from __future__ import annotations

import logging

from nicegui import ui

from .configuration import settings
from .web_ui import create_ui


def run() -> None:
    """Start the local annotation workbench."""
    logging.basicConfig(level=getattr(logging, settings.log_level))
    ui.run(
        create_ui,
        title="spanselector",
        host=settings.host,
        port=settings.port,
        reload=settings.reload,
        show=settings.show,
    )


if __name__ in {"__main__", "__mp_main__"}:
    run()
