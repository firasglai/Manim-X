"""The pre-render static validation gate (RE-12, FR-127).

Three stages run on the AST of the scene under test, before a render is queued
and before the RE-11 render cache is consulted:

1. The RE-07 AST checks: syntax, scene class, class name and banned constructs.
2. A type-checker stage (mypy) for unknown names and missing arguments.
3. A keyword stage against the generated surface in `keyword_surface`, plus the
   Manim-specific rules no type checker can express.

Nothing in the scene under test is imported or executed. The source is parsed,
walked, and — for the type-checker stage — written to a scratch file that mypy
reads statically. Scene code still executes only in the isolated Manim
subprocess, as `CLAUDE.md` requires.

Severity is a property of the rule, fixed by measurement and not configurable:
`blocking` is reserved for defects measured to fail a real render, `warning` for
defects measured to render exit-0 with wrong output.
"""

from __future__ import annotations

import ast
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import warnings
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version as _distribution_version
from pathlib import Path
from typing import Any, Iterable
from uuid import uuid4

from renderer_agent import keyword_surface
from renderer_agent.keyword_surface import KeywordSurface, SurfaceUnavailable
from renderer_agent.rendering.validation import validate_scene_code
from renderer_agent.scene_analysis import detect_scene_classes

SCHEMA_NAME = "scene-code-findings.schema.json"

# RE-12: severity is fixed per rule by measurement against real render
# outcomes. Blocking rules were observed to fail a render; warning rules were
# observed to render exit-0 and produce wrong output.
BLOCKING_RULES = frozenset(
    {
        "CODE_SYNTAX_INVALID",
        "CODE_UNKNOWN_NAME",
        "CODE_MISSING_ARGUMENT",
        "CODE_UNKNOWN_KEYWORD",
        "CODE_IMPORT_POLICY",
        "CODE_TEX_ESCAPE_CORRUPT",
        "CODE_PLAY_ARGUMENT_NOT_ANIMATION",
        "SCENE_CLASS_MISSING",
    }
)
WARNING_RULES = frozenset(
    {
        "SCENE_CONSTRUCT_MISSING",
        "SCENE_TIME_NEVER_ADVANCES",
        "SCENE_MOBJECT_NEVER_ADDED",
        "CODE_KEYWORD_IGNORED",
    }
)

# FR-086's flat, absolute allowlist. Passed in by the caller rather than
# assumed, because it is in scope where that policy already applies.
TEMPLATE_IMPORT_ALLOWLIST = frozenset({"manim", "math", "random", "itertools", "functools", "statistics"})

# The RE-07 banned-construct categories, mapped onto the gate's rule set. The
# gate is not a security boundary; these are reported with the identity the
# closed enum provides.
_RE07_RULE_FOR_CATEGORY = {
    "SYNTAX_ERROR": "CODE_SYNTAX_INVALID",
    "INVALID_SCENE_CLASS": "SCENE_CLASS_MISSING",
    "SCENE_CLASS_NOT_FOUND": "SCENE_CLASS_MISSING",
    "UNSAFE_CODE": "CODE_IMPORT_POLICY",
    "REMOTE_ASSET": "CODE_IMPORT_POLICY",
}

# Tex-family classes whose first string arguments are LaTeX, so a Python escape
# silently consumed inside them corrupts the LaTeX with no warning from any
# tool. Measured failure: `ValueError: latex error converting to dvi`.
TEX_CLASSES = frozenset({"MathTex", "Tex", "SingleStringMathTex", "BraceLabel", "BraceText", "Title"})

# Python escapes that resolve to something other than a backslash. `\\`, `\'`
# and `\"` are excluded: those are the deliberate spellings. An *invalid*
# escape such as `\s` leaves the backslash in place and the LaTeX intact, so it
# is not a defect here.
_CONSUMED_ESCAPES = frozenset("abfnrtv\n01234567xNuU")

# Animations that introduce a mobject into the scene, so a mobject passed to one
# of them has been added even without an explicit `self.add`.
INTRODUCING_ANIMATIONS = frozenset(
    {
        "AddTextLetterByLetter",
        "AddTextWordByWord",
        "Create",
        "DrawBorderThenFill",
        "FadeIn",
        "FadeTransform",
        "FadeTransformPieces",
        "GrowArrow",
        "GrowFromCenter",
        "GrowFromEdge",
        "GrowFromPoint",
        "ReplacementTransform",
        "ShowIncreasingSubsets",
        "ShowSubmobjectsOneByOne",
        "SpinInFromNothing",
        "SpiralIn",
        "Transform",
        "TransformFromCopy",
        "TransformMatchingShapes",
        "TransformMatchingTex",
        "TypeWithCursor",
        "Write",
    }
)

# RE-09 already names the error classes the renderer reports, and the Rust host
# decides from that category whether a failure can seed a repair. A blocking
# finding is, by measurement, the failure the render would have produced, so the
# gate reports that same category — in milliseconds instead of a full render —
# rather than inventing a category no existing consumer understands.
RE09_CATEGORY_FOR_RULE = {
    "CODE_SYNTAX_INVALID": "SYNTAX_ERROR",
    "SCENE_CLASS_MISSING": "SCENE_CLASS_NOT_FOUND",
    # UNSAFE_CODE rather than MISSING_DEPENDENCY: it is what RE-07's existing
    # checker already reports for a disallowed import, it is repairable in the
    # host, and the repair is to stop importing the module, which a composer
    # can actually do.
    "CODE_IMPORT_POLICY": "UNSAFE_CODE",
    "CODE_TEX_ESCAPE_CORRUPT": "LATEX_ERROR",
    "CODE_UNKNOWN_NAME": "PYTHON_RUNTIME_ERROR",
    "CODE_MISSING_ARGUMENT": "PYTHON_RUNTIME_ERROR",
    "CODE_UNKNOWN_KEYWORD": "PYTHON_RUNTIME_ERROR",
    "CODE_PLAY_ARGUMENT_NOT_ANIMATION": "MANIM_RUNTIME_ERROR",
}

