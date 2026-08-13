from __future__ import annotations

import ast
from dataclasses import asdict
from typing import Any

from renderer_agent.rendering.validation import ValidationIssue, validate_scene_code
from renderer_agent.scene_analysis import detect_scene_classes

_ALLOWED_TEMPLATE_MODULES = {"manim", "math", "random", "itertools", "functools", "statistics"}


def validate_template_scene(
    code: Any,
    class_name: Any,
    *,
    additional_allowed_modules: set[str] | None = None,
) -> dict[str, Any]:
    if not isinstance(code, str) or not isinstance(class_name, str):
        raise ValueError("Template validation requires code and className strings.")
    allowed_modules = _ALLOWED_TEMPLATE_MODULES | (additional_allowed_modules or set())
    detection = detect_scene_classes(code)
    issues = validate_scene_code(code, class_name)
    if detection["syntaxError"] is None:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Import, ast.ImportFrom)):
                continue
            modules = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for module in modules:
                root = module.split(".", 1)[0]
                if root not in allowed_modules:
                    issues.append(
                        ValidationIssue(
                            "FORBIDDEN_TEMPLATE_IMPORT",
                            f"Template scenes cannot import {root!r}.",
                            node.lineno,
                        )
                    )
    if class_name not in detection["classes"] and detection["syntaxError"] is None:
        issues.append(
            ValidationIssue(
                "SCENE_CLASS_NOT_DETECTED",
                f"{class_name!r} is not a detected Manim scene class.",
            )
        )
    serialized = [asdict(issue) for issue in _unique(issues)]
    return {
        "valid": not serialized,
        "classes": detection["classes"],
        "syntaxError": detection["syntaxError"],
        "issues": serialized,
    }


def _unique(issues: list[ValidationIssue]) -> list[ValidationIssue]:
    seen: set[tuple[str, str, int | None]] = set()
    result: list[ValidationIssue] = []
    for issue in issues:
        key = (issue.category, issue.message, issue.line)
        if key not in seen:
            seen.add(key)
            result.append(issue)
    return result
