from __future__ import annotations

import logging
from html import escape
from pathlib import Path

from nicegui import ui

from .configuration import settings
from .data_importer import load_events
from .exporter import annotations_to_jsonl
from .models import AppState, Assignment, UIRefs
from .schema_loader import load_schemas_from_dir
from .selection import CAPTURE_SELECTION_EVENT_JS, apply_selection_payload

logging.basicConfig(level=getattr(logging, settings.log_level))

# Load schemas (defaults + YAML files)
SCHEMAS = load_schemas_from_dir(settings.schema_dir)


def _select_default_schema() -> str:
    if settings.schema_name in SCHEMAS:
        return settings.schema_name
    return next(iter(SCHEMAS))


def build_initial_state() -> AppState:
    events = load_events(Path(settings.data_path))
    saved_assignments: dict[str, list[Assignment]] = {event.id: [] for event in events}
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
        refs.event_index_label.text = f"Event {state.current_index + 1} of {len(state.events)}"
    if refs.event_id_label is not None:
        refs.event_id_label.text = state.current_event().id
    if refs.status_label is not None:
        refs.status_label.text = "Unsaved changes" if state.dirty else "Draft kept in session"
    if refs.progress_bar is not None:
        refs.progress_bar.value = (state.current_index + 1) / len(state.events)
    if refs.previous_button is not None:
        refs.previous_button.set_enabled(state.current_index > 0)
    if refs.next_button is not None:
        refs.next_button.set_enabled(state.current_index < len(state.events) - 1)


def total_assignment_count() -> int:
    """Count saved assignments, substituting the active draft for the current event."""
    current_event_id = state.current_event().id
    return sum(
        len(state.assignment_manager.get_all())
        if event.id == current_event_id
        else len(state.saved_assignments.get(event.id, []))
        for event in state.events
    )


def update_counts() -> None:
    count = len(state.assignment_manager.get_all())
    if refs.total_assignments_label is not None:
        refs.total_assignments_label.text = f"{total_assignment_count()} total"
    if refs.count_label is not None:
        refs.count_label.text = f"{count} on this event"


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


def handle_selection_change(e) -> None:
    """Handle selection change events and update UI."""
    if not apply_selection_payload(state.selection, e.args):
        return
    if refs.selected_text_label is not None:
        refs.selected_text_label.text = state.selection.text or "(none)"
    if refs.selected_range_label is not None:
        refs.selected_range_label.text = f"{state.selection.start}..{state.selection.end}"


def add_assignment() -> None:
    if state.selection.end <= state.selection.start:
        ui.notify("Select a text span first", color="warning")
        return

    selected_text = state.current_event().text[state.selection.start : state.selection.end]
    if selected_text != state.selection.text:
        ui.notify("Selection is stale; select the span again", color="warning")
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
    state.saved_assignments[event_id] = clone_assignments(state.assignment_manager.get_all())
    set_dirty(False)
    ui.notify("Draft kept for this session", color="positive")


def export_annotations() -> None:
    """Include the active draft and download the full labeled dataset as JSONL."""
    event_id = state.current_event().id
    state.saved_assignments[event_id] = clone_assignments(state.assignment_manager.get_all())
    set_dirty(False)
    payload = annotations_to_jsonl(
        state.events,
        state.saved_assignments,
        schema_name=state.selected_schema,
    )
    ui.download(
        payload, filename="spanselector-annotations.jsonl", media_type="application/x-ndjson"
    )
    ui.notify("Annotation export downloaded", color="positive")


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
            f"<mark class='annotation' style='--annotation-color:{color}'>"
            f"{marked}<span class='annotation-label'>{escape(a.field)}</span>"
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
    ).classes("preview-panel w-full")


@ui.refreshable
def assignment_rows() -> None:
    colors = get_field_colors()
    assignments = state.assignment_manager.get_all()
    if not assignments:
        ui.label("No spans assigned yet").classes("empty-state")
        return
    for i, a in enumerate(assignments):
        with ui.row().classes("assignment-row items-center gap-2 w-full"):
            color = colors.get(a.field, "#fff3bf")
            ui.badge(a.field, color=color, text_color="#222")
            ui.label(f"{a.start}..{a.end}").classes("text-xs text-grey-6")
            ui.label(a.text.replace("\n", "↵")).classes("assignment-text")
            ui.space()
            ui.button(icon="close", on_click=lambda _=None, idx=i: remove_assignment(idx)).props(
                "flat round dense color=negative aria-label='Remove annotation'"
            ).tooltip("Remove annotation")


