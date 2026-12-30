"""Bounded deterministic exercise grading. Learner input is parsed as data, never evaluated.

`renderer/html_runtime/exercise/grading.js` is the browser twin used by learners. The two are
held together by `schemas/fixtures/exercises/grading-vectors.json`; change them as one.
Grammar and limits: `docs/exercise-grading.md`.
"""
from __future__ import annotations

import re
from fractions import Fraction
from typing import Any

GRADING_VERSION = "evs-grading-1"
MAX_INPUT = 200
MAX_TOKENS = 100
MAX_DEPTH = 16
MAX_EXPONENT = 12
MAX_DEGREE = 24
MAX_TERMS = 300
MAX_DIGITS = 18
MAX_COEFFICIENT_BITS = 4096
MAX_WORK = 20_000

Poly = dict[tuple[int, ...], Fraction]

_NUMBER = re.compile(r"[0-9]+(?:[.,][0-9]+)?")
_NUMERIC = re.compile(r"([+-]?) ?(?:([0-9]+) )?([0-9]+)(?:([.,])([0-9]+)| ?/ ?([0-9]+))?(?: ?([^0-9 .,/+-].*))?")
_SYMBOLS = str.maketrans({"−": "-", "–": "-", "×": "*", "·": "*", "⋅": "*", "∙": "*", "÷": "/", "²": "^2", "³": "^3"})
_UNIT_SYMBOLS = str.maketrans({"⋅": "·", "∙": "·", "*": "·", "²": "^2", "³": "^3", "μ": "µ", "Ω": "Ω"})


class GradingError(ValueError):
    """Input or rule outside the supported grammar. `code` is a stable learner/teacher reason."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class _Budget:
    def __init__(self) -> None:
        self.work = 0

    def spend(self, amount: int) -> None:
        self.work += amount
        if self.work > MAX_WORK:
            raise GradingError("TOO_COMPLEX")


# ---- polynomials: exponent tuple (declared variable order) -> nonzero coefficient

def _bounded(poly: Poly) -> Poly:
    result = {key: value for key, value in poly.items() if value}
    if len(result) > MAX_TERMS or any(sum(key) > MAX_DEGREE for key in result):
        raise GradingError("TOO_COMPLEX")
    if any(max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_COEFFICIENT_BITS for value in result.values()):
        raise GradingError("TOO_COMPLEX")
    return result


def _add(a: Poly, b: Poly, sign: int = 1) -> Poly:
    result = dict(a)
    for key, value in b.items():
        result[key] = result.get(key, Fraction(0)) + sign * value
    return _bounded(result)


def _mul(a: Poly, b: Poly, budget: _Budget) -> Poly:
    budget.spend(len(a) * len(b))
    result: Poly = {}
    for ka, va in a.items():
        for kb, vb in b.items():
            key = tuple(x + y for x, y in zip(ka, kb))
            result[key] = result.get(key, Fraction(0)) + va * vb
    return _bounded(result)


def _constant(poly: Poly) -> bool:
    return all(not any(key) for key in poly)


def _exact_div(a: Poly, b: Poly, budget: _Budget) -> Poly | None:
    """a / b when b divides a exactly, else None (lexicographic leading terms)."""
    lead = max(b)
    quotient: Poly = {}
    rest = dict(a)
    while rest:
        top = max(rest)
        if any(x < y for x, y in zip(top, lead)):
            return None
        shift = tuple(x - y for x, y in zip(top, lead))
        factor = rest[top] / b[lead]
        quotient[shift] = factor
        rest = _add(rest, _mul({shift: factor}, b, budget), -1)
    return quotient


# ---- univariate helpers: coefficient lists, highest degree first, no leading zero

def _used(poly: Poly) -> list[int]:
    return sorted({index for key in poly for index, power in enumerate(key) if power})


def _univariate(poly: Poly, index: int) -> list[Fraction]:
    degree = max(key[index] for key in poly)
    values = [Fraction(0)] * (degree + 1)
    for key, value in poly.items():
        values[degree - key[index]] = value
    return values


def _monic(values: list[Fraction]) -> list[Fraction]:
    size = abs(values[0])
    return [value / size for value in values]


def _divmod(a: list[Fraction], b: list[Fraction], budget: _Budget) -> tuple[list[Fraction], list[Fraction]]:
    rest, quotient = list(a), []
    while len(rest) >= len(b):
        budget.spend(len(b))
        factor = rest[0] / b[0]
        quotient.append(factor)
        for index, value in enumerate(b):
            rest[index] -= factor * value
        rest.pop(0)
    while rest and not rest[0]:
        rest.pop(0)
    return quotient, rest


def _gcd(a: list[Fraction], b: list[Fraction], budget: _Budget) -> list[Fraction]:
    while b:
        a, b = b, _divmod(a, b, budget)[1]
        if b:
            b = _monic(b)
    return a


def _real_roots(values: list[Fraction], budget: _Budget) -> int:
    """Number of distinct real roots, by Sturm's theorem on the whole real line."""
    degree = len(values) - 1
    if degree < 1:
        return 0
    chain = [_monic(values), _monic([value * (degree - index) for index, value in enumerate(values[:-1])])]
    while True:
        rest = _divmod(chain[-2], chain[-1], budget)[1]
        if not rest:
            break
        chain.append(_monic([-value for value in rest]))

    def changes(at_minus: bool) -> int:
        signs = [(item[0] > 0) != (at_minus and (len(item) - 1) % 2 == 1) for item in chain]
        return sum(left != right for left, right in zip(signs, signs[1:]))

    return changes(True) - changes(False)


