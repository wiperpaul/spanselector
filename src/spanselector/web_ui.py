from __future__ import annotations

import logging
from pathlib import Path

from nicegui import ui

from .browser import (
    CLEAR_BROWSER_SELECTION_JS,
    SHORTCUT_BAR_ITEMS,
    SHORTCUT_GROUPS,
    WORKSPACE_SHORTCUT_EVENT_JS,
)
from .configuration import settings
from .data_importer import load_events
from .exporter import annotations_to_jsonl
from .models import AnnotationMode, Assignment, EventStatus, UIRefs, UnlabelableReason
from .presentation import render_annotated_text, render_shortcut_dialog
from .schema_loader import load_schemas_from_dir
from .selection import CAPTURE_SELECTION_EVENT_JS, apply_selection_payload
from .session import (
    AnnotationSession,
    IncompleteEventError,
    SelectionRequiredError,
    StaleSelectionError,
    UnknownLabelError,
)
from .theme import configure_theme

logger = logging.getLogger(__name__)

# Load schemas (defaults + YAML files)
SCHEMAS = load_schemas_from_dir(settings.schema_dir)
session = AnnotationSession.create(
    load_events(Path(settings.data_path)),
    SCHEMAS,
    settings.schema_name,
)
state = session.state
refs = UIRefs()

UNLABELABLE_REASON_OPTIONS = {
    UnlabelableReason.INSUFFICIENT_CONTEXT.value: "Insufficient context",
    UnlabelableReason.CORRUPTED_TEXT.value: "Corrupted or malformed text",
    UnlabelableReason.WRONG_LANGUAGE.value: "Wrong language",
    UnlabelableReason.AMBIGUOUS.value: "Ambiguous",
    UnlabelableReason.OTHER.value: "Other",
}


def get_field_colors() -> dict[str, str]:
    """Get color palette for the currently selected schema."""
    return session.field_colors


def update_nav_state() -> None:
    if refs.event_index_label is not None:
        refs.event_index_label.text = f"Event {state.current_index + 1} of {len(state.events)}"
    if refs.event_id_label is not None:
        refs.event_id_label.text = state.current_event().id
    if refs.status_label is not None:
        review = session.current_review
        if review.status is EventStatus.COMPLETED:
            refs.status_label.text = "Completed"
        elif review.status is EventStatus.UNLABELABLE:
            reason = review.unlabelable_reason
            refs.status_label.text = (
                f"Unable to label · {UNLABELABLE_REASON_OPTIONS[reason.value]}"
                if reason is not None
                else "Unable to label"
            )
        elif review.deferred:
            refs.status_label.text = "Skipped for now"
        else:
            refs.status_label.text = "Draft kept until app stops"
    counts = session.review_counts()
    if refs.progress_bar is not None:
        refs.progress_bar.value = (counts["completed"] + counts["unlabelable"]) / len(state.events)
    if refs.progress_summary_label is not None:
        refs.progress_summary_label.text = (
            f"{counts['completed']} completed · {counts['skipped']} skipped · "
            f"{counts['unlabelable']} unable · {counts['remaining']} remaining"
        )
    if refs.previous_button is not None:
        refs.previous_button.set_enabled(state.current_index > 0)


def total_assignment_count() -> int:
    return session.total_assignment_count()


def update_counts() -> None:
    count = len(state.assignment_manager.get_all())
    if refs.total_assignments_label is not None:
        refs.total_assignments_label.text = f"{total_assignment_count()} total"
    if refs.count_label is not None:
        refs.count_label.text = f"{count} on this event"


def clear_selection_state(*, refresh: bool = True) -> None:
    session.clear_selection()
    if refresh:
        selection_action_tray.refresh()
        event_navigation_controls.refresh()


def update_selected_field_label() -> None:
    if refs.selected_field_label is not None:
        refs.selected_field_label.text = f"Selected: {state.selected_field}"


def handle_selection_change(e) -> None:
    """Handle selection change events and update UI."""
    if isinstance(e.args, dict):
        try:
            if int(e.args.get("end", 0)) <= int(e.args.get("start", 0)):
                return
        except (TypeError, ValueError):
            pass
    if not apply_selection_payload(state.selection, e.args):
        return
    selection_action_tray.refresh()
    event_navigation_controls.refresh()


