from __future__ import annotations

from renderer_agent.rendering.validation import validate_scene_code


def categories(code: str, class_name: str = "Demo") -> set[str]:
    return {issue.category for issue in validate_scene_code(code, class_name)}


def test_accepts_a_basic_scene():
    code = "from manim import Scene\n\nclass Demo(Scene):\n    def construct(self):\n        pass\n"
    assert validate_scene_code(code, "Demo") == []


def test_reports_syntax_and_missing_scene_classes():
    assert categories("class Demo(:\n") == {"SYNTAX_ERROR"}
    assert categories("class Other:\n    pass\n") == {"SCENE_CLASS_NOT_FOUND"}


def test_blocks_dynamic_execution_processes_network_and_deletion():
    code = """
import socket
import subprocess
from pathlib import Path

class Demo:
    def construct(self):
        eval("1 + 1")
        Path("x").unlink()
"""
    assert categories(code) == {"UNSAFE_CODE", "REMOTE_ASSET"}
