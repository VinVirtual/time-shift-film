"""Seeded buildings in three original designs.

brick   narrow brick houses with gables, sash windows and shutters
modern  flat-roofed blocks with wide windows, balconies and shops
garden  timber frames with planted terraces and a solar roof

Each function returns the parts of one building from the ground up. A part is
(name, Mesh). The change moves parts one after another.
"""

from __future__ import annotations

import math
import random

from .mesh import Mesh, rounded, wall

Parts = list[tuple[str, Mesh]]


def _window(m: Mesh, a: float, b: float, c: float, d: float, rng: random.Random, y: float, *,
            frame: str = "frame", bars: tuple[int, int] = (1, 1), lit: float = 0.15, curtains: float = 0.5,
            width: float = 0.07) -> None:
    """Glass, frame, bars and something dark or lit behind the glass."""
    m.face([(a, y, c), (b, y, c), (b, y, d), (a, y, d)], "glass")
    f, y0, y1 = width, y - 0.05, y - 0.002
    m.box(a, a + f, y0, y1, c, d, frame, "b")
    m.box(b - f, b, y0, y1, c, d, frame, "b")
    m.box(a + f, b - f, y0, y1, c, c + f, frame, "blr")
    m.box(a + f, b - f, y0, y1, d - f, d, frame, "blr")
    for i in range(1, bars[0] + 1):
        x = a + (b - a) * i / (bars[0] + 1)
        m.box(x - f * 0.35, x + f * 0.35, y0 + 0.012, y1, c + f, d - f, frame, "bud")
    for i in range(1, bars[1] + 1):
        z = c + (d - c) * i / (bars[1] + 1)
        m.box(a + f, b - f, y0 + 0.012, y1, z - f * 0.35, z + f * 0.35, frame, "blr")
    back = y + 0.45
    m.face([(a, back, c), (b, back, c), (b, back, d), (a, back, d)], "room_lit" if rng.random() < lit else "room")
    if rng.random() < curtains:
        w = (b - a) * rng.uniform(0.16, 0.34)
        for x0, x1 in ((a, a + w), (b - w, b)):
            m.face([(x0, y + 0.08, c), (x1, y + 0.08, c), (x1, y + 0.08, d), (x0, y + 0.08, d)], "curtain")
    elif rng.random() < 0.35:
        z = d - (d - c) * rng.uniform(0.2, 0.55)
        m.face([(a, y + 0.06, z), (b, y + 0.06, z), (b, y + 0.06, d), (a, y + 0.06, d)], "curtain")


def _shell(m: Mesh, w: float, depth: float, z0: float, z1: float, mat: str) -> None:
    """Side and back walls."""
    m.face([(0, depth, z0), (0, 0, z0), (0, 0, z1), (0, depth, z1)], mat)
    m.face([(w, 0, z0), (w, depth, z0), (w, depth, z1), (w, 0, z1)], mat)
    m.face([(w, depth, z0), (0, depth, z0), (0, depth, z1), (w, depth, z1)], mat)


def _chimney(m: Mesh, x: float, y: float, z0: float, z1: float) -> None:
    m.box(x - 0.45, x + 0.45, y - 0.3, y + 0.3, z0, z1, "brick", "d")
    m.box(x - 0.52, x + 0.52, y - 0.37, y + 0.37, z1 - 0.3, z1 - 0.12, "stone")
    for dx in (-0.24, 0.02, 0.27):
        m.lathe([(0.11, 0), (0.13, 0.08), (0.09, 0.42), (0.11, 0.46)], "terracotta", 8, (x + dx, y, z1))


