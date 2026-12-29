"""Street furniture, trees and people, seeded and in code.

Every function takes a random.Random and returns one Mesh standing on z = 0,
centred on x = 0, y = 0, facing -y.
"""

from __future__ import annotations

import math
import random

from .mesh import Mesh, rounded


def gas_lamp(rng: random.Random) -> Mesh:
    m = Mesh()
    m.lathe([(0.17, 0), (0.17, 0.25), (0.1, 0.32), (0.085, 0.9), (0.055, 1.0), (0.045, 3.1), (0.07, 3.16), (0.05, 3.25)], "metal_dark", 12)
    m.box(-0.32, 0.32, -0.02, 0.02, 2.85, 2.89, "metal_dark")
    for (r0, z0), (r1, z1), mat in (((0.11, 3.27), (0.2, 3.75), "lamp"),):
        m.lathe([(r0, z0), (r1, z1)], mat, 4, smooth=False)
    m.lathe([(0.24, 3.75), (0.12, 3.95), (0.05, 4.0), (0.03, 4.12)], "metal_dark", 4, smooth=False)
    for i in range(4):
        a = math.tau * i / 4
        m.tube((0.115 * math.cos(a), 0.115 * math.sin(a), 3.25), (0.205 * math.cos(a), 0.205 * math.sin(a), 3.76), 0.012, 0.012, "metal_dark", 4)
    return m


def street_lamp(rng: random.Random) -> Mesh:
    m = Mesh()
    m.lathe([(0.12, 0), (0.12, 0.8), (0.07, 0.86), (0.05, 6.4)], "metal", 10)
    m.tube((0, 0, 6.35), (0, -1.3, 6.65), 0.045, 0.035, "metal", 8)
    m.box(-0.13, 0.13, -1.9, -1.2, 6.6, 6.7, "metal")
    m.box(-0.1, 0.1, -1.86, -1.3, 6.585, 6.6, "lamp")
    return m


def garden_lamp(rng: random.Random) -> Mesh:
    m = Mesh()
    pts = [(0.0, 0.0, 0.0), (0.0, 0.05, 1.4), (0.0, 0.0, 2.6), (0.0, -0.35, 3.3), (0.0, -0.8, 3.45)]
    for a, b in zip(pts, pts[1:]):
        m.tube(a, b, 0.06, 0.055, "timber", 8, False)
    m.lathe([(0.0, 0.0), (0.2, 0.0), (0.24, 0.06), (0.05, 0.14)], "timber", 14, (0, -0.8, 3.36))
    m.lathe([(0.0, 0.0), (0.18, 0.0)], "lamp", 14, (0, -0.8, 3.355))
    return m


