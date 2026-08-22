"""Tests for spanselector.models module."""

import pytest

from spanselector.models import (
    AnnotationMode,
    Assignment,
    AssignmentCollection,
    SchemaDefinition,
    Selection,
)


def test_selection_create():
    """Test creating a Selection object."""
    sel = Selection(start=0, end=10, text="hello")
    assert sel.start == 0
    assert sel.end == 10
    assert sel.text == "hello"


def test_selection_validation():
    """Test Selection validation (end >= start)."""
    with pytest.raises(ValueError):
        Selection(start=10, end=5)


def test_assignment_create():
    """Test creating an Assignment object."""
    assign = Assignment(start=0, end=5, text="hello", field="EventType")
    assert assign.start == 0
    assert assign.end == 5
    assert assign.text == "hello"
    assert assign.field == "EventType"


def test_schema_definition_with_colors():
    """Test SchemaDefinition with explicit colors."""
    schema = SchemaDefinition(
        fields=["Field1", "Field2"], colors={"Field1": "#FF0000", "Field2": "#00FF00"}
    )
    assert len(schema.colors) == 2
    assert schema.colors["Field1"] == "#FF0000"


def test_schema_definition_auto_colors():
    """Test SchemaDefinition auto-assigns colors when missing."""
    schema = SchemaDefinition(fields=["Time", "Action", "User"])
    # Post-validator should auto-assign colors
    assert len(schema.colors) == 3
    assert all(len(color) == 7 and color.startswith("#") for color in schema.colors.values())


def test_schema_definition_rejects_duplicate_fields():
    with pytest.raises(ValueError, match="unique"):
        SchemaDefinition(fields=["Owner", "Owner"])


def test_schema_definition_validates_required_fields():
    schema = SchemaDefinition(
        annotation_mode=AnnotationMode.STRICT,
        fields=["Owner", "DueDate"],
        required_fields=["Owner"],
    )

    assert schema.required_fields == ["Owner"]

    with pytest.raises(ValueError, match="not present"):
        SchemaDefinition(
            annotation_mode=AnnotationMode.STRICT,
            fields=["Owner"],
            required_fields=["DueDate"],
        )


def test_schema_definition_defaults_to_best_effort_without_requirements():
    schema = SchemaDefinition(fields=["Owner"])

    assert schema.annotation_mode is AnnotationMode.BEST_EFFORT


def test_schema_definition_keeps_annotation_modes_unambiguous():
    with pytest.raises(ValueError, match="strict annotation mode"):
        SchemaDefinition(annotation_mode=AnnotationMode.STRICT, fields=["Owner"])

    with pytest.raises(ValueError, match="best_effort annotation mode"):
        SchemaDefinition(fields=["Owner"], required_fields=["Owner"])


def test_assignment_collection_rejects_overlaps_on_replace():
    collection = AssignmentCollection()

    with pytest.raises(ValueError, match="overlaps"):
        collection.replace_all(
            [
                Assignment(start=0, end=5, text="hello", field="Greeting"),
                Assignment(start=4, end=9, text="o wor", field="Subject"),
            ]
        )


def test_assignment_collection_removes_exact_assignment():
    collection = AssignmentCollection()
    assignment = Assignment(start=0, end=5, text="hello", field="Greeting")
    collection.add(assignment)

    assert collection.remove_exact(assignment)
    assert collection.get_all() == []
    assert not collection.remove_exact(assignment)
