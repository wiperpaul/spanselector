from __future__ import annotations

import logging

from nicegui import ui

from .models import Selection


async def capture_selection(selection: Selection) -> None:
    """Capture text selection from a readonly textarea element.
    
    Updates the provided Selection object with start, end, and selected text.
    Searches for a readonly textarea (log box) first, then falls back to any textarea.
    """
    result = await ui.run_javascript(
        """
        (() => {
            // Find textarea (prefer readonly one which is our log box)
            let ta = document.querySelector('textarea[readonly]');
            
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
            
            const start = ta.selectionStart ?? 0;
            const end = ta.selectionEnd ?? 0;
            const text = ta.value.slice(start, end);
            console.log('Selection:', {start, end, textLength: text.length});
            return {start, end, text};
        })()
        """
    )

    if result:
        try:
            selection.start = int(result.get("start", 0))
            selection.end = int(result.get("end", 0))
            selection.text = str(result.get("text", ""))
            logging.debug("Selection updated: start=%d, end=%d, text=%r", 
                         selection.start, selection.end, selection.text)
        except (ValueError, TypeError) as e:
            logging.error("Error updating selection: %s", e)