def tree(rng: random.Random, height: float = 7.0, spread: float = 2.3, leaves: int = 2600, leaf: str = "leaf") -> Mesh:
    m = Mesh()
    trunk = height * 0.36
    lean = rng.uniform(-0.15, 0.15)
    m.tube((0, 0, 0), (lean, 0, trunk), height * 0.026, height * 0.019, "bark", 9, False)
    top = (lean, 0.0, trunk)
    n = rng.randint(7, 9)
    for i in range(n):
        a = math.tau * i / n + rng.uniform(-0.3, 0.3)
        r = spread * (0.28 if i % 3 == 0 else 0.62) * rng.uniform(0.85, 1.15)
        z = trunk + (height - trunk) * (0.78 if i % 3 == 0 else rng.uniform(0.3, 0.62))
        tip = (lean + r * math.cos(a), r * math.sin(a), z)
        m.tube(top, tip, height * 0.012, height * 0.004, "bark", 6, False)
        size = spread * rng.uniform(0.42, 0.6)
        m.leaves(tip, (size, size, size * 0.8), leaves // n, rng, 0.17, leaf)
    return m


def shrub(rng: random.Random) -> Mesh:
    m = Mesh()
    for _ in range(3):
        r = rng.uniform(0.35, 0.6)
        m.leaves((rng.uniform(-0.5, 0.5), rng.uniform(-0.3, 0.3), r * 0.7), (r, r, r * 0.8), 130, rng, 0.11)
    m.leaves((0, 0, 0.7), (0.8, 0.5, 0.35), 26, rng, 0.07, "flower")
    return m


def reeds(rng: random.Random) -> Mesh:
    m = Mesh()
    for _ in range(90):
        x, y, h = rng.gauss(0, 0.9), rng.gauss(0, 0.28), rng.uniform(0.7, 1.7)
        dx, dy, a = rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, math.pi)
        c, s = 0.028 * math.cos(a), 0.028 * math.sin(a)
        m.face([(x - c, y - s, -0.3), (x + c, y + s, -0.3), (x + dx * 0.4 + c, y + dy * 0.4 + s, h * 0.6), (x + dx * 0.4 - c, y + dy * 0.4 - s, h * 0.6)], "leaf", True)
        m.face([(x + dx * 0.4 - c, y + dy * 0.4 - s, h * 0.6), (x + dx * 0.4 + c, y + dy * 0.4 + s, h * 0.6), (x + dx, y + dy, h)], "leaf", True)
    for _ in range(14):
        x, y, r = rng.uniform(-2.2, 2.2), rng.uniform(-1.4, 0.2), rng.uniform(0.14, 0.32)
        a0 = rng.uniform(0, math.tau)
        m.face([(x, y, 0.02)] + [(x + r * math.cos(a0 + 5.6 * i / 9), y + r * math.sin(a0 + 5.6 * i / 9), 0.02) for i in range(10)], "leaf", False)
    return m


def bench(rng: random.Random, mat: str = "timber") -> Mesh:
    m = Mesh()
    for i in range(4):
        m.box(-0.85, 0.85, -0.24 + i * 0.12, -0.14 + i * 0.12, 0.42, 0.46, mat)
    for i in range(3):
        m.box(-0.85, 0.85, 0.25 + i * 0.03, 0.28 + i * 0.03, 0.56 + i * 0.14, 0.67 + i * 0.14, mat)
    for x in (-0.7, 0.66):
        m.box(x, x + 0.05, -0.22, 0.24, 0.36, 0.42, "metal_dark")
        m.box(x, x + 0.05, -0.2, -0.14, 0, 0.36, "metal_dark")
        m.box(x, x + 0.05, 0.2, 0.27, 0, 0.95, "metal_dark")
    return m


def bollard(rng: random.Random) -> Mesh:
    m = Mesh()
    m.lathe([(0.17, 0), (0.15, 0.1), (0.12, 0.42), (0.19, 0.5), (0.19, 0.58), (0.08, 0.64), (0, 0.65)], "metal_dark", 12)
    return m


def cargo(rng: random.Random) -> Mesh:
    m = Mesh()
    for _ in range(rng.randint(2, 4)):
        x, y = rng.uniform(-1.0, 1.0), rng.uniform(-0.5, 0.5)
        if rng.random() < 0.5:
            m.lathe([(0.24, 0), (0.31, 0.2), (0.33, 0.42), (0.31, 0.64), (0.24, 0.84), (0.0, 0.83)], "timber_dark", 14, (x, y, 0))
            for z, r in ((0.12, 0.29), (0.3, 0.33), (0.54, 0.33), (0.72, 0.29)):
                m.lathe([(r, 0), (r + 0.008, 0.02), (r, 0.05)], "metal_dark", 14, (x, y, z))
        else:
            s, top = rng.uniform(0.35, 0.5), rng.uniform(0.5, 0.8)
            m.box(x - s, x + s, y - s, y + s, 0.05, top, "timber")
            for z in (0.05, top - 0.12):
                m.box(x - s - 0.02, x + s + 0.02, y - s - 0.02, y + s + 0.02, z, z + 0.09, "timber_dark")
    for _ in range(2):
        x, y = rng.uniform(-0.9, 0.9), rng.uniform(-0.6, 0.6)
        m.lathe([(0.2, 0), (0.33, 0.12), (0.34, 0.32), (0.2, 0.55), (0.08, 0.62), (0.13, 0.72)], "canvas", 9, (x, y, 0))
    return m