def brick(w: float, depth: float, rng: random.Random) -> Parts:
    storeys = rng.choice((2, 3, 3, 4))
    bays = max(2, round(w / 2.3))
    gable = rng.choice(("plain", "step", "shoulder", "eaves", "eaves"))
    wall_mat = rng.choice(("brick", "brick", "brick", "limewash"))
    has_shutters = rng.random() < 0.55
    win_w = min(1.25, w / bays * 0.5)
    parts: Parts = []
    z = 0.0
    for s in range(storeys):
        m = Mesh()
        h = 3.5 if s == 0 else 3.1 - 0.15 * s
        door = rng.randrange(bays) if s == 0 else -1
        holes, kinds = [], []
        for i in range(bays):
            cx = w * (i + 0.5) / bays
            if i == door:
                holes.append((cx - 0.6, cx + 0.6, z + 0.12, z + 2.75))
            else:
                holes.append((cx - win_w / 2, cx + win_w / 2, z + 0.85, z + h - 0.55))
            kinds.append(i == door)
        wall(m, 0, w, z, z + h, holes, wall_mat)
        _shell(m, w, depth, z, z + h, wall_mat)
        for (a, b, c, d), is_door in zip(holes, kinds):
            if is_door:
                m.box(a, b, 0.12, 0.2, c, d - 0.5, "tint", "b")
                for px0, px1 in ((a + 0.12, (a + b) / 2 - 0.06), ((a + b) / 2 + 0.06, b - 0.12)):
                    m.box(px0, px1, 0.09, 0.13, c + 0.2, c + 0.95, "tint", "b")
                    m.box(px0, px1, 0.09, 0.13, c + 1.1, d - 0.7, "tint", "b")
                _window(m, a, b, d - 0.46, d, rng, 0.16, bars=(2, 0), curtains=0)
                m.box(a - 0.25, b + 0.25, -0.55, 0.05, z - 0.02, c, "stone")
                m.box(a - 0.18, b + 0.18, -0.12, 0.0, d, d + 0.2, "stone", "b")
            else:
                _window(m, a, b, c, d, rng, 0.14, bars=(1, 3), lit=0.2)
                m.box(a - 0.1, b + 0.1, -0.1, 0.1, c - 0.1, c, "stone", "b")
                m.box(a - 0.12, b + 0.12, -0.03, 0.0, d, d + 0.24, "stone", "b")
                if has_shutters and s < storeys - 1:
                    sw = win_w * 0.48
                    for x0 in (a - sw - 0.03, b + 0.03):
                        m.box(x0, x0 + sw, -0.06, -0.01, c, d, "tint", "b")
                        for k in range(1, 3):
                            zz = c + (d - c) * k / 3
                            m.box(x0 + 0.04, x0 + sw - 0.04, -0.085, -0.06, zz - 0.04, zz + 0.04, "tint", "b")
        if s == 0:
            m.box(-0.0, w, -0.05, 0.0, z, z + 0.55, "stone", "b") if door < 0 else [
                m.box(x0, x1, -0.05, 0.0, z, z + 0.55, "stone", "b")
                for x0, x1 in ((0, holes[door][0] - 0.25), (holes[door][1] + 0.25, w)) if x1 > x0]
        m.box(0, w, -0.07, 0.0, z + h - 0.12, z + h, "stone", "b")
        z += h
        parts.append((f"storey{s}", m))
    parts.append(("roof", _brick_roof(w, depth, z, gable, wall_mat, rng)))
    return parts


