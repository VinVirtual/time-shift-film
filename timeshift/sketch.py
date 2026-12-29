"""A quick drawing of a frame without Blender: flat colours, far things first.

Good enough to judge the camera move, the timing and what stands where. It has
no shadows, no reflections and no textures.
"""

from __future__ import annotations

import math
from typing import Any

from .looks import sun_direction
from .shot import Shot

NEAR = 0.2
TONES = {
    "brick": (0.42, 0.20, 0.14), "limewash": (0.74, 0.69, 0.58), "plaster": (0.80, 0.75, 0.66), "concrete": (0.60, 0.59, 0.57),
    "panel": (0.40, 0.37, 0.34), "stone": (0.66, 0.63, 0.56), "stonework": (0.45, 0.42, 0.36), "cobble": (0.42, 0.40, 0.37),
    "timber": (0.68, 0.50, 0.32), "timber_dark": (0.30, 0.22, 0.16), "hull": (0.22, 0.17, 0.14), "bark": (0.33, 0.27, 0.22),
    "tile": (0.55, 0.29, 0.20), "slate": (0.30, 0.31, 0.35), "frame": (0.82, 0.80, 0.75), "white": (0.88, 0.88, 0.87),
    "glass": (0.25, 0.32, 0.36), "glass_clear": (0.62, 0.72, 0.74), "leaf": (0.30, 0.45, 0.18), "leaf_autumn": (0.62, 0.40, 0.14),
    "grass": (0.36, 0.48, 0.20), "canvas": (0.76, 0.70, 0.60), "copper": (0.38, 0.58, 0.50), "solar": (0.12, 0.17, 0.28),
    "lamp": (0.98, 0.90, 0.68), "room_lit": (0.90, 0.68, 0.40), "flower": (0.85, 0.45, 0.45), "skin": (0.60, 0.42, 0.32),
    "cloth": (0.32, 0.30, 0.32), "terracotta": (0.62, 0.36, 0.25),
}
GROUND = {"cobble": (0.42, 0.39, 0.35), "asphalt": (0.36, 0.36, 0.37), "garden": (0.42, 0.52, 0.24), "paving": (0.60, 0.57, 0.52)}
HIDDEN = {"room", "curtain", "rotor", "glass_clear"}       # behind glass, or too fine to matter here


def _srgb(c: float) -> float:
    return max(0.0, min(1.0, c)) ** (1 / 2.2)


def _clip(points: list[tuple[float, float, float]], low: float = NEAR) -> list[tuple[float, float, float]]:
    """Keep the part of a polygon where the third number is at least low."""
    if all(p[2] >= low for p in points):
        return points
    out = []
    for a, b in zip(points, points[1:] + points[:1]):
        if a[2] >= low:
            out.append(a)
        if (a[2] >= low) != (b[2] >= low):
            k = (low - a[2]) / (b[2] - a[2])
            out.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, low))
    return out


class _Eye:
    def __init__(self, position, target, lens: float, width: int, height: int):
        f = [b - a for a, b in zip(position, target)]
        n = math.sqrt(sum(c * c for c in f))
        self.p, self.f = position, [c / n for c in f]
        flat = math.hypot(self.f[0], self.f[1]) or 1e-9
        self.r = (self.f[1] / flat, -self.f[0] / flat, 0.0)
        r, g = self.r, self.f
        self.u = (r[1] * g[2] - r[2] * g[1], r[2] * g[0] - r[0] * g[2], r[0] * g[1] - r[1] * g[0])
        self.k = lens / 36.0 * max(width, height)
        self.cx, self.cy = width / 2, height / 2

    def see(self, x: float, y: float, z: float) -> tuple[float, float, float]:
        dx, dy, dz = x - self.p[0], y - self.p[1], z - self.p[2]
        return (dx * self.r[0] + dy * self.r[1], dx * self.u[0] + dy * self.u[1] + dz * self.u[2],
                dx * self.f[0] + dy * self.f[1] + dz * self.f[2])

    def flat(self, p: tuple[float, float, float]) -> tuple[float, float]:
        return (self.cx + p[0] / p[2] * self.k, self.cy - p[1] / p[2] * self.k)


def _place(state: Any, pose: Any, verts: list, middle: tuple[float, float]) -> list[tuple[float, float, float]]:
    s = state.thing.scale * pose.scale
    c, d = math.cos(state.turn) * s, math.sin(state.turn) * s
    ct, st = math.cos(pose.tilt), math.sin(pose.tilt)
    ax, ay, az = state.at
    out = []
    for x, y, z in verts:
        x, y = middle[0] + (x - middle[0]) * pose.shrink, middle[1] + (y - middle[1]) * pose.shrink
        y, z = y * ct - z * st, y * st + z * ct
        out.append((ax + x * c - y * d, ay + x * d + y * c, az + z * s * pose.squash - pose.drop))
    return out


