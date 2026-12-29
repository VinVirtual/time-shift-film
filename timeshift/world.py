"""What stands where: the shared data model and the frontages buildings line up on."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Sequence

from .mesh import Mesh

Box = tuple[tuple[float, float, float], tuple[float, float, float]]


@dataclass
class Part:
    name: str
    mesh: str                                              # key into World.meshes


@dataclass
class Thing:
    """One object with a place, a set of eras and its parts from the ground up."""
    key: str
    kind: str
    eras: tuple[int, ...]
    at: tuple[float, float, float]
    turn: float
    parts: list[Part]
    tint: tuple[float, float, float] = (1.0, 1.0, 1.0)
    solids: list[Box] | None = None                        # own boxes for the clearance check
    centre: tuple[float, float] | None = None              # where it counts as standing, for the change
    floats: bool = False
    scale: float = 1.0
    mover: "Mover | None" = None

    @property
    def spot(self) -> tuple[float, float]:
        return self.centre or (self.at[0], self.at[1])


@dataclass
class Mover:
    path: list[tuple[float, float, float]]
    speed: float                                           # metres a second
    offset: float = 0.0                                    # metres along the path at time 0
    closed: bool = False


@dataclass
class Front:
    """A line that buildings stand on. x runs along it, y into the lots."""
    x: float
    y: float
    turn: float
    length: float

    def place(self, along: float, out: float) -> tuple[float, float]:
        """A spot this far along the line and this far out into the street."""
        c, s = math.cos(self.turn), math.sin(self.turn)
        return (self.x + along * c + out * s, self.y + along * s - out * c)

    def gap(self, x: float, y: float) -> float:
        """Distance from a spot to the line."""
        c, s = math.cos(self.turn), math.sin(self.turn)
        dx, dy = x - self.x, y - self.y
        a = min(self.length, max(0.0, dx * c + dy * s))
        return math.hypot(dx - a * c, dy - a * s)


@dataclass
class Ground:
    x0: float
    x1: float
    y0: float
    y1: float
    z: float = 0.0
    step: float = 1.0


@dataclass
class World:
    meshes: dict[str, Mesh] = field(default_factory=dict)
    things: list[Thing] = field(default_factory=list)
    fronts: list[Front] = field(default_factory=list)
    grounds: list[Ground] = field(default_factory=list)
    walls: Mesh | None = None                              # quay walls: always there
    water: Ground | None = None
    lanes: dict[str, dict] = field(default_factory=dict)
    radius: float = 100.0

    def band(self, x: float, y: float) -> float:
        """Distance to the nearest building line."""
        return min((f.gap(x, y) for f in self.fronts), default=99.0)


def local_to_world(at: Sequence[float], turn: float, p: Sequence[float]) -> tuple[float, float, float]:
    c, s = math.cos(turn), math.sin(turn)
    return (at[0] + p[0] * c - p[1] * s, at[1] + p[0] * s + p[1] * c, at[2] + p[2])


def world_to_local(at: Sequence[float], turn: float, p: Sequence[float]) -> tuple[float, float, float]:
    c, s = math.cos(turn), math.sin(turn)
    dx, dy = p[0] - at[0], p[1] - at[1]
    return (dx * c + dy * s, -dx * s + dy * c, p[2] - at[2])
