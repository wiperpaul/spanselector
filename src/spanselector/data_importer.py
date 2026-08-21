from __future__ import annotations

import csv
import json
import logging
from pathlib import Path

from .models import EventRecord

_sample_text_default = (
    "2026-02-06T11:04:12Z fw-01 sshd[21921]: Accepted password for alice from "
    "10.2.40.77 port 55122 ssh2"
)

_ID_KEYS = ("event_id", "eventid", "id")
_TEXT_KEYS = ("text", "message", "log", "content", "body", "raw", "event", "payload")


def _normalize(value: str) -> str:
    # Strip whitespace and optional UTF-8 BOM to make header matching robust.
    return value.strip().lstrip("\ufeff").lower()


def _resolve_column(fieldnames: list[str], desired: str | None, *, label: str) -> str:
    if not fieldnames:
        raise ValueError("No columns found in data source")

    if desired:
        if desired in fieldnames:
            return desired
        normalized = {_normalize(name): name for name in fieldnames}
        normalized_key = _normalize(desired)
        if normalized_key in normalized:
            logging.info(
                "Using column '%s' for %s (case-insensitive match for '%s')",
                normalized[normalized_key],
                label,
                desired,
            )
            return normalized[normalized_key]
        available = ", ".join(fieldnames)
        raise ValueError(
            f"Requested {label} column '{desired}' not found. Available columns: {available}"
        )

    return ""


def _guess_text_column(fieldnames: list[str]) -> str | None:
    normalized = {_normalize(name): name for name in fieldnames}
    for key in _TEXT_KEYS:
        if key in normalized:
            return normalized[key]
    return None


def _row_to_event_id(row: dict[str, str], index: int, id_column: str | None = None) -> str:
    if id_column:
        value = row.get(id_column)
        if value:
            return str(value)
    normalized = {_normalize(key): value for key, value in row.items()}
    for key in _ID_KEYS:
        value = normalized.get(key)
        if value:
            return str(value)
    return f"event-{index + 1}"


def _iter_csv_rows(
    path: Path, *, delimiter: str, encoding: str
) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(encoding=encoding, newline="") as f:
        reader = csv.DictReader(f, delimiter=delimiter)
        fieldnames = list(reader.fieldnames) if reader.fieldnames else []
        rows: list[dict[str, str]] = []
        for row in reader:
            if not isinstance(row, dict):
                continue
            rows.append({str(k): "" if v is None else str(v) for k, v in row.items()})
    return fieldnames, rows


def _iter_jsonl_rows(path: Path, *, encoding: str) -> tuple[list[str], list[dict[str, str]]]:
    rows: list[dict[str, str]] = []
    fieldnames: list[str] = []
    with path.open(encoding=encoding) as f:
        for line in f:
            raw = line.strip()
            if not raw:
                continue
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise ValueError("JSONL rows must be JSON objects")
            if not fieldnames:
                fieldnames = [str(k) for k in payload.keys()]
            rows.append({str(k): "" if v is None else str(v) for k, v in payload.items()})
    return fieldnames, rows


def load_events(
    path: Path,
    *,
    text_column: str | None = None,
    id_column: str | None = None,
    delimiter: str | None = None,
    encoding: str = "utf-8",
    max_rows: int | None = None,
) -> list[EventRecord]:
    """Load events from a data file for annotation.

    The caller can specify which column contains the unstructured text via
    `text_column`. If omitted, we attempt to guess based on common column names.
    """
    path = Path(path)
    try:
        if not path.exists():
            raise FileNotFoundError(f"Data file not found: {path}")

        suffix = path.suffix.lower()
        if suffix in {".csv", ".tsv"}:
            chosen_delimiter = delimiter or ("\t" if suffix == ".tsv" else ",")
            fieldnames, rows = _iter_csv_rows(path, delimiter=chosen_delimiter, encoding=encoding)
        elif suffix in {".jsonl", ".ndjson"}:
            fieldnames, rows = _iter_jsonl_rows(path, encoding=encoding)
        elif suffix in {".txt"}:
            text = path.read_text(encoding=encoding).strip()
            if not text:
                raise ValueError(f"No valid rows found in {path}")
            return [EventRecord(id="event-1", text=text, meta={})]
        else:
            raise ValueError(f"Unsupported file type: {path.suffix}")

        resolved_text_column = _resolve_column(
            fieldnames, text_column, label="text"
        ) or _guess_text_column(fieldnames)
        if not resolved_text_column:
            available = ", ".join(fieldnames)
            raise ValueError(
                f"Unable to infer text column. Provide text_column. Available columns: {available}"
            )

        resolved_id_column = (
            _resolve_column(fieldnames, id_column, label="id") if id_column else None
        )

        events: list[EventRecord] = []
        seen_ids: set[str] = set()
        for idx, row in enumerate(rows):
            if max_rows is not None and len(events) >= max_rows:
                break
            text = (row.get(resolved_text_column) or "").strip()
            if not text:
                continue
            event_id = _row_to_event_id(row, idx, resolved_id_column)
            if event_id in seen_ids:
                raise ValueError(f"Duplicate event id '{event_id}' in {path}")
            seen_ids.add(event_id)
            meta = {k: (v or "") for k, v in row.items()}
            events.append(EventRecord(id=event_id, text=text, meta=meta))

        if not events:
            raise ValueError(f"No valid rows found in {path}")
        return events
    except Exception as e:
        logging.error("Failed to read data file %s: %s", path, e)
        raise


def load_sample_text(path: Path) -> str:
    """Load sample text from a data file.

    Falls back to a small default string if the file is missing.
    """
    try:
        events = load_events(path)
    except FileNotFoundError:
        logging.warning("Sample data not found at %s, using built-in text", path)
        return _sample_text_default
    parts = [event.text for event in events if event.text]
    return "\n".join(parts) if parts else _sample_text_default
