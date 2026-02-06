from __future__ import annotations

from html import escape
from typing import List

from nicegui import ui
from pydantic import BaseModel, Field, field_validator

SAMPLE_TEXT = "2026-02-06T11:04:12Z fw-01 sshd[21921]: Accepted password for alice from 10.2.40.77 port 55122 ssh2"


# Pydantic Models
class SchemaDefinition(BaseModel):
    """ASIM schema definition with fields and color mappings."""

    fields: List[str]
    colors: dict[str, str]

    @field_validator("colors")
    @classmethod
    def validate_hex_colors(cls, v: dict[str, str]) -> dict[str, str]:
        """Validate that all color values are valid hex codes."""
        for field, color in v.items():
            if not (
                isinstance(color, str) and color.startswith("#") and len(color) == 7
            ):
                raise ValueError(f"Invalid hex color for {field}: {color}")
        return v


class Selection(BaseModel):
    """User text selection state."""

    start: int = Field(ge=0, description="Start position")
    end: int = Field(ge=0, description="End position")
    text: str = ""

    @field_validator("end")
    @classmethod
    def validate_range(cls, v: int, info) -> int:
        """Ensure end >= start."""
        if "start" in info.data and v < info.data["start"]:
            raise ValueError("end must be >= start")
        return v


class Assignment(BaseModel):
    """A span assignment to a schema field."""

    start: int = Field(ge=0, description="Start position in text")
    end: int = Field(gt=0, description="End position in text")
    text: str = Field(description="The extracted text")
    field: str = Field(description="The assigned field name")

    @field_validator("end")
    @classmethod
    def validate_span_range(cls, v: int, info) -> int:
        """Ensure end > start."""
        if "start" in info.data and v <= info.data["start"]:
            raise ValueError("end must be > start")
        return v

    @field_validator("text")
    @classmethod
    def validate_text_not_empty(cls, v: str) -> str:
        """Ensure text is not empty."""
        if not v or not v.strip():
            raise ValueError("text cannot be empty")
        return v


# Schema definitions
SCHEMAS = {
    "ASIM Authentication": SchemaDefinition(
        fields=[
            "EventTime",
            "EventType",
            "SrcIpAddr",
            "ActorUsername",
            "TargetUsername",
            "TargetUserType",
            "LogonMethod",
            "TargetHostname",
            "EventResult",
        ],
        colors={
            "EventTime": "#ffe8b6",
            "EventType": "#d5f2d9",
            "SrcIpAddr": "#d7ebff",
            "ActorUsername": "#ffd9db",
            "TargetUsername": "#ffe1c7",
            "TargetUserType": "#f4dcff",
            "LogonMethod": "#d8f0f0",
            "TargetHostname": "#f1f1cf",
            "EventResult": "#ece0ff",
        },
    ),
    "ASIM Audit": SchemaDefinition(
        fields=[
            "EventTime",
            "EventType",
            "SrcIpAddr",
            "ActorUsername",
            "Operation",
            "Object",
            "ObjectType",
            "TargetHostname",
            "EventResult",
        ],
        colors={
            "EventTime": "#fff4e6",
            "EventType": "#e8f5e9",
            "SrcIpAddr": "#e3f2fd",
            "ActorUsername": "#fce4ec",
            "Operation": "#f3e5f5",
            "Object": "#ede7f6",
            "ObjectType": "#e0f2f1",
            "TargetHostname": "#fffde7",
            "EventResult": "#f1f8e9",
        },
    ),
}

# Default schema
selected_schema = "ASIM Authentication"
ASIM_FIELDS = SCHEMAS[selected_schema].fields


# Application state
assignments: List[Assignment] = []
selection = Selection(start=0, end=0, text="")
selected_field = ASIM_FIELDS[0]


def get_field_colors() -> dict[str, str]:
    """Get color palette for the currently selected schema."""
    return SCHEMAS[selected_schema].colors


async def capture_selection() -> None:
    result = await ui.run_javascript(
        f"""
        (() => {{
            // Try to find the textarea element
            let ta = document.getElementById('{text_box.id}');
            
            // If not found, try finding textarea elements
            if (!ta || ta.tagName !== 'TEXTAREA') {{
                const textareas = document.querySelectorAll('textarea[aria-label*="Raw"]');
                if (textareas.length > 0) {{
                    ta = textareas[0];
                }}
            }}
            
            if (!ta || ta.tagName !== 'TEXTAREA') {{
                console.error('Could not find textarea element');
                return {{start: 0, end: 0, text: ''}};
            }}
            
            const start = ta.selectionStart ?? 0;
            const end = ta.selectionEnd ?? 0;
            return {{ start, end, text: ta.value.slice(start, end) }};
        }})()
        """
    )

    if result:
        try:
            selection.start = int(result.get("start", 0))
            selection.end = int(result.get("end", 0))
            selection.text = str(result.get("text", ""))
        except (ValueError, TypeError) as e:
            print(f"Error updating selection: {e}")

    selected_text_label.text = selection.text or "(none)"
    selected_range_label.text = f"{selection.start}..{selection.end}"


def add_assignment() -> None:
    if selection.end <= selection.start:
        ui.notify("Select a text span first", color="warning")
        return

    # Check for overlaps
    for a in assignments:
        if not (selection.end <= a.start or selection.start >= a.end):
            ui.notify("Span overlaps with an existing assignment", color="negative")
            return

    try:
        new_assignment = Assignment(
            start=selection.start,
            end=selection.end,
            text=selection.text,
            field=selected_field,
        )
        assignments.append(new_assignment)
        assignments.sort(key=lambda a: a.start)
        refresh_views()
        ui.notify(
            f"Assigned '{new_assignment.text}' to {new_assignment.field}",
            color="positive",
        )
    except ValueError as e:
        ui.notify(f"Invalid assignment: {e}", color="negative")


