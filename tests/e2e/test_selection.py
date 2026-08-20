from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")
expect = playwright_api.expect

if TYPE_CHECKING:
    from playwright.sync_api import Page


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _available_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="session")
def live_server() -> Iterator[str]:
    port = _available_port()
    base_url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    # NiceGUI uses this pytest variable to enable its own Screen fixture mode.
    # This subprocess is an ordinary app server controlled by Playwright.
    env.pop("PYTEST_CURRENT_TEST", None)
    env.update(
        {
            "DATA_PATH": str(PROJECT_ROOT / "src" / "spanselector" / "data" / "sample.csv"),
            "HOST": "127.0.0.1",
            "PORT": str(port),
            "RELOAD": "false",
        }
    )
    process = subprocess.Popen(
        [sys.executable, "-m", "spanselector.main"],
        cwd=PROJECT_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if process.poll() is not None:
            output = process.stdout.read() if process.stdout else ""
            pytest.fail(f"spanselector exited before it was ready:\n{output}")
        try:
            with urllib.request.urlopen(base_url, timeout=0.5):
                break
        except (OSError, urllib.error.URLError):
            time.sleep(0.1)
    else:
        process.terminate()
        pytest.fail(f"spanselector did not become ready at {base_url}")

    yield base_url

    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)
    if process.stdout:
        process.stdout.close()


@pytest.mark.e2e
def test_pointer_drag_updates_selection_range_and_text(page: Page, live_server: str) -> None:
    page.goto(live_server)
    textarea = page.locator(".log-box textarea")
    expect(textarea).to_be_visible()

    # Locate the first line using the control's real font metrics, then perform the
    # same down/move/up sequence as a user dragging across its opening characters.
    points = textarea.evaluate(
        """
        element => {
            const style = getComputedStyle(element);
            const rect = element.getBoundingClientRect();
            const canvas = document.createElement('canvas');
            const context = canvas.getContext('2d');
            context.font = style.font;
            const width = context.measureText(element.value.slice(0, 8)).width;
            const paddingLeft = parseFloat(style.paddingLeft) || 0;
            const paddingTop = parseFloat(style.paddingTop) || 0;
            const lineHeight = parseFloat(style.lineHeight)
                || (parseFloat(style.fontSize) || 16) * 1.2;
            return {
                startX: rect.left + paddingLeft + 1,
                endX: rect.left + paddingLeft + width,
                y: rect.top + paddingTop + lineHeight / 2,
            };
        }
        """
    )
    page.mouse.move(points["startX"], points["y"])
    page.mouse.down()
    page.mouse.move(points["endX"], points["y"], steps=8)
    page.mouse.up()

    page.wait_for_timeout(250)
    selection = textarea.evaluate(
        """
        element => ({
            start: element.selectionStart,
            end: element.selectionEnd,
            text: element.value.slice(element.selectionStart, element.selectionEnd),
        })
        """
    )
    assert selection["end"] > selection["start"]
    expect(page.locator(".selection-value").nth(0)).to_have_text(
        f"{selection['start']}..{selection['end']}"
    )
    expect(page.locator(".selection-value").nth(1)).to_have_text(selection["text"])


@pytest.mark.e2e
def test_keyboard_selection_updates_selection_range_and_text(page: Page, live_server: str) -> None:
    page.goto(live_server)
    textarea = page.locator(".log-box textarea")
    expect(textarea).to_be_visible()

    textarea.click()
    page.keyboard.press("Control+A")
    selection = textarea.evaluate(
        """
        element => ({
            start: element.selectionStart,
            end: element.selectionEnd,
            text: element.value.slice(element.selectionStart, element.selectionEnd),
        })
        """
    )

    assert selection["start"] == 0
    assert selection["text"]
    expect(page.locator(".selection-value").nth(0)).to_have_text(f"0..{selection['end']}")
    expect(page.locator(".selection-value").nth(1)).to_have_text(selection["text"])
