import pytest

from spanselector.models import Assignment, EventRecord, SchemaDefinition
from spanselector.session import (
    AnnotationSession,
    SelectionRequiredError,
    StaleSelectionError,
    UnknownLabelError,
)


def make_session() -> AnnotationSession:
    return AnnotationSession.create(
        [EventRecord(id="one", text="alpha beta"), EventRecord(id="two", text="gamma")],
        {
            "entities": SchemaDefinition(fields=["name"]),
            "sentiment": SchemaDefinition(fields=["positive", "negative"]),
        },
        "entities",
    )


def select_alpha(session: AnnotationSession) -> None:
    session.state.selection.start = 0
    session.state.selection.end = 5
    session.state.selection.text = "alpha"


def test_add_undo_and_save_are_session_transitions() -> None:
    session = make_session()
    select_alpha(session)

    assignment = session.add_assignment("name")

    assert assignment.text == "alpha"
    assert session.state.dirty is True
    assert session.state.selection.text == ""
    assert session.total_assignment_count() == 1

    session.save_current()
    assert session.state.dirty is False
    assert session.has_assignments() is True

    removed = session.undo_last_assignment()
    assert removed == assignment
    assert session.state.dirty is True


def test_load_and_discard_restore_independent_event_drafts() -> None:
    session = make_session()
    select_alpha(session)
    session.add_assignment()
    session.save_current()

    session.load_event(1)
    assert session.state.assignment_manager.get_all() == []

    session.load_event(0)
    session.remove_assignment(0)
    session.discard_current()

    assert session.state.assignment_manager.get_all() == [
        Assignment(start=0, end=5, text="alpha", field="name")
    ]


def test_schema_change_discards_annotations_only_when_confirmed() -> None:
    session = make_session()
    select_alpha(session)
    session.add_assignment()
    session.save_current()

    session.apply_schema_change("sentiment", discard_existing=True)

    assert session.state.selected_field == "positive"
    assert session.state.saved_assignments["one"] == []
    assert session.has_assignments() is False


def test_assignment_reports_selection_errors() -> None:
    session = make_session()

    with pytest.raises(SelectionRequiredError):
        session.add_assignment()

    select_alpha(session)
    with pytest.raises(UnknownLabelError):
        session.add_assignment("missing")

    session.state.selection.text = "stale"
    with pytest.raises(StaleSelectionError):
        session.add_assignment()