def _brick_roof(w: float, depth: float, z: float, gable: str, wall_mat: str, rng: random.Random) -> Mesh:
    m = Mesh()
    tile = rng.choice(("tile", "tile", "slate"))
    if gable == "eaves":
        rise = min(depth * 0.42, 3.6)
        mid = depth / 2
        m.box(-0.05, w + 0.05, -0.35, 0.05, z, z + 0.28, "frame")
        for i in range(int(w / 0.7)):
            m.box(0.25 + i * 0.7, 0.37 + i * 0.7, -0.3, 0.0, z - 0.18, z, "frame", "bu")
        for y0, y1 in ((-0.3, mid), (depth + 0.3, mid)):
            v = [(-0.05, y0, z + 0.25), (w + 0.05, y0, z + 0.25), (w + 0.05, y1, z + rise), (-0.05, y1, z + rise)]
            m.face(v if y0 < y1 else v[::-1], tile)
        for x in (0.0, w):
            tri = [(x, 0, z), (x, depth, z), (x, mid, z + rise - 0.05)]
            m.face(tri if x else tri[::-1], wall_mat)
        m.tube((-0.05, mid, z + rise), (w + 0.05, mid, z + rise), 0.12, 0.12, tile, 8)
        n = 1 if w < 6.5 else 2
        for i in range(n):
            cx = w * (i + 0.5) / n
            y0, base, top = 0.55, z + 0.5, z + 2.1
            wall(m, cx - 0.75, cx + 0.75, base, top, [(cx - 0.5, cx + 0.5, base + 0.35, top - 0.2)], "frame", y0, 0.1)
            _window(m, cx - 0.5, cx + 0.5, base + 0.35, top - 0.2, rng, y0 + 0.09, bars=(1, 1))
            back = mid * (top - z) / rise
            for x in (cx - 0.75, cx + 0.75):
                m.face([(x, y0, base), (x, back, top), (x, y0, top)], tile)
            m.slab_y([(cx - 0.95, top), (cx + 0.95, top), (cx, top + 0.6)], y0 - 0.15, back + 0.4, tile)
        _chimney(m, rng.choice((0.6, w - 0.6)), mid, z + rise - 0.9, z + rise + 1.3)
        return m
    rise = w * rng.uniform(0.62, 0.78)
    mid = w / 2
    if gable == "step":
        steps = 4
        outline = [(0, z), (w, z)]
        for i in range(steps):
            x = w - i * (mid - 0.55) / steps
            outline += [(x, z + (i + 1) * rise / steps + 0.35), (x - (mid - 0.55) / steps, z + (i + 1) * rise / steps + 0.35)]
        outline += [(w - x, zz) for x, zz in reversed(outline[2:])]
    elif gable == "shoulder":
        curve = [(w - 0.35 - (mid - 1.15) * (1 - math.cos(t)), z + 0.7 + (rise - 0.7) * math.sin(t))
                 for t in (math.pi / 2 * i / 7 for i in range(8))]
        outline = [(0, z), (w, z), (w, z + 0.7), *curve, (mid + 0.75, z + rise + 0.55), (mid, z + rise + 1.0)]
        outline += [(w - x, zz) for x, zz in reversed(outline[2:-1])]
    else:
        outline = [(0, z), (w, z), (w, z + 0.35), (mid, z + rise + 0.4), (0, z + 0.35)]
    m.slab_y(outline, 0.0, 0.32, wall_mat)
    top = outline[2:]
    for (xa, za), (xb, zb) in zip(top, top[1:]):          # stone coping along the gable
        dx, dz = xb - xa, zb - za
        n = math.hypot(dx, dz)
        if n > 0.05:
            m.slab_y([(xa, za), (xa + 0.0, za), (xb, zb), (xb - dz / n * -0.13, zb + abs(dx) / n * 0.13 + 0.02),
                      (xa - dz / n * -0.13, za + abs(dx) / n * 0.13 + 0.02)][1:], -0.08, 0.4, "stone")
    for side in (0, 1):
        x = 0.0 if side == 0 else w
        v = [(x, 0.3, z), (mid, 0.3, z + rise), (mid, depth, z + rise), (x, depth, z)]
        m.face(v if side == 0 else v[::-1], tile)
    m.face([(w, depth, z), (0, depth, z), (mid, depth, z + rise)], wall_mat)
    hz = z + rise * 0.18
    _loft = (mid - 0.5, mid + 0.5, hz, hz + 1.5)
    m.box(_loft[0] - 0.09, _loft[1] + 0.09, -0.05, 0.0, _loft[2] - 0.09, _loft[3] + 0.09, "stone", "b")
    m.box(_loft[0], _loft[1], -0.08, -0.04, _loft[2], _loft[3], "tint", "b")
    m.box(mid - 0.03, mid + 0.03, -0.1, -0.07, _loft[2], _loft[3], "tint", "b")
    m.box(mid - 0.09, mid + 0.09, -1.15, 0.2, z + rise * 0.72, z + rise * 0.72 + 0.2, "timber_dark")   # hoist beam
    m.tube((mid, -1.0, z + rise * 0.72), (mid, -1.0, z + rise * 0.72 - 0.9), 0.02, 0.02, "metal", 5)
    _chimney(m, mid * 0.6, depth * 0.6, z + rise * 0.4, z + rise + 0.9)
    return m