def _nonzero_on_domain(poly: Poly, conditions: list[Poly], budget: _Budget) -> bool | None:
    """True: never zero on the domain. False: zero somewhere in it. None: not decidable here."""
    rest = poly
    for condition in conditions:
        while not _constant(rest):
            quotient = _exact_div(rest, condition, budget)
            if quotient is None:
                break
            rest = quotient
    if _constant(rest):
        return True
    if any(_exact_div(condition, rest, budget) is not None for condition in conditions):
        return True
    used = _used(rest)
    if len(used) != 1:
        return None
    values = _univariate(rest, used[0])
    for condition in conditions:
        if _used(condition) == used:
            other = _univariate(condition, used[0])
            while len(values) > 1:
                common = _gcd(values, other, budget)
                if len(common) == 1:
                    break
                values = _divmod(values, common, budget)[0]
    if _real_roots(values, budget) == 0:
        return True
    # A condition mixing variables may still exclude those roots; never call that wrong.
    mixed = any(len(_used(condition)) > 1 and used[0] in _used(condition) for condition in conditions)
    return None if mixed else False


# ---- expression parser

def _tokens(text: Any, language: str) -> list[str]:
    if not isinstance(text, str) or not text.strip():
        raise GradingError("EMPTY")
    if len(text) > MAX_INPUT:
        raise GradingError("TOO_LONG")
    text = text.translate(_SYMBOLS)
    tokens: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char in " \t\u00a0\u202f":
            index += 1
            continue
        match = _NUMBER.match(text, index)
        if match:
            token = match.group(0)
            if "," in token and language != "fr":
                raise GradingError("DECIMAL_COMMA")
            if any(len(part) > MAX_DIGITS for part in re.split("[.,]", token)):
                raise GradingError("TOO_LONG")
            tokens.append(token.replace(",", "."))
            index = match.end()
        elif char in "+-*/^()" or (char.isascii() and char.isalpha()):
            tokens.append(char)
            index += 1
        else:
            raise GradingError("UNSUPPORTED_SYNTAX")
        if len(tokens) > MAX_TOKENS:
            raise GradingError("TOO_LONG")
    return tokens


