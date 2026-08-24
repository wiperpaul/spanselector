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


def _drag_opening_text(page: Page, textarea) -> None:
    """Drag across the first few characters using the rendered font metrics."""
    textarea.scroll_into_view_if_needed()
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


@pytest.fixture
def live_server() -> Iterator[str]:
    """Run an isolated app because the local workbench has process-scoped state."""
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
            # NiceGUI otherwise opens the system browser for every test server.
            "SHOW": "false",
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

    _drag_opening_text(page, textarea)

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
    expect(page.locator(".selection-range")).to_have_text(
        f"{selection['start']}..{selection['end']}"
    )
    expect(page.locator(".selection-text")).to_have_text(selection["text"])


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
    expect(page.locator(".selection-range")).to_have_text(f"0..{selection['end']}")
    expect(page.locator(".selection-text")).to_have_text(selection["text"])


@pytest.mark.e2e
def test_workspace_has_semantic_structure_and_named_controls(page: Page, live_server: str) -> None:
    page.goto(live_server)

    expect(page.get_by_role("heading", name="spanselector", level=1)).to_be_visible()
    expect(page.get_by_role("heading", name="Source text", level=2)).to_be_visible()
    expect(page.get_by_role("textbox", name="Source text")).to_be_visible()
    expect(page.get_by_role("combobox", name="Schema")).to_be_visible()
    assert page.get_by_role("main").count() == 1
    assert (
        page.locator(".scope-badge").evaluate(
            "element => getComputedStyle(element).backgroundColor"
        )
        != "rgb(95, 141, 246)"
    )
    assert (
        page.get_by_role("button", name="Complete & next")
        .locator(".q-btn__content")
        .evaluate("element => getComputedStyle(element).color")
        != "rgb(255, 255, 255)"
    )


@pytest.mark.e2e
def test_skip_defers_the_current_event_and_advances(page: Page, live_server: str) -> None:
    page.goto(live_server)
    first_text = page.locator(".log-box textarea").input_value()

    page.get_by_role("button", name="Skip for now").click()

    expect(page.get_by_text("Event 2 of 7", exact=True)).to_be_visible()
    expect(page.locator(".log-box textarea")).not_to_have_value(first_text)
    expect(page.get_by_text("0 completed · 1 skipped · 0 unable · 6 remaining")).to_be_visible()


@pytest.mark.e2e
def test_native_word_navigation_shortcuts_are_not_intercepted(page: Page, live_server: str) -> None:
    page.goto(live_server)
    textarea = page.locator(".log-box textarea")
    textarea.evaluate("element => { element.focus(); element.setSelectionRange(0, 0); }")
    page.evaluate(
        """
        () => {
            window.wordNavigationEvents = [];
            document.addEventListener('keydown', event => {
                if (event.ctrlKey && event.code === 'ArrowRight') {
                    window.wordNavigationEvents.push({
                        shift: event.shiftKey,
                        prevented: event.defaultPrevented,
                    });
                }
            });
        }
        """
    )

    page.keyboard.press("Control+ArrowRight")
    page.keyboard.press("Control+Shift+ArrowRight")

    events = page.evaluate("window.wordNavigationEvents")
    assert events == [
        {"shift": False, "prevented": False},
        {"shift": True, "prevented": False},
    ]
    expect(page.get_by_text("Event 1 of 7", exact=True)).to_be_visible()


@pytest.mark.e2e
def test_label_chip_assigns_pending_span_without_separate_button(
    page: Page, live_server: str
) -> None:
    page.goto(live_server)
    textarea = page.locator(".log-box textarea")
    _drag_opening_text(page, textarea)
    selected_text = textarea.evaluate(
        "element => element.value.slice(element.selectionStart, element.selectionEnd)"
    )

    expect(page.get_by_role("button", name="1 TicketId")).to_be_visible()
    expect(page.get_by_role("button", name="Assign selected span")).to_have_count(0)
    page.get_by_role("button", name="1 TicketId").click()

    expect(page.locator(".assignment-row")).to_contain_text("TicketId")
    expect(page.locator(".assignment-row")).to_contain_text(selected_text)
    expect(page.locator(".selection-tray")).to_contain_text("Select text to reveal labels")


