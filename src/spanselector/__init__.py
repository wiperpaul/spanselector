"""spanselector: Field span selection and annotation tool using NiceGUI."""

from __future__ import annotations

__version__ = "0.1.0"

# Export key modules for package users
from .configuration import settings
from .data_importer import load_events, load_sample_text
from .models import Assignment, EventRecord, SchemaDefinition, Selection
from .schema_loader import load_schemas_from_dir
from .selection import capture_selection
from .utils import assign_colors

__all__ = [
    "settings",
    "Assignment",
    "SchemaDefinition",
    "Selection",
    "load_schemas_from_dir",
    "EventRecord",
    "load_events",
    "load_sample_text",
    "capture_selection",
    "assign_colors",
]
