import pytest

from spanselector.models import (
    AnnotationMode,
    Assignment,
    EventRecord,
    EventStatus,
    SchemaDefinition,
    UnlabelableReason,
)
from spanselector.session import (
    AnnotationSession,
    IncompleteEventError,
    SelectionRequiredError,
    StaleSelectionError,
    UnknownLabelError,
)


def make_session() -> AnnotationSession:
    return AnnotationSession.create(
        [EventRecord(id="one", text="alpha beta"), EventRecord(id="two", text="gamma")],
        {
            "entities": SchemaDefinition(
                annotation_mode=AnnotationMode.STRICT,
                fields=["name", "date"],
                required_fields=["name"],
            ),
            "sentiment": SchemaDefinition(fields=["positive", "negative"]),
        },
        "entities",
    )


def select_alpha(session: AnnotationSession) -> None:
    session.state.selection.start = 0
    session.state.selection.end = 5
    session.state.selection.text = "alpha"


def test_add_and_undo_are_automatically_retained() -> None:
    session = make_session()
    select_alpha(session)

    assignment = session.add_assignment("name")

    assert assignment.text == "alpha"
    assert session.state.selection.text == ""
    assert session.total_assignment_count() == 1
    assert session.has_assignments() is True
    assert session.state.saved_assignments["one"] == [assignment]

    removed = session.undo_last_assignment()
    assert removed == assignment
    assert session.state.saved_assignments["one"] == []


def test_load_restores_independent_automatic_event_drafts() -> None:
    session = make_session()
    select_alpha(session)
    session.add_assignment()

    session.load_event(1)
    assert session.state.assignment_manager.get_all() == []

    session.load_event(0)
    assert session.state.assignment_manager.get_all() == [
        Assignment(start=0, end=5, text="alpha", field="name")
    ]


def test_schema_change_discards_annotations_only_when_confirmed() -> None:
    session = make_session()
    select_alpha(session)
    session.add_assignment()

    session.apply_schema_change("sentiment", discard_existing=True)

    assert session.state.selected_field == "positive"
    assert session.state.saved_assignments["one"] == []
    assert session.has_assignments() is False


def test_required_fields_need_a_label_or_not_present_conclusion() -> None:
    session = make_session()

    with pytest.raises(IncompleteEventError) as error:
        session.complete_current()
    assert error.value.missing_fields == ["name"]

    session.set_field_not_present("name", not_present=True)
    session.complete_current()

    assert session.current_review.status is EventStatus.COMPLETED
    assert session.current_review.not_present_fields == {"name"}


def test_best_effort_event_can_finish_without_field_conclusions() -> None:
    session = make_session()
    session.apply_schema_change("sentiment", discard_existing=False)

    session.complete_current()

    assert session.annotation_mode is AnnotationMode.BEST_EFFORT
    assert session.current_review.status is EventStatus.COMPLETED


def test_assignment_replaces_not_present_conclusion_and_reopens_event() -> None:
    session = make_session()
    session.set_field_not_present("name", not_present=True)
    session.complete_current()

    select_alpha(session)
    session.add_assignment("name")

    assert session.current_review.status is EventStatus.DRAFT
    assert session.current_review.not_present_fields == set()


def test_skip_is_deferred_draft_and_returns_after_regular_events() -> None:
    session = make_session()

    session.skip_current()
    assert session.current_review.status is EventStatus.DRAFT
    assert session.current_review.deferred is True
    assert session.next_pending_index() == 1

    session.load_event(1)
    session.set_field_not_present("name", not_present=True)
    session.complete_current()
    assert session.next_pending_index() == 0

    session.load_event(0)
    session.resume_current()
    session.skip_current()

    assert session.next_pending_index() is None
    assert session.review_counts() == {
        "completed": 1,
        "unlabelable": 0,
        "skipped": 1,
        "remaining": 0,
    }


def test_unlabelable_is_a_terminal_outcome_with_a_reason() -> None:
    session = make_session()

    session.mark_current_unlabelable(
        UnlabelableReason.INSUFFICIENT_CONTEXT,
        note="The referenced attachment is unavailable.",
    )

    assert session.current_review.status is EventStatus.UNLABELABLE
    assert session.current_review.unlabelable_reason is UnlabelableReason.INSUFFICIENT_CONTEXT
    assert session.current_review.unlabelable_note == "The referenced attachment is unavailable."


def test_other_unlabelable_reason_requires_a_note() -> None:
    session = make_session()

    with pytest.raises(ValueError, match="Add a note"):
        session.mark_current_unlabelable(UnlabelableReason.OTHER)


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
