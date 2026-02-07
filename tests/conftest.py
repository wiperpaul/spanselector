from __future__ import annotations

import json
from pathlib import Path

import pytest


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