_SUGGESTION_CUTOFF = 0.72
_TYPE_CHECKER_TIMEOUT_SECONDS = 45.0

# mypy error codes the gate adopts, and nothing more. Other codes are dropped:
# the type checker carries only the checks it was measured to be good at.
_MYPY_LINE = re.compile(r"^(?P<path>.+?):(?P<line>\d+):(?:(?P<column>\d+):)?\s*error:\s*(?P<message>.*?)\s*\[(?P<code>[a-z-]+)\]\s*$")
_ADOPTED_MYPY_CODES = {
    "name-defined": "CODE_UNKNOWN_NAME",
    "used-before-def": "CODE_UNKNOWN_NAME",
    "call-arg": "CODE_MISSING_ARGUMENT",
    "import-not-found": "CODE_IMPORT_POLICY",
    "import-untyped": "CODE_IMPORT_POLICY",
}


@dataclass
class Finding:
    rule_id: str
    message: str
    line: int | None = None
    column: int | None = None
    symbol: str | None = None
    class_name: str | None = None
    keyword: str | None = None
    suggestion: str | None = None
    source: str | None = None
    repeated_at: list[dict[str, Any]] = field(default_factory=list)

    @property
    def severity(self) -> str:
        return "blocking" if self.rule_id in BLOCKING_RULES else "warning"

    def to_json(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "ruleId": self.rule_id,
            "severity": self.severity,
            "message": self.message,
        }
        if self.line is not None and self.line >= 1:
            payload["line"] = int(self.line)
        if self.column is not None and self.column >= 0:
            payload["column"] = int(self.column)
        for key, value in (
            ("symbol", self.symbol),
            ("className", self.class_name),
            ("keyword", self.keyword),
            ("suggestion", self.suggestion),
            ("source", self.source),
        ):
            if value:
                payload[key] = value
        if self.repeated_at:
            payload["repeatedAt"] = self.repeated_at
        return payload


@dataclass
class Coverage:
    constructor_calls_total: int = 0
    constructor_calls_checked: int = 0
    keywords_total: int = 0
    keywords_checked: int = 0
    unknown_classes: set[str] = field(default_factory=set)

    def to_json(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "constructorCallsTotal": self.constructor_calls_total,
            "constructorCallsChecked": self.constructor_calls_checked,
            "keywordsTotal": self.keywords_total,
            "keywordsChecked": self.keywords_checked,
        }
        if self.unknown_classes:
            payload["unknownClasses"] = sorted(self.unknown_classes)
        return payload


def _utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _fold(findings: Iterable[Finding]) -> list[Finding]:
    """Fold identical defects at several sites into one finding (RE-12).

    A repair prompt that lists the same typo eight times invites a model to fix
    only the first, so the remaining sites travel on `repeatedAt`.
    """
    folded: dict[tuple[str, str, str | None, str | None], Finding] = {}
    order: list[tuple[str, str, str | None, str | None]] = []
    for finding in findings:
        key = (finding.rule_id, finding.message, finding.class_name, finding.keyword)
        existing = folded.get(key)
        if existing is None:
            folded[key] = finding
            order.append(key)
            continue
        site: dict[str, Any] = {}
        if finding.line is not None and finding.line >= 1:
            site["line"] = int(finding.line)
        if finding.column is not None and finding.column >= 0:
            site["column"] = int(finding.column)
        if finding.symbol:
            site["symbol"] = finding.symbol
        if site.get("line") is None:
            continue
        existing.repeated_at.append(site)
    return [folded[key] for key in order]


# --------------------------------------------------------------------------- #
# Shadowing
# --------------------------------------------------------------------------- #


