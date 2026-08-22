from __future__ import annotations

WORKSPACE_SHORTCUT_EVENT_JS = """
(event) => {
    if (window.spanselectorShortcutsEnabled === false) return;

    const target = event.target;
    const sourceTextarea = target instanceof HTMLTextAreaElement
        && target.readOnly
        && target.closest('.log-box');
    const editable = target instanceof HTMLInputElement
        || target instanceof HTMLSelectElement
        || (target instanceof HTMLTextAreaElement && !sourceTextarea)
        || target?.isContentEditable;
    if (editable) return;

    const primary = event.ctrlKey || event.metaKey;
    let command = null;
    if (sourceTextarea
        && !primary
        && !event.altKey
        && !event.shiftKey
        && /^Digit[1-9]$/.test(event.code)) {
        command = `label:${event.code.slice(-1)}`;
    } else if (sourceTextarea && event.key === 'Escape') {
        command = 'clear-selection';
    } else if (primary && !event.altKey && event.code === 'KeyZ') {
        command = 'undo';
    } else if (primary && !event.altKey && event.code === 'KeyS') {
        command = 'save';
    } else if (primary && !event.altKey && event.code === 'Enter') {
        command = 'save-next';
    } else if (primary && !event.altKey && event.code === 'Slash') {
        command = 'show-shortcuts';
    }

    if (!command) return;
    event.preventDefault();
    event.stopPropagation();
    emit({command});
}
"""

CLEAR_BROWSER_SELECTION_JS = """
(() => {
    const textarea = document.querySelector('.log-box textarea');
    if (!textarea) return;
    const caret = textarea.selectionEnd ?? 0;
    textarea.setSelectionRange(caret, caret);
    window.getSelection()?.removeAllRanges();
})()
"""

Shortcut = tuple[str, str | None, str]

# A shortcut is declared once as (keys, compact label, full description).
SHORTCUTS: dict[str, list[Shortcut]] = {
    "Selection": [
        ("1–9", "Label", "Apply the matching visible label"),
        ("Esc", "Clear", "Clear the pending selection"),
        ("Ctrl/⌘ Z", "Undo", "Undo the most recent assignment"),
    ],
    "Navigation": [
        ("Ctrl/⌘ Enter", "Save + next", "Save the draft and move to the next event"),
    ],
    "Workspace": [
        ("Ctrl/⌘ S", None, "Save the current draft"),
        ("Ctrl/⌘ /", None, "Open this shortcut reference"),
    ],
}

SHORTCUT_BAR_ITEMS = [
    (keys, compact_label)
    for shortcuts in SHORTCUTS.values()
    for keys, compact_label, _description in shortcuts
    if compact_label is not None
]

SHORTCUT_GROUPS = {
    group: [(keys, description) for keys, _compact_label, description in shortcuts]
    for group, shortcuts in SHORTCUTS.items()
}
