"""Mesh building in plain Python: lists of points, faces and material names.

Local axes for everything that stands on the ground: x along the front, y into
the lot, z up. The front of a building faces -y.
"""

from __future__ import annotations

import math
import random
from typing import Iterable, Sequence


class Mesh:
    def __init__(self) -> None:
        self.verts: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, ...]] = []
        self.mats: list[str] = []
        self.smooth: list[bool] = []

    def __len__(self) -> int:
        return len(self.faces)

    def face(self, points: Iterable[Sequence[float]], mat: str, smooth: bool = False) -> None:
        start = len(self.verts)
        self.verts.extend((float(p[0]), float(p[1]), float(p[2])) for p in points)
        self.faces.append(tuple(range(start, len(self.verts))))
        self.mats.append(mat)
        self.smooth.append(smooth)

    def add(self, verts: Sequence[Sequence[float]], faces: Iterable[Sequence[int]], mat: str,
            smooth: bool = False) -> None:
        start = len(self.verts)
        self.verts.extend((float(p[0]), float(p[1]), float(p[2])) for p in verts)
        for f in faces:
            self.faces.append(tuple(start + i for i in f))
            self.mats.append(mat)
            self.smooth.append(smooth)

    def merge(self, other: "Mesh", at: Sequence[float] = (0, 0, 0), turn: float = 0.0,
              scale: float = 1.0) -> None:
        c, s = math.cos(turn) * scale, math.sin(turn) * scale
        start = len(self.verts)
        self.verts.extend((x * c - y * s + at[0], x * s + y * c + at[1], z * scale + at[2])
                          for x, y, z in other.verts)
        self.faces.extend(tuple(start + i for i in f) for f in other.faces)
        self.mats.extend(other.mats)
        self.smooth.extend(other.smooth)

    def bounds(self) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
        if not self.verts:
            raise ValueError("empty mesh has no size")
        xs, ys, zs = zip(*self.verts)
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))

    # -- solids ----------------------------------------------------------------
    def box(self, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, mat: str,
            skip: str = "") -> None:
        """skip: letters of sides to leave out: f(ront -y) b(ack) l(eft) r(ight) d(own) u(p)."""
        v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
             (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        sides = {"d": (0, 3, 2, 1), "u": (4, 5, 6, 7), "f": (0, 1, 5, 4),
                 "r": (1, 2, 6, 5), "b": (2, 3, 7, 6), "l": (3, 0, 4, 7)}
        self.add(v, [f for k, f in sides.items() if k not in skip], mat)

    def prism(self, outline: Sequence[Sequence[float]], z0: float, z1: float, mat: str,
              side: str | None = None, smooth: bool = False) -> None:
        """Raise an anticlockwise (x, y) outline from z0 to z1."""
        n = len(outline)
        v = [(x, y, z0) for x, y in outline] + [(x, y, z1) for x, y in outline]
        self.add(v, [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))], mat)
        self.add(v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], side or mat, smooth)

    def slab_y(self, outline: Sequence[Sequence[float]], y0: float, y1: float, mat: str) -> None:
        """An upright plate: an (x, z) outline, anticlockwise seen from the front, from y0 back to y1."""
        n = len(outline)
        v = [(x, y0, z) for x, z in outline] + [(x, y1, z) for x, z in outline]
        faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
        faces += [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
        self.add(v, faces, mat)

    def tube(self, a: Sequence[float], b: Sequence[float], r0: float, r1: float, mat: str,
             sides: int = 8, caps: bool = True) -> None:
        d = [b[i] - a[i] for i in range(3)]
        length = math.sqrt(sum(c * c for c in d))
        if length < 1e-9:
            return
        d = [c / length for c in d]
        up = (1.0, 0.0, 0.0) if abs(d[2]) > 0.9 else (0.0, 0.0, 1.0)
        u = _unit(_cross(up, d))
        w = _cross(d, u)
        ring = []
        for centre, r in ((a, r0), (b, r1)):
            for i in range(sides):
                t = math.tau * i / sides
                ring.append(tuple(centre[k] + r * (math.cos(t) * u[k] + math.sin(t) * w[k]) for k in range(3)))
        self.add(ring, [(i, (i + 1) % sides, sides + (i + 1) % sides, sides + i) for i in range(sides)], mat, True)
        if caps:
            self.add(ring, [tuple(range(sides - 1, -1, -1)), tuple(range(sides, 2 * sides))], mat)

    def lathe(self, profile: Sequence[Sequence[float]], mat: str, sides: int = 12,
              at: Sequence[float] = (0, 0, 0), smooth: bool = True) -> None:
        """Spin (radius, z) pairs, listed from the bottom up, round the vertical axis."""
        v = [(at[0] + r * math.cos(math.tau * i / sides), at[1] + r * math.sin(math.tau * i / sides), at[2] + z)
             for r, z in profile for i in range(sides)]
        faces = [(j * sides + i, j * sides + (i + 1) % sides, (j + 1) * sides + (i + 1) % sides, (j + 1) * sides + i)
                 for j in range(len(profile) - 1) for i in range(sides)]
        self.add(v, faces, mat, smooth)

    def loft(self, rings: Sequence[Sequence[Sequence[float]]], mat: str, closed: bool = True,
             smooth: bool = True, caps: bool = False) -> None:
        """Skin between rings that all have the same number of points."""
        n = len(rings[0])
        if any(len(r) != n for r in rings):
            raise ValueError("every ring needs the same number of points")
        v = [p for r in rings for p in r]
        last = n if closed else n - 1
        self.add(v, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
                     for j in range(len(rings) - 1) for i in range(last)], mat, smooth)
        if caps:
            self.add(rings[0], [tuple(range(n - 1, -1, -1))], mat)
            self.add(rings[-1], [tuple(range(n))], mat)

    # -- plants ----------------------------------------------------------------
    def leaves(self, centre: Sequence[float], radii: Sequence[float], count: int, rng: random.Random,
               size: float = 0.16, mat: str = "leaf") -> None:
        """Loose leaves near the skin of an egg shape."""
        for _ in range(count):
            z = rng.uniform(-1, 1)
            a = rng.uniform(0, math.tau)
            r = math.sqrt(1 - z * z)
            n = (r * math.cos(a), r * math.sin(a), z)
            depth = rng.uniform(0.62, 1.04)
            p = [centre[i] + n[i] * radii[i] * depth for i in range(3)]
            tilt = _unit([n[i] + rng.uniform(-0.8, 0.8) for i in range(3)])
            u = _unit(_cross(tilt, (rng.uniform(-1, 1), rng.uniform(-1, 1), 0.3)))
            w = _cross(tilt, u)
            s = size * rng.uniform(0.6, 1.3)
            self.face([[p[i] + s * u[i] for i in range(3)], [p[i] + s * 0.55 * w[i] for i in range(3)],
                       [p[i] - s * u[i] for i in range(3)], [p[i] - s * 0.55 * w[i] for i in range(3)]], mat, True)


