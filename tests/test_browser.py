from spanselector.browser import SHORTCUT_BAR_ITEMS, SHORTCUT_GROUPS


def test_shortcut_views_are_derived_from_the_same_definitions() -> None:
    assert ("Ctrl/⌘ Enter", "Done") in SHORTCUT_BAR_ITEMS
    assert (
        "Ctrl/⌘ Enter",
        "Finish the event and move to the next draft",
    ) in SHORTCUT_GROUPS["Navigation"]