@pytest.mark.e2e
def test_pending_selection_requires_a_label_or_explicit_clear(page: Page, live_server: str) -> None:
    page.goto(live_server)
    textarea = page.locator(".log-box textarea")
    _drag_opening_text(page, textarea)

    finish = page.get_by_role("button", name="Complete & next")
    expect(finish).to_be_disabled()
    assert (
        finish.evaluate("element => getComputedStyle(element).backgroundColor")
        != "rgb(95, 141, 246)"
    )
    expect(page.get_by_text("Selection pending · apply a label or clear it first")).to_be_visible()

    page.get_by_role("button", name="Clear selection").click()

    expect(page.locator(".selection-tray")).to_contain_text("Select text to reveal labels")
    expect(finish).to_be_enabled()


@pytest.mark.e2e
def test_number_shortcut_assigns_and_undo_removes_span(page: Page, live_server: str) -> None:
    page.goto(live_server)
    textarea = page.locator(".log-box textarea")
    _drag_opening_text(page, textarea)
    expect(page.locator(".selection-tray")).to_contain_text("Apply a label")

    page.keyboard.press("2")
    expect(page.locator(".assignment-row")).to_contain_text("CreatedAt")
    page.wait_for_timeout(250)

    textarea.focus()
    page.keyboard.press("Control+Z")
    expect(page.locator(".assignment-row")).to_have_count(0)
    expect(page.locator(".empty-state")).to_have_text("No spans assigned yet")


