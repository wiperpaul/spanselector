from __future__ import annotations

import json
from collections.abc import Iterable, Mapping

from .models import AnnotationMode, Assignment, EventRecord, EventReview, EventStatus


def annotations_to_jsonl(
    events: Iterable[EventRecord],
    assignments_by_event: Mapping[str, list[Assignment]],
    *,
    schema_name: str,
    annotation_mode: AnnotationMode | str = AnnotationMode.BEST_EFFORT,
    schema_fields: Iterable[str] = (),
    reviews_by_event: Mapping[str, EventReview] | None = None,
) -> bytes:
    """Serialize every input event and its annotations as UTF-8 JSON Lines."""
    lines: list[str] = []
    mode = AnnotationMode(annotation_mode)
    fields = list(schema_fields)
    for event in events:
        assignments = assignments_by_event.get(event.id, [])
        review = (reviews_by_event or {}).get(event.id, EventReview())
        labelled_fields = {assignment.field for assignment in assignments}
        record = {
            "id": event.id,
            "text": event.text,
            "metadata": event.meta,
            "schema": schema_name,
            "annotation_mode": mode.value,
            "status": review.status.value,
            "deferred": review.deferred,
            "field_conclusions": {
                field: (
                    "labelled"
                    if field in labelled_fields
                    else "confirmed_absent"
                    if field in review.not_present_fields
                    else "not_reviewed"
                )
                for field in fields
            },
            "annotations": [assignment.model_dump(mode="json") for assignment in assignments],
        }
        if review.status is EventStatus.UNLABELABLE and review.unlabelable_reason is not None:
            record["unlabelable_reason"] = review.unlabelable_reason.value
            if review.unlabelable_note:
                record["unlabelable_note"] = review.unlabelable_note
        lines.append(json.dumps(record, ensure_ascii=False))
    return ("\n".join(lines) + "\n").encode("utf-8")