def modern(w: float, depth: float, rng: random.Random) -> Parts:
    storeys = rng.choice((4, 5, 5, 6))
    skin = rng.choice(("plaster", "plaster", "plaster", "brick", "concrete", "panel"))
    bays = max(2, round(w / 3.1))
    balcony_bays = [i for i in range(bays) if rng.random() < 0.5] or [0]
    glass_rail = rng.random() < 0.5
    dark = rng.random() < 0.7
    frame = "metal_dark" if dark else "frame"
    parts: Parts = []
    z = 0.0
    for s in range(storeys):
        m = Mesh()
        h = 4.0 if s == 0 else 3.05
        if s == 0:
            _shopfront(m, w, h, bays, rng)
            _shell(m, w, depth, 0, h, skin)
        else:
            holes = []
            for i in range(bays):
                cx, half = w * (i + 0.5) / bays, w / bays * 0.36
                holes.append((cx - half, cx + half, z + (0.12 if i in balcony_bays else 0.7), z + h - 0.4))
            wall(m, 0, w, z, z + h, holes, skin, 0.0, 0.24)
            _shell(m, w, depth, z, z + h, skin)
            for i, (a, b, c, d) in enumerate(holes):
                _window(m, a, b, c, d, rng, 0.2, frame=frame, bars=(rng.choice((1, 1, 2)), 0), lit=0.2, width=0.06)
                if i in balcony_bays:
                    _balcony(m, a - 0.25, b + 0.25, z, glass_rail, rng)
                else:
                    m.box(a - 0.03, b + 0.03, -0.06, 0.1, c - 0.05, c, "metal", "b")
        z += h
        parts.append((f"storey{s}", m))
    m = Mesh()
    m.box(0, w, 0, depth, z, z + 0.05, "gravel", "d")
    for x0, x1, y0, y1 in ((0, w, 0, 0.25), (0, w, depth - 0.25, depth), (0, 0.25, 0.25, depth - 0.25), (w - 0.25, w, 0.25, depth - 0.25)):
        m.box(x0, x1, y0, y1, z, z + 0.75, skin, "d")
    m.box(-0.04, w + 0.04, -0.05, 0.3, z + 0.75, z + 0.83, "metal")
    hut = w * rng.uniform(0.2, 0.5)
    m.box(hut, hut + 2.6, depth * 0.45, depth * 0.45 + 3, z, z + 2.5, "concrete", "d")
    for _ in range(rng.randint(2, 4)):
        x, y = rng.uniform(0.8, w - 1.8), rng.uniform(1.0, depth * 0.4)
        m.box(x, x + 1.0, y, y + 0.7, z + 0.1, z + 1.05, "metal")
        m.lathe([(0.0, 0.0), (0.28, 0.0), (0.3, 0.06), (0.0, 0.06)], "metal_dark", 10, (x + 0.5, y + 0.35, z + 1.05))
    x = hut + 1.0
    m.tube((x, depth * 0.45 + 1, z + 2.5), (x, depth * 0.45 + 1, z + 5.4), 0.035, 0.02, "metal", 5)
    for k in range(4):
        m.tube((x - 0.5 + k * 0.06, depth * 0.45 + 1, z + 4.2 + k * 0.32), (x + 0.5 - k * 0.06, depth * 0.45 + 1, z + 4.2 + k * 0.32), 0.015, 0.015, "metal", 4)
    parts.append(("roof", m))
    return parts


