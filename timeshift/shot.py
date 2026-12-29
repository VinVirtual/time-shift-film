"""The whole shot as a function of time.

Shot.state(t) gives everything the renderer needs. It keeps no memory between
calls, so frames can be rendered in any order, in batches, and again after a stop.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .change import Change, Pose, WHOLE, GONE, part_amount, pose, presence, sequence_order
from .looks import look_at_time, resolve
from .place import WATER, build_world
from .plan import PlanError
from .spline import Pace, Path, Spline
from .world import Thing, World

EXTENT = 130.0      # nothing further than this from the camera path sets the speed of a change


@dataclass
class ThingState:
    thing: Thing
    at: tuple[float, float, float]
    turn: float
    poses: list[Pose]


class Shot:
    def __init__(self, plan: dict[str, Any], world: World | None = None):
        self.plan = plan
        self.world = world or build_world(plan)
        self.loop: bool = plan["loop"]
        self.seconds: float = plan["seconds"]
        cam = plan["camera"]
        self.path = Path(cam["points"], self.loop)
        self.pace = Pace(cam["pace"])
        looks = cam["look"]
        self.aim = None
        if looks != "ahead":
            pts = [tuple(p) for p in looks] + ([tuple(looks[0])] if self.loop else [])
            self.aim = Spline(pts, self.loop, self.path.spline.knots)
        self.looks = [resolve(e["look"]) for e in plan["eras"]]
        self.changes = [self._change(c) for c in plan["changes"]]
        self._check_changes()
        self.mover_paths = {t.key: Path(t.mover.path, t.mover.closed) for t in self.world.things if t.mover}
        self.starts = {t.key: self._starts(t) for t in self.world.things}
        self.heights = {k: m.bounds()[1][2] for k, m in self.world.meshes.items()}

    # -- setting up ------------------------------------------------------------
    def _change(self, c: dict[str, Any]) -> Change:
        n = math.hypot(*c["direction"])
        ch = Change(c["start"], 0.0, c["shape"], c["object_seconds"], tuple(c["from"]),
                    (c["direction"][0] / n, c["direction"][1] / n), 1.0, 1.0, c["jitter"], c["seed"], c["enter"], c["leave"], c["effects"])
        spots = [t.spot for t in self.world.things if not t.mover]
        ch.reach = max(1.0, min(EXTENT * 2, max((ch.distance(x, y) for x, y in spots), default=1.0)))
        if c["speed"]:
            ch.speed = c["speed"]
            ch.end = ch.start + ch.reach / ch.speed + ch.object_seconds
        else:
            ch.end = ch.start + c["seconds"]
            ch.speed = ch.reach / max(1e-6, c["seconds"] - ch.object_seconds)
        if ch.shape == "sequence":
            ch.lots = sequence_order([(t.key.rsplit("-", 1)[0], *t.spot) for t in self.world.things
                                      if t.kind == "building" and t.key.startswith("lot") and 0 in t.eras], ch.seed)
        return ch

    def _check_changes(self) -> None:
        bad, before = [], 0.0
        for i, ch in enumerate(self.changes):
            if ch.start < before - 1e-9:
                bad.append(f"changes[{i}]: starts at {ch.start:g} s, before the change ahead of it ends at {before:.2f} s")
            before = ch.end
            if ch.end > self.seconds + 1e-6:
                hint = f" At {ch.speed:g} m/s it needs {ch.end - ch.start:.1f} s to cross {ch.reach:.0f} m." if self.plan["changes"][i]["speed"] else ""
                bad.append(f"changes[{i}]: ends at {ch.end:.2f} s, but the shot is {self.seconds:g} s long.{hint}")
        if bad:
            raise PlanError(bad)

    def _starts(self, thing: Thing) -> list[float]:
        if not thing.mover:
            return [c.object_start(thing.key, *thing.spot) for c in self.changes]
        out = []
        for c in self.changes:                             # when the change catches up with it
            t, step = c.start, 1.0 / 60.0
            while t < c.last_start and t < c.start_time(*self.mover_at(thing, t)[0][:2]):
                t += step
            out.append(min(t, c.last_start))
        return out

    # -- reading the shot ------------------------------------------------------
    def time_of(self, frame: int) -> float:
        return frame / self.plan["fps"]

    def camera(self, t: float) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
        """Position and the spot it looks at."""
        f = self.pace.progress(t / self.seconds)
        here = self.path.at(f)
        if self.aim:
            return here, self.aim.at(self.path.knob(f))
        ahead = 0.06
        if self.loop:
            there = self.path.at(f + ahead)
        elif f + ahead <= 1.0:
            there = self.path.at(f + ahead)
        else:                                              # straight on past the end
            a, b = self.path.at(1.0 - 1e-3), self.path.at(1.0)
            k = (f + ahead - 1.0) / 1e-3
            there = tuple(q + (q - p) * k for p, q in zip(a, b))
        return here, there

    def _clock(self, thing: Thing, t: float) -> float:
        """In a loop, a first-era object that has come back counts down to time 0."""
        if self.loop and 0 in thing.eras and t > self.changes[-1].start:
            return t - self.seconds
        return t

    def mover_at(self, thing: Thing, t: float) -> tuple[tuple[float, float, float], float, bool]:
        """Position, heading and whether it is still on its path."""
        mover, path = thing.mover, self.mover_paths[thing.key]
        f = (mover.offset + mover.speed * self._clock(thing, t)) / path.length
        return path.at(f), path.heading(f), mover.closed or 0.0 <= f <= 1.0

    def thing_state(self, thing: Thing, t: float) -> ThingState:
        pres = presence(thing.eras, len(self.plan["eras"]), self.changes, self.starts[thing.key], t)
        n = len(thing.parts)
        if pres.how in ("in", "out"):
            poses = [WHOLE if pres.how == "in" else GONE] * n
        else:
            effect = self.changes[pres.change].effect(thing.kind, pres.how)
            poses = [pose(effect, part_amount(pres.how, pres.p, i, n), self.heights[part.mesh] * thing.scale, i)
                     for i, part in enumerate(thing.parts)]
        at, turn = thing.at, thing.turn
        if thing.mover:
            at, turn, on_path = self.mover_at(thing, t)
            if not on_path:
                poses = [GONE] * n
        if thing.floats:
            at = (at[0], at[1], at[2] + self._bob(thing.key, t))
        return ThingState(thing, at, turn, poses)

    def _bob(self, key: str, t: float) -> float:
        phase = sum(map(ord, key)) * 0.7
        rate = 0.45 if not self.loop else max(1, round(0.45 * self.seconds)) / self.seconds
        return 0.035 * math.sin(math.tau * rate * t + phase)

    def look(self, t: float) -> dict[str, Any]:
        return look_at_time(self.looks, self.changes, t)

    def ripple(self, t: float) -> tuple[float, float]:
        """Offsets that move the water and the clouds. A circle in a loop, a line otherwise."""
        if self.loop:
            a = math.tau * t / self.seconds
            r = min(1.2, 0.35 * self.seconds / math.tau)
            return (r * math.sin(a), r * (1.0 - math.cos(a)))
        return (0.35 * t, 0.0)

    def state(self, t: float) -> dict[str, Any]:
        position, target = self.camera(t)
        return {"time": t, "camera": position, "target": target, "look": self.look(t), "ripple": self.ripple(t),
                "things": [self.thing_state(x, t) for x in self.world.things]}

    def era_label(self, t: float) -> str:
        eras = self.plan["eras"]
        for i, c in enumerate(self.changes):
            if t < c.start:
                return eras[i]["name"]
            if t < c.end:
                return f"{eras[i]['name']} > {eras[(i + 1) % len(eras)]['name']}"
        return eras[len(self.changes) % len(eras)]["name"]


__all__ = ["Shot", "ThingState", "WATER"]