def handcart(rng: random.Random) -> Mesh:
    m = Mesh()
    m.box(-0.5, 0.5, -0.9, 0.9, 0.62, 0.68, "timber")
    for x in (-0.5, 0.46):
        m.box(x, x + 0.04, -0.9, 0.9, 0.68, 0.95, "tint")
    for y in (-0.9, 0.86):
        m.box(-0.5, 0.5, y, y + 0.04, 0.68, 0.95, "tint")
    for x in (-0.6, 0.56):
        wheel(m, x, 0.1, 0.5, 0.5, 0.05, "timber_dark", spokes=8)
        m.box(x + 0.02, x + 0.06, -2.0, -0.6, 0.68, 0.74, "timber_dark")
    m.tube((-0.6, 0.1, 0.5), (0.6, 0.1, 0.5), 0.03, 0.03, "metal_dark", 6)
    m.lathe([(0.3, 0), (0.42, 0.15), (0.36, 0.4), (0.12, 0.55)], "canvas", 10, (0, 0.3, 0.68))
    m.lathe([(0.26, 0), (0.38, 0.13), (0.3, 0.36), (0.1, 0.5)], "canvas", 10, (0.05, -0.4, 0.68))
    return m


def wheel(m: Mesh, x: float, y: float, z: float, r: float, w: float, mat: str = "rubber", spokes: int = 0) -> None:
    n = 18
    outer = [(x, y + r * math.cos(math.tau * i / n), z + r * math.sin(math.tau * i / n)) for i in range(n)]
    k = 0.86 if spokes else 0.62
    inner = [(x, y + r * k * math.cos(math.tau * i / n), z + r * k * math.sin(math.tau * i / n)) for i in range(n)]

    def shift(ring: list, d: float) -> list:
        return [(p[0] + d, p[1], p[2]) for p in ring]

    m.loft([inner, outer, shift(outer, w), shift(inner, w), inner], mat, True, False)
    if spokes:
        for i in range(spokes):
            a = math.tau * i / spokes
            m.tube((x + w / 2, y, z), (x + w / 2, y + r * k * math.cos(a), z + r * k * math.sin(a)), 0.022, 0.018, mat, 5, False)
        m.tube((x - 0.03, y, z), (x + w + 0.03, y, z), 0.07, 0.07, mat, 8)
    else:
        for d in (0.02, w - 0.02):
            m.face(shift(inner, d), "metal")


def person(rng: random.Random, look: str = "old") -> Mesh:
    """A small standing figure for scale: a coat, a head, no face."""
    m = Mesh()
    h = rng.uniform(0.94, 1.06)
    skirt = rng.random() < 0.5
    if look == "old" and skirt:
        m.lathe([(0.3, 0.02), (0.24, 0.5), (0.15, 0.95), (0.19, 1.25), (0.17, 1.42), (0.06, 1.5)], "cloth", 12)
    else:
        for x in (-0.09, 0.09):
            m.tube((x, 0.02, 0.05), (x * 0.9, 0, 0.85), 0.065, 0.085, "cloth_dark", 7)
            m.box(x - 0.05, x + 0.05, -0.16, 0.1, 0, 0.09, "rubber")
        low = 0.55 if look == "old" else 0.78
        m.lathe([(0.2, low), (0.17, 1.0), (0.21, 1.3), (0.18, 1.43), (0.06, 1.5)], "cloth", 12)
    for s in (-1, 1):
        m.tube((s * 0.2, 0, 1.38), (s * 0.26, -0.05, 1.1), 0.055, 0.048, "cloth", 7)
        m.tube((s * 0.26, -0.05, 1.1), (s * 0.18, -0.2, 0.9), 0.045, 0.035, "cloth", 7)
    m.lathe([(0.05, 1.46), (0.055, 1.54), (0.1, 1.6), (0.115, 1.68), (0.09, 1.77), (0.0, 1.8)], "skin", 12)
    if look == "old":
        m.lathe([(0.2, 1.72), (0.2, 1.735), (0.12, 1.74), (0.12, 1.86), (0.0, 1.87)], "cloth_dark", 14)
    else:
        m.lathe([(0.118, 1.68), (0.12, 1.75), (0.08, 1.81), (0.0, 1.83)], "cloth_dark", 12)
    m.verts = [(x, y, z * h) for x, y, z in m.verts]
    return m


