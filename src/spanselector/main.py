from __future__ import annotations

import logging
from html import escape
from pathlib import Path

from nicegui import ui

from .configuration import settings
from .data_importer import load_events
from .models import AppState, Assignment, UIRefs
from .schema_loader import load_schemas_from_dir
from .selection import capture_selection

logging.basicConfig(level=logging.INFO)

# Load schemas (defaults + YAML files)
SCHEMAS = load_schemas_from_dir(settings.schema_dir)


def _select_default_schema() -> str:
    if settings.schema_name in SCHEMAS:
        return settings.schema_name
    return next(iter(SCHEMAS))


def build_initial_state() -> AppState:
    events = load_events(Path(settings.sample_csv))
    saved_assignments = {event.id: [] for event in events}
    selected_schema = _select_default_schema()
    schema_fields = list(SCHEMAS[selected_schema].fields)
    selected_field = schema_fields[0]
    return AppState(
        events=events,
        saved_assignments=saved_assignments,
        selected_schema=selected_schema,
        schema_fields=schema_fields,
        selected_field=selected_field,
    )


state = build_initial_state()
refs = UIRefs()


def get_field_colors() -> dict[str, str]:
    """Get color palette for the currently selected schema."""
    return SCHEMAS[state.selected_schema].colors


def clone_assignments(assignments: list[Assignment]) -> list[Assignment]:
    return [a.model_copy() for a in assignments]


def update_nav_state() -> None:
    if refs.event_index_label is not None:
        refs.event_index_label.text = (
            f"Event {state.current_index + 1} of {len(state.events)}"
        )
    if refs.event_id_label is not None:
        refs.event_id_label.text = state.current_event().id
    if refs.status_label is not None:
        refs.status_label.text = "Unsaved changes" if state.dirty else "All changes saved"


def update_counts() -> None:
    count = len(state.assignment_manager.get_all())
    if refs.total_assignments_label is not None:
        refs.total_assignments_label.text = f"Total Assignments: {count}"
    if refs.count_label is not None:
        refs.count_label.text = f"Count: {count}"


def set_dirty(value: bool) -> None:
    state.dirty = value
    update_nav_state()


def reset_selection_labels() -> None:
    if refs.selected_text_label is not None:
        refs.selected_text_label.text = "(none)"
    if refs.selected_range_label is not None:
        refs.selected_range_label.text = "0..0"


def set_selected_field(value: str) -> None:
    state.selected_field = value
    if refs.selected_field_label is not None:
        refs.selected_field_label.text = f"Selected: {value}"


def has_any_saved_assignments() -> bool:
    if state.assignment_manager.get_all():
        return True
    return any(state.saved_assignments.get(event.id) for event in state.events)


async def handle_selection_change(e=None) -> None:
    """Handle selection change events and update UI."""
    await capture_selection(state.selection)
    if refs.selected_text_label is not None:
        refs.selected_text_label.text = state.selection.text or "(none)"
    if refs.selected_range_label is not None:
        refs.selected_range_label.text = f"{state.selection.start}..{state.selection.end}"


def add_assignment() -> None:
    if state.selection.end <= state.selection.start:
        ui.notify("Select a text span first", color="warning")
        return

    try:
        new_assignment = Assignment(
            start=state.selection.start,
            end=state.selection.end,
            text=state.selection.text,
            field=state.selected_field,
        )
        state.assignment_manager.add(new_assignment)
        set_dirty(True)
        refresh_views()
        ui.notify(
            f"Assigned '{new_assignment.text}' to {new_assignment.field}",
            color="positive",
        )
    except ValueError as e:
        ui.notify(f"Invalid assignment: {e}", color="negative")


def remove_assignment(index: int) -> None:
    try:
        state.assignment_manager.remove(index)
        set_dirty(True)
        refresh_views()
    except IndexError as e:
        logging.warning("Tried to remove assignment with invalid index %s: %s", index, e)


def save_current() -> None:
    event_id = state.current_event().id
    state.saved_assignments[event_id] = clone_assignments(
        state.assignment_manager.get_all()
    )
    set_dirty(False)
    ui.notify("Annotations saved", color="positive")


def discard_current() -> None:
    state.assignment_manager.replace_all(
        clone_assignments(state.saved_assignments.get(state.current_event().id, []))
    )
    set_dirty(False)
    refresh_views()


def load_event(index: int, *, refresh: bool = True) -> None:
    state.current_index = index
    state.assignment_manager.replace_all(
        clone_assignments(state.saved_assignments.get(state.current_event().id, []))
    )
    state.selection.start = 0
    state.selection.end = 0
    state.selection.text = ""
    reset_selection_labels()
    if refs.text_box is not None:
        refs.text_box.value = state.current_event().text
    set_dirty(False)
    if refresh:
        refresh_views()
    else:
        update_counts()
        update_nav_state()


