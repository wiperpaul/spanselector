from __future__ import annotations

from pathlib import Path

import pytest

from spanselector.data_importer import load_events, load_sample_text


@pytest.fixture
def sample_rows() -> list[dict[str, str]]:
    return [
        {"id": "e1", "text": "alpha", "source": "one"},
        {"id": "e2", "text": "beta", "source": "two"},
    ]


@pytest.mark.parametrize(
    "suffix,writer,delimiter",
    [
        (".csv", "csv", ","),
        (".tsv", "csv", "\t"),
        (".jsonl", "jsonl", None),
        (".ndjson", "jsonl", None),
    ],
)
def test_load_events_structured_formats(
    tmp_path: Path,
    sample_rows: list[dict[str, str]],
    suffix: str,
    writer: str,
    delimiter,
    write_csv,
    write_jsonl,
) -> None:
    path = tmp_path / f"events{suffix}"
    if writer == "csv":
        write_csv(path, sample_rows, delimiter=delimiter)
    else:
        write_jsonl(path, sample_rows)

    events = load_events(path)
    assert [e.id for e in events] == ["e1", "e2"]
    assert [e.text for e in events] == ["alpha", "beta"]
    assert events[0].meta["source"] == "one"


def test_load_events_txt(tmp_path: Path) -> None:
    path = tmp_path / "events.txt"
    path.write_text("hello world\nsecond line", encoding="utf-8")

    events = load_events(path)
    assert len(events) == 1
    assert events[0].text == "hello world\nsecond line"


@pytest.mark.parametrize("text_column", ["body", "Body", "BODY"])
def test_load_events_text_column_override(tmp_path: Path, text_column: str, write_csv) -> None:
    path = tmp_path / "events.csv"
    write_csv(
        path,
        [
            {"event_id": "a1", "body": "alpha", "misc": "x"},
            {"event_id": "a2", "body": "beta", "misc": "y"},
        ],
    )

    events = load_events(path, text_column=text_column)
    assert [e.id for e in events] == ["a1", "a2"]
    assert [e.text for e in events] == ["alpha", "beta"]


def test_load_events_raises_on_no_valid_rows(tmp_path: Path, write_csv) -> None:
    path = tmp_path / "events.csv"
    write_csv(
        path,
        [
            {"id": "e1", "text": "   ", "source": "x"},
            {"id": "e2", "text": "", "source": "y"},
        ],
    )

    with pytest.raises(ValueError, match="No valid rows"):
        load_events(path)


def test_load_events_raises_on_missing_text_column(tmp_path: Path, write_csv) -> None:
    path = tmp_path / "events.csv"
    write_csv(path, [{"id": "e1", "message_body": "alpha"}])

    with pytest.raises(ValueError, match="Provide text_column"):
        load_events(path)


def test_load_events_missing_file_fails_loudly(tmp_path: Path) -> None:
    path = tmp_path / "missing.csv"

    with pytest.raises(FileNotFoundError, match="Data file not found"):
        load_events(path)


def test_load_sample_text_keeps_demo_fallback(tmp_path: Path) -> None:
    text = load_sample_text(tmp_path / "missing.csv")

    assert "Accepted password" in text


def test_load_events_id_column_override(tmp_path: Path, write_csv) -> None:
    path = tmp_path / "events.csv"
    write_csv(
        path,
        [
            {"custom_id": "x1", "text": "alpha"},
            {"custom_id": "x2", "text": "beta"},
        ],
    )

    events = load_events(path, id_column="custom_id")
    assert [e.id for e in events] == ["x1", "x2"]


def test_load_events_max_rows(tmp_path: Path, write_csv) -> None:
    path = tmp_path / "events.csv"
    write_csv(
        path,
        [
            {"id": "e1", "text": "alpha"},
            {"id": "e2", "text": "beta"},
            {"id": "e3", "text": "gamma"},
        ],
    )

    events = load_events(path, max_rows=2)
    assert [e.id for e in events] == ["e1", "e2"]


def test_load_events_rejects_duplicate_ids(tmp_path: Path, write_csv) -> None:
    path = tmp_path / "events.csv"
    write_csv(
        path,
        [
            {"id": "e1", "text": "alpha"},
            {"id": "e1", "text": "beta"},
        ],
    )

    with pytest.raises(ValueError, match="Duplicate event id 'e1'"):
        load_events(path)