def cafe(rng: random.Random) -> Mesh:
    m = Mesh()
    m.lathe([(0.03, 0), (0.03, 2.5)], "metal_dark", 8)
    n = 8
    for i in range(n):
        a, b = math.tau * i / n, math.tau * (i + 1) / n
        pa, pb = (1.5 * math.cos(a), 1.5 * math.sin(a), 2.15), (1.5 * math.cos(b), 1.5 * math.sin(b), 2.15)
        mat = "tint" if i % 2 else "canvas"
        m.face([pa, pb, (0, 0, 2.62)], mat)
        m.face([(pa[0], pa[1], 1.98), (pb[0], pb[1], 1.98), pb, pa], mat)
    m.lathe([(0.0, 0.72), (0.42, 0.72), (0.42, 0.75), (0.0, 0.75)], "timber", 18)
    for i in range(3):
        a = math.tau * i / 3 + 0.4
        x, y = 0.85 * math.cos(a), 0.85 * math.sin(a)
        m.box(x - 0.2, x + 0.2, y - 0.2, y + 0.2, 0.44, 0.48, "timber")
        for dx in (-0.18, 0.15):
            for dy in (-0.18, 0.15):
                m.box(x + dx, x + dx + 0.03, y + dy, y + dy + 0.03, 0, 0.44, "metal_dark")
        bx, by = 0.21 * math.cos(a), 0.21 * math.sin(a)
        m.box(x + bx - 0.16, x + bx + 0.16, y + by - 0.02, y + by + 0.02, 0.48, 0.85, "timber")
    return m


def bed(rng: random.Random) -> Mesh:
    """A raised planting bed."""
    m = Mesh()
    m.prism(rounded(-1.6, 1.6, -0.55, 0.55, 0.5), 0, 0.42, "timber")
    m.prism(rounded(-1.5, 1.5, -0.46, 0.46, 0.42), 0.4, 0.44, "soil")
    for i in range(6):
        x = -1.2 + i * 0.48
        r = rng.uniform(0.28, 0.5)
        m.leaves((x, rng.uniform(-0.1, 0.1), 0.42 + r * 0.6), (r, 0.42, r), 90, rng, 0.1)
        m.leaves((x, 0, 0.55 + r), (r, 0.35, r * 0.4), 10, rng, 0.06, "flower")
    return m


def smokestack(rng: random.Random) -> Mesh:
    m = Mesh()
    h = rng.uniform(24, 34)
    m.box(-3.5, 3.5, -3.5, 3.5, 0, 7, "brick")
    m.lathe([(1.7, 0), (1.05, h - 1.4), (1.3, h - 1.2), (1.3, h - 0.3), (1.1, h)], "brick", 20)
    return m


