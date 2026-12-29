"""Things that move: carts, cars, boats and drones, seeded and in code.

Each function returns one Mesh. The front points along +y, so a mover on a path
faces the way it goes. Boats sit with the water line at z = 0.
"""

from __future__ import annotations

import math
import random

from .mesh import Mesh
from .props import person, wheel


def _hull(m: Mesh, length: float, beam: float, deck: float, draught: float, mat: str, bluff: float = 0.5,
          stern: float = 0.75, rail: str = "timber_dark") -> None:
    rings, n = [], 18
    for i in range(n + 1):
        t = i / n
        y = (t - 0.5) * length
        if t > 0.6:
            w = max(0.03, (1 - ((t - 0.6) / 0.4) ** (2.0 + bluff)))
        else:
            w = stern + (1 - stern) * math.sin(math.pi / 2 * min(1.0, t / 0.35))
        half = beam / 2 * w
        top = deck + 0.35 * max(0.0, (t - 0.55) / 0.45) ** 2 + 0.12 * max(0.0, (0.2 - t) / 0.2) ** 2
        rings.append([(-half, y, top), (-half * 0.97, y, top * 0.3), (-half * 0.7, y, -draught * 0.7), (0, y, -draught),
                      (half * 0.7, y, -draught * 0.7), (half * 0.97, y, top * 0.3), (half, y, top)])
    m.loft(rings, mat, False)
    m.face(rings[0], mat)
    for side in (0, 6):
        s = -1 if side == 0 else 1
        m.loft([[(r[side][0], r[side][1], r[side][2] - 0.02), (r[side][0] + s * 0.05, r[side][1], r[side][2] - 0.02),
                 (r[side][0] + s * 0.05, r[side][1], r[side][2] + 0.09), (r[side][0] - s * 0.06, r[side][1], r[side][2] + 0.09)] for r in rings], rail)
    m.loft([[(r[0][0], r[0][1], r[0][2] - 0.22), (r[6][0], r[6][1], r[6][2] - 0.22)] for r in rings], "timber", False, False)


def barge(rng: random.Random) -> Mesh:
    m = Mesh()
    _hull(m, 11.5, 2.9, 0.75, 0.4, "hull")
    m.box(-0.95, 0.95, -4.6, -2.2, 0.5, 1.75, "tint")
    m.slab_y([(-1.1, 1.75), (1.1, 1.75), (1.0, 1.86), (0, 2.0), (-1.0, 1.86)], -4.75, -2.05, "canvas")
    for x in (-0.97, 0.95):
        for y in (-4.1, -3.1):
            m.box(x, x + 0.02, y, y + 0.55, 1.05, 1.5, "glass")
    for i in range(7):                                     # cargo under canvas
        y = -1.6 + i * 0.75
        m.lathe([(0.55, 0), (0.62, 0.3), (0.4, 0.62), (0.0, 0.7)], "canvas", 10, (rng.uniform(-0.4, 0.4), y, 0.5))
    m.tube((0, 3.6, 0.5), (0, 3.6, 1.5), 0.05, 0.05, "timber", 6)
    m.tube((0, 5.0, 1.45), (0, -2.0, 1.95), 0.08, 0.05, "timber", 8)     # the mast is down, for the bridges
    m.tube((0, 3.4, 1.72), (0, -1.6, 2.04), 0.15, 0.11, "canvas", 8)
    m.merge(person(rng, "old"), (0.5, -5.1, 0.5), 0.4)
    m.lathe([(0.08, 0), (0.08, 0.7), (0.13, 0.72), (0.12, 0.85)], "metal_dark", 8, (0.55, -2.8, 1.8))
    return m


def rowboat(rng: random.Random) -> Mesh:
    m = Mesh()
    _hull(m, 4.4, 1.45, 0.45, 0.2, "tint", 0.2, 0.7)
    for y in (-1.2, 0.1, 1.1):
        m.box(-0.62, 0.62, y, y + 0.25, 0.3, 0.35, "timber")
    for s in (-1, 1):
        m.tube((s * 0.3, 0.2, 0.62), (s * 2.0, -0.4, 0.0), 0.025, 0.025, "timber", 6)
    m.merge(person(rng, "old"), (0, 0.2, 0.02), math.pi, 0.8)
    return m


