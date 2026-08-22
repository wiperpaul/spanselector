from __future__ import annotations

from collections.abc import Mapping, Sequence

from .models import (
    AnnotationMode,
    AppState,
    Assignment,
    EventRecord,
    EventReview,
    EventStatus,
    SchemaDefinition,
    UnlabelableReason,
)


class SelectionRequiredError(ValueError):
    """Raised when an assignment is requested without a selected span."""


class StaleSelectionError(ValueError):
    """Raised when the selected text no longer matches the current event."""


class UnknownLabelError(ValueError):
    """Raised when an assignment refers to a label outside the active schema."""


class IncompleteEventError(ValueError):
    """Raised when required fields do not have explicit conclusions."""

    def __init__(self, missing_fields: Sequence[str]) -> None:
        self.missing_fields = list(missing_fields)
        super().__init__(f"Required fields need a conclusion: {', '.join(self.missing_fields)}")


def _clone_assignments(assignments: Sequence[Assignment]) -> list[Assignment]:
    return [assignment.model_copy() for assignment in assignments]


class AnnotationSession:
    """Framework-free state transitions for an annotation session."""

    def __init__(
        self,
        state: AppState,
        schemas: Mapping[str, SchemaDefinition],
    ) -> None:
        self.state = state
        self.schemas = schemas

    @classmethod
    def create(
        cls,
        events: Sequence[EventRecord],
        schemas: Mapping[str, SchemaDefinition],
        preferred_schema: str,
    ) -> AnnotationSession:
        if not schemas:
            raise ValueError("At least one annotation schema is required")

        selected_schema = preferred_schema if preferred_schema in schemas else next(iter(schemas))
        schema_fields = list(schemas[selected_schema].fields)
        event_list = list(events)
        state = AppState(
            events=event_list,
            saved_assignments={event.id: [] for event in event_list},
            event_reviews={event.id: EventReview() for event in event_list},
            selected_schema=selected_schema,
            schema_fields=schema_fields,
            selected_field=schema_fields[0],
        )
        return cls(state, schemas)

    @property
    def field_colors(self) -> dict[str, str]:
        return self.schemas[self.state.selected_schema].colors

    @property
    def annotation_mode(self) -> AnnotationMode:
        return self.schemas[self.state.selected_schema].annotation_mode

    @property
    def required_fields(self) -> list[str]:
        return list(self.schemas[self.state.selected_schema].required_fields)

    @property
    def current_review(self) -> EventReview:
        return self.state.event_reviews[self.state.current_event().id]

    def _persist_current_assignments(self) -> None:
        event_id = self.state.current_event().id
        self.state.saved_assignments[event_id] = _clone_assignments(
            self.state.assignment_manager.get_all()
        )

    def _reopen_current(self) -> None:
        review = self.current_review
        review.status = EventStatus.DRAFT
        review.deferred = False
        review.unlabelable_reason = None
        review.unlabelable_note = ""

    def total_assignment_count(self) -> int:
        """Count automatically retained assignments across the session."""
        return sum(
            len(self.state.saved_assignments.get(event.id, [])) for event in self.state.events
        )

    def has_assignments(self) -> bool:
        return bool(self.state.assignment_manager.get_all()) or any(
            self.state.saved_assignments.get(event.id) for event in self.state.events
        )

    def clear_selection(self) -> None:
        self.state.selection.start = 0
        self.state.selection.end = 0
        self.state.selection.text = ""

    def add_assignment(self, field: str | None = None) -> Assignment:
        selection = self.state.selection
        if selection.end <= selection.start:
            raise SelectionRequiredError("Select a text span first")

        target_field = field or self.state.selected_field
        if target_field not in self.state.schema_fields:
            raise UnknownLabelError(f"Unknown label: {target_field}")

        selected_text = self.state.current_event().text[selection.start : selection.end]
        if selected_text != selection.text:
            raise StaleSelectionError("Selection is stale; select the span again")

        assignment = Assignment(
            start=selection.start,
            end=selection.end,
            text=selection.text,
            field=target_field,
        )
        self.state.assignment_manager.add(assignment)
        self.state.undo_stack.append(assignment.model_copy())
        self.state.selected_field = target_field
        self.current_review.not_present_fields.discard(target_field)
        self._reopen_current()
        self._persist_current_assignments()
        self.clear_selection()
        return assignment

    def undo_last_assignment(self) -> Assignment | None:
        while self.state.undo_stack:
            assignment = self.state.undo_stack.pop()
            if not self.state.assignment_manager.remove_exact(assignment):
                continue
            self._reopen_current()
            self._persist_current_assignments()
            return assignment
        return None

    def remove_assignment(self, index: int) -> None:
        self.state.assignment_manager.remove(index)
        self._reopen_current()
        self._persist_current_assignments()

    def save_current(self) -> None:
        """Persist the active draft; mutations normally do this automatically."""
        self._persist_current_assignments()

    def load_event(self, index: int) -> None:
        if not 0 <= index < len(self.state.events):
            raise IndexError("event index out of range")
        self._persist_current_assignments()
        self.state.current_index = index
        saved = self.state.saved_assignments.get(self.state.current_event().id, [])
        self.state.assignment_manager.replace_all(_clone_assignments(saved))
        self.state.undo_stack.clear()
        self.clear_selection()

    def labelled_fields(self) -> set[str]:
        return {assignment.field for assignment in self.state.assignment_manager.get_all()}

    def missing_required_fields(self) -> list[str]:
        concluded = self.labelled_fields() | self.current_review.not_present_fields
        return [field for field in self.required_fields if field not in concluded]

    def set_field_not_present(self, field: str, *, not_present: bool) -> None:
        if field not in self.required_fields:
            raise UnknownLabelError(f"Field is not required: {field}")
        if not_present and field in self.labelled_fields():
            raise ValueError(f"Remove the {field} annotations before marking it not present")

        self._reopen_current()
        if not_present:
            self.current_review.not_present_fields.add(field)
        else:
            self.current_review.not_present_fields.discard(field)

    def complete_current(self) -> None:
        missing = self.missing_required_fields()
        if missing:
            raise IncompleteEventError(missing)
        self._persist_current_assignments()
        review = self.current_review
        review.status = EventStatus.COMPLETED
        review.deferred = False
        review.unlabelable_reason = None
        review.unlabelable_note = ""

    def skip_current(self) -> None:
        self._persist_current_assignments()
        review = self.current_review
        review.status = EventStatus.DRAFT
        review.deferred = True
        review.unlabelable_reason = None
        review.unlabelable_note = ""

    def mark_current_unlabelable(
        self,
        reason: UnlabelableReason | str,
        *,
        note: str = "",
    ) -> None:
        resolved_reason = UnlabelableReason(reason)
        cleaned_note = note.strip()
        if resolved_reason is UnlabelableReason.OTHER and not cleaned_note:
            raise ValueError("Add a note when selecting Other")

        self._persist_current_assignments()
        review = self.current_review
        review.status = EventStatus.UNLABELABLE
        review.deferred = False
        review.unlabelable_reason = resolved_reason
        review.unlabelable_note = cleaned_note

    def resume_current(self) -> None:
        if self.current_review.status is EventStatus.DRAFT:
            self.current_review.deferred = False

    def next_pending_index(self) -> int | None:
        """Prefer untouched drafts, then return deferred drafts for another pass."""
        current = self.state.current_index
        ordered_indices = list(range(current + 1, len(self.state.events))) + list(range(0, current))
        for deferred in (False, True):
            for index in ordered_indices:
                event_id = self.state.events[index].id
                review = self.state.event_reviews[event_id]
                if review.status is EventStatus.DRAFT and review.deferred is deferred:
                    return index
        return None

    def review_counts(self) -> dict[str, int]:
        reviews = self.state.event_reviews.values()
        completed = sum(review.status is EventStatus.COMPLETED for review in reviews)
        unlabelable = sum(review.status is EventStatus.UNLABELABLE for review in reviews)
        skipped = sum(review.status is EventStatus.DRAFT and review.deferred for review in reviews)
        return {
            "completed": completed,
            "unlabelable": unlabelable,
            "skipped": skipped,
            "remaining": len(self.state.events) - completed - unlabelable - skipped,
        }

    def has_progress(self) -> bool:
        return self.has_assignments() or any(
            review.status is not EventStatus.DRAFT or review.deferred or review.not_present_fields
            for review in self.state.event_reviews.values()
        )

    def apply_schema_change(self, new_schema: str, *, discard_existing: bool) -> None:
        if new_schema not in self.schemas:
            raise ValueError(f"Unknown schema: {new_schema}")
        if discard_existing:
            for event in self.state.events:
                self.state.saved_assignments[event.id] = []
                self.state.event_reviews[event.id] = EventReview()
            self.state.assignment_manager.replace_all([])
        self.state.undo_stack.clear()
        self.clear_selection()
        self.state.selected_schema = new_schema
        self.state.schema_fields = list(self.schemas[new_schema].fields)
        self.state.selected_field = self.state.schema_fields[0]
