from __future__ import annotations

import ast
import keyword
from dataclasses import dataclass
from renderer_agent.planning.style_bindings import binding_import_allowed


@dataclass(frozen=True)
class ValidationIssue:
    category: str
    message: str
    line: int | None = None


BLOCKED_CALLS = {"eval", "exec", "compile", "__import__"}
BLOCKED_MODULES = {"subprocess"}
NETWORK_MODULES = {"aiohttp", "httpx", "requests", "socket", "urllib"}
DESTRUCTIVE_ATTRIBUTES = {"rmdir", "rmtree", "unlink"}


def validate_scene_code(code: str, class_name: str) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if not class_name.isidentifier() or keyword.iskeyword(class_name):
        return [ValidationIssue("INVALID_SCENE_CLASS", f"{class_name!r} is not a valid Python class name.")]

    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return [ValidationIssue("SYNTAX_ERROR", exc.msg, exc.lineno)]

    classes = {node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)}
    if class_name not in classes:
        issues.append(
            ValidationIssue("SCENE_CLASS_NOT_FOUND", f"Scene class {class_name!r} was not found in the source.")
        )

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in BLOCKED_CALLS:
                issues.append(
                    ValidationIssue("UNSAFE_CODE", f"Call to {node.func.id}() is not allowed.", node.lineno)
                )
            if isinstance(node.func, ast.Attribute) and node.func.attr in DESTRUCTIVE_ATTRIBUTES:
                issues.append(
                    ValidationIssue(
                        "UNSAFE_CODE",
                        f"Filesystem operation {node.func.attr}() is not allowed in scene code.",
                        node.lineno,
                    )
                )

        if isinstance(node, (ast.Import, ast.ImportFrom)):
            binding_modules = [alias.name for alias in node.names] if isinstance(node, ast.Import) or node.module is None else [node.module]
            if any(name.split(".", 1)[0] == "evs_style" for name in binding_modules) and not binding_import_allowed(node):
                issues.append(ValidationIssue("UNSAFE_CODE", "Only named EVS style constants may be imported from evs_style.", node.lineno))
            names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for name in names:
                root = name.split(".", 1)[0]
                if root in BLOCKED_MODULES:
                    issues.append(
                        ValidationIssue("UNSAFE_CODE", f"Importing {root!r} is not allowed.", node.lineno)
                    )
                elif root in NETWORK_MODULES:
                    issues.append(
                        ValidationIssue("REMOTE_ASSET", f"Network module {root!r} is not allowed.", node.lineno)
                    )

    return _unique_issues(issues)


def _unique_issues(issues: list[ValidationIssue]) -> list[ValidationIssue]:
    seen: set[tuple[str, str, int | None]] = set()
    result: list[ValidationIssue] = []
    for issue in issues:
        key = (issue.category, issue.message, issue.line)
        if key not in seen:
            seen.add(key)
            result.append(issue)
    return result