def tourboat(rng: random.Random) -> Mesh:
    m = Mesh()
    _hull(m, 13.0, 3.1, 0.7, 0.35, "white", 1.0, 0.85, "tint")
    m.box(-1.25, 1.25, -5.3, 3.4, 0.5, 0.95, "white")
    m.box(-1.2, 1.2, -5.2, 3.3, 0.95, 1.85, "glass_clear", "ud")
    m.box(-1.3, 1.3, -5.4, 3.5, 1.85, 1.95, "white")
    for i in range(8):
        y = -5.25 + i * 1.22
        for x in (-1.23, 1.17):
            m.box(x, x + 0.06, y, y + 0.06, 0.95, 1.85, "metal_dark", "ud")
    for i in range(6):
        for x in (-0.65, 0.65):
            m.box(x - 0.35, x + 0.35, -4.6 + i * 1.25, -4.2 + i * 1.25, 0.5, 1.2, "tint")
            if rng.random() < 0.6:
                m.merge(person(rng, "new"), (x, -4.5 + i * 1.25, 0.2), math.pi, 0.78)
    m.tube((-0.9, 5.6, 0.8), (-0.9, 5.6, 1.6), 0.02, 0.02, "metal", 5)
    return m


def ferry(rng: random.Random) -> Mesh:
    """A quiet electric boat with a planted roof."""
    m = Mesh()
    for x in (-1.15, 1.15):                                # two slim hulls
        part = Mesh()
        _hull(part, 11.0, 0.95, 0.45, 0.35, "white", 0.4, 0.5, "white")
        m.merge(part, (x, 0, 0))
    m.box(-1.6, 1.6, -4.4, 3.6, 0.42, 0.56, "timber")
    ring = []
    for y, s in ((-4.1, 0.82), (-3.4, 1.0), (2.2, 1.0), (3.3, 0.72)):
        ring.append([(x * s, y, 0.56 + z * (0.9 + 0.1 * s)) for x, z in ((-1.4, 0), (-1.5, 0.9), (-1.15, 1.7), (1.15, 1.7), (1.5, 0.9), (1.4, 0))])
    m.loft(ring, "glass_clear", False, False)
    for r in ring[1:3]:
        for a, b in zip(r, r[1:]):
            m.tube(a, b, 0.05, 0.05, "timber", 6)
    m.box(-1.2, 1.2, -3.6, 2.3, 2.2, 2.3, "timber")
    for i in range(3):
        m.box(-1.05, 1.05, -3.4 + i * 1.1, -2.4 + i * 1.1, 2.31, 2.35, "solar")
    for i in range(4):
        m.leaves((rng.uniform(-0.5, 0.5), 0.2 + i * 0.55, 2.45), (0.6, 0.4, 0.25), 60, rng, 0.09)
    for i in range(4):
        m.box(-1.0, -0.4, -3.2 + i * 1.3, -2.8 + i * 1.3, 0.56, 1.05, "tint")
        m.box(0.4, 1.0, -3.2 + i * 1.3, -2.8 + i * 1.3, 0.56, 1.05, "tint")
        if rng.random() < 0.7:
            m.merge(person(rng, "new"), (-0.7, -3.1 + i * 1.3, 0.15), math.pi, 0.78)
    return m


def car(rng: random.Random, van: bool = False) -> Mesh:
    m = Mesh()
    length, half = (5.0, 0.95) if van else (4.2, 0.88)
    if van:
        shape = [(-2.5, 0.35), (2.35, 0.35), (2.5, 0.6), (2.45, 1.0), (1.75, 1.2), (1.15, 1.98), (0.9, 2.08), (-2.4, 2.08), (-2.5, 1.9)]
        glass = [(1.68, 1.24), (1.12, 1.92), (0.35, 1.92), (0.35, 1.24)]
    else:
        shape = [(-2.1, 0.35), (2.0, 0.32), (2.1, 0.55), (2.0, 0.78), (1.15, 0.95), (0.45, 1.4), (0.1, 1.46), (-1.1, 1.46),
                 (-1.55, 1.38), (-2.0, 0.95), (-2.12, 0.7)]
        glass = [(1.05, 0.96), (0.42, 1.36), (-1.1, 1.38), (-1.62, 0.96)]
    belt = 1.2 if van else 0.95

    def across(z: float) -> float:
        return half - 0.05 - max(0.0, z - belt) * (0.12 if van else 0.34) - (0.06 if z < 0.4 else 0.0)

    rings = []
    for k, inset in ((-1, 0.06), (-1, 0.0), (1, 0.0), (1, 0.06)):
        cy, cz = 0.0, 0.8
        rings.append([(k * (across(z) + (0.05 if not inset else 0.0)), y - (y - cy) * inset * 0.4, z - (z - cz) * inset * 0.6) for y, z in shape])
    m.loft(rings, "tint", True, False)
    m.face(rings[0][::-1], "tint")
    m.face(rings[-1], "tint")
    for k in (-1, 1):
        m.face([(k * (across(z) + 0.012), y, z) for y, z in glass], "glass")
        x = k * (across(1.1) + 0.02)
        m.box(min(x, x * 0.98), max(x, x * 0.98), -0.32, -0.25, glass[0][1], glass[1][1], "tint")
    front = (shape[4], shape[5])
    rear = (shape[-1], shape[-1]) if van else (shape[8], shape[9])
    for (ya, za), (yb, zb), d in ((*front, 0.02), (*rear, -0.02)):
        if abs(za - zb) > 0.1:
            wa, wb = across(za) - 0.08, across(zb) - 0.1
            m.face([(-wa, ya + d, za + 0.02), (wa, ya + d, za + 0.02), (wb, yb + d, zb + 0.02), (-wb, yb + d, zb + 0.02)], "glass")
    y1 = shape[2][0]
    for k in (-1, 1):
        m.box(min(k * 0.45, k * 0.78), max(k * 0.45, k * 0.78), y1 - 0.12, y1 + 0.01, 0.58, 0.74, "lamp")
        m.box(min(k * 0.5, k * 0.78), max(k * 0.5, k * 0.78), shape[0][0] - 0.03, shape[0][0] + 0.1, 0.72, 0.86, "red")
    m.box(-0.4, 0.4, y1 - 0.1, y1 + 0.015, 0.38, 0.5, "rubber")
    wheelbase = length * 0.31
    for y in (-wheelbase, wheelbase):
        for x in (-half - 0.0, half - 0.2):
            wheel(m, x, y, 0.33, 0.33, 0.2)
    return m