def _cross(a: Sequence[float], b: Sequence[float]) -> tuple[float, float, float]:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(v: Sequence[float]) -> tuple[float, float, float]:
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return (v[0] / n, v[1] / n, v[2] / n)


def rounded(x0: float, x1: float, y0: float, y1: float, r: float, steps: int = 5,
            corners: str = "abcd") -> list[tuple[float, float]]:
    """Anticlockwise rectangle with round corners. a: x0 y0, b: x1 y0, c: x1 y1, d: x0 y1."""
    out: list[tuple[float, float]] = []
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    for key, cx, cy, px, py, start in (("a", x0 + r, y0 + r, x0, y0, math.pi), ("b", x1 - r, y0 + r, x1, y0, 1.5 * math.pi),
                                       ("c", x1 - r, y1 - r, x1, y1, 0.0), ("d", x0 + r, y1 - r, x0, y1, 0.5 * math.pi)):
        if key in corners and r > 0:
            out += [(cx + r * math.cos(start + math.pi / 2 * i / steps), cy + r * math.sin(start + math.pi / 2 * i / steps))
                    for i in range(steps + 1)]
        else:
            out.append((px, py))
    return out


def wall(m: Mesh, x0: float, x1: float, z0: float, z1: float, holes: Sequence[Sequence[float]], mat: str,
         y: float = 0.0, reveal: float = 0.18, reveal_mat: str | None = None) -> None:
    """A front wall at y with a row of openings (x0, x1, z0, z1), left to right."""
    side = reveal_mat or mat
    at = x0
    for a, b, c, d in holes:
        if a < at - 1e-6 or b > x1 + 1e-6 or b <= a or c < z0 - 1e-6 or d > z1 + 1e-6 or d <= c:
            raise ValueError("wall opening is outside the wall or overlaps the one before it")
        if a > at:
            m.face([(at, y, z0), (a, y, z0), (a, y, z1), (at, y, z1)], mat)
        if c > z0:
            m.face([(a, y, z0), (b, y, z0), (b, y, c), (a, y, c)], mat)
        if d < z1:
            m.face([(a, y, d), (b, y, d), (b, y, z1), (a, y, z1)], mat)
        e = y + reveal
        m.face([(a, y, c), (a, e, c), (a, e, d), (a, y, d)], side)
        m.face([(b, y, c), (b, y, d), (b, e, d), (b, e, c)], side)
        m.face([(a, y, d), (a, e, d), (b, e, d), (b, y, d)], side)
        m.face([(a, y, c), (b, y, c), (b, e, c), (a, e, c)], side)
        at = b
    if at < x1:
        m.face([(at, y, z0), (x1, y, z0), (x1, y, z1), (at, y, z1)], mat)