def block(rng: random.Random, look: str = "old") -> Mesh:
    """Plain building for the second row, seen over the roofs."""
    m = Mesh()
    w, d = rng.uniform(9, 14), rng.uniform(8, 11)
    if look == "old":
        h = rng.uniform(9, 13)
        m.box(-w / 2, w / 2, -d / 2, d / 2, 0, h, "brick", "d")
        r = rng.uniform(2.5, 4)
        m.slab_y([(-w / 2 - 0.2, h), (w / 2 + 0.2, h), (0, h + r)], -d / 2, d / 2, "tile")
        return m
    h = rng.uniform(17, 27) if look == "new" else rng.uniform(17, 25)
    mat = rng.choice(("plaster", "concrete", "panel")) if look == "new" else "timber"
    m.box(-w / 2, w / 2, -d / 2, d / 2, 0, h, mat, "d")
    z = 3.0
    while z < h - 2:
        m.box(-w / 2 + 0.4, w / 2 - 0.4, -d / 2 - 0.05, d / 2 + 0.05, z, z + 1.7, "glass", "ud")
        m.box(-w / 2 - 0.05, w / 2 + 0.05, -d / 2 + 0.4, d / 2 - 0.4, z, z + 1.7, "glass", "ud")
        for i in range(6):
            x = -w / 2 + 0.4 + (w - 0.8) * i / 5
            m.box(x - 0.18, x + 0.18, -d / 2 - 0.12, d / 2 + 0.12, z, z + 1.7, mat, "ud")
        if look == "green":
            for y in (-d / 2 - 0.5, d / 2 + 0.5):
                m.box(-w / 2, w / 2, min(y, y * 0.9), max(y, y * 0.9), z - 0.5, z - 0.2, "timber")
                for _ in range(4):
                    m.leaves((rng.uniform(-w / 2 + 1, w / 2 - 1), y, z + 0.1), (1.3, 0.6, 0.6), 60, rng, 0.24)
        z += 3.2
    if look == "green":
        for _ in range(5):
            m.leaves((rng.uniform(-w / 3, w / 3), rng.uniform(-d / 3, d / 3), h + 1.0), (2.0, 2.0, 1.4), 170, rng, 0.3)
    return m


def turbine(rng: random.Random) -> Mesh:
    """A slim vertical-axis wind turbine."""
    m = Mesh()
    h = rng.uniform(26, 32)
    m.lathe([(0.55, 0), (0.28, h)], "white", 14)
    for i in range(3):
        a = math.tau * i / 3
        ring = []
        for k in range(13):
            t = k / 12
            b = a + (t - 0.5) * 1.5
            r = 2.4 * (0.55 + 0.45 * math.sin(math.pi * t))
            ring.append((r * math.cos(b), r * math.sin(b), h - 8 + 9 * t))
        for p, q in zip(ring, ring[1:]):
            m.tube(p, q, 0.16, 0.16, "white", 6, False)
        for z in (h - 5.6, h - 1.4):
            k = (z - h + 8) / 9
            b = a + (k - 0.5) * 1.5
            r = 2.4 * (0.55 + 0.45 * math.sin(math.pi * k))
            m.tube((0, 0, z), (r * math.cos(b), r * math.sin(b), z), 0.07, 0.07, "white", 6, False)
    return m


