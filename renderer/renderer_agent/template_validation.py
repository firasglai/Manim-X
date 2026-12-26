from __future__ import annotations

import ast
from dataclasses import asdict
from typing import Any

from renderer_agent.rendering.validation import ValidationIssue, validate_scene_code
from renderer_agent.scene_analysis import detect_scene_classes
from renderer_agent.static_gate import TEMPLATE_IMPORT_ALLOWLIST
from renderer_agent.planning.style_bindings import binding_import_allowed

# The same FR-086 allowlist the static gate applies, kept in step with it rather
# than duplicated by hand: this module is the AST safety check every composed
# proposal passes through, so a composed `import manimgx` must not be rejected
# here after the gate accepted it.
_ALLOWED_TEMPLATE_MODULES = set(TEMPLATE_IMPORT_ALLOWLIST)


def validate_template_scene(code: Any, class_name: Any) -> dict[str, Any]:
    if not isinstance(code, str) or not isinstance(class_name, str):
        raise ValueError("Scene validation requires code and className strings.")
    allowed_modules = _ALLOWED_TEMPLATE_MODULES
    detection = detect_scene_classes(code)
    issues = validate_scene_code(code, class_name)
    if detection["syntaxError"] is None:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Import, ast.ImportFrom)):
                continue
            if binding_import_allowed(node):
                continue
            modules = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for module in modules:
                root = module.split(".", 1)[0]
                if root not in allowed_modules:
                    issues.append(
                        ValidationIssue(
                            "FORBIDDEN_TEMPLATE_IMPORT",
                            f"Scene code cannot import {root!r}.",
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
