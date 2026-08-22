from __future__ import annotations

from collections.abc import Mapping, Sequence
from html import escape

from .models import Assignment


def render_annotated_text(
    raw: str,
    spans: Sequence[Assignment],
    colors: Mapping[str, str],
) -> str:
    """Render escaped source text with its annotations highlighted."""
    if not spans:
        return f"<pre class='mono'>{escape(raw)}</pre>"

    parts: list[str] = []
    cursor = 0
    for assignment in sorted(spans, key=lambda item: item.start):
        parts.append(escape(raw[cursor : assignment.start]))
        color = colors.get(assignment.field, "#fff3bf")
        marked = escape(raw[assignment.start : assignment.end])
        parts.append(
            f"<mark class='annotation' style='--annotation-color:{color}'>"
            f"{marked}<span class='annotation-label'>{escape(assignment.field)}</span>"
            "</mark>"
        )
        cursor = assignment.end

    parts.append(escape(raw[cursor:]))
    return f"<pre class='mono'>{''.join(parts)}</pre>"


def render_shortcut_dialog(groups: Mapping[str, Sequence[tuple[str, str]]]) -> str:
    """Render the native shortcut reference dialog."""
    rendered_groups = "".join(
        f'<h3 class="section-label shortcut-group-title">{escape(group)}</h3>'
        '<div class="shortcut-list">'
        + "".join(
            '<div class="shortcut-reference-row">'
            f'<span class="shortcut-reference-description">{escape(description)}</span>'
            f'<span class="keycap">{escape(keys)}</span>'
            "</div>"
            for keys, description in shortcuts
        )
        + "</div>"
        for group, shortcuts in groups.items()
    )
    return f"""
        <dialog class="shortcut-dialog-native" aria-labelledby="shortcut-dialog-title">
            <div class="shortcut-dialog-header">
                <div>
                    <h2 id="shortcut-dialog-title" class="dialog-title">Keyboard shortcuts</h2>
                    <p class="supporting-text">Keep labeling actions close to the source text.</p>
                </div>
                <button type="button" class="shortcut-close-button"
                    aria-label="Close shortcut reference"
                    onclick="this.closest('dialog').close()">
                    <span class="material-icons" aria-hidden="true">close</span>
                </button>
            </div>
            <label class="shortcut-toggle">
                <input class="shortcut-toggle-input" type="checkbox" checked
                    onchange="window.spanselectorShortcutsEnabled = this.checked;
                        const badge = document.querySelector('.shortcut-status');
                        if (badge) badge.textContent = this.checked ? 'On' : 'Off';">
                <span>Enable workspace shortcuts</span>
            </label>
            <p class="shortcut-note">
                Number keys only apply labels while the source text has focus.
                Shortcuts are ignored in editable controls and dialogs.
            </p>
            {rendered_groups}
        </dialog>
    """