class _Parser:
    def __init__(self, text: Any, variables: list[str], language: str, budget: _Budget) -> None:
        self.tokens = _tokens(text, language)
        self.variables = variables
        self.budget = budget
        self.at = 0
        self.depth = 0
        self.divisors: list[Poly] = []
        self.zero = (0,) * len(variables)

    def peek(self) -> str:
        return self.tokens[self.at] if self.at < len(self.tokens) else ""

    def take(self) -> str:
        token = self.peek()
        self.at += 1
        return token

    def parse(self) -> tuple[Poly, Poly]:
        value = self.expression()
        if self.at != len(self.tokens):
            raise GradingError("UNSUPPORTED_SYNTAX")
        return value

    def expression(self) -> tuple[Poly, Poly]:
        left = self.term()
        while self.peek() in ("+", "-"):
            sign = 1 if self.take() == "+" else -1
            right = self.term()
            left = (_add(_mul(left[0], right[1], self.budget), _mul(right[0], left[1], self.budget), sign),
                    _mul(left[1], right[1], self.budget))
        return left

    def term(self) -> tuple[Poly, Poly]:
        left = self.unary()
        divided = False
        while True:
            token = self.peek()
            if token in ("*", "/"):
                self.take()
                right = self.unary()
                divided = token == "/"
                left = self.divide(left, right) if divided else self.multiply(left, right)
            elif token == "(" or (token and token.isalpha()):
                if divided:
                    raise GradingError("AMBIGUOUS_DIVISION")
                left = self.multiply(left, self.power())
            else:
                return left

    def multiply(self, a: tuple[Poly, Poly], b: tuple[Poly, Poly]) -> tuple[Poly, Poly]:
        return _mul(a[0], b[0], self.budget), _mul(a[1], b[1], self.budget)

    def divide(self, a: tuple[Poly, Poly], b: tuple[Poly, Poly]) -> tuple[Poly, Poly]:
        if not b[0]:
            raise GradingError("DIVISION_BY_ZERO")
        if not _constant(b[0]):
            self.divisors.append(b[0])
        return self.multiply(a, (b[1], b[0]))

    def enter(self) -> None:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise GradingError("TOO_COMPLEX")

    def unary(self) -> tuple[Poly, Poly]:
        if self.peek() not in ("+", "-"):
            return self.power()
        self.enter()
        negative = self.take() == "-"
        value = self.unary()
        self.depth -= 1
        return ({key: -item for key, item in value[0].items()}, value[1]) if negative else value

    def power(self) -> tuple[Poly, Poly]:
        base = self.atom()
        if self.peek() != "^":
            return base
        self.take()
        wrapped = self.peek() == "("
        if wrapped:
            self.take()
        negative = self.peek() == "-"
        if negative:
            self.take()
        token = self.take()
        if not re.fullmatch("[0-9]+", token) or (wrapped and self.take() != ")") or self.peek() == "^":
            raise GradingError("UNSUPPORTED_EXPONENT")
        exponent = int(token)
        if exponent > MAX_EXPONENT:
            raise GradingError("UNSUPPORTED_EXPONENT")
        if exponent == 0 and not base[0]:
            raise GradingError("DIVISION_BY_ZERO")
        one: tuple[Poly, Poly] = ({self.zero: Fraction(1)}, {self.zero: Fraction(1)})
        if exponent == 0 and not _constant(base[0]):
            self.divisors.append(base[0])  # 0^0 has no value, so x^0 needs x != 0.
        value = one
        for _ in range(exponent):
            value = self.multiply(value, base)
        return self.divide(one, value) if negative else value

    def atom(self) -> tuple[Poly, Poly]:
        token = self.take()
        one = {self.zero: Fraction(1)}
        if token and token[0].isdigit():
            if self.peek()[:1].isdigit():
                raise GradingError("UNSUPPORTED_SYNTAX")
            value = Fraction(token)
            return ({self.zero: value} if value else {}), one
        if token.isalpha():
            if token not in self.variables:
                raise GradingError("UNKNOWN_SYMBOL")
            if self.peek()[:1].isdigit():
                raise GradingError("UNSUPPORTED_SYNTAX")
            return {tuple(int(name == token) for name in self.variables): Fraction(1)}, one
        if token == "(":
            self.enter()
            value = self.expression()
            if self.take() != ")" or self.peek()[:1].isdigit():
                raise GradingError("UNSUPPORTED_SYNTAX")
            self.depth -= 1
            return value
        raise GradingError("UNSUPPORTED_SYNTAX")