class _BindingCollector(ast.NodeVisitor):
    """Names the module binds itself, which must not be read as Manim classes.

    A module that assigns its own `Circle` is using its own object, and checking
    it against the Manim class would be a false positive.
    """

    def __init__(self) -> None:
        self.bound: set[str] = set()

    def _bind_target(self, target: ast.expr) -> None:
        if isinstance(target, ast.Name):
            self.bound.add(target.id)
        elif isinstance(target, (ast.Tuple, ast.List)):
            for element in target.elts:
                self._bind_target(element)
        elif isinstance(target, ast.Starred):
            self._bind_target(target.value)

    def visit_Assign(self, node: ast.Assign) -> None:
        for target in node.targets:
            self._bind_target(target)
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        self._bind_target(node.target)
        self.generic_visit(node)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        self._bind_target(node.target)
        self.generic_visit(node)

    def visit_NamedExpr(self, node: ast.NamedExpr) -> None:
        self._bind_target(node.target)
        self.generic_visit(node)

    def visit_For(self, node: ast.For) -> None:
        self._bind_target(node.target)
        self.generic_visit(node)

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        self._bind_target(node.target)
        self.generic_visit(node)

    def visit_comprehension(self, node: ast.comprehension) -> None:  # pragma: no cover - via generic_visit
        self._bind_target(node.target)
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self.bound.add(node.name)
        self._bind_arguments(node.args)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self.bound.add(node.name)
        self._bind_arguments(node.args)
        self.generic_visit(node)

    def visit_Lambda(self, node: ast.Lambda) -> None:
        self._bind_arguments(node.args)
        self.generic_visit(node)

    def _bind_arguments(self, arguments: ast.arguments) -> None:
        for argument in (
            *arguments.posonlyargs,
            *arguments.args,
            *arguments.kwonlyargs,
            *( [arguments.vararg] if arguments.vararg else [] ),
            *( [arguments.kwarg] if arguments.kwarg else [] ),
        ):
            self.bound.add(argument.arg)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.bound.add(node.name)
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self.bound.add(alias.asname or alias.name.split(".", 1)[0])
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        for alias in node.names:
            if alias.name == "*":
                # A star import binds the module's own names, not the scene's,
                # so it does not shadow anything.
                continue
            self.bound.add(alias.asname or alias.name)
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.name:
            self.bound.add(node.name)
        self.generic_visit(node)

    def visit_withitem(self, node: ast.withitem) -> None:  # pragma: no cover - via generic_visit
        if node.optional_vars is not None:
            self._bind_target(node.optional_vars)
        self.generic_visit(node)

    def visit_Global(self, node: ast.Global) -> None:
        self.bound.update(node.names)

    def visit_Nonlocal(self, node: ast.Nonlocal) -> None:
        self.bound.update(node.names)


def locally_bound_names(tree: ast.Module) -> set[str]:
    collector = _BindingCollector()
    collector.visit(tree)
    # A name imported explicitly from manim is the Manim class, not a shadow.
    from_manim: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").split(".", 1)[0] == "manim":
            for alias in node.names:
                if alias.name != "*" and alias.asname is None:
                    from_manim.add(alias.name)
    return collector.bound - from_manim


# --------------------------------------------------------------------------- #
# Stage 1: the RE-07 AST checks
# --------------------------------------------------------------------------- #


def _ast_stage(code: str, class_name: str | None, import_allowlist: frozenset[str] | None) -> tuple[list[Finding], ast.Module | None, str | None]:
    # An invalid escape such as `\s` makes the compiler emit a SyntaxWarning.
    # The gate reports escape defects itself, with a rule identity and a line,
    # so the warning would only pollute the agent's stderr.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        return _ast_stage_inner(code, class_name, import_allowlist)


def _ast_stage_inner(code: str, class_name: str | None, import_allowlist: frozenset[str] | None) -> tuple[list[Finding], ast.Module | None, str | None]:
    detection = detect_scene_classes(code)
    syntax_error = detection.get("syntaxError")
    if syntax_error:
        return (
            [
                Finding(
                    "CODE_SYNTAX_INVALID",
                    str(syntax_error.get("message") or "Scene source is not valid Python."),
                    line=syntax_error.get("line"),
                    column=syntax_error.get("column"),
                    source="ast",
                )
            ],
            None,
            None,
        )
    classes = list(detection.get("classes") or [])
    findings: list[Finding] = []
    resolved = class_name if class_name in classes else (classes[0] if len(classes) == 1 else None)
    if not classes:
        findings.append(
            Finding(
                "SCENE_CLASS_MISSING",
                "The source defines no Scene, MovingCameraScene or ThreeDScene subclass, so there is nothing to render.",
                source="ast",
            )
        )
    elif class_name is not None and class_name not in classes:
        findings.append(
            Finding(
                "SCENE_CLASS_MISSING",
                f"Scene class {class_name!r} is not a detected Manim scene class in this source.",
                symbol=class_name,
                source="ast",
            )
        )
    tree = ast.parse(code)
    if resolved is not None:
        for issue in validate_scene_code(code, resolved):
            rule_id = _RE07_RULE_FOR_CATEGORY.get(issue.category)
            if rule_id is None or rule_id == "SCENE_CLASS_MISSING":
                continue
            findings.append(Finding(rule_id, issue.message, line=issue.line, source="ast"))
    if import_allowlist is not None:
        findings.extend(_import_policy(tree, import_allowlist))
    return findings, tree, resolved


def _import_policy(tree: ast.Module, allowlist: frozenset[str]) -> list[Finding]:
    findings: list[Finding] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules = [node.module or ""]
        else:
            continue
        for module in modules:
            root = module.split(".", 1)[0]
            if root and root not in allowlist:
                findings.append(
                    Finding(
                        "CODE_IMPORT_POLICY",
                        f"Scene code cannot import {root!r}. The allowed modules are {', '.join(sorted(allowlist))}.",
                        line=node.lineno,
                        symbol=root,
                        source="ast",
                    )
                )
    return findings


# --------------------------------------------------------------------------- #
# Stage 2: the type-checker stage
# --------------------------------------------------------------------------- #


@dataclass
class TypeCheckerOutcome:
    findings: list[Finding]
    version: str | None
    skipped_reason: str | None


def type_checker_version() -> str | None:
    """The installed mypy version, without importing mypy.

    Importing it in the persistent agent is expensive on the render-worker
    thread for the same reason importing ManimCE is, and the checker itself runs
    as a subprocess, so the agent has no other use for the module. Distribution
    metadata answers the question and imports nothing; the import stays as a
    fallback for an installation with no metadata.
    """
    try:
        return str(_distribution_version("mypy"))
    except PackageNotFoundError:
        pass
    except Exception:
        pass
    try:
        from mypy.version import __version__
    except Exception:
        return None
    return str(__version__)