@pytest.mark.e2e
def test_complete_shortcut_validates_requirements_and_advances(
    page: Page, live_server: str
) -> None:
    page.goto(live_server)
    textarea = page.locator(".log-box textarea")
    _drag_opening_text(page, textarea)
    expect(page.locator(".selection-tray")).to_contain_text("Apply a label")
    page.keyboard.press("1")
    expect(page.locator(".assignment-row")).to_contain_text("TicketId")
    page.get_by_role("button", name="Confirm IssueSummary absent").click()
    page.wait_for_timeout(250)

    textarea.focus()
    page.keyboard.press("Control+Enter")
    expect(page.get_by_text("Event 2 of 7", exact=True)).to_be_visible()
    expect(page.get_by_text("0 of 2", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Confirm TicketId absent")).to_be_visible()

    page.get_by_role("button", name="Previous").click()
    expect(page.get_by_text("Event 1 of 7", exact=True)).to_be_visible()
    expect(page.get_by_text("2 of 2", exact=True)).to_be_visible()
    expect(page.locator(".assignment-row")).to_contain_text("TicketId")
    expect(page.get_by_text("Completed", exact=True)).to_be_visible()


@pytest.mark.e2e
def test_incomplete_event_cannot_be_completed(page: Page, live_server: str) -> None:
    page.goto(live_server)

    page.get_by_role("button", name="Complete & next").click()

    expect(page.get_by_text("Event 1 of 7", exact=True)).to_be_visible()
    expect(page.get_by_text("0 of 2", exact=True)).to_be_visible()
    expect(page.get_by_text("Required fields need a conclusion", exact=False)).to_be_visible()


@pytest.mark.e2e
def test_event_can_be_marked_unlabelable_with_a_reason(page: Page, live_server: str) -> None:
    page.goto(live_server)

    page.get_by_role("button", name="Unable to label", exact=True).click()
    dialog = page.locator(".outcome-dialog")
    expect(dialog).to_be_visible()
    dialog.get_by_label("Reason").click()
    page.get_by_text("Insufficient context", exact=True).click()
    dialog.get_by_role("button", name="Mark unable & next").click()

    expect(page.get_by_text("Event 2 of 7", exact=True)).to_be_visible()
    expect(page.get_by_text("0 completed · 0 skipped · 1 unable · 6 remaining")).to_be_visible()


@pytest.mark.e2e
def test_export_preflight_explains_unresolved_events(page: Page, live_server: str) -> None:
    page.goto(live_server)

    page.get_by_role("button", name="Export JSONL").click()

    dialog = page.locator(".export-dialog")
    expect(dialog).to_be_visible()
    expect(dialog.get_by_role("heading", name="Export review", level=2)).to_be_visible()
    expect(dialog.get_by_text("7 unresolved events will be included as drafts.")).to_be_visible()
    expect(dialog.get_by_role("button", name="Export anyway")).to_be_visible()
    dialog.get_by_role("button", name="Continue reviewing").click()
    expect(dialog).to_be_hidden()


@pytest.mark.e2e
def test_shortcut_reference_is_available_from_bottom_helper(page: Page, live_server: str) -> None:
    page.goto(live_server)

    expect(page.locator(".shortcut-bar")).to_contain_text("1–9")
    page.get_by_role("button", name="All shortcuts").click()
    expect(page.get_by_text("Keyboard shortcuts", exact=True)).to_be_visible()
    expect(page.get_by_text("Enable workspace shortcuts", exact=True)).to_be_visible()
    page.get_by_role("button", name="Close shortcut reference").click()
    expect(page.get_by_text("Keyboard shortcuts", exact=True)).to_be_hidden()


@pytest.mark.e2e
def test_selected_schema_can_be_previewed_and_closed(page: Page, live_server: str) -> None:
    page.goto(live_server)

    page.get_by_role("button", name="Preview selected schema").click()

    dialog = page.locator(".schema-preview-dialog")
    expect(dialog).to_be_visible()
    expect(dialog.get_by_text("Schema preview", exact=True)).to_be_visible()
    expect(dialog.get_by_text("Customer Support Ticket", exact=True)).to_be_visible()
    expect(
        dialog.get_by_text("9 labels in selection order · Strict review", exact=True)
    ).to_be_visible()
    expect(dialog.get_by_text("TicketId", exact=True)).to_be_visible()
    expect(dialog.get_by_text("Resolution", exact=True)).to_be_visible()

    dialog.get_by_role("button", name="Close schema preview").click()
    expect(dialog).to_be_hidden()


@pytest.mark.e2e
def test_best_effort_schema_can_finish_without_conclusions(page: Page, live_server: str) -> None:
    page.goto(live_server)

    page.locator(".setup-panel .q-select").click()
    page.locator(".q-menu").get_by_text("Project Meeting Notes", exact=True).click()

    expect(page.get_by_text("Best effort", exact=True)).to_be_visible()
    expect(page.get_by_text("Required conclusions", exact=True)).to_have_count(0)
    page.get_by_role("button", name="Finish with no labels").click()
    expect(page.get_by_text("Event 2 of 7", exact=True)).to_be_visible()


@pytest.mark.e2e
def test_shortcuts_can_be_disabled_from_reference(page: Page, live_server: str) -> None:
    page.goto(live_server)
    page.get_by_role("button", name="All shortcuts").click()
    toggle = page.locator(".shortcut-toggle-input")
    toggle.click()
    expect(page.locator(".shortcut-status")).to_have_text("Off")
    page.get_by_role("button", name="Close shortcut reference").click()
    expect(page.get_by_text("Keyboard shortcuts", exact=True)).to_be_hidden()

    textarea = page.locator(".log-box textarea")
    _drag_opening_text(page, textarea)
    native_selection = textarea.evaluate(
        "element => ({start: element.selectionStart, end: element.selectionEnd})"
    )
    assert native_selection["end"] > native_selection["start"]
    expect(page.locator(".selection-tray")).to_contain_text("Apply a label")
    page.keyboard.press("1")
    expect(page.locator(".assignment-row")).to_have_count(0)
    expect(page.locator(".selection-tray")).to_contain_text("Apply a label")
