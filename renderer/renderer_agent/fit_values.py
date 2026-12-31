"""Timing expressions as comparable values, computed from the syntax tree alone (Decision 0066).

A value is a sum of numbers and of numbers times unchanged content, such as `0.5 * len(items)`.
A helper parameter or loop variable stands for one value per call or step.
"""
from __future__ import annotations

import ast
import math
import operator
from dataclasses import dataclass
from fractions import Fraction
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from renderer_agent.fit_content import Names

ABSENT, UNKNOWN = "absent", "unknown"
Sum = dict[tuple[str, ...], Fraction]
MAX_SIZE = 200


@dataclass(frozen=True)
class Each:
    """One value per call of a helper, or per step of a loop."""
    owner: str
    items: tuple[Any, ...]


def number(value: float | Fraction) -> Sum:
    return {(): value if isinstance(value, Fraction) else Fraction(repr(value))}


def plain(value: Any) -> Fraction | None:
    return value.get((), Fraction(0)) if isinstance(value, dict) and not set(value) - {()} else None


def _combine(left: Any, right: Any, apply: Any) -> Any:
    if left is UNKNOWN or right is UNKNOWN:
        return UNKNOWN
    if isinstance(left, Each) or isinstance(right, Each):
        owner = left.owner if isinstance(left, Each) else right.owner
        if isinstance(left, Each) and isinstance(right, Each) and (left.owner, len(left.items)) != (right.owner, len(right.items)):
            return UNKNOWN
        size = len(left.items if isinstance(left, Each) else right.items)
        pairs = zip(left.items if isinstance(left, Each) else [left] * size, right.items if isinstance(right, Each) else [right] * size)
        return Each(owner, tuple(_combine(a, b, apply) for a, b in pairs))
    return apply(left, right)


def _add(sign: int) -> Any:
    def apply(left: Sum, right: Sum) -> Any:
        total = dict(left)
        for term, factor in right.items():
            total[term] = total.get(term, Fraction(0)) + sign * factor
        return total if len(total) <= MAX_SIZE else UNKNOWN
    return apply


def _multiply(left: Sum, right: Sum) -> Any:
    if len(left) * len(right) > MAX_SIZE:
        return UNKNOWN
    total: Sum = {}
    for a, x in left.items():
        for b, y in right.items():
            term = tuple(sorted(a + b))
            total[term] = total.get(term, Fraction(0)) + x * y
    return total


def _numbers(function: Any) -> Any:
    def apply(left: Sum, right: Sum) -> Any:
        a, b = plain(left), plain(right)
        if a is None or b is None or b and abs(b) > 10**6:
            return UNKNOWN
        try:
            result = function(a, b)
            return number(result if isinstance(result, Fraction) else float(result))
        except (ArithmeticError, ValueError, TypeError):
            return UNKNOWN
    return apply


def _divide(left: Sum, right: Sum) -> Any:
    divisor = plain(right)
    return {term: factor / divisor for term, factor in left.items()} if divisor else UNKNOWN


def _power(a: Fraction, b: Fraction) -> float:
    return math.pow(a, b)


OPERATORS = {ast.Add: _add(1), ast.Sub: _add(-1), ast.Mult: _multiply, ast.Div: _divide,
             ast.FloorDiv: _numbers(lambda a, b: Fraction(a // b)), ast.Mod: _numbers(operator.mod), ast.Pow: _numbers(_power)}


class Values:
    def __init__(self, names: Names, timing: set[str]):
        self.names, self.timing = names, timing
        self.known: dict[str, Any] = {}

    def evaluate(self, node: ast.expr) -> Any:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return number(node.value) if math.isfinite(node.value) else UNKNOWN
        if key := self._key(node):
            if key not in self.known:
                self.known[key] = UNKNOWN  # A name defined by itself stays unknown.
                self.known[key] = self._name(key)
            return self.known[key]
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            return _combine(self.evaluate(node.left), self.evaluate(node.right), OPERATORS[type(node.op)])
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            return _combine(number(-1 if isinstance(node.op, ast.USub) else 1), self.evaluate(node.operand), _multiply)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id not in self.names.rebound and not node.keywords:
            function = {"min": min, "max": max, "abs": abs, "round": round, "float": float, "int": int}.get(node.func.id)
            arguments = [plain(self.evaluate(item)) if function and not isinstance(item, ast.Starred) else None for item in node.args]
            if function and arguments and None not in arguments:
                if function is round and len(arguments) == 2:
                    arguments[1] = int(arguments[1])
                try:
                    return number(Fraction(function(*arguments)))
                except (ArithmeticError, TypeError, ValueError):
                    return UNKNOWN
        return self._content(node)

    @staticmethod
    def _key(node: ast.expr) -> str | None:
        from renderer_agent.fit_content import name_key
        return name_key(node)

    def _content(self, node: ast.expr) -> Any:
        """Content is identical in both sources, unless timing is hidden in it."""
        for part in ast.walk(node):
            if self._key(part) in self.timing or isinstance(part, ast.Attribute) and part.attr in ("run_time", "get_run_time"):
                return UNKNOWN
        return {(ast.dump(node),): Fraction(1)}

    def _name(self, key: str) -> Any:
        names = self.names
        fallback = UNKNOWN if key in self.timing else {(key,): Fraction(1)}
        attribute = key.removeprefix("self.")
        bindings = names.bindings.get(key, [])
        if attribute in names.class_level and (key != attribute and bindings or attribute != key and not names.bindings.get(attribute)):
            return fallback
        if key != attribute and not bindings:
            bindings = names.bindings.get(attribute, []) if attribute in names.class_level else []
        loops, parameters = names.loops.get(key, []), names.parameters.get(key, []) if key == attribute else []
        if key in names.bound or len(bindings) + len(loops) + len(parameters) != 1:
            return fallback
        if bindings:
            value = bindings[0]
            result = self.evaluate(value) if value is not None else UNKNOWN
            return result if result is not UNKNOWN else fallback
        if loops:
            steps = loops[0].iter
            if not isinstance(steps, (ast.List, ast.Tuple)) or any(isinstance(item, ast.Starred) for item in steps.elts):
                return fallback
            items = tuple(self.evaluate(item) for item in steps.elts)
        else:
            owner, function = parameters[0]
            if owner not in names.only_called:
                return fallback
            items = tuple(self._argument(call, owner, function, key) for call in names.calls.get(owner, []))
        if any(item is UNKNOWN or isinstance(item, Each) for item in items):
            return fallback
        return Each(parameters[0][0] if parameters else f"for {key}", items)

    def _argument(self, call: ast.Call, owner: str, function: Any, key: str) -> Any:
        if any(isinstance(item, ast.Starred) for item in call.args) or any(item.arg is None for item in call.keywords):
            return UNKNOWN
        for item in call.keywords:
            if item.arg == key:
                return self.evaluate(item.value)
        ordered = [*function.args.posonlyargs, *function.args.args]
        positions = [item.arg for item in ordered]
        if key in positions:
            position = positions.index(key)
            bound = self.names.helpers[owner][1] and isinstance(call.func, ast.Attribute)
            if position - bound < len(call.args):
                return self.evaluate(call.args[position - bound]) if position - bound >= 0 else UNKNOWN
            first = len(positions) - len(function.args.defaults)
            return self.evaluate(function.args.defaults[position - first]) if position >= first else UNKNOWN
        for item, default in zip(function.args.kwonlyargs, function.args.kw_defaults, strict=True):
            if item.arg == key:
                return self.evaluate(default) if default is not None else UNKNOWN
        return UNKNOWN
