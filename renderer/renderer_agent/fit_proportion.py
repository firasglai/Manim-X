"""Does every part of a fitted Manim scene scale by the same frozen ratio? (Decision 0066)

The two scenes are known to be identical apart from timing, so their timed calls correspond one
to one. Each pair is either proven even, proven uneven, or not decidable from the code.
"""
from __future__ import annotations

from fractions import Fraction
from typing import TYPE_CHECKING, Any

from renderer_agent.fit_values import ABSENT, UNKNOWN, Each, number, plain

if TYPE_CHECKING:
    from renderer_agent.fit_content import Blank, Sink

# Both ends of an action may be rounded to a preview frame, so its length may move by one.
TOLERANCE = Fraction(1, 15) + Fraction(1, 10**6)
FACTOR_TOLERANCE = Fraction(1, 100)


def _scales(base: Any, proposed: Any, ratio: Fraction) -> bool | None:
    """True or False when proven, None when the code does not say."""
    if base in (ABSENT, UNKNOWN) or proposed in (ABSENT, UNKNOWN):
        return None
    if isinstance(base, Each) or isinstance(proposed, Each):
        size = len(base.items if isinstance(base, Each) else proposed.items)
        left = base.items if isinstance(base, Each) else [base] * size
        right = proposed.items if isinstance(proposed, Each) else [proposed] * size
        if len(left) != len(right):
            return None
        results = [_scales(a, b, ratio) for a, b in zip(left, right)]
        return False if False in results else None if None in results else True
    difference = {term: proposed.get(term, Fraction(0)) - ratio * base.get(term, Fraction(0)) for term in {*base, *proposed}}
    if all(abs(value) <= (FACTOR_TOLERANCE if term else TOLERANCE) for term, value in difference.items()):
        return True
    # Different content may still have equal values; the same content cannot.
    return False if {*base} - {()} == {*proposed} - {()} else None


def _seconds(value: Any) -> str:
    amount = plain(value)
    return f"{float(amount):.4g} s" if amount is not None else ""


class _Comparison:
    def __init__(self, base: Blank, proposed: Blank, ratio: Fraction):
        self.sides, self.ratio = (base, proposed), ratio
        self.mismatches: list[str] = []
        self.unproven: list[str] = []
        self.decided: set[int] = set()

    def report(self, result: bool | None, index: int, before: Any, after: Any) -> None:
        if result is True:
            return
        label = self.sides[1].sinks[index].label[:120]
        if result is None:
            self.unproven.append(label)
            return
        old, new = _seconds(before), _seconds(after)
        if old and new:
            wanted = number(plain(before) * self.ratio)
            self.mismatches.append(f"{label}: {old} should become {_seconds(wanted)}, not {new}")
        else:
            self.mismatches.append(f"{label}: every timing here should become {float(self.ratio):.4g} times as long")

    def own(self, side: int, index: int) -> Any:
        """How long this animation lasts when nothing around it overrides it."""
        sink = self.sides[side].sinks[index]
        if sink.name is not None:
            return self.named(side, sink.name)
        return self._constructed(side, index)

    def _constructed(self, side: int, index: int) -> Any:
        sink = self.sides[side].sinks[index]
        value = sink.values["run_time"]
        if value is not ABSENT:
            return value
        default = sink.defaults["run_time"]
        return UNKNOWN if default is None or sink.kind != "animation" else number(default)

    def named(self, side: int, name: str) -> Any:
        uses = self.sides[side].uses.get(name)
        if uses is None or len(uses.created) != 1 or len(uses.changed) > 1:
            return UNKNOWN
        if not uses.changed:
            return self._constructed(side, uses.created[0])
        order, value = uses.changed[0]
        return value if all(order < played for played, _ in uses.played) else UNKNOWN

    def child(self, side: int, child: int | str) -> Any:
        return self.named(side, child) if isinstance(child, str) else self.own(side, child)

    def run(self) -> tuple[list[str], list[str]]:
        base, proposed = self.sides
        if [sink.kind for sink in base.sinks] != [sink.kind for sink in proposed.sinks]:
            return [], ["The timed calls of the two versions could not be matched."]
        for index, (before, after) in enumerate(zip(base.sinks, proposed.sinks)):
            overridden = before.parent in self.decided
            for name in before.values:
                if name != "run_time":
                    self.simple(index, name, before, after)
            if "run_time" not in before.values:
                continue
            if overridden:
                self.decided.add(index)
            elif before.kind == "animation":
                self.single(index, before)
            else:
                self.container(index, before, after)
        return self.mismatches, self.unproven

    def simple(self, index: int, name: str, before: Sink, after: Sink) -> None:
        values = [sink.values[name] for sink in (before, after)]
        if values == [ABSENT, ABSENT] and before.defaults[name] in (None, 0.0, 60.0):
            return
        default = before.defaults[name]
        values = [UNKNOWN if value is ABSENT and default is None else number(default) if value is ABSENT else value for value in values]
        self.report(_scales(*values, self.ratio), index, *values)

    def single(self, index: int, before: Sink) -> None:
        """One animation. Whoever plays it may set another run time, which is then judged there."""
        values = [self.own(side, index) for side in (0, 1)]
        result = _scales(*values, self.ratio)
        if before.parent is None and result is not True:
            players = self._players(before.name)
            if players and all(player is not None and self._explicit_somewhere(player) for player in players):
                return
            if not players or None in players:
                result = None
        self.report(result, index, *values)

    def _players(self, name: str | None) -> list[int | None]:
        uses = self.sides[0].uses.get(name) if name is not None else None
        return [parent for _, parent in uses.played] if uses else []

    def _explicit_somewhere(self, index: int | None) -> bool:
        while index is not None:
            if any(side.sinks[index].values.get("run_time", ABSENT) is not ABSENT for side in self.sides):
                return True
            index = self.sides[0].sinks[index].parent
        return False

    def container(self, index: int, before: Sink, after: Sink) -> None:
        """`play`, or a group: its own run time counts, otherwise that of what it plays."""
        values = [sink.values["run_time"] for sink in (before, after)]
        if values == [ABSENT, ABSENT]:
            if not before.complete or not before.children:
                self.report(None, index, *values)
            return
        self.decided.add(index)
        if ABSENT not in values:
            self.report(_scales(*values, self.ratio), index, *values)
            return
        if before.kind == "group" or not before.complete or not before.children:
            self.report(None, index, *values)
            return
        # One version sets the run time here, the other on each animation: all must agree.
        side = values.index(ABSENT)
        results = []
        for child in self.sides[side].sinks[index].children:
            pair = list(values)
            pair[side] = self.child(side, child)
            results.append((_scales(*pair, self.ratio), pair))
        worst = min(results, key=lambda item: (item[0] is not False, item[0] is not None))
        self.report(worst[0], index, *worst[1])


def compare_timing(base: Blank, proposed: Blank, ratio: Fraction) -> tuple[list[str], list[str]]:
    return _Comparison(base, proposed, ratio).run()
