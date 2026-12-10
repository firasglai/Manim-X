"""The AST safety check on scene code that the application did not write.

`validate_template_scene` is named for the template systems that ladder step C1
removed, but it is the only AST check standing between an AI-generated proposal
and the project: `planning/composer.py` raises `CODE_SAFETY_INVALID` from it for
every composed proposal, and the Rust host runs it again on every accepted one.
These cases moved here from the deleted `test_template_library.py`, whose
subject was the bundled pack rather than this check.
"""

from __future__ import annotations

import pytest

from renderer_agent.template_validation import validate_template_scene


@pytest.mark.parametrize("module", ["subprocess", "socket", "requests", "urllib", "httpx", "aiohttp"])
def test_the_check_rejects_external_or_process_imports(module: str) -> None:
    result = validate_template_scene(
        f"from manim import Scene\nimport {module}\nclass Demo(Scene):\n    pass\n",
        "Demo",
    )
    assert not result["valid"]
    assert any(issue["category"] == "FORBIDDEN_TEMPLATE_IMPORT" for issue in result["issues"])


def test_the_check_rejects_an_invalid_or_missing_scene_class() -> None:
    result = validate_template_scene("from manim import Scene\nclass Demo(Scene)\n    pass\n", "Demo")
    assert not result["valid"]
    assert result["syntaxError"] is not None

    result = validate_template_scene("from manim import Scene\nclass Helper:\n    pass\n", "Demo")
    assert not result["valid"]
    assert any(issue["category"] == "SCENE_CLASS_NOT_DETECTED" for issue in result["issues"])


def test_the_allowed_scene_passes() -> None:
    result = validate_template_scene(
        "from manim import *\nimport math\n\n\nclass Demo(Scene):\n    def construct(self):\n        self.wait(math.pi)\n",
        "Demo",
    )
    assert result["valid"], result["issues"]
