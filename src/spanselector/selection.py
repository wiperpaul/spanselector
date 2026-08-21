from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from nicegui import ui

from .models import Selection

CAPTURE_SELECTION_EVENT_JS = """
(event) => {
    if (event.type === 'keyup'
        && (event.ctrlKey
            || event.metaKey
            || event.altKey
            || ['Control', 'Meta', 'Alt'].includes(event.key))) {
        return;
    }

    const target = event.target;
    const logBox = target instanceof Element ? target.closest('.log-box') : null;
    const textarea = target instanceof HTMLTextAreaElement
        ? target
        : logBox?.querySelector?.('textarea');
    if (!textarea || !textarea.readOnly || !textarea.closest('.log-box')) return;

    const domStart = textarea.selectionStart ?? 0;
    const domEnd = textarea.selectionEnd ?? 0;
    const selectedText = textarea.value.slice(domStart, domEnd);
    const start = [...textarea.value.slice(0, domStart)].length;
    const end = start + [...selectedText].length;
    emit({start, end, text: selectedText});
}
"""


def apply_selection_payload(selection: Selection, payload: Any) -> bool:
    """Apply a browser selection payload after validating its offsets and text."""
    if not isinstance(payload, Mapping):
        logging.warning("Ignoring malformed selection payload: %r", payload)
        return False

    try:
        start = int(payload.get("start", 0))
        end = int(payload.get("end", 0))
        text = str(payload.get("text", ""))
        validated = Selection(start=start, end=end, text=text)
        if len(validated.text) != validated.end - validated.start:
            raise ValueError("selection text length does not match its range")
    except (ValueError, TypeError) as error:
        logging.warning("Ignoring invalid selection payload: %s", error)
        return False

    selection.start = validated.start
    selection.end = validated.end
    selection.text = validated.text
    return True


async def capture_selection(selection: Selection) -> None:
    """Capture text selection from a readonly textarea element.

    Updates the provided Selection object with start, end, and selected text.
    Searches for a readonly textarea (log box) first, then falls back to any textarea.
    """
    result = await ui.run_javascript(
        """
        (() => {
            // Find textarea (prefer the annotation source control)
            let ta = document.querySelector('.log-box textarea');
            
            // Fallback: get first textarea
            if (!ta) {
                const textareas = document.querySelectorAll('textarea');
                if (textareas.length > 0) {
                    ta = textareas[0];
                }
            }
            
            if (!ta || ta.tagName !== 'TEXTAREA') {
                console.error('Could not find textarea element');
                return {start: 0, end: 0, text: ''};
            }
            
            const domStart = ta.selectionStart ?? 0;
            const domEnd = ta.selectionEnd ?? 0;
            const text = ta.value.slice(domStart, domEnd);
            const start = [...ta.value.slice(0, domStart)].length;
            const end = start + [...text].length;
            return {start, end, text};
        })()
        """
    )

    if result and apply_selection_payload(selection, result):
        logging.debug(
            "Selection updated: start=%d, end=%d, text=%r",
            selection.start,
            selection.end,
            selection.text,
        )
