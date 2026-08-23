from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .utils import assign_colors


class AnnotationMode(StrEnum):
    BEST_EFFORT = "best_effort"
    STRICT = "strict"


class SchemaDefinition(BaseModel):
    """Schema definition with fields and color mappings.
    Colors are auto-assigned if missing via post-validation.
    """

    annotation_mode: AnnotationMode = AnnotationMode.BEST_EFFORT
    fields: list[str] = Field(min_length=1)
    required_fields: list[str] = Field(default_factory=list)
    colors: dict[str, str] = Field(default_factory=dict)

    @field_validator("colors")
    @classmethod
    def validate_hex_colors(cls, v: dict[str, str]) -> dict[str, str]:
        for field, color in v.items():
            if not (
                isinstance(color, str)
                and color.startswith("#")
                and len(color) == 7
                and all(character in "0123456789abcdefABCDEF" for character in color[1:])
            ):
                raise ValueError(f"Invalid hex color for {field}: {color}")
        return v

    @field_validator("fields")
    @classmethod
    def validate_fields(cls, value: list[str]) -> list[str]:
        normalized = [field.strip() for field in value]
        if any(not field for field in normalized):
            raise ValueError("field names cannot be empty")
        if len(set(normalized)) != len(normalized):
            raise ValueError("field names must be unique")
        return normalized

    @field_validator("required_fields")
    @classmethod
    def validate_required_fields(cls, value: list[str]) -> list[str]:
        normalized = [field.strip() for field in value]
        if any(not field for field in normalized):
            raise ValueError("required field names cannot be empty")
        if len(set(normalized)) != len(normalized):
            raise ValueError("required field names must be unique")
        return normalized

    @model_validator(mode="after")
    def fill_missing_colors(self) -> SchemaDefinition:
        """Auto-assign colors for fields that do not have them."""
        if self.annotation_mode is AnnotationMode.STRICT and not self.required_fields:
            raise ValueError("strict annotation mode requires at least one required field")
        if self.annotation_mode is AnnotationMode.BEST_EFFORT and self.required_fields:
            raise ValueError("best_effort annotation mode cannot define required fields")
        unknown_required = set(self.required_fields) - set(self.fields)
        if unknown_required:
            raise ValueError(
                f"required fields not present in fields: {', '.join(sorted(unknown_required))}"
            )
        unknown = set(self.colors) - set(self.fields)
        if unknown:
            raise ValueError(f"colors defined for unknown fields: {', '.join(sorted(unknown))}")
        if not self.colors or len(self.colors) < len(self.fields):
            self.colors = assign_colors(self.fields, self.colors)
        return self


class EventStatus(StrEnum):
    DRAFT = "draft"
    COMPLETED = "completed"
    UNLABELABLE = "unlabelable"


class UnlabelableReason(StrEnum):
    INSUFFICIENT_CONTEXT = "insufficient_context"
    CORRUPTED_TEXT = "corrupted_text"
    WRONG_LANGUAGE = "wrong_language"
    AMBIGUOUS = "ambiguous"
    OTHER = "other"


class EventReview(BaseModel):
    """Annotation outcome and explicit field conclusions for one event."""

    status: EventStatus = EventStatus.DRAFT
    deferred: bool = False
    not_present_fields: set[str] = Field(default_factory=set)
    unlabelable_reason: UnlabelableReason | None = None
    unlabelable_note: str = ""


class EventRecord(BaseModel):
    """Single event record loaded from CSV."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    meta: dict[str, str] = Field(default_factory=dict)


class Selection(BaseModel):
    start: int = Field(ge=0)
    end: int = Field(ge=0)
    text: str = ""

    @field_validator("end")
    @classmethod
    def validate_range(cls, v: int, info) -> int:
        if "start" in info.data and v < info.data["start"]:
            raise ValueError("end must be >= start")
        return v


class Assignment(BaseModel):
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    text: str
    field: str = Field(min_length=1)

    @field_validator("end")
    @classmethod
    def validate_span_range(cls, v: int, info) -> int:
        if "start" in info.data and v <= info.data["start"]:
            raise ValueError("end must be > start")
        return v

    @field_validator("text")
    @classmethod
    def validate_text_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("text cannot be empty")
        return v


class AssignmentCollection(BaseModel):
    assignments: list[Assignment] = Field(default_factory=list)

    def get_all(self) -> list[Assignment]:
        return list(self.assignments)

    def add(self, assignment: Assignment) -> None:
        # check overlaps
        for a in self.assignments:
            if not (assignment.end <= a.start or assignment.start >= a.end):
                raise ValueError("Span overlaps with an existing assignment")
        self.assignments.append(assignment)
        self.assignments.sort(key=lambda a: a.start)

    def remove(self, index: int) -> None:
        if index < 0 or index >= len(self.assignments):
            raise IndexError("assignment index out of range")
        self.assignments.pop(index)

    def remove_exact(self, assignment: Assignment) -> bool:
        """Remove an assignment by value, returning whether it was present."""
        try:
            self.assignments.remove(assignment)
        except ValueError:
            return False
        return True

    def replace_all(self, assignments: list[Assignment]) -> None:
        replacement = AssignmentCollection()
        for assignment in assignments:
            replacement.add(assignment)
        self.assignments = replacement.assignments


class AppState(BaseModel):
    events: list[EventRecord] = Field(min_length=1)
    current_index: int = 0
    saved_assignments: dict[str, list[Assignment]] = Field(default_factory=dict)
    event_reviews: dict[str, EventReview] = Field(default_factory=dict)
    assignment_manager: AssignmentCollection = Field(default_factory=AssignmentCollection)
    selection: Selection = Field(default_factory=lambda: Selection(start=0, end=0, text=""))
    pending_schema: str | None = None
    selected_schema: str = ""
    schema_fields: list[str] = Field(default_factory=list)
    selected_field: str = ""
    undo_stack: list[Assignment] = Field(default_factory=list)

    def current_event(self) -> EventRecord:
        return self.events[self.current_index]


class UIRefs(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    event_index_label: Any = None
    event_id_label: Any = None
    status_label: Any = None
    progress_bar: Any = None
    progress_summary_label: Any = None
    previous_button: Any = None
    text_box: Any = None
    schema_confirm_dialog: Any = None
    schema_preview_dialog: Any = None
    export_dialog: Any = None
    unlabelable_dialog: Any = None
    unlabelable_reason_select: Any = None
    unlabelable_note_input: Any = None
    selected_text_label: Any = None
    selected_range_label: Any = None
    total_assignments_label: Any = None
    count_label: Any = None
    selected_field_label: Any = None
    app_shell: Any = None