def _terminate_process_tree(process: subprocess.Popen[Any]) -> None:
    """Kill a timed-out checker and anything it started.

    `process.kill()` reaches only the immediate child, which in a virtual
    environment is the launcher rather than the interpreter doing the work.
    """
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            capture_output=True,
            text=True,
            check=False,
            shell=False,
        )
    else:
        process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass


def _type_checker_stage(
    code: str, *, enabled: bool = True, timeout_seconds: float | None = None
) -> TypeCheckerOutcome:
    """Run mypy for unknown names and missing arguments.

    Degradation (decided in this increment): when mypy is absent, errors
    internally, or exceeds its timeout, the stage is skipped. The gate still
    runs the AST and keyword stages and still returns a status, so a missing
    checker never refuses a render. `engine.typeCheckerVersion` is then omitted,
    which is how a result records that it was produced without this stage.

    `timeout_seconds` is a parameter rather than module state so a warmup can
    give itself a longer budget without changing the budget of a render that
    happens to run at the same time.
    """
    if not enabled:
        return TypeCheckerOutcome([], None, "disabled by the caller")
    budget = _TYPE_CHECKER_TIMEOUT_SECONDS if timeout_seconds is None else timeout_seconds
    version = type_checker_version()
    if version is None:
        return TypeCheckerOutcome([], None, "mypy is not installed in the agent interpreter")
    with tempfile.TemporaryDirectory(prefix="evs-gate-") as directory:
        root = Path(directory)
        target = root / "scene_under_test.py"
        target.write_text(code, encoding="utf-8")
        command = [
            sys.executable,
            "-m",
            "mypy",
            "--no-error-summary",
            "--no-color-output",
            "--no-pretty",
            "--hide-error-context",
            "--show-column-numbers",
            "--show-error-codes",
            "--follow-imports=normal",
            # Scene `construct` methods are unannotated, and mypy skips the
            # body of an unannotated function by default, which hides every
            # unknown name and missing argument the stage exists to catch.
            "--check-untyped-defs",
            "--cache-dir",
            str(_type_checker_cache_directory()),
            str(target),
        ]
        environment = dict(os.environ)
        environment["MYPY_FORCE_COLOR"] = "0"
        # The checker's output goes to files rather than pipes. `capture_output`
        # drains pipes on reader threads and waits for end-of-file, which a
        # grandchild of this process keeps open: `sys.executable` in a virtual
        # environment is a launcher that re-executes the real interpreter, so the
        # process this one can see and kill is not the process holding the pipe.
        # On the render-worker thread that cost the gate its whole budget on every
        # render, and a run that crossed the budget never returned at all,
        # because CPython collects a timed-out Windows child with a second,
        # unbounded `communicate()`. Files have no reader threads and no
        # end-of-file to wait for.
        stdout_path = root / "mypy-stdout.txt"
        stderr_path = root / "mypy-stderr.txt"
        try:
            with stdout_path.open("w", encoding="utf-8") as stdout, stderr_path.open(
                "w", encoding="utf-8"
            ) as stderr:
                process = subprocess.Popen(
                    command,
                    stdin=subprocess.DEVNULL,
                    stdout=stdout,
                    stderr=stderr,
                    shell=False,
                    cwd=str(root),
                    env=environment,
                )
                try:
                    returncode = process.wait(timeout=budget)
                except subprocess.TimeoutExpired:
                    _terminate_process_tree(process)
                    return TypeCheckerOutcome([], None, "the type checker exceeded its timeout")
        except OSError as exc:
            return TypeCheckerOutcome([], None, f"the type checker could not be started: {exc}")
        # mypy exits 1 when it reports errors and 2 on an internal failure.
        if returncode not in (0, 1):
            return TypeCheckerOutcome([], None, f"the type checker failed internally (exit {returncode})")
        try:
            output = stdout_path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            return TypeCheckerOutcome([], None, f"the type checker output could not be read: {exc}")
        return TypeCheckerOutcome(_parse_mypy(output, target.name), version, None)


def _type_checker_cache_directory() -> Path:
    configured = os.environ.get("EVS_TYPE_CHECK_CACHE_DIR")
    if configured:
        return Path(configured)
    return Path(tempfile.gettempdir()) / "evs-type-check-cache"


def _parse_mypy(output: str, filename: str) -> list[Finding]:
    findings: list[Finding] = []
    for raw_line in output.splitlines():
        match = _MYPY_LINE.match(raw_line.strip())
        if match is None:
            continue
        rule_id = _ADOPTED_MYPY_CODES.get(match.group("code"))
        if rule_id is None:
            continue
        if Path(match.group("path")).name != filename:
            # Only the scene under test is reported; errors inside the
            # installed library are not the author's to fix.
            continue
        message = match.group("message")
        if rule_id == "CODE_MISSING_ARGUMENT" and "unexpected keyword argument" in message:
            rule_id = "CODE_UNKNOWN_KEYWORD"
        column = int(match.group("column")) if match.group("column") else None
        findings.append(
            Finding(
                rule_id,
                message,
                line=int(match.group("line")),
                column=max(0, column - 1) if column is not None else None,
                symbol=_quoted_symbol(message),
                source="type-checker",
            )
        )
    return findings


def _quoted_symbol(message: str) -> str | None:
    match = re.search(r'"([A-Za-z_][A-Za-z0-9_.]*)"', message)
    return match.group(1) if match else None


# --------------------------------------------------------------------------- #
# Stage 3: the keyword stage and the Manim-specific rules
# --------------------------------------------------------------------------- #


