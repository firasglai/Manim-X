from renderer_agent.scene_analysis import detect_scene_classes


def test_detects_direct_and_derived_scene_classes():
    result = detect_scene_classes("from manim import Scene\nclass A(Scene): pass\nclass B(A): pass\nclass Helper: pass\n")
    assert result == {"classes": ["A", "B"], "syntaxError": None}


def test_reports_syntax_errors_without_executing_code():
    result = detect_scene_classes("class Broken(Scene)\n pass")
    assert result["classes"] == []
    assert result["syntaxError"]["line"] == 1

def test_reports_lone_surrogate_as_invalid_unicode():
    result = detect_scene_classes("class Broken(Scene):\n    label = '\udc90'\n")
    assert result["classes"] == []
    assert result["syntaxError"] == {
        "message": "Scene source contains invalid Unicode. Paste or save the source as UTF-8 text.",
        "line": 2,
        "column": None,
    }