def sketch(shot: Shot, t: float, width: int, height: int):
    """Returns a Pillow image."""
    from PIL import Image, ImageDraw

    position, target = shot.camera(t)
    eye = _Eye(position, target, shot.plan["camera"]["lens"], width, height)
    look = shot.look(t)
    sun = sun_direction(look)
    air = look["haze_color"]
    haze = -math.log(max(1e-4, 1 - look["haze"])) / 100.0
    image = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(image)
    for y in range(height):
        k = min(1.0, y / height * 1.5)
        draw.line([(0, y), (width, y)], fill=tuple(int(255 * _srgb(a + (b - a) * k)) for a, b in zip(look["sky_zenith"], look["sky_horizon"])))
    jobs: list[tuple[float, list, tuple[int, int, int]]] = []

    def add(points: list, tone: tuple[float, float, float], bias: float = 0.0) -> None:
        seen = _clip([eye.see(*p) for p in points])
        if len(seen) < 3:
            return
        flat = [eye.flat(p) for p in seen]
        if max(p[0] for p in flat) < 0 or min(p[0] for p in flat) > width or max(p[1] for p in flat) < 0 or min(p[1] for p in flat) > height:
            return
        depth = sum(p[2] for p in seen) / len(seen)
        a, b, c = points[0], points[1], points[2]
        n = ((b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1]), (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2]),
             (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
        size = math.sqrt(sum(v * v for v in n)) or 1.0
        facing = sum(p * (q - r) for p, q, r in zip(n, position, a))
        light = 0.5 + 0.5 * max(0.0, sum(p * q for p, q in zip(n, sun)) / size * (1 if facing >= 0 else -1))
        lost = 1 - math.exp(-haze * depth)
        jobs.append((depth + bias, flat, tuple(int(255 * (v * light * (1 - lost) + _srgb(h) * lost)) for v, h in zip(tone, air))))

    kinds = [e["ground"] for e in shot.plan["eras"]]
    for area in shot.world.grounds:
        nx, ny = max(1, round((area.x1 - area.x0) / 4)), max(1, round((area.y1 - area.y0) / 4))
        for i in range(nx):
            for j in range(ny):
                x0, x1 = (area.x0 + (area.x1 - area.x0) * k / nx for k in (i, i + 1))
                y0, y1 = (area.y0 + (area.y1 - area.y0) * k / ny for k in (j, j + 1))
                n = sum(t >= c.start_time((x0 + x1) / 2, (y0 + y1) / 2) + c.object_seconds / 2 for c in shot.changes)
                add([(x0, y0, area.z), (x1, y0, area.z), (x1, y1, area.z), (x0, y1, area.z)], GROUND[kinds[n % len(kinds)]], 400.0)
    if shot.world.water:
        w = shot.world.water
        n = max(1, round((w.y1 - w.y0) / 4))
        for j in range(n):
            y0, y1 = (w.y0 + (w.y1 - w.y0) * k / n for k in (j, j + 1))
            add([(w.x0, y0, w.z), (w.x1, y0, w.z), (w.x1, y1, w.z), (w.x0, y1, w.z)], (0.30, 0.38, 0.36), 400.0)
    if shot.world.walls:
        m = shot.world.walls
        for f, mat in zip(m.faces, m.mats):
            add([m.verts[i] for i in f], TONES.get(mat, (0.4, 0.4, 0.4)), 200.0 if mat == "stonework" else 0.0)
    for state in (shot.thing_state(x, t) for x in shot.world.things):
        for part, pose in zip(state.thing.parts, state.poses):
            if not pose.visible or pose.dissolve > 0.97:
                continue
            m = shot.world.meshes[part.mesh]
            lo, hi = m.bounds()
            size = max(hi[k] - lo[k] for k in range(3))
            away = math.dist(position, state.at)
            if eye.see(*state.at)[2] < -25:
                continue
            tiny = size / max(1.0, away) * eye.k
            if tiny < 2:
                continue
            verts = _place(state, pose, m.verts, ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2))
            for i in range(len(m.faces)):
                mat = m.mats[i]
                if mat in HIDDEN or (pose.dissolve and (i * 0.61803) % 1.0 < pose.dissolve):
                    continue
                points = [verts[k] for k in m.faces[i]]
                if pose.drop:                              # still under the ground
                    points = _clip(points, state.at[2])
                    if len(points) < 3:
                        continue
                add(points, state.thing.tint if mat == "tint" else TONES.get(mat, (0.35, 0.35, 0.35)))
    jobs.sort(key=lambda j: -j[0])
    for _, flat, colour in jobs:
        draw.polygon(flat, fill=colour)
    return image
