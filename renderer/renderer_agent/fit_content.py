"""Proof that a Manim fit changes timing and nothing else (Decision 0066).

Both sources are parsed, never executed. Timing values are blanked in each syntax tree and the
rest must be identical. A value counts as timing only where it demonstrably reaches the timing
of an animation or a pause, and a name only if nothing but timing ever reads it. Any part of a
timing expression that is not plain arithmetic is kept, so content cannot hide there. Whether
the blanked values also scale evenly is judged in `fit_proportion`.
"""
from __future__ import annotations

import ast
import difflib
from collections import Counter
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

from renderer_agent.fit_values import ABSENT, UNKNOWN, Values

# Every animation class of the pinned engine with its default run time. None: decided at run time.
ANIMATIONS: dict[str, float | None] = {
    **dict.fromkeys((
        "Animation ApplyComplexFunction ApplyFunction ApplyMethod ChangeDecimalToValue ChangingDecimal Circumscribe "
        "ClockwiseTransform CounterclockwiseTransform Create CyclicReplace FadeIn FadeOut FadeToColor FadeTransform "
        "FadeTransformPieces Flash GrowArrow GrowFromCenter GrowFromEdge GrowFromPoint Indicate MaintainPositionRelativeTo "
        "MoveAlongPath MoveToTarget PhaseFlow ReplacementTransform Restore Rotate ScaleInPlace ShowIncreasingSubsets "
        "ShowPartial ShowPassingFlash ShowSubmobjectsOneByOne ShrinkToCenter SpinInFromNothing SpiralIn Swap Transform "
        "TransformAnimations TransformFromCopy Uncreate UpdateFromAlphaFunc UpdateFromFunc Wait").split(), 1.0),
    **dict.fromkeys("ApplyWave DrawBorderThenFill FocusOn LaggedStartMap Wiggle".split(), 2.0),
    **dict.fromkeys(("ApplyMatrix ApplyPointwiseFunction ApplyPointwiseFunctionToCenter Broadcast ComplexHomotopy Homotopy "
                     "SmoothedVectorizedHomotopy").split(), 3.0),
    "Rotating": 5.0, "Add": 0.0,
    **dict.fromkeys(("AddTextLetterByLetter AddTextWordByWord AnimationGroup Blink ChangeSpeed LaggedStart RemoveTextLetterByLetter "
                     "ShowPassingFlashWithThinningStrokeWidth Succession TransformMatchingShapes TransformMatchingTex "
                     "TypeWithCursor UntypeWithCursor Unwrite Write").split()),
}
# These last as long as the animations inside them unless a run time is given.
GROUPS = {"AnimationGroup", "ChangeSpeed", "LaggedStart", "Succession"}
# Scene methods with their timing parameters: position, if any, and default.
PAUSE = {"duration": (0, 1.0)}
SCENE_CALLS: dict[str, dict[str, tuple[int | None, float | None]]] = {
    "wait": PAUSE, "pause": PAUSE, "wait_until": {"max_time": (1, 60.0)}, "add_sound": {"time_offset": (1, 0.0)},
    "add_subcaption": {"duration": (1, 1.0), "offset": (2, 0.0)},
    "play": {"run_time": (None, None), "subcaption_duration": (None, None), "subcaption_offset": (None, 0.0)},
}
# Methods of specialised scenes that hand their run time to `play`. Mobjects share some names.
SELF_CALLS = {"apply_function", "apply_inverse", "apply_inverse_transpose", "apply_matrix", "apply_nonlinear_transformation",
              "apply_transposed_matrix", "move_camera"}
# With these a program can read any name or attribute, so nothing is provably timing.
REFLECTION = {"vars", "getattr", "locals", "globals", "eval", "exec", "attrgetter", "inspect"}
ARITHMETIC = {"min", "max", "abs", "round", "float", "int"}
BLANK = "TIMING"
Function = ast.FunctionDef | ast.AsyncFunctionDef


def self_attribute(node: ast.AST) -> str | None:
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self":
        return f"self.{node.attr}"
    return None


def name_key(node: ast.AST | None) -> str | None:
    return node.id if isinstance(node, ast.Name) else self_attribute(node) if node is not None else None


def _assignment_target(node: ast.AST) -> ast.expr | None:
    if isinstance(node, ast.Assign) and len(node.targets) == 1:
        return node.targets[0]
    if isinstance(node, (ast.AnnAssign, ast.AugAssign)):
        return node.target
    return None