# ---- grading

def _result(verdict: str, code: str | None = None) -> dict[str, Any]:
    return {"verdict": verdict, "code": code}


def _domain(grading: dict[str, Any], language: str, budget: _Budget) -> tuple[list[str], list[Poly]]:
    names = [item["name"] for item in grading["variables"]]
    conditions = []
    for text in grading["nonzero"]:
        numerator, denominator = _Parser(text, names, language, budget).parse()
        if not _constant(denominator) or _constant(numerator):
            raise GradingError("DOMAIN_CONDITION_INVALID")
        conditions.append(numerator)
    return names, conditions


def _grade_algebraic(grading: dict[str, Any], submission: Any, language: str) -> dict[str, Any]:
    budget = _Budget()
    names, conditions = _domain(grading, language, budget)
    key = _Parser(grading["acceptedAnswer"], names, language, budget).parse()
    parser = _Parser(submission, names, language, budget)
    answer = parser.parse()
    if _mul(answer[0], key[1], budget) != _mul(key[0], answer[1], budget):
        return _result("incorrect")
    defined = [_nonzero_on_domain(divisor, conditions, budget) for divisor in parser.divisors]
    if False in defined:
        return _result("incorrect", "DOMAIN_NARROWED")
    if None in defined:
        return _result("invalid", "DOMAIN_UNDECIDED")
    return _result("correct")


def _unit(symbol: str) -> str:
    return re.sub(r"\s+", "", symbol).translate(_UNIT_SYMBOLS)


def _grade_numeric(grading: dict[str, Any], submission: Any, language: str) -> dict[str, Any]:
    if not isinstance(submission, str) or not submission.strip():
        raise GradingError("EMPTY")
    if len(submission) > MAX_INPUT:
        raise GradingError("TOO_LONG")
    text = re.sub(r"[ \t\u00a0\u202f]+", " ", submission).strip().replace("−", "-").replace("–", "-")
    match = _NUMERIC.fullmatch(text)
    if not match:
        raise GradingError("UNSUPPORTED_SYNTAX")
    sign, whole, digits, separator, decimals, denominator, unit = match.groups()
    if whole is not None and denominator is None:
        raise GradingError("UNSUPPORTED_SYNTAX")
    if separator == "," and language != "fr":
        raise GradingError("DECIMAL_COMMA")
    if any(part is not None and len(part) > MAX_DIGITS for part in (whole, digits, decimals, denominator)):
        raise GradingError("TOO_LONG")
    if denominator is not None and int(denominator) == 0:
        raise GradingError("DIVISION_BY_ZERO")
    value = Fraction(int(digits), int(denominator)) if denominator is not None else Fraction(f"{digits}.{decimals or 0}")
    value = (value + int(whole or 0)) * (-1 if sign == "-" else 1)
    units = grading["units"]
    if units is None:
        if unit:
            raise GradingError("UNIT_UNEXPECTED")
    else:
        if not unit:
            raise GradingError("UNIT_REQUIRED")
        factor = next((item["factor"] for item in units if _unit(item["symbol"]) == _unit(unit)), None)
        if factor is None:
            raise GradingError("UNIT_UNKNOWN")
        value *= Fraction(factor)
    expected = Fraction(grading["acceptedAnswer"])
    tolerance = grading["tolerance"]
    allowed = Fraction(0) if tolerance["kind"] == "exact" else Fraction(tolerance["value"])
    if tolerance["kind"] == "relative":
        allowed *= abs(expected)
    return _result("correct" if abs(value - expected) <= allowed else "incorrect")


