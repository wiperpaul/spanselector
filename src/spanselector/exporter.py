from __future__ import annotations

import json
from collections.abc import Iterable, Mapping

from .models import Assignment, EventRecord


def annotations_to_jsonl(
    events: Iterable[EventRecord],
    assignments_by_event: Mapping[str, list[Assignment]],
    *,
    schema_name: str,
) -> bytes:
    """Serialize every input event and its annotations as UTF-8 JSON Lines."""
    lines: list[str] = []
    for event in events:
        record = {
            "id": event.id,
            "text": event.text,
            "metadata": event.meta,
            "schema": schema_name,
            "annotations": [
                assignment.model_dump(mode="json")
                for assignment in assignments_by_event.get(event.id, [])
            ],
        }
        lines.append(json.dumps(record, ensure_ascii=False))
    return ("\n".join(lines) + "\n").encode("utf-8")
