from __future__ import annotations

from spanselector.models import Selection
from spanselector.selection import apply_selection_payload


def test_apply_selection_payload_updates_selection() -> None:
    selection = Selection(start=0, end=0, text="")

    applied = apply_selection_payload(
        selection,
        {"start": 7, "end": 11, "text": "Jörg"},
    )

    assert applied is True
    assert selection == Selection(start=7, end=11, text="Jörg")


def test_apply_selection_payload_rejects_inconsistent_range() -> None:
    selection = Selection(start=1, end=2, text="a")

    applied = apply_selection_payload(
        selection,
        {"start": 7, "end": 12, "text": "Jörg"},
    )

    assert applied is False
    assert selection == Selection(start=1, end=2, text="a")