def _grade_choice(grading: dict[str, Any], submission: Any) -> dict[str, Any]:
    known = {option["id"] for option in grading["options"]}
    if not isinstance(submission, list) or not submission:
        raise GradingError("EMPTY")
    if (any(not isinstance(item, str) or item not in known for item in submission) or len(set(submission)) != len(submission)
            or (grading["selection"] == "single" and len(submission) != 1)):
        raise GradingError("CHOICE_INVALID")
    return _result("correct" if set(submission) == set(grading["acceptedChoiceIds"]) else "incorrect")


def grade(grading: dict[str, Any], submission: Any, language: str = "en") -> dict[str, Any]:
    """Grade one submission. `invalid` means it could not be read; it never counts as wrong."""
    try:
        if grading["kind"] == "choice":
            return _grade_choice(grading, submission)
        if grading["kind"] == "numeric":
            return _grade_numeric(grading, submission, language)
        if grading["kind"] == "algebraic":
            return _grade_algebraic(grading, submission, language)
        raise GradingError("UNSUPPORTED_RULE")
    except GradingError as exc:
        return _result("invalid", exc.code)


def check_rule(grading: dict[str, Any], language: str) -> list[str]:
    """Reasons why this schema-valid rule cannot be graded reliably. Empty means approvable."""
    kind = grading["kind"]
    problems: list[str] = []
    if kind == "choice":
        ids = [option["id"] for option in grading["options"]]
        texts = [" ".join(option["text"].split()) for option in grading["options"]]
        accepted = grading["acceptedChoiceIds"]
        if len(set(ids)) != len(ids):
            problems.append("Two options have the same ID.")
        if len(set(texts)) != len(texts):
            problems.append("Two options have the same text, so the key is contradictory.")
        if len(set(accepted)) != len(accepted) or not set(accepted) <= set(ids):
            problems.append("The answer key names an option that does not exist or repeats one.")
        if grading["selection"] == "single" and len(accepted) != 1:
            problems.append("A single-choice question needs exactly one correct option.")
        return problems
    if kind == "numeric":
        try:
            expected = Fraction(grading["acceptedAnswer"])
            tolerance = grading["tolerance"]
            if tolerance["kind"] != "exact" and Fraction(tolerance["value"]) == 0:
                problems.append("A zero tolerance is ambiguous. Choose the exact rule instead.")
            if tolerance["kind"] == "relative" and expected == 0:
                problems.append("A relative tolerance has no meaning for an answer of 0. Use an absolute tolerance.")
            units = grading["units"]
            if units is not None:
                factors = [Fraction(item["factor"]) for item in units]
                symbols = [_unit(item["symbol"]) for item in units]
                if factors[0] != 1:
                    problems.append("The first unit is the unit of the answer, so its factor must be 1.")
                if 0 in factors:
                    problems.append("A unit factor cannot be 0.")
                if len(set(symbols)) != len(symbols):
                    problems.append("The same unit is declared twice.")
        except ZeroDivisionError:
            problems.append("A value in the grading rule divides by zero.")
        return problems
    names = [item["name"] for item in grading["variables"]]
    if len(set(names)) != len(names):
        return ["A variable is declared twice."]
    budget = _Budget()
    try:
        _names, conditions = _domain(grading, language, budget)
    except GradingError as exc:
        return [f"A domain condition must be a supported nonconstant polynomial ({exc.code})."]
    try:
        parser = _Parser(grading["acceptedAnswer"], names, language, budget)
        parser.parse()
        defined = [_nonzero_on_domain(divisor, conditions, budget) for divisor in parser.divisors]
    except GradingError as exc:
        return [f"The answer key is outside the supported algebra ({exc.code}). Rewrite the question or use choices."]
    if False in defined:
        problems.append("The answer key divides by an expression that can be zero. Declare the excluded values as nonzero conditions.")
    elif None in defined:
        problems.append("The domain of the answer key cannot be decided. Declare each denominator factor as a nonzero condition.")
    else:
        # The key must accept itself within the compute limits a learner's browser applies.
        verdict = grade(grading, grading["acceptedAnswer"], language)
        if verdict["verdict"] != "correct":
            problems.append(f"The answer key is too complex to grade reliably ({verdict['code']}).")
    return problems
