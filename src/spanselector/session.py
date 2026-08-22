from __future__ import annotations

from collections.abc import Mapping, Sequence

from .models import AppState, Assignment, EventRecord, SchemaDefinition


class SelectionRequiredError(ValueError):
    """Raised when an assignment is requested without a selected span."""


class StaleSelectionError(ValueError):
    """Raised when the selected text no longer matches the current event."""


class UnknownLabelError(ValueError):
    """Raised when an assignment refers to a label outside the active schema."""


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
            selected_schema=selected_schema,
            schema_fields=schema_fields,
            selected_field=schema_fields[0],
        )
        return cls(state, schemas)

    @property
    def field_colors(self) -> dict[str, str]:
        return self.schemas[self.state.selected_schema].colors

    def total_assignment_count(self) -> int:
        """Count saved assignments, substituting the active event's draft."""
        current_event_id = self.state.current_event().id
        return sum(
            len(self.state.assignment_manager.get_all())
            if event.id == current_event_id
            else len(self.state.saved_assignments.get(event.id, []))
            for event in self.state.events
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
        self.clear_selection()
        self.state.dirty = True
        return assignment

    def undo_last_assignment(self) -> Assignment | None:
        while self.state.undo_stack:
            assignment = self.state.undo_stack.pop()
            if not self.state.assignment_manager.remove_exact(assignment):
                continue
            self.state.dirty = True
            return assignment
        return None

    def remove_assignment(self, index: int) -> None:
        self.state.assignment_manager.remove(index)
        self.state.dirty = True

    def save_current(self) -> None:
        event_id = self.state.current_event().id
        self.state.saved_assignments[event_id] = _clone_assignments(
            self.state.assignment_manager.get_all()
        )
        self.state.dirty = False

    def discard_current(self) -> None:
        saved = self.state.saved_assignments.get(self.state.current_event().id, [])
        self.state.assignment_manager.replace_all(_clone_assignments(saved))
        self.state.undo_stack.clear()
        self.state.dirty = False

    def load_event(self, index: int) -> None:
        if not 0 <= index < len(self.state.events):
            raise IndexError("event index out of range")
        self.state.current_index = index
        saved = self.state.saved_assignments.get(self.state.current_event().id, [])
        self.state.assignment_manager.replace_all(_clone_assignments(saved))
        self.state.undo_stack.clear()
        self.clear_selection()
        self.state.dirty = False

    def apply_schema_change(self, new_schema: str, *, discard_existing: bool) -> None:
        if new_schema not in self.schemas:
            raise ValueError(f"Unknown schema: {new_schema}")
        if discard_existing:
            for event in self.state.events:
                self.state.saved_assignments[event.id] = []
            self.state.assignment_manager.replace_all([])
            self.state.dirty = False
        self.state.undo_stack.clear()
        self.clear_selection()
        self.state.selected_schema = new_schema
        self.state.schema_fields = list(self.schemas[new_schema].fields)
        self.state.selected_field = self.state.schema_fields[0]