def _parameters(function: Function) -> list[str]:
    return [item.arg for item in (*function.args.posonlyargs, *function.args.args)]


class Names:
    """What the source binds: plain values, dictionaries, animations, helpers and classes."""

    def __init__(self, source: str):
        self.tree = tree = ast.parse(source)
        plain: set[str] = set()
        self.bound: set[str] = set()
        allowed: set[int] = set()
        self.class_level: set[str] = set()
        # What each name imported from the engine stands for. Two meanings make it unknown.
        imported: dict[str, set[str]] = {}
        imports: set[int] = set()
        # Every value a name is bound to. None: a binding that is not one plain expression.
        self.bindings: dict[str, list[ast.expr | None]] = {}
        self.loops: dict[str, list[ast.For]] = {}
        self.parameters: dict[str, list[tuple[str, Function]]] = {}
        functions: dict[str, list[tuple[Function, bool]]] = {}
        classes: dict[str, list[ast.ClassDef]] = {}
        for node in ast.walk(tree):
            target = _assignment_target(node)
            if isinstance(node, ast.For):
                target = node.target
            if target is not None and (key := name_key(target)):
                plain.add(key)
                allowed.add(id(target))
                if isinstance(node, ast.For):
                    self.loops.setdefault(key, []).append(node)
                else:
                    self.bindings.setdefault(key, []).append(None if isinstance(node, ast.AugAssign) else node.value)
            if isinstance(node, ast.ClassDef):
                classes.setdefault(node.name, []).append(node)
                for item in node.body:
                    if isinstance(item, Function):
                        functions.setdefault(item.name, []).append((item, True))
                    elif isinstance(name := _assignment_target(item), ast.Name):
                        self.class_level.add(name.id)
                        plain.add(f"self.{name.id}")
            elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0].startswith("manim"):
                for item in node.names:
                    name = item.asname or item.name
                    # `Create as Write` would depend on the order of the imports.
                    if name == item.name or item.name in ANIMATIONS and name not in ANIMATIONS:
                        imports.add(id(item))
                        imported.setdefault(name, set()).add(item.name)
            elif isinstance(node, ast.Import):
                for item in node.names:
                    if item.name.split(".")[0].startswith("manim") and (item.asname or "." not in item.name):
                        imports.add(id(item))
                        imported.setdefault(item.asname or item.name, set()).add(f"module {item.name}")
        methods = {id(item) for entries in functions.values() for item, _ in entries}
        for node in ast.walk(tree):
            if isinstance(node, Function):
                plain.update(item.arg for item in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs))
                if id(node) not in methods:
                    functions.setdefault(node.name, []).append((node, False))
            if isinstance(node, (*Function.__args__, ast.ClassDef)):
                self.bound.add(node.name)
            elif isinstance(node, ast.alias):
                if id(node) not in imports:
                    self.bound.add((node.asname or node.name).split(".")[0])
            elif isinstance(node, (ast.Name, ast.Attribute)) and not isinstance(node.ctx, ast.Load) and id(node) not in allowed:
                self.bound.add(name_key(node) or "")
            elif isinstance(node, (ast.Global, ast.Nonlocal)):
                self.bound.update(node.names)
            elif isinstance(node, ast.arguments):
                self.bound.update(item.arg for item in (node.vararg, node.kwarg) if item)
        self.bound.update(name for name, meanings in imported.items() if len(meanings) > 1)
        self.rebound = self.bound | plain
        # Methods and classes replaced on any object: `display.wait = ...`, `manim.Create = ...`.
        self.replaced = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute) and not isinstance(node.ctx, ast.Load)}
        meaning = {name: next(iter(meanings)) for name, meanings in imported.items() if name not in self.rebound}
        self.engine_modules = {name for name, meant in meaning.items() if meant.startswith("module ")}
        self.engine_names = {name: meant for name, meant in meaning.items() if meant in ANIMATIONS}
        parameters = {item.arg for node in ast.walk(tree) if isinstance(node, ast.arguments)
                      for item in (*node.posonlyargs, *node.args, *node.kwonlyargs)}
        for name, values in self.bindings.items():
            # `Draw = Create`, once and nowhere else.
            if (len(values) == 1 and values[0] is not None and name not in self.bound | set(self.loops) | parameters | set(imported) | set(ANIMATIONS)
                    and "." not in name and name not in self.class_level and (engine := self._engine_animation(values[0]))):
                self.engine_names[name] = engine
        self.functions = set(functions)
        # A call by name is only understood when that name has exactly one definition.
        self.helpers = {name: entries[0] for name, entries in functions.items() if len(entries) == 1 and name not in classes}
        self.animation_classes: dict[str, bool] = {}
        self._find_animation_classes(classes)
        for name, (function, _) in self.helpers.items():
            for item in (*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs):
                self.parameters.setdefault(item.arg, []).append((name, function))
        for entries in functions.values():
            for function, _ in entries:
                if not any(function is helper for helper, _ in self.helpers.values()):
                    for name in _parameters(function) + [item.arg for item in function.args.kwonlyargs]:
                        self.parameters.setdefault(name, []).append(("", function))
        single = {key: values[0] for key, values in self.bindings.items()
                  if len(values) == 1 and key not in self.bound and key not in self.loops and key not in self.parameters}
        self.dictionaries = {key: value for key, value in single.items() if self.dictionary_items(value) is not None}
        self.animations = {key for key, values in self.bindings.items()
                           if key not in self.bound and key not in self.loops and key not in self.parameters
                           and all(value is not None and self.is_animation(value) for value in values)}
        self.values = plain - self.bound - set(self.dictionaries)
        self.reflective = any((isinstance(node, ast.Name) and node.id in REFLECTION)
                              or (isinstance(node, ast.Attribute) and (node.attr in REFLECTION or node.attr.startswith("__") and node.attr != "__init__"))
                              or (isinstance(node, ast.alias) and node.name in REFLECTION) for node in ast.walk(tree))
        self.calls: dict[str, list[ast.Call]] = {}
        loads: Counter[str] = Counter()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and (name := called(node)) in self.helpers:
                self.calls.setdefault(name, []).append(node)
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                loads[node.id] += 1
            elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load):
                loads[node.attr] += 1
        # A helper that is also passed around has callers that cannot be seen.
        self.only_called = {name for name in self.helpers if loads[name] == len(self.calls.get(name, []))}
        self._find_scenes(methods)

    def _find_scenes(self, methods: set[int]) -> None:
        """Names that only ever hold the scene: a method's own first parameter, a plain second name
        for it, and a helper's parameter that receives nothing else."""
        every = [node for node in ast.walk(self.tree) if isinstance(node, Function)]
        static = {id(node) for node in every if any(isinstance(item, ast.Name) and item.id == "staticmethod" for item in node.decorator_list)}
        owners = {id(node) for node in every if id(node) in methods - static and _parameters(node)}
        lambdas = {item.arg for node in ast.walk(self.tree) if isinstance(node, ast.Lambda)
                   for item in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs)}
        named = {name for name in self.bindings if name.removeprefix("self.") not in self.class_level}
        self.scenes = (named | set(self.parameters)) - self.bound - set(self.loops) - lambdas

        def receives_scene(name: str, helper: str, function: Function) -> bool:
            positional = _parameters(function)
            if id(function) in owners and positional[0] == name:
                return True
            calls = self.calls.get(helper, [])
            if helper not in self.only_called or not calls:
                return False
            for call in calls:
                offset = 1 if id(function) in owners and isinstance(call.func, ast.Attribute) else 0
                position = positional.index(name) - offset if name in positional else -1
                given = [item.value for item in call.keywords if item.arg == name]
                if 0 <= position < len(call.args) and not any(isinstance(item, ast.Starred) for item in call.args):
                    given.append(call.args[position])
                if len(given) != 1 or not self.is_scene(given[0]):
                    return False
            return True

        while True:
            wrong = {name for name in self.scenes if not all(self.is_scene(value) for value in self.bindings.get(name, []))
                     or not all(receives_scene(name, helper, function) for helper, function in self.parameters.get(name, []))}
            if not wrong:
                return
            self.scenes -= wrong

    def is_scene(self, node: ast.expr | None) -> bool:
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "super":
            return "super" not in self.rebound and not node.args
        return name_key(node) in self.scenes

    def _find_animation_classes(self, classes: dict[str, list[ast.ClassDef]]) -> None:
        """Local animations whose constructor, if any, only hands its keywords to the engine's."""
        found = True
        while found:
            found = False
            for name, definitions in classes.items():
                if name in self.animation_classes or len(definitions) != 1 or not definitions[0].bases:
                    continue
                if not all(self._engine_animation(base) or isinstance(base, ast.Name) and base.id in self.animation_classes
                           for base in definitions[0].bases):
                    continue
                constructor = next((item for item in definitions[0].body if isinstance(item, Function) and item.name == "__init__"), None)
                if constructor is None or self._forwards_keywords(constructor):
                    self.animation_classes[name] = found = True

    @staticmethod
    def _forwards_keywords(function: Function) -> bool:
        keywords = function.args.kwarg
        if keywords is None or "run_time" in _parameters(function) + [item.arg for item in function.args.kwonlyargs]:
            return False
        forwarded = {id(item.value) for node in ast.walk(function) if isinstance(node, ast.Call)
                     and isinstance(node.func, ast.Attribute) and node.func.attr == "__init__"
                     and isinstance(node.func.value, ast.Call) and called(node.func.value) == "super"
                     for item in node.keywords if item.arg is None}
        reads = [node for node in ast.walk(function) if isinstance(node, ast.Name) and node.id == keywords.arg]
        return bool(reads) and all(id(node) in forwarded for node in reads)

    def _engine_animation(self, node: ast.expr) -> str | None:
        if isinstance(node, ast.Name):
            return self.engine_names.get(node.id, node.id if node.id in ANIMATIONS and node.id not in self.rebound else None)
        if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in self.engine_modules
                and node.attr in ANIMATIONS and node.attr not in self.replaced):
            return node.attr
        return None

    def is_animation(self, node: ast.expr) -> bool:
        if not isinstance(node, ast.Call):
            return False
        if isinstance(node.func, ast.Attribute) and node.func.attr == "set_run_time" and "set_run_time" not in self.functions:
            return self.is_animation(node.func.value)
        return self._engine_animation(node.func) is not None or isinstance(node.func, ast.Name) and node.func.id in self.animation_classes

    def dictionary_items(self, node: ast.expr | None) -> list[tuple[str | None, ast.expr]] | None:
        """The entries of a literal dictionary; a key is None when it is not a literal string."""
        if isinstance(node, ast.Dict):
            return [(key.value if isinstance(key, ast.Constant) and isinstance(key.value, str) else None, value)
                    for key, value in zip(node.keys, node.values, strict=True)]
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "dict"
                and "dict" not in self.rebound and not node.args):
            return [(item.arg, item.value) for item in node.keywords]
        return None

    def timing_parameters(self, node: ast.Call) -> tuple[str, dict[str, tuple[int | None, float | None]]] | None:
        """What kind of engine call this is and which of its parameters are timing."""
        function = node.func
        if engine := self._engine_animation(function):
            kind = "group" if engine in GROUPS else "animation"
            return kind, {"run_time": (0 if engine == "Wait" else None, ANIMATIONS[engine])}
        if isinstance(function, ast.Name):
            return ("animation", {"run_time": (None, None)}) if function.id in self.animation_classes else None
        if (not isinstance(function, ast.Attribute) or function.attr in self.functions | self.replaced
                or f"self.{function.attr}" in self.rebound):
            return None
        if function.attr == "animate":
            return "animation", {"run_time": (None, 1.0)}
        # Other objects may have a `wait` or `play` of their own, with visible arguments.
        if not self.is_scene(function.value):
            return None
        if function.attr in SCENE_CALLS:
            return "play" if function.attr == "play" else "simple", SCENE_CALLS[function.attr]
        if function.attr in SELF_CALLS:
            return "play", {"run_time": (None, None)}
        return None