def refresh_views() -> None:
    annotated_preview.refresh()
    assignment_rows.refresh()
    update_counts()
    update_nav_state()


@ui.refreshable
def field_section() -> None:
    ui.label("Label").classes("section-label")
    refs.selected_field_label = ui.label(f"Selected: {state.selected_field}").classes(
        "supporting-text mb-2"
    )

    def on_field_change(e) -> None:
        set_selected_field(e.value)

    ui.select(
        state.schema_fields,
        value=state.selected_field,
        on_change=on_field_change,
    ).classes("w-full")


def build_header() -> None:
    with ui.row().classes("hero items-start justify-between w-full"):
        with ui.column().classes("gap-1"):
            with ui.row().classes("items-center gap-2"):
                ui.label("spanselector").classes("brand")
                ui.badge("ALPHA").classes("release-badge")
            ui.label("Turn unstructured text into reviewable training data.").classes("hero-copy")
        ui.badge("LOCAL · SESSION ONLY", color="grey-9").classes("scope-badge")


def build_sidebar() -> None:
    ui.label("Annotation setup").classes("panel-title")
    ui.label("Choose a schema, select text, then assign a label.").classes("supporting-text")
    ui.separator()
    with ui.row().classes("items-center justify-between w-full"):
        ui.label("Schema").classes("section-label")
        refs.total_assignments_label = ui.label(f"{total_assignment_count()} total").classes(
            "count-pill"
        )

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

    ui.button(
        "Assign selected span",
        icon="add",
        on_click=add_assignment,
        color="primary",
    ).classes("primary-action w-full mt-4").props("no-caps unelevated")

    ui.separator()
    with ui.row().classes("items-center justify-between w-full"):
        ui.label("Assignments").classes("section-label")
        refs.count_label = ui.label(
            f"{len(state.assignment_manager.get_all())} on this event"
        ).classes("supporting-text")
    with ui.column().classes("w-full gap-2 mt-2 max-h-96 overflow-y-auto"):
        assignment_rows()


def build_main_panel() -> None:
    with ui.element("main").classes("workspace-grid w-full"):
        with ui.column().classes("content-panel min-w-0"):
            with ui.row().classes("items-center justify-between w-full"):
                ui.label("Source text").classes("panel-title")
                ui.label("Drag across text to select a span").classes("supporting-text")

            refs.text_box = (
                ui.textarea(value=state.current_event().text)
                .props("outlined readonly rows=10")
                .classes("w-full log-box")
            )
            # Capturing while the browser is still emitting `select` events can rerender
            # the textarea mid-drag and collapse the range. Wait for the completed pointer
            # or keyboard interaction and read the range synchronously in the client.
            for event_name in ("pointerup", "keyup"):
                refs.text_box.on(
                    event_name,
                    handle_selection_change,
                    js_handler=CAPTURE_SELECTION_EVENT_JS,
                )

            with ui.element("section").classes("selection-panel w-full"):
                ui.label("Current selection").classes("section-label")
                with ui.row().classes("items-center gap-4 w-full"):
                    ui.label("Range").classes("metadata-label")
                    refs.selected_range_label = ui.label("0..0").classes(
                        "selection-value font-mono"
                    )
                with ui.row().classes("items-center gap-4 w-full"):
                    ui.label("Text").classes("metadata-label")
                    refs.selected_text_label = ui.label("(none)").classes(
                        "selection-value font-mono truncate flex-grow"
                    )

            ui.separator()
            ui.label("Annotated preview").classes("panel-title")
            annotated_preview()

        with ui.element("aside").classes("setup-panel"):
            build_sidebar()


def build_navigation() -> None:
    with ui.element("section").classes("navigation-panel w-full"):
        with ui.row().classes("items-center justify-between gap-3 w-full"):
            with ui.column().classes("gap-0"):
                refs.event_index_label = ui.label("").classes("panel-title")
                with ui.row().classes("items-center gap-2"):
                    refs.event_id_label = ui.label("").classes("supporting-text font-mono")
                    refs.status_label = ui.label("").classes("status-text")
            with ui.row().classes("navigation-actions items-center gap-2"):
                refs.previous_button = ui.button(
                    "Previous", icon="arrow_back", on_click=lambda: request_navigation(-1)
                ).props("outline no-caps")
                refs.next_button = ui.button(
                    "Next", icon="arrow_forward", on_click=lambda: request_navigation(1)
                ).props("outline no-caps icon-right")
                ui.button("Save draft", icon="bookmark", on_click=save_current).props(
                    "flat no-caps"
                ).tooltip("Keep this event's annotations in memory")
                ui.button(
                    "Export JSONL",
                    icon="download",
                    on_click=export_annotations,
                    color="primary",
                ).classes("primary-action").props("no-caps unelevated")
        refs.progress_bar = ui.linear_progress(
            value=0,
            color="primary",
            size="4px",
            show_value=False,
        ).classes("event-progress")