def _shopfront(m: Mesh, w: float, h: float, bays: int, rng: random.Random) -> None:
    holes = [(w * i / bays + 0.25, w * (i + 1) / bays - 0.25, 0.35, h - 1.05) for i in range(bays)]
    door = rng.randrange(bays)
    holes[door] = (holes[door][0], holes[door][1], 0.05, h - 1.05)
    wall(m, 0, w, 0, h, holes, "concrete", 0.0, 0.3)
    for i, (a, b, c, d) in enumerate(holes):
        _window(m, a, b, c, d, rng, 0.26, frame="metal_dark", bars=(2 if i == door else 1, 0), lit=0.75, curtains=0)
        if i == door:
            m.box((a + b) / 2 - 0.45, (a + b) / 2 - 0.4, 0.12, 0.2, 0.9, 1.6, "metal")
    m.box(0.15, w - 0.15, -0.1, 0.0, h - 0.95, h - 0.4, "tint", "b")
    if rng.random() < 0.75:
        x0, x1 = 0.3, w - 0.3
        z1, z0 = h - 1.0, h - 1.65
        n = max(4, int((x1 - x0) / 0.45))
        for i in range(n):
            a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
            mat = "tint" if i % 2 else "canvas"
            m.face([(a, -1.35, z0), (b, -1.35, z0), (b, -0.02, z1), (a, -0.02, z1)], mat)
            m.face([(a, -1.35, z0 - 0.22), (b, -1.35, z0 - 0.22), (b, -1.35, z0), (a, -1.35, z0)], mat)


def _balcony(m: Mesh, a: float, b: float, z: float, glass_rail: bool, rng: random.Random) -> None:
    out = -1.25
    m.box(a, b, out, 0, z - 0.04, z + 0.1, "concrete", "b")
    top = z + 1.08
    if glass_rail:
        m.box(a + 0.03, b - 0.03, out + 0.03, out + 0.045, z + 0.12, top, "glass_clear")
        for x in (a + 0.03, b - 0.045):
            m.box(x, x + 0.015, out + 0.045, -0.02, z + 0.12, top, "glass_clear")
    else:
        n = int((b - a) / 0.14)
        for i in range(n + 1):
            x = a + 0.03 + (b - a - 0.06) * i / n
            m.box(x - 0.01, x + 0.01, out + 0.03, out + 0.05, z + 0.1, top, "metal_dark", "ud")
    m.box(a, b, out + 0.01, out + 0.07, top, top + 0.045, "metal_dark")
    for x in (a, b - 0.05):
        m.box(x, x + 0.05, out + 0.07, 0, top, top + 0.045, "metal_dark")
    if rng.random() < 0.45:
        m.box(a + 0.15, a + 0.85, out + 0.12, out + 0.4, z + 0.1, z + 0.45, "terracotta")
        m.leaves((a + 0.5, out + 0.26, z + 0.7), (0.42, 0.25, 0.34), 60, rng, 0.09)


def garden(w: float, depth: float, rng: random.Random) -> Parts:
    storeys = rng.choice((5, 6, 6, 7))
    bays = max(2, round(w / 3.4))
    step_from = rng.randint(2, 4)
    corner = rng.choice(("a", "b", "ab"))
    parts: Parts = []
    z, back = 0.0, 0.0
    for s in range(storeys):
        m = Mesh()
        h = 4.2 if s == 0 else 3.2
        if s >= step_from:
            back = min(back + rng.choice((0.0, 1.0, 1.6)), depth * 0.45)
        reach = 1.5 if s else 0.0
        face = back + 1.1
        _timber_floor(m, w, depth, z, h, back, face, bays, rng, ground=s == 0)
        edge = back - reach * 0.55
        m.prism(rounded(0.0, w, edge, depth, 1.5, 6, corner), z + h - 0.3, z + h, "timber", "timber")
        m.prism(rounded(-0.04, w + 0.04, edge - 0.04, edge + 1.6, 1.5, 6, corner), z + h - 0.02, z + h + 0.1, "stone")
        if s < storeys - 1:
            _planter(m, 0.5, w - 0.5, edge + 0.12, z + h + 0.08, rng)
        z += h
        parts.append((f"storey{s}", m))
    m = Mesh()
    y0 = back + 0.4
    m.box(0.3, w - 0.3, y0 + 0.4, depth - 0.3, z, z + 0.16, "grass", "d")
    n = max(3, int(w / 1.7))
    for r in range(2):                                    # solar canopy on slim posts
        ya, yb = y0 + 1.0 + r * 2.7, y0 + 3.4 + r * 2.7
        for i in range(n):
            a, b = 0.5 + (w - 1.0) * i / n, 0.5 + (w - 1.0) * (i + 1) / n - 0.06
            m.face([(a, ya, z + 2.35), (b, ya, z + 2.35), (b, yb, z + 3.15), (a, yb, z + 3.15)], "solar")
            m.face([(a, ya, z + 2.31), (a, yb, z + 3.11), (b, yb, z + 3.11), (b, ya, z + 2.31)], "timber")
        for x in (0.6, w / 2, w - 0.6):
            m.box(x - 0.06, x + 0.06, ya + 0.1, ya + 0.22, z, z + 2.35, "timber")
            m.box(x - 0.06, x + 0.06, yb - 0.22, yb - 0.1, z, z + 3.05, "timber")
    for _ in range(3):
        x = rng.uniform(1.0, w - 1.0)
        m.leaves((x, y0 + 0.55, z + 0.55), (0.75, 0.5, 0.55), 170, rng, 0.13)
    parts.append(("roof", m))
    return parts