def _call_class_name(node: ast.Call, shadowed: set[str]) -> str | None:
    func = node.func
    if isinstance(func, ast.Name):
        return None if func.id in shadowed else func.id
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id == "manim":
        return func.attr
    return None


def _keyword_stage(tree: ast.Module, surface: KeywordSurface, shadowed: set[str]) -> tuple[list[Finding], Coverage]:
    findings: list[Finding] = []
    coverage = Coverage()
    for node, class_name, symbol in _constructor_calls(tree, surface, shadowed):
        keywords = [keyword for keyword in node.keywords if keyword.arg is not None]
        coverage.constructor_calls_total += 1
        coverage.keywords_total += len(keywords)
        accepted = surface.accepts(class_name)
        if accepted is None:
            coverage.unknown_classes.add(class_name)
            continue
        coverage.constructor_calls_checked += 1
        coverage.keywords_checked += len(keywords)
        for keyword in keywords:
            name = keyword.arg or ""
            if name in accepted:
                continue
            suggestion = _nearest(name, accepted)
            detail = f" The nearest accepted spelling is {suggestion!r}." if suggestion else ""
            findings.append(
                Finding(
                    "CODE_UNKNOWN_KEYWORD",
                    f"{class_name} does not accept the keyword argument {name!r}.{detail}",
                    line=keyword.value.lineno if keyword.value is not None else node.lineno,
                    column=node.col_offset,
                    symbol=symbol,
                    class_name=class_name,
                    keyword=name,
                    suggestion=suggestion,
                    source="keyword-surface",
                )
            )
    return findings, coverage