def navigate(delta: int) -> None:
    new_index = state.current_index + delta
    if new_index < 0 or new_index >= len(state.events):
        ui.notify("No more events", color="warning")
        return
    load_event(new_index)


def request_navigation(delta: int) -> None:
    if not state.dirty:
        navigate(delta)
        return
    state.pending_nav_delta = delta
    if refs.confirm_dialog is not None:
        refs.confirm_dialog.open()


def save_and_navigate() -> None:
    if refs.confirm_dialog is not None:
        refs.confirm_dialog.close()
    save_current()
    navigate(state.pending_nav_delta)


def discard_and_navigate() -> None:
    if refs.confirm_dialog is not None:
        refs.confirm_dialog.close()
    navigate(state.pending_nav_delta)


def apply_schema_change(new_schema: str, *, discard_existing: bool) -> None:
    if discard_existing:
        for event in state.events:
            state.saved_assignments[event.id] = []
        state.assignment_manager.replace_all([])
        set_dirty(False)
    state.selected_schema = new_schema
    state.schema_fields = list(SCHEMAS[state.selected_schema].fields)
    set_selected_field(state.schema_fields[0])


def render_annotated_text(raw: str, spans: list[Assignment]) -> str:
    if not spans:
        return f"<pre class='mono'>{escape(raw)}</pre>"

    parts: list[str] = []
    cursor = 0
    colors = get_field_colors()

    for a in sorted(spans, key=lambda x: x.start):
        parts.append(escape(raw[cursor : a.start]))
        color = colors.get(a.field, "#fff3bf")
        marked = escape(raw[a.start : a.end])
        parts.append(
            f"<mark style='background:{color}; padding:2px 4px; border-radius:4px; font-weight:500;'>"
            f"{marked}<span style='font-size:11px; margin-left:6px; color:#333; font-weight:normal;'>[{escape(a.field)}]</span>"
            "</mark>"
        )
        cursor = a.end

    parts.append(escape(raw[cursor:]))
    return f"<pre class='mono'>{''.join(parts)}</pre>"


@ui.refreshable
def annotated_preview() -> None:
    ui.html(
        render_annotated_text(
            state.current_event().text,
            state.assignment_manager.get_all(),
        )
    ).classes("w-full border rounded p-4 bg-white")


@ui.refreshable
def assignment_rows() -> None:
    colors = get_field_colors()
    for i, a in enumerate(state.assignment_manager.get_all()):
        with ui.row().classes("items-center gap-2 w-full"):
            color = colors.get(a.field, "#fff3bf")
            ui.badge(a.field, color=color, text_color="#222")
            ui.label(f"{a.start}..{a.end}").classes("text-xs text-gray-600")
            ui.label(a.text.replace("\n", "?")).classes("truncate")
            ui.button("Remove", on_click=lambda _=None, idx=i: remove_assignment(idx)).props(
                "flat dense"
            )


def refresh_views() -> None:
    annotated_preview.refresh()
    assignment_rows.refresh()
    update_counts()
    update_nav_state()


@ui.refreshable
def field_section() -> None:
    ui.label("Field").classes("text-subtitle2 font-semibold")
    refs.selected_field_label = ui.label(
        f"Selected: {state.selected_field}"
    ).classes("text-xs text-gray-500 mb-2")

    def on_field_change(e) -> None:
        set_selected_field(e.value)

    ui.select(
        state.schema_fields,
        value=state.selected_field,
        on_change=on_field_change,
    ).classes("w-full")


def build_header() -> None:
    ui.label("Field Span Annotator").classes("text-h4 font-bold")
    ui.label("Select text spans and assign schema fields").classes("text-gray-600")


def build_sidebar() -> None:
    ui.label("Schema").classes("text-subtitle2 font-semibold")
    refs.total_assignments_label = ui.label(
        f"Total Assignments: {len(state.assignment_manager.get_all())}"
    ).classes("text-xs text-gray-500")

    def on_schema_change(e) -> None:
        new_schema = e.value
        if new_schema == state.selected_schema:
            return
        if state.dirty or has_any_saved_assignments():
            state.pending_schema = new_schema
            if refs.schema_confirm_dialog is not None:
                refs.schema_confirm_dialog.open()
            schema_select.value = state.selected_schema
            return
        apply_schema_change(new_schema, discard_existing=False)
        field_section.refresh()
        refresh_views()

    schema_select = ui.select(
        list(SCHEMAS.keys()),
        value=state.selected_schema,
        on_change=on_schema_change,
    ).classes("w-full")

    ui.separator()
    field_section()

    build_schema_confirm_dialog(schema_select)

    ui.button("Assign Selected Span", on_click=add_assignment, color="primary").classes(
        "w-full mt-4"
    )

    ui.separator()
    ui.label("Assignments").classes("text-subtitle2 font-semibold")
    refs.count_label = ui.label(
        f"Count: {len(state.assignment_manager.get_all())}"
    ).classes("text-xs text-gray-500")
    with ui.column().classes("w-full gap-2 mt-2 max-h-96 overflow-y-auto"):
        assignment_rows()


