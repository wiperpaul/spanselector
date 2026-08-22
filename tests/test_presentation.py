from spanselector.models import Assignment
from spanselector.presentation import render_annotated_text, render_shortcut_dialog


def test_render_annotated_text_escapes_source_and_labels() -> None:
    assignment = Assignment(start=0, end=5, text="<tag>", field="label<script>")

    rendered = render_annotated_text(
        "<tag> & tail",
        [assignment],
        {"label<script>": "#123456"},
    )

    assert "<tag>" not in rendered
    assert "label<script>" not in rendered
    assert "&lt;tag&gt;" in rendered
    assert "label&lt;script&gt;" in rendered
    assert "--annotation-color:#123456" in rendered
    assert " &amp; tail" in rendered


def test_render_shortcut_dialog_escapes_configuration() -> None:
    rendered = render_shortcut_dialog({"Unsafe <group>": [("<key>", "Use & enjoy")]})

    assert "Unsafe &lt;group&gt;" in rendered
    assert "&lt;key&gt;" in rendered
    assert "Use &amp; enjoy" in rendered
    assert "Unsafe <group>" not in rendered
