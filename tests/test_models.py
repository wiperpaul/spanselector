"""Tests for spanselector.models module."""

import pytest

from spanselector.models import Assignment, AssignmentCollection, SchemaDefinition, Selection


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