def build_main_panel() -> None:
    with ui.row().classes("w-full gap-8 items-start"):
        with ui.column().classes("flex-grow max-w-6xl"):
            ui.label("Raw Log Text").classes("text-subtitle2 font-semibold")

            refs.text_box = (
                ui.textarea(value=state.current_event().text)
                .props("outlined readonly rows=10")
                .classes("w-full log-box")
            )
            refs.text_box.on("mouseup", handle_selection_change)
            refs.text_box.on("keyup", handle_selection_change)

            with ui.card().classes("w-full mt-4 border-l-4 border-blue-500"):
                ui.label("Selection Feedback").classes("text-subtitle2 font-semibold mb-2")
                with ui.row().classes("items-center gap-4 w-full"):
                    ui.label("Range:").classes("text-sm text-gray-600 font-medium")
                    refs.selected_range_label = ui.label("0..0").classes(
                        "text-sm font-mono bg-blue-50 px-3 py-1 rounded"
                    )
                with ui.row().classes("items-center gap-4 w-full"):
                    ui.label("Text:").classes("text-sm text-gray-600 font-medium")
                    refs.selected_text_label = ui.label("(none)").classes(
                        "text-sm font-mono bg-blue-50 px-3 py-1 rounded truncate flex-grow"
                    )

            ui.separator()
            ui.label("Annotated Preview").classes("text-subtitle2 font-semibold")
            annotated_preview()

        with ui.column().classes("min-w-96"):
            build_sidebar()


def build_navigation() -> None:
    with ui.card().classes("w-full mt-6"):
        ui.label("Event Navigation").classes("text-subtitle2 font-semibold")
        with ui.row().classes("items-center gap-3 w-full"):
            ui.button("Previous", on_click=lambda: request_navigation(-1)).props("outline")
            ui.button("Next", on_click=lambda: request_navigation(1)).props("outline")
            ui.button("Save", on_click=save_current, color="primary")
            ui.button("Discard", on_click=discard_current).props("flat color=warning")
            ui.space()
            refs.event_index_label = ui.label("").classes("text-sm text-gray-600")
            refs.event_id_label = ui.label("").classes("text-xs text-gray-500 font-mono")
            refs.status_label = ui.label("").classes("text-xs text-gray-500")


def build_confirm_dialog() -> None:
    refs.confirm_dialog = ui.dialog()
    with refs.confirm_dialog:
        with ui.card().classes("w-96"):
            ui.label("Unsaved changes").classes("text-subtitle2 font-semibold")
            ui.label("Save changes before moving to another event?")
            with ui.row().classes("justify-end gap-2"):
                ui.button("Cancel", on_click=refs.confirm_dialog.close)
                ui.button("Discard", on_click=discard_and_navigate).props(
                    "flat color=warning"
                )
                ui.button("Save", on_click=save_and_navigate, color="primary")


def build_schema_confirm_dialog(schema_select) -> None:
    refs.schema_confirm_dialog = ui.dialog()
    with refs.schema_confirm_dialog:
        with ui.card().classes("w-96"):
            ui.label("Discard existing annotations?").classes("text-subtitle2 font-semibold")
            ui.label(
                "Changing the schema will discard all saved annotations. Continue?"
            )
            with ui.row().classes("justify-end gap-2"):
                def cancel_change() -> None:
                    if refs.schema_confirm_dialog is not None:
                        refs.schema_confirm_dialog.close()
                    state.pending_schema = None

                ui.button("Cancel", on_click=cancel_change)

                def discard_and_change() -> None:
                    if refs.schema_confirm_dialog is not None:
                        refs.schema_confirm_dialog.close()
                    if state.pending_schema is None:
                        return
                    apply_schema_change(state.pending_schema, discard_existing=True)
                    schema_select.value = state.selected_schema
                    field_section.refresh()
                    refresh_views()
                    state.pending_schema = None

                ui.button("Discard & Switch", on_click=discard_and_change).props(
                    "flat color=warning"
                )


def create_ui() -> None:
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
    build_header()
    build_main_panel()
    build_navigation()
    build_confirm_dialog()
    load_event(state.current_index, refresh=False)


ui.run(create_ui, title="spanselector", reload=False)
