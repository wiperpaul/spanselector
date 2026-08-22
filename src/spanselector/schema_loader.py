from __future__ import annotations

import logging
from pathlib import Path

import yaml

from .models import SchemaDefinition

# Built-in default schemas (fallback if no YAML provided)
_DEFAULT_SCHEMAS: dict[str, dict] = {
    "Customer Support Ticket": {
        "annotation_mode": "strict",
        "fields": [
            "TicketId",
            "CreatedAt",
            "CustomerName",
            "ContactChannel",
            "Product",
            "IssueSummary",
            "Priority",
            "Status",
            "Resolution",
        ],
        "required_fields": ["TicketId", "IssueSummary"],
        # leave colors empty to allow auto-assignment
        "colors": {},
    },
    "Project Meeting Notes": {
        "annotation_mode": "best_effort",
        "fields": [
            "MeetingDate",
            "Attendees",
            "AgendaItem",
            "Decision",
            "ActionItem",
            "Owner",
            "DueDate",
            "Risks",
            "NextSteps",
        ],
        "colors": {},
    },
}


def load_schemas_from_dir(folder: Path) -> dict[str, SchemaDefinition]:
    """Load YAML schema files from `folder`, validate with Pydantic.
    SchemaDefinition auto-assigns colors when missing.
    Returns a mapping of schema name -> `SchemaDefinition`.
    """
    schemas: dict[str, SchemaDefinition] = {}

    # start with defaults; SchemaDefinition post-validator fills colors
    for name, data in _DEFAULT_SCHEMAS.items():
        try:
            schemas[name] = SchemaDefinition.model_validate(data)
        except Exception as e:
            logging.error("Failed to validate default schema %s: %s", name, e)

    # load YAML files from the folder
    try:
        if folder.exists() and folder.is_dir():
            for p in sorted(folder.glob("*.yaml")):
                try:
                    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
                    name = raw.get("name") or p.stem
                    schema = SchemaDefinition.model_validate(raw)
                    schemas[name] = schema
                except Exception as e:
                    logging.warning("Failed to load schema %s: %s", p, e)
    except Exception as e:
        logging.error("Error scanning schema folder %s: %s", folder, e)

    return schemas