def called(node: ast.Call) -> str:
    return node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else ""


@dataclass
class Sink:
    """One engine call that takes time, in source order. Equal scenes have equal lists of these."""
    kind: str
    label: str
    parent: int | None
    values: dict[str, Any]
    defaults: dict[str, float | None]
    name: str | None = None
    # What it plays: positions of nested sinks, or names of animations.
    children: list[int | str] = field(default_factory=list)
    complete: bool = True


@dataclass
class Uses:
    """Where an animation held in a variable is played, and what sets its run time."""
    order: int = 0
    played: list[tuple[int, int | None]] = field(default_factory=list)
    changed: list[tuple[int, Any]] = field(default_factory=list)
    created: list[int] = field(default_factory=list)


class Blank(ast.NodeTransformer):
    """Blank timing, given the names currently believed to be timing-only."""

    def __init__(self, names: Names, timing: set[str], dictionaries: set[str], displayed: bool):
        self.names, self.timing, self.dictionaries = names, timing, dictionaries
        # Once a run time is read back as content, all run times are content.
        self.displayed = displayed
        self.content_reads: set[str] = set()
        self.timing_reads: set[str] = set()
        self.values = Values(names, timing)
        self.sinks: list[Sink] = []
        self.uses: dict[str, Uses] = {}
        self.parent: int | None = None
        self.order = 0
        self.assigned: str | None = None

    def residue(self, node: ast.expr) -> list[ast.expr]:
        """The parts of a timing expression that are more than arithmetic on timing values."""
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return []
        if (key := name_key(node)) and key in self.timing:
            self.timing_reads.add(key)
            return []
        if isinstance(node, ast.Attribute) and node.attr == "run_time" and name_key(node.value) in self.names.animations and not self.displayed:
            return []
        if isinstance(node, ast.BinOp):
            return self.residue(node.left) + self.residue(node.right)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            return self.residue(node.operand)
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ARITHMETIC - self.names.rebound
                and not node.keywords and not any(isinstance(item, ast.Starred) for item in node.args)):
            return [part for item in node.args for part in self.residue(item)]
        return [self.visit(node)]

    def blank(self, node: ast.expr) -> ast.expr | None:
        """None when nothing but timing was there."""
        rest = self.residue(node)
        return ast.Tuple(rest, ast.Load()) if rest else None

    def value(self, node: ast.expr) -> ast.expr:
        return self.blank(node) or ast.Name(BLANK, ast.Load())

    def visit_Name(self, node: ast.Name) -> ast.AST:
        if isinstance(node.ctx, ast.Load):
            self.content_reads.add(node.id)
            self._use(node.id)
        return node

    def visit_Attribute(self, node: ast.Attribute) -> ast.AST:
        if isinstance(node.ctx, ast.Load):
            if key := self_attribute(node):
                self.content_reads.add(key)
                self._use(key)
            elif node.attr in self.names.class_level or f"self.{node.attr}" in self.names.rebound:
                # The class, or the scene under another name.
                self.content_reads.update((node.attr, f"self.{node.attr}"))
            if node.attr in ("run_time", "get_run_time"):
                self.displayed = True
            elif node.attr == "animate" and node.attr not in self.names.functions:
                # `x.animate.shift(...)` plays with the default run time.
                self._sink("animation", node, {"run_time": ABSENT}, {"run_time": 1.0})
        return self.generic_visit(node)

    def _use(self, key: str) -> None:
        if key in self.names.animations:
            self.order += 1
            self.uses.setdefault(key, Uses()).played.append((self.order, self.parent))
            if self.parent is not None:
                self.sinks[self.parent].children.append(key)

    def _sink(self, kind: str, node: ast.AST, values: dict[str, Any], defaults: dict[str, float | None]) -> int:
        index = len(self.sinks)
        self.sinks.append(Sink(kind, " ".join(ast.unparse(node).split()), self.parent, values, defaults))
        if self.parent is not None:
            self.sinks[self.parent].children.append(index)
        return index

    def _explicit(self, node: ast.Call, parameters: dict[str, tuple[int | None, float | None]]) -> dict[str, Any]:
        starred = any(isinstance(item, ast.Starred) for item in node.args)
        found: dict[str, Any] = {}
        for name, (position, _) in parameters.items():
            value: Any = ABSENT
            if position is not None and len(node.args) > position:
                value = UNKNOWN if starred else self.values.evaluate(node.args[position])
            for item in node.keywords:
                if item.arg == name:
                    value = self.values.evaluate(item.value)
                elif item.arg is None and name == "run_time" and value is ABSENT:
                    entries = self.names.dictionary_items(self.names.dictionaries.get(name_key(item.value) or "", item.value))
                    if entries is None or any(key is None for key, _ in entries):
                        value = UNKNOWN
                    else:
                        value = next((self.values.evaluate(entry) for key, entry in entries if key == name), ABSENT)
            found[name] = value
        return found

    def _dictionary(self, node: ast.expr) -> ast.expr:
        """A literal dictionary that only animations receive: its run time is timing."""
        if isinstance(node, ast.Dict):
            node.values = [self.value(value) if isinstance(key, ast.Constant) and key.value == "run_time" else self.visit(value)
                           for key, value in zip(node.keys, node.values, strict=True)]
            node.keys = [key and self.visit(key) for key in node.keys]
        elif isinstance(node, ast.Call):
            for item in node.keywords:
                item.value = self.value(item.value) if item.arg == "run_time" else self.visit(item.value)
        return node

    def visit_Call(self, node: ast.Call) -> ast.AST:
        name = called(node)
        if name == "set_run_time" and isinstance(node.func, ast.Attribute) and len(node.args) == 1 and not node.keywords:
            if (changed := self._set_run_time(node)) is not None:
                return changed
        engine = self.names.timing_parameters(node)
        animate = engine is not None and name == "animate"
        previous, assigned = self.parent, self.assigned
        self.assigned = None
        index = None
        accepts_dictionary = False
        positional: set[int] = set()
        keywords: set[str] = set()
        if engine is not None:
            kind, parameters = engine
            index = self._sink(kind, node, self._explicit(node, parameters), {key: default for key, (_, default) in parameters.items()})
            if assigned is not None and kind != "simple":
                self.sinks[index].name = assigned
                self.uses.setdefault(assigned, Uses()).created.append(index)
            timed = {key: position for key, (position, _) in parameters.items() if key != "run_time" or not self.displayed}
            keywords = set(timed)
            positional = {position for position in timed.values() if position is not None}
            accepts_dictionary = "run_time" in timed
        elif helper := self.names.helpers.get(name):
            function, method = helper
            names = _parameters(function)
            if method and isinstance(node.func, ast.Attribute):
                names = names[1:]
            positional = {position for position, item in enumerate(names) if item in self.timing}
            keywords = self.timing & {*names, *(item.arg for item in function.args.kwonlyargs)}
        if animate:
            node.func.value = self.visit(node.func.value)
        else:
            node.func = self.visit(node.func)
        if index is not None:
            self.parent = index
        if any(isinstance(item, ast.Starred) for item in node.args):
            positional = set()
        # `wait()` and `wait(2)`, or a helper's default pause and a given one, differ in timing only.
        optional = len(node.args)
        while optional - 1 in positional:
            optional -= 1
        arguments = []
        for position, item in enumerate(node.args):
            before = len(self.sinks[index].children) if index is not None else 0
            if position not in positional:
                arguments.append(self.visit(item))
                if index is not None and len(self.sinks[index].children) == before:
                    self.sinks[index].complete = False
            elif position >= optional:
                if (rest := self.blank(item)) is not None:
                    arguments.append(rest)
            else:
                arguments.append(self.value(item))
        node.args = arguments
        kept = []
        for item in node.keywords:
            if item.arg in keywords:
                if (rest := self.blank(item.value)) is not None:
                    kept.append(ast.keyword(item.arg, rest))
            elif item.arg is None and accepts_dictionary and name_key(item.value) in self.dictionaries:
                kept.append(item)
            elif item.arg is None and accepts_dictionary and self.names.dictionary_items(item.value) is not None:
                item.value = self._dictionary(item.value)
                kept.append(item)
            else:
                item.value = self.visit(item.value)
                kept.append(item)
        node.keywords = kept
        self.parent = previous
        if animate and not node.args and not node.keywords:
            return node.func
        return node

    def _set_run_time(self, node: ast.Call) -> ast.AST | None:
        if self.displayed or "set_run_time" in self.names.functions:
            return None
        receiver, value = node.func.value, self.values.evaluate(node.args[0])
        if (key := name_key(receiver)) in self.names.animations:
            self._changed(key, value)
        elif self.names.is_animation(receiver):
            index = len(self.sinks)
            node.func.value = self.visit(receiver)
            self.sinks[index].values["run_time"] = value
        else:
            return None
        node.args = [self.value(node.args[0])]
        return node

    def _changed(self, key: str, value: Any) -> None:
        self.order += 1
        self.uses.setdefault(key, Uses()).changed.append((self.order, value))

    def _assign(self, node: Any) -> ast.AST | None:
        target = _assignment_target(node)
        key = name_key(target)
        if key in self.dictionaries:
            node.value = self._dictionary(node.value)
            return node
        run_time_of = (name_key(target.value) if isinstance(target, ast.Attribute) and target.attr == "run_time" and not self.displayed else None)
        if run_time_of in self.names.animations:
            self._changed(run_time_of, UNKNOWN if isinstance(node, ast.AugAssign) or node.value is None else self.values.evaluate(node.value))
        elif key not in self.timing:
            self.assigned = key if key in self.names.animations else None
            result = self.generic_visit(node)
            self.assigned = None
            return result
        rest = self.blank(node.value) if node.value is not None else None
        return ast.Expr(rest) if rest is not None else None

    visit_Assign = visit_AnnAssign = visit_AugAssign = _assign

    def visit_For(self, node: ast.For) -> ast.AST:
        key = name_key(node.target)
        if key in self.timing:
            if isinstance(node.iter, (ast.List, ast.Tuple)) and not any(isinstance(item, ast.Starred) for item in node.iter.elts):
                node.iter.elts = [self.value(item) for item in node.iter.elts]
                node.body = [item for part in node.body if (item := self.visit(part)) is not None]
                node.orelse = [item for part in node.orelse if (item := self.visit(part)) is not None]
                return node
            # The number of steps of any other loop is content.
            self.content_reads.add(key)
        return self.generic_visit(node)

    def visit_arguments(self, node: ast.arguments) -> ast.AST:
        positional = [*node.posonlyargs, *node.args]
        owners = positional[len(positional) - len(node.defaults):]
        node.defaults = [self.value(value) if owner.arg in self.timing else self.visit(value)
                         for owner, value in zip(owners, node.defaults, strict=True)]
        node.kw_defaults = [value and (self.value(value) if owner.arg in self.timing else self.visit(value))
                            for owner, value in zip(node.kwonlyargs, node.kw_defaults, strict=True)]
        return node


