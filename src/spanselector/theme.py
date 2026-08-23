from __future__ import annotations

from importlib.resources import files

from nicegui import ui

THEME_COLORS = {
    "primary": "#5F8DF6",
    "secondary": "#2DD4BF",
    "accent": "#7CA5FF",
    "positive": "#22C55E",
    "negative": "#FB7185",
    "info": "#38BDF8",
    "warning": "#F59E0B",
}


def load_stylesheet() -> str:
    """Load the packaged application stylesheet."""
    return files("spanselector").joinpath("assets", "app.css").read_text(encoding="utf-8")


def configure_theme() -> None:
    """Apply the visual theme to the current NiceGUI page."""
    ui.dark_mode(True)
    ui.colors(**THEME_COLORS)
    ui.add_head_html(f"<style>{load_stylesheet()}</style>")
