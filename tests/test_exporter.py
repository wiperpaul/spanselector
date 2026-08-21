from __future__ import annotations

import json

from spanselector.exporter import annotations_to_jsonl
from spanselector.models import Assignment, EventRecord


def test_annotations_to_jsonl_preserves_event_context() -> None:
    events = [
        EventRecord(id="event-1", text="Hello, Jörg", meta={"source": "inbox"}),
        EventRecord(id="event-2", text="No labels yet"),
    ]
    assignments = {"event-1": [Assignment(start=7, end=11, text="Jörg", field="CustomerName")]}

    payload = annotations_to_jsonl(
        events,
        assignments,
        schema_name="Customer Support Ticket",
    ).decode("utf-8")
    records = [json.loads(line) for line in payload.splitlines()]

    assert records[0] == {
        "id": "event-1",
        "text": "Hello, Jörg",
        "metadata": {"source": "inbox"},
        "schema": "Customer Support Ticket",
        "annotations": [
            {
                "start": 7,
                "end": 11,
                "text": "Jörg",
                "field": "CustomerName",
            }
        ],
    }
    assert records[1]["annotations"] == []
