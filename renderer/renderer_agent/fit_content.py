"""Proof that a Manim fit changes timing and nothing else (Decision 0066).

Both sources are parsed, never executed. Timing values are blanked in each syntax tree and the
rest must be identical. A name counts as timing only if nothing but timing ever reads it. Any
part of a timing expression that is not plain arithmetic is kept, so content cannot hide there.
"""
from __future__ import annotations

import ast
import difflib
from typing import Any

TIMING_KEYWORDS = {"run_time", "duration", "time_offset", "max_time", "subcaption_duration", "subcaption_offset"}
WAITS = {"wait", "pause", "Wait"}
ARITHMETIC = {"min", "max", "abs", "round", "float", "int"}
BLANK = "TIMING"
Function = ast.FunctionDef | ast.AsyncFunctionDef


def _self_attribute(node: ast.AST) -> str | None:
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self":
        return f"self.{node.attr}"
    return None


def _key(node: ast.AST) -> str | None:
    return node.id if isinstance(node, ast.Name) else _self_attribute(node)


def _assignment_target(node: ast.AST) -> ast.expr | None:
    if isinstance(node, ast.Assign) and len(node.targets) == 1:
        return node.targets[0]
    if isinstance(node, (ast.AnnAssign, ast.AugAssign)):
        return node.target
    return None


class _Names:
    """What the source binds: plain values that may be timing, and helper functions."""

    def __init__(self, tree: ast.Module):
        plain: set[str] = set()
        self.bound: set[str] = set()
        allowed: set[int] = set()
        self.class_level: set[str] = set()
        functions: dict[str, list[tuple[Function, bool]]] = {}
        for node in ast.walk(tree):
            target = _assignment_target(node)
            if isinstance(node, ast.For):
                target = node.target
            if target is not None and (key := _key(target)):
                plain.add(key)
                allowed.add(id(target))
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if isinstance(item, Function):
                        functions.setdefault(item.name, []).append((item, True))
                    elif isinstance(name := _assignment_target(item), ast.Name):
                        self.class_level.add(name.id)
                        plain.add(f"self.{name.id}")
            elif isinstance(node, Function):
                arguments = node.args
                plain.update(item.arg for item in (*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs))
        methods = {id(item) for entries in functions.values() for item, _ in entries}
        for node in ast.walk(tree):
            if isinstance(node, Function) and id(node) not in methods:
                functions.setdefault(node.name, []).append((node, False))
            if isinstance(node, (*Function.__args__, ast.ClassDef)):
                self.bound.add(node.name)
            elif isinstance(node, ast.alias):
                self.bound.add((node.asname or node.name).split(".")[0])
            elif isinstance(node, (ast.Name, ast.Attribute)) and not isinstance(node.ctx, ast.Load) and id(node) not in allowed:
                self.bound.add(_key(node) or "")
            elif isinstance(node, (ast.Global, ast.Nonlocal)):
                self.bound.update(node.names)
            elif isinstance(node, ast.arguments):
                self.bound.update(item.arg for item in (node.vararg, node.kwarg) if item)
        self.values = plain - self.bound
        self.rebound = self.bound | plain
        # A call by name is only understood when that name has exactly one definition.
        self.helpers = {name: entries[0] for name, entries in functions.items() if len(entries) == 1}
        self.functions = set(functions)


class _Blank(ast.NodeTransformer):
    """Blank timing, given the names currently believed to be timing-only."""

    def __init__(self, names: _Names, timing: set[str]):
        self.names, self.timing = names, timing
        self.content_reads: set[str] = set()
        self.timing_reads: set[str] = set()

    def residue(self, node: ast.expr) -> list[ast.expr]:
        """The parts of a timing expression that are more than arithmetic on timing values."""
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return []
        if (key := _key(node)) and key in self.timing:
            self.timing_reads.add(key)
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

    def is_timing(self, target: ast.AST | None) -> bool:
        key = _key(target) if target is not None else None
        return key in self.timing

    def visit_Name(self, node: ast.Name) -> ast.AST:
        if isinstance(node.ctx, ast.Load):
            self.content_reads.add(node.id)
        return node

    def visit_Attribute(self, node: ast.Attribute) -> ast.AST:
        if isinstance(node.ctx, ast.Load) and (key := _self_attribute(node)):
            self.content_reads.add(key)
        return self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> ast.AST:
        name = node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else ""
        node.func = self.visit(node.func)
        positional: set[int] = set()
        keywords = TIMING_KEYWORDS
        optional = False
        if name in self.names.functions:
            keywords = set()
            if helper := self.names.helpers.get(name):
                function, method = helper
                parameters = [item.arg for item in (*function.args.posonlyargs, *function.args.args)]
                if method and isinstance(node.func, ast.Attribute):
                    parameters = parameters[1:]
                positional = {index for index, item in enumerate(parameters) if item in self.timing}
                keywords = self.timing & {*parameters, *(item.arg for item in function.args.kwonlyargs)}
        elif name in WAITS and name not in self.names.rebound:
            positional, optional = {0}, True
        if any(isinstance(item, ast.Starred) for item in node.args):
            positional = set()
        arguments = []
        for index, item in enumerate(node.args):
            if index not in positional:
                arguments.append(self.visit(item))
            elif optional and len(node.args) == 1:
                # `wait()` and `wait(2)` differ in timing only.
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
            else:
                item.value = self.visit(item.value)
                kept.append(item)
        node.keywords = kept
        return node

    def visit_Dict(self, node: ast.Dict) -> ast.AST:
        node.values = [self.value(value) if isinstance(key, ast.Constant) and key.value == "run_time" else self.visit(value)
                       for key, value in zip(node.keys, node.values, strict=True)]
        node.keys = [key and self.visit(key) for key in node.keys]
        return node

    def _assign(self, node: Any) -> ast.AST | None:
        if not self.is_timing(_assignment_target(node)):
            return self.generic_visit(node)
        rest = self.blank(node.value) if node.value is not None else None
        return ast.Expr(rest) if rest is not None else None

    visit_Assign = visit_AnnAssign = visit_AugAssign = _assign

    def visit_For(self, node: ast.For) -> ast.AST:
        if self.is_timing(node.target):
            if isinstance(node.iter, (ast.List, ast.Tuple)) and not any(isinstance(item, ast.Starred) for item in node.iter.elts):
                node.iter.elts = [self.value(item) for item in node.iter.elts]
                node.body = [item for part in node.body if (item := self.visit(part)) is not None]
                node.orelse = [item for part in node.orelse if (item := self.visit(part)) is not None]
                return node
            # The number of steps of any other loop is content.
            self.content_reads.add(_key(node.target) or "")
        return self.generic_visit(node)

    def visit_arguments(self, node: ast.arguments) -> ast.AST:
        positional = [*node.posonlyargs, *node.args]
        owners = positional[len(positional) - len(node.defaults):]
        node.defaults = [self.value(value) if owner.arg in self.timing else self.visit(value)
                         for owner, value in zip(owners, node.defaults, strict=True)]
        node.kw_defaults = [value and (self.value(value) if owner.arg in self.timing else self.visit(value))
                            for owner, value in zip(node.kwonlyargs, node.kw_defaults, strict=True)]
        return node


def _without_timing(source: str) -> ast.Module:
    names = _Names(ast.parse(source))
    timing = set(names.values)
    while True:
        blank = _Blank(names, timing)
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
        if remaining == timing:
            return tree
        timing = remaining


def content_changes(base: str, proposed: str) -> list[str]:
    """What differs beyond timing, in words. Empty means that only timing changed."""
    before, after = _without_timing(base), _without_timing(proposed)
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