def clock_tower(rng: random.Random, height: float = 26.0) -> Mesh:
    """A landmark that stays through every era."""
    m = Mesh()
    s, h = 3.0, height * 0.62
    m.box(-s - 0.35, s + 0.35, -s - 0.35, s + 0.35, 0, 1.2, "stone", "d")
    m.box(-s, s, -s, s, 1.2, h, "brick", "du")
    for x in (-s, s):
        for y in (-s, s):
            for i in range(int(h / 0.9)):
                e = 0.34 if i % 2 else 0.22
                z = 1.2 + i * 0.9
                if z + 0.85 < h:
                    m.box(x - e, x + e, y - e, y + e, z, z + 0.8, "stone")
    for z in (h * 0.36, h * 0.72):
        m.box(-s - 0.18, s + 0.18, -s - 0.18, s + 0.18, z, z + 0.3, "stone")
    for turn in range(4):
        side = Mesh()
        for z in (h * 0.42, h * 0.14):
            side.slab_y([(-0.45, z), (0.45, z), (0.45, z + 2.2), (0.0, z + 2.8), (-0.45, z + 2.2)], -s - 0.03, -s + 0.02, "room")
            side.box(-0.65, 0.65, -s - 0.12, -s, z - 0.2, z, "stone")
        side.slab_y([(1.75 * math.cos(math.tau * i / 28), h - 2.4 + 1.75 * math.sin(math.tau * i / 28)) for i in range(28)], -s - 0.16, -s, "stone")
        side.slab_y([(1.5 * math.cos(math.tau * i / 28), h - 2.4 + 1.5 * math.sin(math.tau * i / 28)) for i in range(28)], -s - 0.2, -s - 0.16, "white")
        for i in range(12):
            a = math.tau * i / 12
            c, d = math.cos(a), math.sin(a)
            side.tube((1.15 * c, -s - 0.21, h - 2.4 + 1.15 * d), (1.38 * c, -s - 0.21, h - 2.4 + 1.38 * d), 0.045, 0.045, "metal_dark", 4)
        side.tube((0, -s - 0.24, h - 2.4), (0.55, -s - 0.24, h - 1.8), 0.07, 0.04, "metal_dark", 5)
        side.tube((0, -s - 0.25, h - 2.4), (-0.35, -s - 0.25, h - 1.25), 0.05, 0.03, "metal_dark", 5)
        m.merge(side, turn=turn * math.pi / 2)
    m.box(-s - 0.4, s + 0.4, -s - 0.4, s + 0.4, h, h + 0.5, "stone")
    for x in (-2.3, 2.3):
        for y in (-2.3, 2.3):
            m.box(x - 0.4, x + 0.4, y - 0.4, y + 0.4, h + 0.5, h + 3.4, "stone", "d")
    m.lathe([(0.3, 0), (0.75, 0.1), (0.62, 0.75), (0.32, 1.1), (0.0, 1.15)], "bronze", 14, (0, 0, h + 1.5))
    m.box(-2.95, 2.95, -2.95, 2.95, h + 3.4, h + 3.8, "stone")
    top = height
    m.lathe([(4.1, h + 3.8), (2.9, h + 4.7), (1.1, h + 4.7 + (top - h - 4.7) * 0.4), (0.12, top)], "copper", 4, smooth=False)
    m.verts[-16:] = [(x * math.cos(math.pi / 4) - y * math.sin(math.pi / 4), x * math.sin(math.pi / 4) + y * math.cos(math.pi / 4), z)
                     for x, y, z in m.verts[-16:]]
    m.lathe([(0.0, 0.0), (0.22, 0.2), (0.0, 0.45)], "bronze", 10, (0, 0, top))
    m.tube((0, 0, top), (0, 0, top + 1.6), 0.04, 0.02, "bronze", 5)
    return m


def fountain(rng: random.Random) -> Mesh:
    m = Mesh()
    m.lathe([(3.0, 0), (3.0, 0.55), (2.8, 0.6), (2.65, 0.55), (2.65, 0.25), (0.0, 0.25)], "stone", 36)
    m.lathe([(0.0, 0.46), (2.66, 0.46)], "pool", 36)
    m.lathe([(0.5, 0.2), (0.3, 0.7), (0.25, 1.5), (1.15, 1.9), (1.2, 2.0), (1.05, 1.98), (0.2, 1.85), (0.16, 2.6), (0.5, 2.8), (0.0, 2.85)], "stone", 24)
    return m


RISE = 2.0                                                 # how far the bridge climbs above the quay


