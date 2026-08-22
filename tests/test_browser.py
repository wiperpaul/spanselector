from spanselector.browser import SHORTCUT_BAR_ITEMS, SHORTCUT_GROUPS


def test_shortcut_views_are_derived_from_the_same_definitions() -> None:
    assert ("Ctrl/⌘ Enter", "Save + next") in SHORTCUT_BAR_ITEMS
    assert (
        "Ctrl/⌘ Enter",
        "Save the draft and move to the next event",
    ) in SHORTCUT_GROUPS["Navigation"]