def remove_assignment(index: int) -> None:
    assignments.pop(index)
    refresh_views()


def render_annotated_text(raw: str, spans: List[Assignment]) -> str:
    if not spans:
        return f"<pre class='mono'>{escape(raw)}</pre>"

    parts: List[str] = []
    cursor = 0
    colors = get_field_colors()

    for a in sorted(spans, key=lambda x: x.start):
        parts.append(escape(raw[cursor : a.start]))
        color = colors.get(a.field, "#fff3bf")
        marked = escape(raw[a.start : a.end])
        parts.append(
            (
                "<mark style='background:{color}; padding:2px 4px; border-radius:4px; font-weight:500;'>"
                "{text}<span style='font-size:11px; margin-left:6px; color:#333; font-weight:normal;'>[{field}]</span>"
                "</mark>"
            ).format(color=color, text=marked, field=escape(a.field))
        )
        cursor = a.end

    parts.append(escape(raw[cursor:]))
    return f"<pre class='mono'>{''.join(parts)}</pre>"


def refresh_views() -> None:
    annotated.content = render_annotated_text(SAMPLE_TEXT, assignments)

    rows.clear()
    colors = get_field_colors()
    with rows:
        for i, a in enumerate(assignments):
            with ui.row().classes("items-center gap-2 w-full"):
                ui.badge(a.field).style(
                    f"background:{colors.get(a.field, '#ddd')}; color:#222"
                )
                ui.label(f"{a.start}..{a.end}").classes("text-xs text-gray-600")
                ui.label(a.text.replace("\n", "?")).classes("truncate")
                ui.button(
                    "Remove", on_click=lambda _=None, idx=i: remove_assignment(idx)
                ).props("flat dense")


ui.add_head_html(
    """
    <style>
    .mono {
        white-space: pre-wrap;
        font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace;
        line-height: 1.6;
        font-size: 14px;
        margin: 0;
    }
    .log-box {
        background: #fafafa;
        border: 2px solid #e0e0e0;
        border-radius: 8px;
        padding: 16px;
        font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace;
        font-size: 14px;
        line-height: 1.6;
    }
    </style>
    """
)

ui.label("Log Field Annotator").classes("text-h4 font-bold")
ui.label("Select text spans and assign ASIM schema fields").classes("text-gray-600")

with ui.row().classes("w-full gap-8 items-start"):
    with ui.column().classes("flex-grow max-w-6xl"):
        ui.label("Raw Log Text").classes("text-subtitle2 font-semibold")

        async def on_selection_change(e=None):
            await capture_selection()

        text_box = (
            ui.textarea(value=SAMPLE_TEXT)
            .props("outlined readonly rows=10")
            .classes("w-full log-box")
        )
        text_box.on("mouseup", on_selection_change)
        text_box.on("keyup", on_selection_change)

        with ui.card().classes("w-full mt-4 border-l-4 border-blue-500"):
            ui.label("Selection Feedback").classes("text-subtitle2 font-semibold mb-2")
            with ui.row().classes("items-center gap-4 w-full"):
                ui.label("Range:").classes("text-sm text-gray-600 font-medium")
                selected_range_label = ui.label("0..0").classes(
                    "text-sm font-mono bg-blue-50 px-3 py-1 rounded"
                )
            with ui.row().classes("items-center gap-4 w-full"):
                ui.label("Text:").classes("text-sm text-gray-600 font-medium")
                selected_text_label = ui.label("(none)").classes(
                    "text-sm font-mono bg-blue-50 px-3 py-1 rounded truncate flex-grow"
                )

        ui.separator()
        ui.label("Annotated Preview").classes("text-subtitle2 font-semibold")
        annotated = ui.html(render_annotated_text(SAMPLE_TEXT, assignments)).classes(
            "w-full border rounded p-4 bg-white"
        )

    with ui.column().classes("min-w-96"):
        ui.label("Schema").classes("text-subtitle2 font-semibold")
        ui.label(f"Total Assignments: {len(assignments)}").classes(
            "text-xs text-gray-500"
        )
        schema_select = ui.select(
            list(SCHEMAS.keys()),
            value=selected_schema,
        ).classes("w-full")

        def on_schema_change(e) -> None:
            global selected_schema, ASIM_FIELDS, selected_field
            selected_schema = e.value
            ASIM_FIELDS = SCHEMAS[selected_schema].fields
            selected_field = ASIM_FIELDS[0]
            field_select.set_options(ASIM_FIELDS)
            field_select.value = ASIM_FIELDS[0]
            refresh_views()

        schema_select.on_change(on_schema_change)

        ui.separator()
        ui.label("Field").classes("text-subtitle2 font-semibold")
        ui.label(f"Selected: {selected_field}").classes("text-xs text-gray-500 mb-2")
        field_select = ui.select(
            ASIM_FIELDS,
            value=ASIM_FIELDS[0],
            on_change=lambda e: globals().__setitem__("selected_field", e.value),
        ).classes("w-full")
        ui.button(
            "Assign Selected Span", on_click=add_assignment, color="primary"
        ).classes("w-full mt-4")

        ui.separator()
        ui.label("Assignments").classes("text-subtitle2 font-semibold")
        ui.label(f"Count: {len(assignments)}").classes("text-xs text-gray-500")
        rows = ui.column().classes("w-full gap-2 mt-2 max-h-96 overflow-y-auto")

refresh_views()

ui.run(title="spanselector", reload=False)