def without_timing(source: str) -> tuple[ast.Module, Blank]:
    names = Names(source)
    timing = set() if names.reflective else set(names.values)
    dictionaries = set() if names.reflective else set(names.dictionaries)
    displayed = names.reflective
    while True:
        blank = Blank(names, timing, dictionaries, displayed)
        tree = blank.visit(ast.parse(source))
        # Manim itself may read attributes of the scene, so one is timing only if the source
        # demonstrably uses it that way. A class-level name is also reachable as an attribute.
        remaining = timing - blank.content_reads
        remaining -= {name for name in timing if name.startswith("self.")
                      and name not in blank.timing_reads and name[5:] not in names.class_level}
        for name in names.class_level:
            both = {name, f"self.{name}"}
            if not both <= remaining or not both & blank.timing_reads:
                remaining -= both
        kept = dictionaries - blank.content_reads
        kept -= {name for name in kept if name.removeprefix("self.") in names.class_level}
        if (remaining, kept, blank.displayed) == (timing, dictionaries, displayed):
            return tree, blank
        timing, dictionaries, displayed = remaining, kept, blank.displayed


def content_changes(base: str, proposed: str) -> list[str]:
    """What differs beyond timing, in words. Empty means that only timing changed."""
    before, after = without_timing(base)[0], without_timing(proposed)[0]
    if ast.dump(before) == ast.dump(after):
        return []
    old, new = (ast.unparse(tree).splitlines() for tree in (before, after))
    changes = []
    for kind, a, b, c, d in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        removed, added = ([line.strip() for line in lines if line.strip()] for lines in (old[a:b], new[c:d]))
        if kind == "equal" or not removed and not added:
            continue
        if removed and added:
            changes += [f"changed: {was[:92]} -> {now[:92]}" for was, now in zip(removed, added)]
        shared = min(len(removed), len(added))
        changes += [f"removed: {line[:180]}" for line in removed[shared:]]
        changes += [f"added: {line[:180]}" for line in added[shared:]]
    return changes or ["The scene's structure changed."]


def timing_problems(base: str, proposed: str, ratio: Fraction) -> tuple[list[str], list[str]]:
    """For two sources that differ in timing only: what provably does not scale by the ratio,
    and what cannot be judged from the code."""
    from renderer_agent.fit_proportion import compare_timing
    return compare_timing(without_timing(base)[1], without_timing(proposed)[1], ratio)