def _constructor_calls(
    tree: ast.Module, surface: KeywordSurface, shadowed: set[str]
) -> list[tuple[ast.Call, str, str | None]]:
    """Every call that names a class the surface knows of, with its variable.

    A class that is neither checkable nor excluded is not a Manim class at all
    and is left alone; the coverage block distinguishes the two.
    """
    known = set(surface.classes) | set(surface.excluded)
    assigned = _assignment_symbols(tree)
    calls: list[tuple[ast.Call, str, str | None]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        class_name = _call_class_name(node, shadowed)
        if class_name is None or class_name not in known:
            continue
        calls.append((node, class_name, assigned.get(id(node))))
    return calls


def _assignment_symbols(tree: ast.Module) -> dict[int, str]:
    """Map each call node to the author's variable name, where there is one."""
    symbols: dict[int, str] = {}
    for node in ast.walk(tree):
        targets: list[ast.expr] = []
        if isinstance(node, ast.Assign):
            targets = list(node.targets)
            value = node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets = [node.target]
            value = node.value
        else:
            continue
        if not isinstance(value, ast.Call):
            continue
        for target in targets:
            if isinstance(target, ast.Name):
                symbols[id(value)] = target.id
                break
    return symbols


def _nearest(name: str, accepted: Iterable[str]) -> str | None:
    matches = difflib.get_close_matches(name, sorted(accepted), n=1, cutoff=_SUGGESTION_CUTOFF)
    return matches[0] if matches else None


def _scene_classes(tree: ast.Module, class_name: str | None) -> list[ast.ClassDef]:
    nodes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
    if class_name is None:
        return nodes
    named = [node for node in nodes if node.name == class_name]
    return named or nodes


def _construct_body(scene: ast.ClassDef) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    for node in scene.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "construct":
            return node
    return None


def _self_calls(node: ast.AST, method: str) -> list[ast.Call]:
    calls: list[ast.Call] = []
    for child in ast.walk(node):
        if (
            isinstance(child, ast.Call)
            and isinstance(child.func, ast.Attribute)
            and child.func.attr == method
            and isinstance(child.func.value, ast.Name)
            and child.func.value.id == "self"
        ):
            calls.append(child)
    return calls


def _mobject_variables(tree: ast.Module, surface: KeywordSurface, shadowed: set[str]) -> dict[str, int]:
    """Variables bound to a Mobject construction, with the binding's line.

    Which names are Mobjects comes from the surface. It used to come from
    importing ManimCE here, which made every render pay for that import inside
    the persistent agent: measured at about 98 seconds on the render-worker
    thread, against under 2 seconds in an ordinary process. The surface is
    generated out of process, where the import is harmless.
    """
    mobjects = surface.mobject_classes
    known = set(surface.classes) | set(surface.excluded)
    variables: dict[str, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            target = node.targets[0].id
            value = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            target = node.target.id
            value = node.value
        else:
            continue
        if not isinstance(value, ast.Call):
            continue
        class_name = _call_class_name(value, shadowed)
        if class_name is None or class_name not in known:
            continue
        # An empty set means a surface generated before this was recorded; the
        # old behaviour of accepting every known class is kept for it.
        if mobjects and class_name not in mobjects:
            continue
        variables[target] = node.lineno
    return variables


def _play_argument_rule(
    tree: ast.Module, scenes: list[ast.ClassDef], mobjects: dict[str, int]
) -> list[Finding]:
    """A bare mobject passed to `self.play` (CODE_PLAY_ARGUMENT_NOT_ANIMATION).

    The published stub types `Scene.play` as accepting `Mobject`, so no type
    checker objects; the runtime raises
    `TypeError: Object Circle cannot be converted to an animation`.
    """
    findings: list[Finding] = []
    for scene in scenes:
        for call in _self_calls(scene, "play"):
            for argument in call.args:
                if isinstance(argument, ast.Starred):
                    argument = argument.value
                if not isinstance(argument, ast.Name) or argument.id not in mobjects:
                    continue
                findings.append(
                    Finding(
                        "CODE_PLAY_ARGUMENT_NOT_ANIMATION",
                        f"self.play() was given the mobject {argument.id!r} rather than an animation. "
                        f"Wrap it in an animation such as Create({argument.id}) or use {argument.id}.animate.",
                        line=argument.lineno,
                        column=argument.col_offset,
                        symbol=argument.id,
                        source="ast",
                    )
                )
    return findings


def _tex_escape_rule(tree: ast.Module, shadowed: set[str]) -> list[Finding]:
    """A Tex literal whose backslash escapes Python silently consumes.

    `\\f`, `\\t` and `\\a` are valid Python escapes, so no tool warns; the LaTeX
    is corrupted and the render fails at dvi conversion.
    """
    findings: list[Finding] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        class_name = _call_class_name(node, shadowed)
        if class_name not in TEX_CLASSES:
            continue
        for argument in node.args:
            for literal, raw in _string_literals(argument):
                consumed = _consumed_escape(raw)
                if consumed is None:
                    continue
                findings.append(
                    Finding(
                        "CODE_TEX_ESCAPE_CORRUPT",
                        f"The {class_name} literal contains the Python escape {consumed!r}, which Python consumes "
                        f"before LaTeX sees it. Use a raw string (r\"...\") or double the backslash.",
                        line=getattr(literal, "lineno", node.lineno),
                        column=getattr(literal, "col_offset", node.col_offset),
                        class_name=class_name,
                        source="ast",
                    )
                )
    return findings


def _string_literals(node: ast.expr) -> list[tuple[ast.AST, str]]:
    """String constants under a node, paired with their raw source spelling."""
    results: list[tuple[ast.AST, str]] = []
    for child in ast.walk(node):
        if isinstance(child, ast.Constant) and isinstance(child.value, str):
            raw = getattr(child, "_evs_raw", None)
            if isinstance(raw, str):
                results.append((child, raw))
    return results


def _annotate_raw_strings(tree: ast.Module, code: str) -> None:
    """Attach each string literal's raw source text to its node.

    The gate must see what the author typed, not what Python decoded, because
    the defect is precisely the difference between the two.
    """
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        segment = ast.get_source_segment(code, node)
        setattr(node, "_evs_raw", segment if isinstance(segment, str) else None)


def _consumed_escape(segment: str) -> str | None:
    """The first escape in a literal's source that Python consumes, if any.

    Returns None for a raw string, for `\\\\`, `\\'` and `\\"` — the deliberate
    spellings — and for an invalid escape such as `\\s`, which leaves the
    backslash in place and the LaTeX intact.
    """
    prefix_match = re.match(r"^([A-Za-z]*)('''|\"\"\"|'|\")", segment)
    if prefix_match is None:
        return None
    prefix = prefix_match.group(1).lower()
    if "r" in prefix:
        return None
    quote = prefix_match.group(2)
    body = segment[len(prefix_match.group(0)) :]
    if body.endswith(quote):
        body = body[: -len(quote)]
    index = 0
    while index < len(body) - 1:
        if body[index] != "\\":
            index += 1
            continue
        following = body[index + 1]
        if following in ("\\", "'", '"'):
            index += 2
            continue
        if following in _CONSUMED_ESCAPES:
            return "\\n" if following == "\n" else f"\\{following}"
        index += 2
    return None


def _ignored_keyword_rule(
    tree: ast.Module, scenes: list[ast.ClassDef], surface: KeywordSurface
) -> list[Finding]:
    """A keyword `Scene.play` accepts and silently ignores (CODE_KEYWORD_IGNORED).

    `Scene.play` takes `**kwargs: Any`, so `duration=2.0` is accepted and the
    author's intended `run_time` stays at its default 1.0. The render succeeds
    with the wrong timing, which is why this is a warning.
    """
    findings: list[Finding] = []
    for label, method in (("Scene.play", "play"), ("Scene.wait", "wait")):
        accepted = surface.method_keywords.get(label)
        if not accepted:
            continue
        for scene in scenes:
            for call in _self_calls(scene, method):
                for keyword in call.keywords:
                    name = keyword.arg
                    if name is None or name in accepted:
                        continue
                    suggestion = _nearest(name, accepted)
                    detail = f" Did you mean {suggestion!r}?" if suggestion else ""
                    findings.append(
                        Finding(
                            "CODE_KEYWORD_IGNORED",
                            f"self.{method}() accepts {name!r} into **kwargs and ignores it, so it has no effect."
                            f"{detail}",
                            line=keyword.value.lineno if keyword.value is not None else call.lineno,
                            column=call.col_offset,
                            keyword=name,
                            suggestion=suggestion,
                            source="keyword-surface",
                        )
                    )
    add_updater = surface.method_keywords.get("Mobject.add_updater")
    if add_updater:
        for node in ast.walk(tree):
            if not (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "add_updater"
            ):
                continue
            for keyword in node.keywords:
                name = keyword.arg
                if name is None or name in add_updater:
                    continue
                suggestion = _nearest(name, add_updater)
                detail = f" Did you mean {suggestion!r}?" if suggestion else ""
                findings.append(
                    Finding(
                        "CODE_KEYWORD_IGNORED",
                        f"add_updater() does not declare {name!r}, so it has no effect.{detail}",
                        line=keyword.value.lineno if keyword.value is not None else node.lineno,
                        column=node.col_offset,
                        keyword=name,
                        suggestion=suggestion,
                        source="keyword-surface",
                    )
                )
    return findings


def _time_rule(scenes: list[ast.ClassDef]) -> list[Finding]:
    """A scene whose time never advances (SCENE_TIME_NEVER_ADVANCES).

    Measured: exit 0 and a static video, so a warning.
    """
    findings: list[Finding] = []
    for scene in scenes:
        construct = _construct_body(scene)
        if construct is None:
            findings.append(
                Finding(
                    "SCENE_CONSTRUCT_MISSING",
                    f"{scene.name} defines no construct() method, so the render produces an empty video.",
                    line=scene.lineno,
                    symbol=scene.name,
                    source="ast",
                )
            )
            continue
        if _self_calls(construct, "play") or _self_calls(construct, "wait"):
            continue
        findings.append(
            Finding(
                "SCENE_TIME_NEVER_ADVANCES",
                f"{scene.name}.construct() never calls self.play() or self.wait(), so no time passes and the "
                "render produces a static video.",
                line=construct.lineno,
                symbol=scene.name,
                source="ast",
            )
        )
    return findings


def _never_added_rule(
    scenes: list[ast.ClassDef], mobjects: dict[str, int]
) -> list[Finding]:
    """A mobject animated but never added (SCENE_MOBJECT_NEVER_ADDED).

    Only fires when the variable's *only* appearance is an `.animate` chain: a
    mobject that reaches any other call may have been introduced there, and a
    false positive on working code would cost more than the warning is worth.
    Measured: exit 0 and silently nothing, so a warning.
    """
    findings: list[Finding] = []
    for scene in scenes:
        animated: dict[str, ast.AST] = {}
        animate_bases: set[int] = set()
        for node in ast.walk(scene):
            if isinstance(node, ast.Attribute) and node.attr == "animate" and isinstance(node.value, ast.Name):
                animated.setdefault(node.value.id, node)
                animate_bases.add(id(node.value))
        introduced: set[str] = set()
        for node in ast.walk(scene):
            if not isinstance(node, ast.Call):
                continue
            for argument in (*node.args, *(keyword.value for keyword in node.keywords)):
                if isinstance(argument, ast.Starred):
                    argument = argument.value
                for inner in ast.walk(argument):
                    # Any call argument other than the base of an `.animate`
                    # chain may introduce the mobject: an introducing
                    # animation, a VGroup later added, or self.add itself.
                    if isinstance(inner, ast.Name) and id(inner) not in animate_bases:
                        introduced.add(inner.id)
        for name, node in animated.items():
            if name in introduced or name not in mobjects:
                continue
            findings.append(
                Finding(
                    "SCENE_MOBJECT_NEVER_ADDED",
                    f"{name!r} is animated but never added to the scene, so the animation has no visible effect. "
                    f"Add it with self.add({name}) or introduce it with an animation such as Create({name}).",
                    line=getattr(node, "lineno", mobjects[name]),
                    symbol=name,
                    source="ast",
                )
            )
    return findings


# --------------------------------------------------------------------------- #
# The gate
# --------------------------------------------------------------------------- #


@dataclass
class GateResult:
    document: dict[str, Any]

    @property
    def status(self) -> str:
        return str(self.document["status"])

    @property
    def blocked(self) -> bool:
        return self.status == "blocked"

    @property
    def findings(self) -> list[dict[str, Any]]:
        return list(self.document["findings"])

    def blocking_findings(self) -> list[dict[str, Any]]:
        return [finding for finding in self.findings if finding["severity"] == "blocking"]

    def warnings(self) -> list[dict[str, Any]]:
        return [finding for finding in self.findings if finding["severity"] == "warning"]

    def render_error_category(self) -> str:
        """The RE-09 category the render would have failed with."""
        for finding in self.blocking_findings():
            category = RE09_CATEGORY_FOR_RULE.get(str(finding["ruleId"]))
            if category is not None:
                return category
        return "UNKNOWN_ERROR"


def run_gate(
    code: Any,
    class_name: Any = None,
    *,
    import_allowlist: frozenset[str] | None = None,
    type_check: bool = True,
    task_id: str | None = None,
    project_id: str | None = None,
    scene_id: str | None = None,
    proposal_id: str | None = None,
    surface: KeywordSurface | None = None,
) -> GateResult:
    """Run the gate and return a `scene-code-findings` document (RE-12).

    `import_allowlist` scopes the FR-086 flat allowlist. The composer passes it,
    because composed scene code is bound by that policy; the render path leaves
    it unset so a hand-edited project scene is not newly rejected for an import
    that renders fine, where RE-07's banned-construct set still applies as
    before.
    """
    if not isinstance(code, str):
        raise ValueError("The static validation gate requires a scene source string.")
    if class_name is not None and not isinstance(class_name, str):
        raise ValueError("The static validation gate requires a className string or None.")

    findings: list[Finding] = []
    coverage = Coverage()
    ast_findings, tree, resolved = _ast_stage(code, class_name, import_allowlist)
    findings.extend(ast_findings)

    surface_error: str | None = None
    type_checker = TypeCheckerOutcome([], None, "skipped: the source does not parse")
    if tree is not None:
        _annotate_raw_strings(tree, code)
        shadowed = locally_bound_names(tree)
        type_checker = _type_checker_stage(code, enabled=type_check)
        findings.extend(type_checker.findings)
        try:
            resolved_surface = surface if surface is not None else keyword_surface.load()
        except SurfaceUnavailable as exc:
            resolved_surface = None
            surface_error = str(exc)
        if resolved_surface is not None:
            keyword_findings, coverage = _keyword_stage(tree, resolved_surface, shadowed)
            findings.extend(keyword_findings)
            scenes = _scene_classes(tree, resolved)
            mobjects = _mobject_variables(tree, resolved_surface, shadowed)
            findings.extend(_tex_escape_rule(tree, shadowed))
            findings.extend(_play_argument_rule(tree, scenes, mobjects))
            findings.extend(_ignored_keyword_rule(tree, scenes, resolved_surface))
            findings.extend(_time_rule(scenes))
            findings.extend(_never_added_rule(scenes, mobjects))
    else:
        resolved_surface = None

    folded = _fold(findings)
    if any(finding.severity == "blocking" for finding in folded):
        status = "blocked"
    elif folded:
        status = "passed_with_warnings"
    else:
        status = "passed"

    engine: dict[str, Any] = {
        "manimVersion": (
            resolved_surface.manim_version if resolved_surface is not None else (keyword_surface.installed_manim_version() or "unavailable")
        ),
        "surfaceHash": resolved_surface.surface_hash if resolved_surface is not None else _hash_text(f"surface-unavailable:{surface_error}"),
    }
    if resolved_surface is not None:
        engine["pythonVersion"] = resolved_surface.python_version
        engine["surfaceClassCount"] = len(resolved_surface.classes)
    if type_checker.version is not None:
        engine["typeCheckerVersion"] = type_checker.version

    document: dict[str, Any] = {
        "schemaVersion": 1,
        "checkRunId": f"check_{uuid4().hex}",
        "codeHash": _hash_text(code),
        "className": resolved or (class_name if isinstance(class_name, str) and class_name.isidentifier() else "Unknown"),
        "engine": engine,
        "status": status,
        "coverage": coverage.to_json(),
        "findings": [finding.to_json() for finding in folded],
        "createdAt": _utc_now(),
    }
    for key, value in (
        ("taskId", task_id),
        ("projectId", project_id),
        ("sceneId", scene_id),
        ("proposalId", proposal_id),
    ):
        if isinstance(value, str) and value:
            document[key] = value
    return GateResult(document)


def warm(timeout_seconds: float = 180.0) -> None:
    """Pay the gate's one-off costs away from a user's first render.

    Two costs are paid once and then cached: generating the keyword surface
    (seconds, cached on disk per pin) and building the type checker's cache over
    the installed ManimCE package. Measured on ManimCE 0.22.0 the type-checker
    stage costs about 33 s cold and about 1.4 s afterwards, so warming it in the
    background keeps that cost out of the render path. Every failure here is
    swallowed: a cold gate is slower, never broken.
    """
    probe = "from manim import *\n\n\nclass Warmup(Scene):\n    def construct(self):\n        self.wait(1)\n"
    try:
        keyword_surface.load()
    except Exception:
        pass
    try:
        _type_checker_stage(probe, timeout_seconds=timeout_seconds)
    except Exception:
        pass


def validate_scene_code_statically(params: Any) -> dict[str, Any]:
    """The JSONL entry point: a `scene-code-findings` document (RE-12).

    `enforceImportAllowlist` selects whether FR-086's flat allowlist is in
    scope, because it applies to composed and template scene code rather than
    to every source a project happens to hold.
    """
    if not isinstance(params, dict):
        raise ValueError("validateSceneCodeStatically requires an object of parameters.")
    allowlist = TEMPLATE_IMPORT_ALLOWLIST if params.get("enforceImportAllowlist") else None
    result = run_gate(
        params.get("code"),
        params.get("className"),
        import_allowlist=allowlist,
        type_check=params.get("typeCheck", True) is not False,
        task_id=params.get("taskId") if isinstance(params.get("taskId"), str) else None,
        project_id=params.get("projectId") if isinstance(params.get("projectId"), str) else None,
        scene_id=params.get("sceneId") if isinstance(params.get("sceneId"), str) else None,
    )
    return result.document


def gate_summary(result: GateResult) -> str:
    """A compact rendering of the findings for a repair instruction."""
    lines: list[str] = []
    for finding in result.findings:
        location = f"line {finding['line']}" if "line" in finding else "no line"
        symbol = f" ({finding['symbol']})" if "symbol" in finding else ""
        lines.append(f"[{finding['severity']}] {finding['ruleId']} at {location}{symbol}: {finding['message']}")
    coverage = result.document["coverage"]
    lines.append(
        "coverage: "
        f"{coverage['constructorCallsChecked']}/{coverage['constructorCallsTotal']} constructor calls, "
        f"{coverage['keywordsChecked']}/{coverage['keywordsTotal']} keyword arguments checked"
    )
    unknown = coverage.get("unknownClasses")
    if unknown:
        lines.append("unchecked classes: " + ", ".join(unknown))
    return "\n".join(lines)


def main() -> int:  # pragma: no cover - operator entry point
    paths = [argument for argument in sys.argv[1:] if not argument.startswith("-")]
    if not paths:
        print("usage: python -m renderer_agent.static_gate <scene.py> [...]", file=sys.stderr)
        return 2
    exit_code = 0
    for path in paths:
        source = Path(path).read_text(encoding="utf-8-sig")
        result = run_gate(source, type_check="--no-type-check" not in sys.argv)
        print(f"== {path}: {result.status}")
        print(gate_summary(result))
        if "--json" in sys.argv:
            print(json.dumps(result.document, indent=2, ensure_ascii=False))
        if result.blocked:
            exit_code = 1
    return exit_code


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
