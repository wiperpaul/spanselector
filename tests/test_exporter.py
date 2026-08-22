from __future__ import annotations

import json

from spanselector.exporter import annotations_to_jsonl
from spanselector.models import (
    AnnotationMode,
    Assignment,
    EventRecord,
    EventReview,
    EventStatus,
    UnlabelableReason,
)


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
        annotation_mode=AnnotationMode.STRICT,
        schema_fields=["CustomerName", "IssueSummary"],
        reviews_by_event={
            "event-1": EventReview(status=EventStatus.COMPLETED),
            "event-2": EventReview(
                status=EventStatus.UNLABELABLE,
                unlabelable_reason=UnlabelableReason.INSUFFICIENT_CONTEXT,
                unlabelable_note="Missing attachment",
            ),
        },
    ).decode("utf-8")
    records = [json.loads(line) for line in payload.splitlines()]

    assert records[0] == {
        "id": "event-1",
        "text": "Hello, Jörg",
        "metadata": {"source": "inbox"},
        "schema": "Customer Support Ticket",
        "annotation_mode": "strict",
        "status": "completed",
        "deferred": False,
        "field_conclusions": {
            "CustomerName": "labelled",
            "IssueSummary": "not_reviewed",
        },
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
    assert records[1]["status"] == "unlabelable"
    assert records[1]["unlabelable_reason"] == "insufficient_context"
    assert records[1]["unlabelable_note"] == "Missing attachment"


def test_best_effort_export_keeps_unlabelled_fields_not_reviewed() -> None:
    payload = annotations_to_jsonl(
        [EventRecord(id="event-1", text="Partial annotation")],
        {"event-1": []},
        schema_name="Exploration",
        annotation_mode=AnnotationMode.BEST_EFFORT,
        schema_fields=["Person", "Organization"],
        reviews_by_event={"event-1": EventReview(status=EventStatus.COMPLETED)},
    ).decode("utf-8")

    record = json.loads(payload)
    assert record["annotation_mode"] == "best_effort"
    assert record["field_conclusions"] == {
        "Person": "not_reviewed",
        "Organization": "not_reviewed",
    }