def add_assignment(field: str | None = None, *, notify_missing: bool = True) -> Assignment | None:
    try:
        new_assignment = session.add_assignment(field)
    except SelectionRequiredError as error:
        if notify_missing:
            ui.notify(str(error), color="warning")
        return None
    except UnknownLabelError as error:
        ui.notify(str(error), color="negative")
        return None
    except StaleSelectionError as error:
        ui.notify(str(error), color="warning")
        return None
    except ValueError as error:
        ui.notify(f"Invalid assignment: {error}", color="negative")
        return None

    update_selected_field_label()
    selection_action_tray.refresh()
    refresh_views()
    event_navigation_controls.refresh()
    ui.notify(
        f"Assigned '{new_assignment.text}' to {new_assignment.field}",
        color="positive",
    )
    return new_assignment


async def assign_selected_span(field: str, *, notify_missing: bool = True) -> None:
    if add_assignment(field, notify_missing=notify_missing) is not None:
        await ui.run_javascript(CLEAR_BROWSER_SELECTION_JS)


def undo_last_assignment() -> None:
    assignment = session.undo_last_assignment()
    if assignment is None:
        ui.notify("Nothing to undo on this event", color="warning")
        return
    refresh_views()
    ui.notify(f"Removed {assignment.field} assignment", color="info")


async def handle_workspace_shortcut(e) -> None:
    if not isinstance(e.args, dict):
        return

    command = e.args.get("command")
    if isinstance(command, str) and command.startswith("label:"):
        index = int(command.removeprefix("label:")) - 1
        if 0 <= index < len(state.schema_fields):
            await assign_selected_span(state.schema_fields[index], notify_missing=False)
        return
    if command == "clear-selection":
        clear_selection_state()
        await ui.run_javascript(CLEAR_BROWSER_SELECTION_JS)
    elif command == "undo":
        undo_last_assignment()
    elif command == "complete-next":
        # Firefox can restore focused-control DOM after keydown. Navigate on the
        # next event-loop turn so the new event renders as one coherent update.
        ui.timer(0.01, complete_and_move_next, once=True)
    elif command == "show-shortcuts":
        await ui.run_javascript("document.querySelector('.shortcut-dialog-native')?.showModal()")


def remove_assignment(index: int) -> None:
    try:
        session.remove_assignment(index)
        refresh_views()
    except IndexError as e:
        logger.warning("Tried to remove assignment with invalid index %s: %s", index, e)


def advance_to_next_pending() -> None:
    next_index = session.next_pending_index()
    if next_index is None:
        refresh_views()
        counts = session.review_counts()
        if counts["skipped"] or counts["remaining"]:
            ui.notify("No other events to review; this draft remains unresolved", color="info")
        else:
            ui.notify("All events have a conclusion", color="positive")
        return
    load_event(next_index, resume_deferred=True)


def complete_and_move_next() -> None:
    try:
        session.complete_current()
    except IncompleteEventError as error:
        required_fields_section.refresh()
        update_nav_state()
        ui.notify(str(error), color="warning")
        return
    advance_to_next_pending()


def skip_current() -> None:
    session.skip_current()
    advance_to_next_pending()


def open_unlabelable_dialog() -> None:
    if refs.unlabelable_reason_select is not None:
        refs.unlabelable_reason_select.value = None
    if refs.unlabelable_note_input is not None:
        refs.unlabelable_note_input.value = ""
    if refs.unlabelable_dialog is not None:
        refs.unlabelable_dialog.open()


def confirm_unlabelable() -> None:
    reason = (
        refs.unlabelable_reason_select.value if refs.unlabelable_reason_select is not None else None
    )
    note = refs.unlabelable_note_input.value if refs.unlabelable_note_input is not None else ""
    if not reason:
        ui.notify("Choose why this event cannot be labeled", color="warning")
        return
    try:
        session.mark_current_unlabelable(reason, note=note)
    except ValueError as error:
        ui.notify(str(error), color="warning")
        return
    if refs.unlabelable_dialog is not None:
        refs.unlabelable_dialog.close()
    advance_to_next_pending()


