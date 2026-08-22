from spanselector.theme import load_stylesheet


def test_packaged_stylesheet_can_be_loaded() -> None:
    stylesheet = load_stylesheet()

    assert ".app-shell" in stylesheet
    assert "@media (prefers-reduced-motion: reduce)" in stylesheet
