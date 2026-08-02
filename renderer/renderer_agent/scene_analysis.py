from __future__ import annotations

import ast
from typing import Any

_ALLOWED_BASES = {"Scene", "ThreeDScene", "MovingCameraScene"}


def detect_scene_classes(code: Any) -> dict[str, Any]:
    if not isinstance(code, str):
        raise ValueError("Scene source must be a string.")
    try:
        tree = ast.parse(code)
    except UnicodeError as exc:
        position = getattr(exc, "start", None)
        line = code.count("\n", 0, position) + 1 if isinstance(position, int) else None
        return {
            "classes": [],
            "syntaxError": {
                "message": "Scene source contains invalid Unicode. Paste or save the source as UTF-8 text.",
                "line": line,
                "column": None,
            },
        }
    except SyntaxError as exc:
        return {"classes": [], "syntaxError": {"message": exc.msg, "line": exc.lineno, "column": exc.offset}}
    detected: list[str] = []
    inherited: dict[str, bool] = {}
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        bases = {_base_name(base) for base in node.bases}
        is_scene = bool(bases & _ALLOWED_BASES) or any(inherited.get(base, False) for base in bases)
        inherited[node.name] = is_scene
        if is_scene:
            detected.append(node.name)
    return {"classes": detected, "syntaxError": None}


def _base_name(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""