def build_confirm_dialog() -> None:
    refs.confirm_dialog = ui.dialog()
    with refs.confirm_dialog:
        with ui.card().classes("w-96"):
            ui.label("Unsaved changes").classes("text-subtitle2 font-semibold")
            ui.label("Save changes before moving to another event?")
            with ui.row().classes("justify-end gap-2"):
                ui.button("Cancel", on_click=refs.confirm_dialog.close)
                ui.button("Discard", on_click=discard_and_navigate).props("flat color=warning")
                ui.button("Save", on_click=save_and_navigate, color="primary")


def build_schema_confirm_dialog(schema_select) -> None:
    refs.schema_confirm_dialog = ui.dialog()
    with refs.schema_confirm_dialog:
        with ui.card().classes("w-96"):
            ui.label("Discard existing annotations?").classes("text-subtitle2 font-semibold")
            ui.label("Changing the schema will discard all saved annotations. Continue?")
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
    ui.dark_mode(True)
    ui.colors(
        primary="#7C5CFC",
        secondary="#2DD4BF",
        accent="#A78BFA",
        positive="#22C55E",
        negative="#FB7185",
        info="#38BDF8",
        warning="#F59E0B",
    )
    ui.add_head_html(
        """
        <style>
        :root {
            --canvas: #0c0c0f;
            --surface: #151519;
            --surface-raised: #1b1b21;
            --border: #2b2b33;
            --border-strong: #3b3b46;
            --text: #f5f5f7;
            --text-muted: #9c9ca8;
            --primary: #7c5cfc;
            --primary-soft: rgba(124, 92, 252, 0.14);
        }
        body {
            background: var(--canvas) !important;
            color: var(--text);
        }
        .nicegui-content {
            padding: 0;
        }
        .app-shell {
            width: min(100%, 1440px);
            margin: 0 auto;
            padding: 40px 32px 48px;
            gap: 28px;
        }
        .hero {
            padding: 0 4px 24px;
            border-bottom: 1px solid var(--border);
            animation: enter 260ms ease-out both;
        }
        .brand {
            color: var(--text);
            font-size: clamp(2rem, 5vw, 3.4rem);
            font-weight: 600;
            letter-spacing: -0.055em;
            line-height: 1;
        }
        .hero-copy {
            color: var(--text-muted);
            font-size: 1rem;
            letter-spacing: 0.01em;
        }
        .release-badge, .scope-badge, .count-pill {
            border: 1px solid var(--border-strong);
            border-radius: 999px;
            background: transparent !important;
            color: var(--text-muted) !important;
            font-size: 10px;
            letter-spacing: 0.08em;
            padding: 5px 9px;
        }
        .workspace-grid {
            display: grid;
            grid-template-columns: minmax(0, 1fr) minmax(300px, 360px);
            gap: 24px;
            align-items: start;
            animation: enter 320ms 40ms ease-out both;
        }
        .content-panel, .setup-panel, .navigation-panel {
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 20px;
        }
        .content-panel {
            padding: 24px;
            gap: 18px;
        }
        .setup-panel {
            display: flex;
            flex-direction: column;
            gap: 14px;
            padding: 22px;
            position: sticky;
            top: 20px;
        }
        .navigation-panel {
            padding: 18px 20px 14px;
            animation: enter 360ms 80ms ease-out both;
        }
        .panel-title {
            color: var(--text);
            font-size: 15px;
            font-weight: 600;
            letter-spacing: -0.01em;
        }
        .section-label, .metadata-label {
            color: #d6d6dc;
            font-size: 12px;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
        }
        .supporting-text, .status-text {
            color: var(--text-muted);
            font-size: 12px;
        }
        .status-text::before {
            content: '';
            display: inline-block;
            width: 6px;
            height: 6px;
            margin-right: 7px;
            border-radius: 999px;
            background: var(--primary);
        }
        .mono {
            white-space: pre-wrap;
            font-family: ui-monospace, SFMono-Regular, Menlo, Consolas,
                'Liberation Mono', monospace;
            line-height: 1.6;
            font-size: 14px;
            margin: 0;
            color: #dedee3;
        }
        .log-box .q-field__control {
            background: #101014 !important;
            border: 1px solid var(--border) !important;
            border-radius: 14px;
            color: var(--text);
        }
        .log-box textarea {
            color: #e5e5e9 !important;
            font-family: ui-monospace, SFMono-Regular, Menlo, Consolas,
                'Liberation Mono', monospace;
            font-size: 14px;
            line-height: 1.6;
            padding: 18px !important;
        }
        .selection-panel {
            display: flex;
            flex-direction: column;
            gap: 10px;
            padding: 16px;
            border: 1px solid rgba(124, 92, 252, 0.35);
            border-radius: 14px;
            background: var(--primary-soft);
        }
        .metadata-label {
            width: 52px;
            color: var(--text-muted);
        }
        .selection-value {
            min-width: 72px;
            padding: 5px 9px;
            border: 1px solid var(--border-strong);
            border-radius: 8px;
            background: rgba(12, 12, 15, 0.55);
            color: #c4b5fd;
            font-size: 12px;
        }
        .preview-panel {
            min-height: 112px;
            padding: 18px;
            overflow: auto;
            border: 1px solid var(--border);
            border-radius: 14px;
            background: #101014;
        }
        .annotation {
            padding: 2px 4px;
            border-radius: 5px;
            background: var(--annotation-color);
            color: #111114;
            font-weight: 600;
        }
        .annotation-label {
            margin-left: 6px;
            color: #3f3f46;
            font-size: 10px;
            font-weight: 600;
            letter-spacing: 0.02em;
        }
        .assignment-row {
            min-width: 0;
            padding: 8px 4px 8px 0;
            border-bottom: 1px solid var(--border);
        }
        .assignment-text {
            min-width: 0;
            max-width: 120px;
            overflow: hidden;
            color: #d6d6dc;
            font-size: 12px;
            text-overflow: ellipsis;
            white-space: nowrap;
        }
        .empty-state {
            width: 100%;
            padding: 18px 10px;
            border: 1px dashed var(--border-strong);
            border-radius: 12px;
            color: var(--text-muted);
            font-size: 12px;
            text-align: center;
        }
        .q-btn {
            border-radius: 999px;
            transition: transform 160ms ease, background-color 160ms ease,
                border-color 160ms ease;
        }
        .q-btn:not(.disabled):hover {
            transform: translateY(-1px);
        }
        .primary-action {
            min-height: 42px;
            padding-inline: 18px;
        }
        .q-field--outlined .q-field__control {
            border-radius: 12px;
        }
        .q-card {
            border: 1px solid var(--border);
            border-radius: 18px;
            background: var(--surface-raised);
            box-shadow: none;
        }
        .event-progress {
            margin-top: 14px;
            border-radius: 999px;
            opacity: 0.75;
        }
        :focus-visible {
            outline: 2px solid #a78bfa !important;
            outline-offset: 3px;
        }
        @keyframes enter {
            from { opacity: 0; transform: translateY(8px); }
            to { opacity: 1; transform: translateY(0); }
        }
        @media (max-width: 900px) {
            .app-shell { padding: 24px 16px 32px; }
            .workspace-grid { grid-template-columns: 1fr; }
            .setup-panel { position: static; }
            .navigation-actions { width: 100%; }
        }
        @media (max-width: 600px) {
            .hero { gap: 16px; }
            .scope-badge { display: none; }
            .content-panel, .setup-panel { padding: 18px; }
            .navigation-actions .q-btn { flex: 1 1 auto; }
        }
        @media (prefers-reduced-motion: reduce) {
            *, *::before, *::after {
                scroll-behavior: auto !important;
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.01ms !important;
            }
        }
        </style>
        """
    )
    with ui.column().classes("app-shell"):
        build_header()
        build_main_panel()
        build_navigation()
        build_confirm_dialog()
    load_event(state.current_index, refresh=False)


def run() -> None:
    """Start the local annotation workbench."""
    ui.run(
        create_ui,
        title="spanselector",
        host=settings.host,
        port=settings.port,
        reload=settings.reload,
    )


if __name__ in {"__main__", "__mp_main__"}:
    run()
