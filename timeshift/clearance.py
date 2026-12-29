"""Does the camera ever get too close to something?

Every part is wrapped in a box that turns with it. The check walks the camera
path in small steps and measures from the lens to each box that is there at that
moment. While an object changes, it counts as fully there.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

from .shot import Shot
from .world import Box, world_to_local


@dataclass(frozen=True)
class Hit:
    time: float
    thing: str
    distance: float


def box_distance(p: Sequence[float], box: Box) -> float:
    """From a point to a box. 0 inside."""
    lo, hi = box
    return math.sqrt(sum(max(lo[i] - p[i], 0.0, p[i] - hi[i]) ** 2 for i in range(3)))


def thing_boxes(shot: Shot, thing) -> list[Box]:
    if thing.solids is not None:
        return thing.solids
    out = []
    for part in thing.parts:
        lo, hi = shot.world.meshes[part.mesh].bounds()
        out.append((tuple(c * thing.scale for c in lo), tuple(c * thing.scale for c in hi)))
    return out


def surface_height(shot: Shot, x: float, y: float) -> float:
    w = shot.world.water
    if w and w.x0 <= x <= w.x1 and w.y0 <= y <= w.y1:
        return w.z
    return 0.0


def check_camera(shot: Shot, per_frame: int = 2) -> list[Hit]:
    """The closest moment for each object that is nearer than camera.clearance."""
    need = shot.plan["camera"]["clearance"]
    low = shot.plan["camera"]["min_height"]
    boxes = {t.key: thing_boxes(shot, t) for t in shot.world.things}
    reach = {k: max(math.dist((0, 0, 0), [max(abs(a), abs(b)) for a, b in zip(lo, hi)]) for lo, hi in v) for k, v in boxes.items()}
    worst: dict[str, Hit] = {}
    steps = shot.plan["frames"] * per_frame
    for i in range(steps + 1):
        t = min(shot.seconds, i / per_frame / shot.plan["fps"])
        eye, _ = shot.camera(t)
        height = eye[2] - surface_height(shot, eye[0], eye[1])
        if height < low and height < worst.get("the ground", Hit(0, "", 1e9)).distance:
            worst["the ground"] = Hit(t, "the ground" if surface_height(shot, eye[0], eye[1]) == 0 else "the water", height)
        for thing in shot.world.things:
            if not thing.mover and math.hypot(eye[0] - thing.at[0], eye[1] - thing.at[1]) > reach[thing.key] + need:
                continue
            state = shot.thing_state(thing, t)
            if not any(p.visible for p in state.poses):
                continue
            local = world_to_local(state.at, state.turn, eye)
            d = min(box_distance(local, b) for b in boxes[thing.key])
            if d < need and d < worst.get(thing.key, Hit(0, "", 1e9)).distance:
                worst[thing.key] = Hit(t, thing.key, d)
    return sorted(worst.values(), key=lambda h: h.time)


def describe(shot: Shot, hits: Sequence[Hit]) -> list[str]:
    cam = shot.plan["camera"]
    out = []
    for h in hits:
        frame = round(h.time * shot.plan["fps"])
        f = shot.path.knob(shot.pace.progress(h.time / shot.seconds))
        knots = shot.path.spline.knots
        near = min(range(len(knots)), key=lambda i: abs(knots[i] - f)) % len(cam["points"])
        what = "is inside" if h.distance <= 0 else f"is {h.distance:.2f} m from"
        need = cam["min_height"] if h.thing in ("the ground", "the water") else cam["clearance"]
        out.append(f"frame {frame} ({h.time:.2f} s): the camera {what} {h.thing}, and needs {need:g} m. "
                   f"Move camera.points[{near}] {cam['points'][near]}.")
    return out