def download_annotations() -> None:
    """Include the active draft and download the full labeled dataset as JSONL."""
    payload = annotations_to_jsonl(
        state.events,
        state.saved_assignments,
        schema_name=state.selected_schema,
        annotation_mode=session.annotation_mode,
        schema_fields=state.schema_fields,
        reviews_by_event=state.event_reviews,
    )
    ui.download(
        payload, filename="spanselector-annotations.jsonl", media_type="application/x-ndjson"
    )
    if refs.export_dialog is not None:
        refs.export_dialog.close()
    ui.notify("Annotation export downloaded", color="positive")


def open_export_dialog() -> None:
    export_dialog_content.refresh()
    if refs.export_dialog is not None:
        refs.export_dialog.open()


def load_event(index: int, *, refresh: bool = True, resume_deferred: bool = False) -> None:
    session.load_event(index)
    if resume_deferred:
        session.resume_current()
    if refresh:
        event_workspace.refresh()
        assignment_section.refresh()
        required_fields_section.refresh()
        update_counts()
        event_navigation_controls.refresh()
    else:
        if refs.text_box is not None:
            refs.text_box.value = state.current_event().text
        update_counts()
        update_nav_state()


def navigate(delta: int) -> None:
    new_index = state.current_index + delta
    if new_index < 0 or new_index >= len(state.events):
        ui.notify("No more events", color="warning")
        return
    load_event(new_index)


def apply_schema_change(new_schema: str, *, discard_existing: bool) -> None:
    session.apply_schema_change(new_schema, discard_existing=discard_existing)
    update_selected_field_label()
    selection_action_tray.refresh()
    required_fields_section.refresh()
    schema_policy_summary.refresh()
    event_navigation_controls.refresh()


def close_schema_preview() -> None:
    if refs.schema_preview_dialog is not None:
        refs.schema_preview_dialog.close()


def open_schema_preview() -> None:
    schema_preview_content.refresh()
    if refs.schema_preview_dialog is not None:
        refs.schema_preview_dialog.open()


@ui.refreshable
def schema_preview_content() -> None:
    schema = SCHEMAS[state.selected_schema]
    mode_label = (
        "Strict review" if schema.annotation_mode is AnnotationMode.STRICT else "Best effort"
    )
    with ui.row().classes("items-center justify-between gap-3 w-full"):
        with ui.column().classes("gap-0 min-w-0"):
            ui.label(state.selected_schema).classes("schema-preview-name")
            ui.label(f"{len(schema.fields)} labels in selection order · {mode_label}").classes(
                "supporting-text"
            )
        ui.badge(
            mode_label,
            color="#1b1b21" if schema.annotation_mode is AnnotationMode.STRICT else "#101014",
            text_color=(
                "#f5f5f7" if schema.annotation_mode is AnnotationMode.STRICT else "#38bdf8"
            ),
        ).classes(
            "schema-mode-badge is-strict"
            if schema.annotation_mode is AnnotationMode.STRICT
            else "schema-mode-badge"
        )

    with ui.element("div").classes("schema-preview-grid"):
        for index, field in enumerate(schema.fields, start=1):
            color = schema.colors[field]
            with ui.element("div").classes("schema-preview-item"):
                ui.element("span").classes("schema-color-swatch").style(
                    f"--schema-color: {color}"
                ).props("aria-hidden=true")
                with ui.column().classes("gap-0 min-w-0"):
                    ui.label(field).classes("schema-preview-field")
                    ui.label(color.upper()).classes("schema-preview-color font-mono")
                ui.space()
                if field in schema.required_fields:
                    ui.badge("Required", color="#1b1b21", text_color="#7ca5ff").classes(
                        "required-badge"
                    )
                if index <= 9:
                    ui.label(str(index)).classes("keycap").props(
                        f"aria-label='Keyboard shortcut {index}'"
                    )