def van(rng: random.Random) -> Mesh:
    return car(rng, True)


def cart(rng: random.Random) -> Mesh:
    """A steam wagon, slow and tall."""
    m = Mesh()
    m.box(-0.85, 0.85, -2.4, 1.0, 0.85, 0.97, "timber_dark")
    for x in (-0.85, 0.8):
        m.box(x, x + 0.05, -2.4, 0.2, 0.97, 1.5, "tint")
    m.box(-0.85, 0.85, -2.4, -2.35, 0.97, 1.5, "tint")
    for i in range(4):
        m.lathe([(0.3, 0), (0.42, 0.2), (0.35, 0.55), (0.1, 0.72)], "canvas", 9, (rng.uniform(-0.35, 0.35), -2.0 + i * 0.6, 0.97))
    m.lathe([(0.42, 0), (0.42, 1.0), (0.3, 1.15), (0.12, 1.2), (0.1, 1.9), (0.17, 1.95), (0.17, 2.05)], "metal_dark", 16, (0, 1.55, 0.7))
    m.lathe([(0.435, 0.0), (0.435, 0.05)], "bronze", 16, (0, 1.55, 1.3))
    m.box(-0.8, 0.8, 0.45, 1.6, 2.4, 2.46, "canvas")
    for x in (-0.75, 0.72):
        for y in (0.5, 1.5):
            m.box(x, x + 0.03, y, y + 0.03, 0.97, 2.4, "metal_dark")
    for y, r in ((-1.5, 0.6), (1.3, 0.5)):
        for x in (-1.0, 0.9):
            wheel(m, x, y, r, r, 0.1, "timber_dark", 10)
    m.merge(person(rng, "old"), (0.3, 0.75, 0.75), math.pi, 0.85)
    return m


def drone(rng: random.Random) -> Mesh:
    """A parcel drone with four guarded rotors."""
    m = Mesh()
    m.lathe([(0.0, -0.1), (0.26, -0.06), (0.32, 0.02), (0.2, 0.12), (0.0, 0.15)], "white", 16)
    m.box(-0.2, 0.2, -0.24, 0.24, -0.46, -0.12, "timber")
    m.box(-0.205, 0.205, -0.03, 0.03, -0.465, -0.115, "tint")
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = (sx * 0.62, sy * 0.62, 0.08)
            m.tube((sx * 0.18, sy * 0.18, 0.02), c, 0.03, 0.025, "white", 6)
            ring = [[(c[0] + (0.4 + dr) * math.cos(math.tau * i / 20), c[1] + (0.4 + dr) * math.sin(math.tau * i / 20), c[2] + dz)
                     for dr, dz in ((0, 0), (0.03, 0), (0.03, 0.09), (0, 0.09))] for i in range(21)]
            m.loft(ring, "white", True, False)
            m.lathe([(0.0, 0.05), (0.38, 0.05)], "rotor", 16, c)
    return m


def bird(rng: random.Random) -> Mesh:
    m = Mesh()
    m.lathe([(0.0, -0.05), (0.05, 0.0), (0.0, 0.05)], "white", 6)
    for s in (-1, 1):
        lift = rng.uniform(0.05, 0.3)
        m.face([(0, -0.09, 0), (0, 0.1, 0), (s * 0.35, 0.08, lift), (s * 0.75, -0.1, lift * 0.8), (s * 0.35, -0.08, lift)], "white")
    return m
