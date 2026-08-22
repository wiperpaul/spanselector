from __future__ import annotations

import socket
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

IMAGE_TAG = "spanselector:smoke"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
STARTUP_TIMEOUT_SECONDS = 30


def _available_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _docker(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", *args],
        check=check,
        cwd=PROJECT_ROOT,
        text=True,
    )


def _require_docker_daemon() -> None:
    try:
        result = subprocess.run(
            ["docker", "info"],
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        raise SystemExit("Docker is not installed or is not available on PATH.") from None

    if result.returncode == 0:
        return

    detail = f"{result.stderr}\n{result.stdout}".strip().splitlines()
    connection_errors = [line for line in detail if "error during connect" in line.lower()]
    reason = connection_errors[-1] if connection_errors else "Docker did not report a server."
    raise SystemExit(
        "Docker daemon is unavailable. Start your Docker engine or compatible Docker API "
        f"provider, wait until it is ready, and retry.\nDocker said: {reason}"
    )


def _wait_for_app(url: str) -> None:
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                body = response.read().decode("utf-8", errors="replace")
                if response.status == 200 and "spanselector" in body.lower():
                    return
        except (OSError, urllib.error.URLError) as error:
            last_error = error
        time.sleep(0.25)
    raise RuntimeError(f"Container did not serve spanselector at {url}: {last_error}")


def main() -> None:
    _require_docker_daemon()
    container_name = f"spanselector-smoke-{uuid.uuid4().hex[:12]}"
    host_port = _available_port()
    url = f"http://127.0.0.1:{host_port}/"

    _docker("build", "--tag", IMAGE_TAG, ".")
    try:
        _docker(
            "run",
            "--detach",
            "--name",
            container_name,
            "--publish",
            f"127.0.0.1:{host_port}:8080",
            "--env",
            "SHOW=false",
            IMAGE_TAG,
        )
        _wait_for_app(url)
        print(f"Docker smoke test passed: {url}")
    except Exception:
        _docker("logs", container_name, check=False)
        raise
    finally:
        _docker("rm", "--force", container_name, check=False)


if __name__ == "__main__":
    main()