@ui.refreshable
def annotated_preview() -> None:
    assignments = state.assignment_manager.get_all()
    if not assignments:
        with ui.element("div").classes("preview-panel preview-empty w-full").props("role=status"):
            ui.icon("format_color_text", size="20px").props("aria-hidden=true")
            ui.label("Labelled evidence will appear here").classes("preview-empty-title")
            ui.label("Select a span above, then apply a label to build the preview.").classes(
                "supporting-text"
            )
        return
    ui.html(
        render_annotated_text(
            state.current_event().text,
            assignments,
            get_field_colors(),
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
    assignment_section.refresh()
    required_fields_section.refresh()
    update_counts()
    update_nav_state()


def set_field_not_present(field: str, *, not_present: bool) -> None:
    try:
        session.set_field_not_present(field, not_present=not_present)
    except (UnknownLabelError, ValueError) as error:
        ui.notify(str(error), color="warning")
        return
    required_fields_section.refresh()
    update_nav_state()


@ui.refreshable
def required_fields_section() -> None:
    required = session.required_fields
    if not required:
        return

    labelled = session.labelled_fields()
    not_present = session.current_review.not_present_fields
    concluded = len(set(required) & (labelled | not_present))

    ui.separator()
    with ui.row().classes("items-center justify-between w-full"):
        ui.label("Required conclusions").classes("section-label")
        ui.label(f"{concluded} of {len(required)}").classes("supporting-text")

    with ui.column().classes("required-fields-list w-full gap-2"):
        for field in required:
            with ui.row().classes("required-field-row items-center gap-2 w-full"):
                ui.element("span").classes("required-field-dot").style(
                    f"--schema-color: {get_field_colors()[field]}"
                ).props("aria-hidden=true")
                ui.label(field).classes("required-field-name")
                ui.space()
                if field in labelled:
                    ui.badge("Labelled", color="#101014", text_color="#22c55e").classes(
                        "conclusion-badge is-labelled"
                    )
                elif field in not_present:
                    ui.button(
                        "Confirmed absent",
                        icon="check",
                        on_click=lambda _=None, target=field: set_field_not_present(
                            target, not_present=False
                        ),
                    ).classes("conclusion-action is-concluded").props(
                        f"flat dense no-caps aria-label='Reset {field} conclusion'"
                    )
                else:
                    ui.button(
                        "Confirm absent",
                        on_click=lambda _=None, target=field: set_field_not_present(
                            target, not_present=True
                        ),
                    ).classes("conclusion-action").props(
                        f"flat dense no-caps aria-label='Confirm {field} absent'"
                    )


@ui.refreshable
def schema_policy_summary() -> None:
    strict = session.annotation_mode is AnnotationMode.STRICT
    ui.badge(
        "Strict" if strict else "Best effort",
        color="#1b1b21" if strict else "#101014",
        text_color="#f5f5f7" if strict else "#38bdf8",
    ).classes("schema-mode-badge is-strict" if strict else "schema-mode-badge")
    ui.button(
        "Preview schema",
        icon="visibility",
        on_click=open_schema_preview,
    ).classes("schema-preview-trigger").props(
        "flat dense no-caps aria-label='Preview selected schema'"
    )


@ui.refreshable
def selection_action_tray() -> None:
    has_selection = state.selection.end > state.selection.start and bool(state.selection.text)
    tray_class = "selection-tray is-pending" if has_selection else "selection-tray is-idle"
    with (
        ui.element("section")
        .classes(tray_class)
        .props("aria-live=polite aria-label='Selection actions'")
    ):
        if not has_selection:
            with ui.row().classes("items-center justify-between gap-3 w-full"):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("format_quote", size="18px").classes("selection-icon")
                    ui.label("Select text to reveal labels").classes("supporting-text")
                ui.label("Drag or use Shift + Arrow").classes(
                    "selection-hint desktop-selection-hint"
                )
                ui.label("Touch and drag the selection handles").classes(
                    "selection-hint mobile-selection-hint"
                )
            return

        with ui.row().classes("selection-summary items-start justify-between gap-3 w-full"):
            with ui.column().classes("gap-1 min-w-0"):
                ui.label("Selected span").classes("section-label")
                refs.selected_text_label = ui.label(state.selection.text).classes(
                    "selection-value selection-text font-mono"
                )
            refs.selected_range_label = ui.label(
                f"{state.selection.start}..{state.selection.end}"
            ).classes("selection-value selection-range font-mono")

        with ui.row().classes("items-center justify-between gap-3 w-full"):
            ui.label("Apply a label").classes("section-label")

            async def clear_pending_selection() -> None:
                clear_selection_state()
                await ui.run_javascript(CLEAR_BROWSER_SELECTION_JS)

            ui.button(
                "Clear selection",
                icon="close",
                on_click=clear_pending_selection,
            ).classes("clear-selection-action").props("flat no-caps")
        with ui.element("div").classes("label-grid"):
            colors = get_field_colors()
            for index, field in enumerate(state.schema_fields, start=1):

                async def apply_field(_event=None, *, target_field: str = field) -> None:
                    await assign_selected_span(target_field)

                shortcut = str(index) if index <= 9 else ""
                button_text = f"{shortcut}  {field}" if shortcut else field
                button = (
                    ui.button(button_text, on_click=apply_field)
                    .classes("label-option")
                    .props("outline no-caps")
                    .style(f"--label-color: {colors.get(field, '#7c5cfc')}")
                )
                if shortcut:
                    button.props["aria-keyshortcuts"] = shortcut


def build_header() -> None:
    with ui.row().classes("hero items-start justify-between w-full"):
        with ui.column().classes("gap-1"):
            with ui.row().classes("items-center gap-2"):
                ui.html('<h1 class="brand">spanselector</h1>', sanitize=False)
                ui.badge("ALPHA", color="#1b1b21", text_color="#f5f5f7").classes("release-badge")
            ui.label("Turn unstructured text into reviewable training data.").classes("hero-copy")
        ui.badge(
            "LOCAL SESSION · CLEARS WHEN APP STOPS",
            color="#1b1b21",
            text_color="#f5f5f7",
        ).classes("scope-badge")


def build_sidebar() -> None:
    ui.html('<h2 class="panel-title">Annotation setup</h2>', sanitize=False)
    ui.separator()
    with ui.row().classes("items-center justify-between w-full"):
        ui.label("Schema").classes("section-label").props("id=schema-label")
        refs.total_assignments_label = ui.label(f"{total_assignment_count()} total").classes(
            "count-pill"
        )

    def on_schema_change(e) -> None:
        new_schema = e.value
        if new_schema == state.selected_schema:
            return
        if session.has_progress():
            state.pending_schema = new_schema
            if refs.schema_confirm_dialog is not None:
                refs.schema_confirm_dialog.open()
            schema_select.value = state.selected_schema
            return
        apply_schema_change(new_schema, discard_existing=False)
        selection_action_tray.refresh()
        refresh_views()

    schema_select = (
        ui.select(
            list(SCHEMAS.keys()),
            value=state.selected_schema,
            on_change=on_schema_change,
        )
        .classes("w-full")
        .props("aria-labelledby=schema-label")
    )

    with ui.row().classes("items-center justify-between w-full"):
        schema_policy_summary()

    build_schema_confirm_dialog(schema_select)

    required_fields_section()

    assignment_section()


@ui.refreshable
def assignment_section() -> None:
    ui.separator()
    with ui.row().classes("items-center justify-between w-full"):
        ui.label("Assignments").classes("section-label")
        refs.count_label = ui.label(
            f"{len(state.assignment_manager.get_all())} on this event"
        ).classes("supporting-text")
    with ui.column().classes("w-full gap-2 mt-2 max-h-96 overflow-y-auto"):
        assignment_rows()


@ui.refreshable
def event_workspace() -> None:
    ui.html(
        '<h2 id="source-text-heading" class="panel-title">Source text</h2>',
        sanitize=False,
    )

    refs.text_box = (
        ui.textarea(value=state.current_event().text)
        .props("outlined readonly rows=6 aria-labelledby=source-text-heading")
        .classes("w-full log-box")
    )
    refs.text_box.on(
        "select",
        handle_selection_change,
        throttle=0.12,
        leading_events=False,
        trailing_events=True,
        js_handler=CAPTURE_SELECTION_EVENT_JS,
    )
    refs.text_box.on(
        "keyup",
        handle_selection_change,
        js_handler=CAPTURE_SELECTION_EVENT_JS,
    )

    selection_action_tray()

    ui.separator()
    ui.html('<h2 class="panel-title">Annotated preview</h2>', sanitize=False)
    annotated_preview()


def build_main_panel() -> None:
    with (
        ui.element("div")
        .classes("workspace-grid w-full")
        .props("role=region aria-label='Annotation workspace'")
    ):
        with ui.column().classes("content-panel min-w-0"):
            event_workspace()

        with ui.element("aside").classes("setup-panel"):
            build_sidebar()


@ui.refreshable
def shortcut_bar() -> None:
    with ui.row().classes("shortcut-bar items-center justify-between gap-3 w-full"):
        with ui.row().classes("shortcut-items items-center gap-4"):
            ui.label("Shortcuts").classes("shortcut-title")
            for keys, description in SHORTCUT_BAR_ITEMS:
                with ui.row().classes("shortcut-item items-center gap-1"):
                    ui.label(keys).classes("keycap")
                    ui.label(description).classes("shortcut-description")
        with ui.row().classes("items-center gap-2"):
            ui.badge("On", color="#1b1b21", text_color="#f5f5f7").classes("shortcut-status")
            ui.html(
                """
                <button type="button" class="shortcut-open-button"
                    aria-keyshortcuts="Control+/"
                    onclick="document.querySelector('.shortcut-dialog-native').showModal()">
                    <span class="material-icons" aria-hidden="true">keyboard</span>
                    All shortcuts
                </button>
                """,
                sanitize=False,
            )


@ui.refreshable
def event_navigation_controls() -> None:
    has_pending_selection = state.selection.end > state.selection.start and bool(
        state.selection.text
    )
    if session.annotation_mode is AnnotationMode.STRICT:
        finish_label = "Complete & next"
    elif state.assignment_manager.get_all():
        finish_label = "Done & next"
    else:
        finish_label = "Finish with no labels"
    layout_class = "navigation-layout items-center justify-between gap-3 w-full"
    if has_pending_selection:
        layout_class += " is-selection-pending"
    with ui.row().classes(layout_class):
        with ui.column().classes("gap-0"):
            refs.event_index_label = (
                ui.label("").classes("panel-title").props("role=heading aria-level=2")
            )
            with ui.row().classes("items-center gap-2"):
                refs.event_id_label = ui.label("").classes("supporting-text font-mono")
                refs.status_label = ui.label("").classes("status-text")
            refs.progress_summary_label = ui.label("").classes("supporting-text")
            if has_pending_selection:
                ui.label("Selection pending · apply a label or clear it first").classes(
                    "pending-navigation-note"
                )
        with ui.row().classes("navigation-actions items-center gap-2"):
            refs.previous_button = ui.button(
                "Previous", icon="arrow_back", on_click=lambda: navigate(-1)
            ).props("outline no-caps")
            ui.button("Skip for now", icon="skip_next", on_click=skip_current).props(
                "flat no-caps"
            ).tooltip("Keep this draft and return to it after the other events")
            ui.button(
                "Unable to label",
                icon="report_problem",
                on_click=open_unlabelable_dialog,
            ).classes("unlabelable-action").props("flat no-caps color=warning")
            finish_button = (
                ui.button(
                    finish_label,
                    icon="check",
                    on_click=complete_and_move_next,
                    color="grey-10" if has_pending_selection else "primary",
                )
                .classes("primary-action")
                .props(
                    "no-caps unelevated text-color=grey-4"
                    if has_pending_selection
                    else "no-caps unelevated text-color=dark"
                )
            )
            if has_pending_selection:
                finish_button.disable()
            ui.button(
                "Export JSONL",
                icon="download",
                on_click=open_export_dialog,
            ).classes("export-action").props("flat no-caps")
    refs.progress_bar = ui.linear_progress(
        value=0,
        color="primary",
        size="4px",
        show_value=False,
    ).classes("event-progress")
    update_nav_state()


def build_navigation() -> None:
    with ui.element("section").classes("navigation-panel w-full"):
        event_navigation_controls()
        ui.separator().classes("shortcut-separator")
        shortcut_bar()


@ui.refreshable
def export_dialog_content() -> None:
    counts = session.review_counts()
    unresolved = counts["skipped"] + counts["remaining"]

    ui.html('<h2 class="dialog-title">Export review</h2>', sanitize=False)
    ui.label("Check the session state before downloading the complete JSONL dataset.").classes(
        "supporting-text"
    )
    with ui.element("dl").classes("export-summary-grid"):
        for label, value in (
            ("Completed", counts["completed"]),
            ("Skipped", counts["skipped"]),
            ("Unable", counts["unlabelable"]),
            ("Remaining", counts["remaining"]),
        ):
            with ui.element("div").classes("export-summary-item"):
                ui.html(f'<dt class="metadata-label">{label}</dt>', sanitize=False)
                ui.html(f'<dd class="export-summary-value">{value}</dd>', sanitize=False)

    if unresolved:
        ui.label(
            f"{unresolved} unresolved event{'s' if unresolved != 1 else ''} will be "
            "included as drafts."
        ).classes("export-warning").props("role=status")
    else:
        ui.label("Every event has a recorded conclusion.").classes("export-ready").props(
            "role=status"
        )

    with ui.row().classes("justify-end gap-2 w-full"):
        ui.button("Continue reviewing", on_click=refs.export_dialog.close).props("flat no-caps")
        ui.button(
            "Export anyway" if unresolved else "Download export",
            icon="download",
            on_click=download_annotations,
            color="primary",
        ).classes("primary-action").props("unelevated no-caps text-color=dark")


def build_export_dialog() -> None:
    refs.export_dialog = ui.dialog()
    with refs.export_dialog:
        with ui.card().classes("export-dialog"):
            export_dialog_content()


def build_shortcuts_dialog() -> None:
    ui.html(render_shortcut_dialog(SHORTCUT_GROUPS), sanitize=False)


def build_schema_confirm_dialog(schema_select) -> None:
    refs.schema_confirm_dialog = ui.dialog()
    with refs.schema_confirm_dialog:
        with ui.card().classes("w-96"):
            ui.label("Discard existing session progress?").classes("text-subtitle2 font-semibold")
            ui.label(
                "Changing the schema will discard annotations and event conclusions. Continue?"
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
                    selection_action_tray.refresh()
                    refresh_views()
                    state.pending_schema = None

                ui.button("Discard & Switch", on_click=discard_and_change).props(
                    "flat color=warning"
                )


def build_unlabelable_dialog() -> None:
    refs.unlabelable_dialog = ui.dialog()
    with refs.unlabelable_dialog:
        with ui.card().classes("outcome-dialog"):
            ui.label("Unable to label this event").classes("dialog-title")
            ui.label(
                "Record why this event cannot be concluded. Partial annotations are retained."
            ).classes("supporting-text")
            refs.unlabelable_reason_select = ui.select(
                UNLABELABLE_REASON_OPTIONS,
                label="Reason",
            ).classes("w-full")
            refs.unlabelable_note_input = (
                ui.textarea(label="Note (required for Other)")
                .props("outlined autogrow")
                .classes("w-full")
            )
            with ui.row().classes("justify-end gap-2 w-full"):
                ui.button("Cancel", on_click=refs.unlabelable_dialog.close).props("flat no-caps")
                ui.button(
                    "Mark unable & next",
                    icon="report_problem",
                    on_click=confirm_unlabelable,
                ).props("unelevated no-caps color=warning text-color=dark")


def build_schema_preview_dialog() -> None:
    refs.schema_preview_dialog = ui.dialog()
    with refs.schema_preview_dialog:
        with ui.card().classes("schema-preview-dialog"):
            with ui.row().classes("items-start justify-between gap-4 w-full"):
                with ui.column().classes("gap-1"):
                    ui.label("Schema preview").classes("dialog-title")
                    ui.label("Labels available for the active annotation schema.").classes(
                        "supporting-text"
                    )
                ui.button(icon="close", on_click=close_schema_preview).props(
                    "flat round dense aria-label='Close schema preview'"
                )
            ui.separator()
            schema_preview_content()
            with ui.row().classes("justify-end w-full"):
                ui.button("Close", on_click=close_schema_preview).props("outline no-caps")


def create_ui() -> None:
    configure_theme()
    refs.app_shell = (
        ui.column()
        .classes("app-shell")
        .on(
            "keydown",
            handle_workspace_shortcut,
            js_handler=WORKSPACE_SHORTCUT_EVENT_JS,
        )
    )
    with refs.app_shell:
        build_header()
        build_main_panel()
        build_navigation()
        build_export_dialog()
        build_unlabelable_dialog()
        build_schema_preview_dialog()
        build_shortcuts_dialog()
    load_event(state.current_index, refresh=False)