def arch_bridge(rng: random.Random, span: float = 12.0, width: float = 5.0, land: float = 5.0, water: float = -1.6) -> Mesh:
    """A stone bridge across x, over a channel this wide. Its road rises gently to the middle."""
    m = Mesh()
    half, n = span / 2, 20
    reach = half + land

    def road(x: float) -> float:
        return RISE * math.cos(math.pi / 2 * min(1.0, abs(x) / reach)) ** 1.4 + 0.02

    def soffit(x: float) -> float:
        k = min(1.0, abs(x) / (half - 0.3))
        return water - 0.4 + (road(0) - 0.55 - water + 0.4) * math.sqrt(max(0.0, 1 - k * k))

    xs = [-reach + 2 * reach * i / (n * 2) for i in range(n * 2 + 1)]
    for y, flip in ((-width / 2, False), (width / 2, True)):
        for a, b in zip(xs, xs[1:]):
            la = soffit(a) if abs(a) < half - 0.3 else water - 0.4
            lb = soffit(b) if abs(b) < half - 0.3 else water - 0.4
            quad = [(a, y, la), (b, y, lb), (b, y, road(b)), (a, y, road(a))]
            m.face(quad[::-1] if flip else quad, "stonework")
        ring, k = [], 21
        for i in range(k + 1):                             # arch stones
            t = math.pi * i / k
            ring.append(((half - 0.3) * math.cos(t), water - 0.4 + (road(0) - 0.55 - water + 0.4) * math.sin(t)))
        for i in range(k):
            (xa, za), (xb, zb) = ring[i], ring[i + 1]
            ca, cb = 1 + 0.55 / half, 1 + 0.55 / half
            e = -0.06 if not flip else 0.06
            gap = 0.03
            xa2, xb2 = xa + (xb - xa) * gap, xb - (xb - xa) * gap
            za2, zb2 = za + (zb - za) * gap, zb - (zb - za) * gap
            m.face([(xa2, y + e, za2), (xa2 * ca, y + e, za2 + 0.42), (xb2 * cb, y + e, zb2 + 0.42), (xb2, y + e, zb2)], "stone")
    arch = [x for x in xs if abs(x) < half - 0.3]
    m.loft([[(x, -width / 2, soffit(x)), (x, width / 2, soffit(x))] for x in arch], "stonework", False)
    m.loft([[(x, -width / 2, road(x)), (x, width / 2, road(x))] for x in xs], "cobble", False)
    for y0, y1 in ((-width / 2 - 0.1, -width / 2 + 0.25), (width / 2 - 0.25, width / 2 + 0.1)):
        for lo, hi, mat, o in ((0.0, 0.85, "stonework", 0.0), (0.85, 1.02, "stone", 0.06)):
            m.loft([[(x, y0 - o, road(x) + lo), (x, y1 + o, road(x) + lo), (x, y1 + o, road(x) + hi), (x, y0 - o, road(x) + hi)] for x in xs],
                   mat, True, False, True)
    return m


def bridge_solids(span: float = 12.0, width: float = 5.0, land: float = 5.0, water: float = -1.6) -> list[tuple[tuple, tuple]]:
    """Boxes that wrap the bridge but leave the arch open, for the clearance check."""
    half, reach, y = span / 2, span / 2 + land, width / 2 + 0.2
    out = [((-reach, -y, water - 0.4), (-half + 0.3, y, RISE + 0.15)), ((half - 0.3, -y, water - 0.4), (reach, y, RISE + 0.15)),
           ((-half - 0.2, -y, RISE - 0.6), (half + 0.2, y, RISE + 1.1))]
    for i in range(6):                                     # the arch, stepped
        x0, x1 = (half - 0.3) * i / 6, (half - 0.3) * (i + 1) / 6
        z = water - 0.4 + (RISE + 0.02 - 0.55 - water + 0.4) * math.sqrt(1 - ((i + 1) / 6) ** 2)
        if z < RISE - 0.6:
            out += [((x0, -y, z), (x1, y, RISE - 0.6)), ((-x1, -y, z), (-x0, y, RISE - 0.6))]
    return out
