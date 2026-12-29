"""When each object changes, and how it looks part way through.

A change has a start and an end. Every object gets its own window inside it, so
before the change everything is old and after it everything is new.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Sequence

from .easing import clamp01, settle, smooth, smoother, window

SHAPES = ("front", "radius", "sequence")
EFFECTS = ("rise", "sink", "dissolve", "fold", "grow")

# Share of an object's window used by the old parts leaving and the new parts arriving.
LEAVE_UNTIL = 0.64
ENTER_FROM = 0.30


@dataclass
class Change:
    start: float
    end: float
    shape: str
    object_seconds: float
    origin: tuple[float, float] = (0.0, 0.0)
    direction: tuple[float, float] = (0.0, 1.0)
    speed: float = 1.0
    reach: float = 1.0
    jitter: float = 0.0
    seed: int = 0
    enter: str = "rise"
    leave: str = "dissolve"
    effects: dict[str, dict[str, str]] = field(default_factory=dict)
    lots: list[tuple[float, float, float]] = field(default_factory=list)   # x, y, share of the order

    @property
    def last_start(self) -> float:
        return self.end - self.object_seconds

    def distance(self, x: float, y: float) -> float:
        dx, dy = x - self.origin[0], y - self.origin[1]
        if self.shape == "front":
            return max(0.0, dx * self.direction[0] + dy * self.direction[1])
        return math.hypot(dx, dy)

    def start_time(self, x: float, y: float) -> float:
        """When the place at x, y starts to change. Smooth over the ground except in a sequence."""
        if self.shape == "sequence":
            share = self._nearest_share(x, y)
            return self.start + share * (self.last_start - self.start)
        return min(self.last_start, self.start + min(self.distance(x, y), self.reach) / self.speed)

    def _nearest_share(self, x: float, y: float) -> float:
        if not self.lots:
            return 0.0
        total = weight = 0.0
        for lx, ly, share in self.lots:                    # soft vote of the lots around
            w = 1.0 / ((x - lx) ** 2 + (y - ly) ** 2 + 0.25) ** 3
            total += w * share
            weight += w
        return clamp01(total / weight)

    def object_start(self, key: str, x: float, y: float) -> float:
        base = self.start_time(x, y)
        if self.jitter:
            base += random.Random(f"{self.seed}:{key}").uniform(-self.jitter, self.jitter)
        return min(self.last_start, max(self.start, base))

    def effect(self, kind: str, way: str) -> str:
        own = self.effects.get(kind, {}).get(way)
        if own:
            return own
        if way in DEFAULT_EFFECTS.get(kind, {}):
            return DEFAULT_EFFECTS[kind][way]
        return self.enter if way == "enter" else self.leave


# Small things look odd when they leave the way a house does.
DEFAULT_EFFECTS: dict[str, dict[str, str]] = {
    "tree": {"enter": "grow", "leave": "dissolve"},
    "plant": {"enter": "grow", "leave": "dissolve"},
    "person": {"enter": "dissolve", "leave": "dissolve"},
    "vehicle": {"enter": "dissolve", "leave": "dissolve"},
    "boat": {"enter": "dissolve", "leave": "dissolve"},
    "own": {"enter": "rise", "leave": "sink"},
}


def sequence_order(spots: Sequence[tuple[str, float, float]], seed: int) -> list[tuple[float, float, float]]:
    """A seeded running order: (x, y, share) with shares spread evenly over 0..1."""
    order = sorted(spots)
    random.Random(f"order:{seed}").shuffle(order)
    last = max(1, len(order) - 1)
    return [(x, y, i / last) for i, (_, x, y) in enumerate(order)]


@dataclass(frozen=True)
class Presence:
    """how: "in", "out", "enter" or "leave". p runs 0..1 through the object's window."""
    how: str
    p: float = 0.0
    change: int = -1


def presence(eras: Sequence[int], era_count: int, changes: Sequence[Change], starts: Sequence[float], t: float) -> Presence:
    """Is an object that belongs to these eras here at time t?

    starts holds the object's own start time in each change.
    """
    for i, change in enumerate(changes):
        p = window(t, starts[i], change.object_seconds)
        if p >= 1.0:
            continue
        before, after = i % era_count in eras, (i + 1) % era_count in eras
        if p <= 0.0 or before == after:
            return Presence("in" if before else "out")
        return Presence("leave" if before else "enter", p, i)
    return Presence("in" if len(changes) % era_count in eras else "out")


def part_amount(how: str, p: float, index: int, count: int) -> float:
    """How much of one part is here, 0..1. Old parts go from the top, new parts come from the ground."""
    if how == "in":
        return 1.0
    if how == "out":
        return 0.0
    span = LEAVE_UNTIL if how == "leave" else 1.0 - ENTER_FROM
    each = span if count < 2 else span * 0.6
    turn = 0.0 if count < 2 else (count - 1 - index if how == "leave" else index) / (count - 1)
    begin = (0.0 if how == "leave" else ENTER_FROM) + turn * (span - each)
    k = window(p, begin, each)
    return 1.0 - k if how == "leave" else k


@dataclass(frozen=True)
class Pose:
    """How to draw a part: moved down, squashed, tilted, scaled or eaten away."""
    visible: bool = True
    drop: float = 0.0          # metres down
    squash: float = 1.0        # height scale about the ground
    tilt: float = 0.0          # radians about the front edge
    scale: float = 1.0         # size about the foot
    shrink: float = 1.0        # width scale, keeps moving walls off resting ones
    dissolve: float = 0.0      # 0 whole, 1 gone


WHOLE, GONE = Pose(), Pose(visible=False)


def pose(effect: str, amount: float, height: float, index: int = 0) -> Pose:
    """height is the top of the part above the ground."""
    if amount >= 1.0:
        return WHOLE
    if amount <= 0.0:
        return GONE
    gone = 1.0 - amount
    if effect == "dissolve":
        return Pose(dissolve=smooth(gone))
    if effect in ("rise", "sink"):
        return Pose(drop=(1.0 - smoother(amount)) * (height + 0.4), shrink=1.0 - 0.012 * min(1.0, gone * 6.0))
    if effect == "fold":
        k = smoother(amount)
        return Pose(squash=max(0.004, k), tilt=(0.3 if index % 2 else -0.3) * k * (1.0 - k) * 4.0,
                    shrink=1.0 - 0.012 * min(1.0, gone * 6.0))
    if effect == "grow":
        return Pose(scale=max(0.004, settle(amount)))
    raise ValueError(f"unknown effect {effect!r}")