def _timber_floor(m: Mesh, w: float, depth: float, z: float, h: float, back: float, face: float, bays: int,
                  rng: random.Random, ground: bool) -> None:
    top = z + h - 0.3
    m.face([(0.12, depth, z), (0.12, face, z), (0.12, face, top), (0.12, depth, top)], "timber")
    m.face([(w - 0.12, face, z), (w - 0.12, depth, z), (w - 0.12, depth, top), (w - 0.12, face, top)], "timber")
    m.face([(w, depth, z), (0, depth, z), (0, depth, top), (w, depth, top)], "timber")
    for i in range(bays):
        a, b = 0.12 + (w - 0.24) * i / bays, 0.12 + (w - 0.24) * (i + 1) / bays
        if not ground and rng.random() < 0.25:
            n = 9                                          # a bay of timber slats
            m.face([(a, face, z), (b, face, z), (b, face, top), (a, face, top)], "timber_dark")
            for k in range(n):
                x = a + (b - a) * (k + 0.5) / n
                m.box(x - 0.05, x + 0.05, face - 0.12, face, z, top, "timber", "bud")
        else:
            _window(m, a, b, z + 0.05, top, rng, face, frame="timber", bars=(1, 1 if ground else 0),
                    lit=0.6 if ground else 0.35, curtains=0.2, width=0.09)
    for i in range(bays + 1):
        x = 0.2 + (w - 0.4) * i / bays
        m.box(x - 0.14, x + 0.14, back + 0.15, back + 0.43, z, top, "timber", "ud")
        for d in (-1, 1):                                  # braces under the floor above
            if 0 < x + d * 0.8 < w:
                m.tube((x + d * 0.1, back + 0.29, top - 0.85), (x + d * 0.8, back + 0.29, top), 0.06, 0.06, "timber", 6, False)


def _planter(m: Mesh, x0: float, x1: float, y: float, z: float, rng: random.Random) -> None:
    m.box(x0, x1, y, y + 0.5, z, z + 0.45, "timber")
    m.box(x0 + 0.05, x1 - 0.05, y + 0.05, y + 0.45, z + 0.45, z + 0.47, "soil", "d")
    x = x0 + 0.3
    while x < x1 - 0.2:
        r = rng.uniform(0.3, 0.62)
        m.leaves((x, y + 0.25, z + 0.45 + r * 0.45), (r, 0.34, r * 0.75), int(110 * r + 20), rng, 0.11)
        if rng.random() < 0.5:                             # trailing plants
            m.leaves((x, y - 0.04, z - 0.15), (r * 0.75, 0.1, rng.uniform(0.45, 0.95)), int(90 * r + 15), rng, 0.09)
        if rng.random() < 0.3:
            m.leaves((x, y + 0.2, z + 0.65 + r * 0.5), (r * 0.8, 0.3, r * 0.4), 14, rng, 0.07, "flower")
        x += r * rng.uniform(1.0, 1.9)


DESIGNS = {"brick": brick, "modern": modern, "garden": garden}
