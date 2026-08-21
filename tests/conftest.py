from __future__ import annotations

import json
from pathlib import Path

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--run-e2e",
        action="store_true",
        default=False,
        help="run browser-level end-to-end tests",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if config.getoption("--run-e2e"):
        return

    skip_e2e = pytest.mark.skip(reason="use --run-e2e to run browser tests")
    for item in items:
        if "e2e" in item.keywords:
            item.add_marker(skip_e2e)


def _write_csv(path: Path, rows: list[dict[str, str]], *, delimiter: str = ",") -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    headers = list(rows[0].keys())
    lines = [delimiter.join(headers)]
    for row in rows:
        lines.append(delimiter.join(row.get(h, "") for h in headers))
    path.write_text("\n".join(lines), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, str]]) -> None:
    lines = [json.dumps(row) for row in rows]
    path.write_text("\n".join(lines), encoding="utf-8")


@pytest.fixture
def write_csv():
    return _write_csv


@pytest.fixture
def write_jsonl():
    return _write_jsonl
