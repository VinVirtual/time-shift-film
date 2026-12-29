"""Turns a checked plan into a World: lots, buildings, street furniture and traffic.

Every random choice comes from random.Random with a text seed made from the plan
seed and the object's own name, so adding one thing never reshuffles the rest.
"""

from __future__ import annotations

import math
import random
from typing import Any, Callable

from . import houses, props, vehicles
from .mesh import Mesh
from .styles import PROP_RULES, SKYLINE, STYLES, TRAFFIC
from .world import Front, Ground, Mover, Part, Thing, World

WATER = -1.6
LOT_DEPTH = 11.0


def _rng(plan: dict[str, Any], *name: Any) -> random.Random:
    return random.Random(":".join(map(str, (plan["seed"], *name))))


def build_world(plan: dict[str, Any]) -> World:
    world = World()
    {"canal": _canal, "street": _street, "square": _square}[plan["place"]["type"]](plan, world)
    _houses(plan, world)
    for era in range(len(plan["eras"])):
        _street_props(plan, world, era)
        _water_props(plan, world, era)
        _skyline(plan, world, era)
        _traffic(plan, world, era)
        _hand_placed(plan, world, era)
    keys = [t.key for t in world.things]
    if len(set(keys)) != len(keys):
        raise AssertionError("object names must be unique")
    world.radius = max(math.hypot(*t.spot) for t in world.things) + 20.0
    return world


def _all(plan: dict[str, Any]) -> tuple[int, ...]:
    return tuple(range(len(plan["eras"])))


def _add_single(world: World, key: str, kind: str, eras: tuple[int, ...], at: tuple[float, float, float], turn: float,
                mesh_key: str, make: Callable[[], Mesh], **more: Any) -> Thing:
    if mesh_key not in world.meshes:
        world.meshes[mesh_key] = make()
    thing = Thing(key, kind, eras, at, turn, [Part("all", mesh_key)], **more)
    world.things.append(thing)
    return thing


# -- the three places ----------------------------------------------------------
def _canal(plan: dict[str, Any], world: World) -> None:
    p = plan["place"]
    half, quay, length, back = p["width"] / 2, p["side"], p["length"], 24.0
    line = half + quay
    end = length + quay
    world.fronts = [Front(-line, -back, math.pi / 2, back + end), Front(line, end, -math.pi / 2, back + end),
                    Front(-line, end, 0.0, line - 4.4), Front(4.4, end, 0.0, line - 4.4)]
    far = 46.0
    world.grounds = [Ground(-line - far, -half, -back, length, 0.0), Ground(half, line + far, -back, length, 0.0),
                     Ground(-line - far, line + far, length, end + far, 0.0)]
    world.water = Ground(-half, half, -back - 30, length, WATER)
    w = Mesh()
    for x, s in ((-half, 1), (half, -1)):
        w.face([(x, -back - 30, WATER - 0.6), (x, length, WATER - 0.6), (x, length, -0.02), (x, -back - 30, -0.02)][::s], "stonework")
        a, b = sorted((x + s * 0.06, x - s * 0.42))
        for i in range(int((back + 30 + length) / 1.5)):
            y = -back - 30 + i * 1.5
            w.box(a, b, y + 0.012, y + 1.488, -0.2, 0.075, "stone", "d")
    w.face([(-half, length, WATER - 0.6), (half, length, WATER - 0.6), (half, length, -0.02), (-half, length, -0.02)], "stonework")
    for i in range(int(2 * half / 1.5)):
        w.box(-half + i * 1.5 + 0.012, -half + i * 1.5 + 1.488, length - 0.06, length + 0.42, -0.2, 0.075, "stone", "d")
    world.walls = w
    key, rng = "bollard", _rng(plan, "bollard")
    for i in range(int((length + back) / 7)):
        for side in (-1, 1):
            _add_single(world, f"bollard-{side}-{i}", "prop", _all(plan), (side * (half + 0.75), -back + 4 + i * 7, 0), 0, key,
                        lambda: props.bollard(rng))
    if p["bridge"] is not None:
        span, land = p["width"], min(quay - 1.8, 6.0)
        _add_single(world, "bridge", "landmark", _all(plan), (0, p["bridge"], 0), 0, "bridge",
                    lambda: props.arch_bridge(rng, span, 5.0, land, WATER),
                    solids=props.bridge_solids(span, 5.0, land, WATER))
    if p["landmark"]:
        _add_single(world, "tower", "landmark", _all(plan), (0, end + 4.6, 0), 0, "tower",
                    lambda: props.clock_tower(rng, p["landmark"]))
    lane = half * 0.42
    y0, y1 = -back - 20.0, length - 8.0
    road = half + quay * 0.52
    world.lanes = {
        "water": {"paths": [[(lane, y0, WATER), (lane, y1, WATER)], [(-lane, y1, WATER), (-lane, y0, WATER)]]},
        "road": {"paths": [[(road, -back, 0.0), (road, length + quay * 0.45, 0.0)], [(-road, length + quay * 0.45, 0.0), (-road, -back, 0.0)]]},
        "air": {"paths": [[(x, a, z), (x * 0.6, (a + b) / 2, z + 2.0), (x, b, z)]
                          for x, z, a, b in ((-half - 1, 9.0, y0, end - 6), (half + 2, 11.5, end - 6, y0), (1.5, 14.0, end - 6, y0))]},
    }


def _street(plan: dict[str, Any], world: World) -> None:
    p = plan["place"]
    line, length, back = p["width"] / 2 + p["side"], p["length"], 24.0
    end = length + 12.0
    world.fronts = [Front(-line, -back, math.pi / 2, back + length), Front(line, length, -math.pi / 2, back + length),
                    Front(-line - 8, end, 0.0, line + 8 - 4.4), Front(4.4, end, 0.0, line + 8 - 4.4)]
    world.grounds = [Ground(-line - 46, line + 46, -back, end + 46, 0.0)]
    if p["landmark"]:
        _add_single(world, "tower", "landmark", _all(plan), (0, end + 4.6, 0), 0, "tower",
                    lambda: props.clock_tower(_rng(plan, "tower"), p["landmark"]))
    x = p["width"] / 4
    world.lanes = {"road": {"paths": [[(x, -back, 0.0), (x, length + 4, 0.0)], [(-x, length + 4, 0.0), (-x, -back, 0.0)]]},
                   "air": {"paths": [[(-x, -back, 10.0), (x, length, 13.0)], [(x * 2, length, 11.0), (-x, -back, 9.0)]]}}


def _square(plan: dict[str, Any], world: World) -> None:
    p = plan["place"]
    half, gap = p["length"] / 2, 5.0
    run = 2 * half - 2 * gap
    world.fronts = [Front(-half + gap, half, 0.0, run), Front(half, half - gap, -math.pi / 2, run),
                    Front(half - gap, -half, math.pi, run), Front(-half, -half + gap, math.pi / 2, run)]
    world.grounds = [Ground(-half - 46, half + 46, -half - 46, half + 46, 0.0)]
    if p["landmark"]:
        _add_single(world, "tower", "landmark", _all(plan), (0, 0, 0), math.pi / 4, "tower",
                    lambda: props.clock_tower(_rng(plan, "tower"), p["landmark"]))
    r = half - p["side"] * 0.52
    ring = [(r * 0.9 * math.cos(a), r * 0.9 * math.sin(a)) for a in (math.tau * i / 16 for i in range(16))]
    world.lanes = {"road": {"paths": [[(x, y, 0.0) for x, y in ring]], "closed": True},
                   "air": {"paths": [[(x * 0.6, y * 0.6, 12.0 + 2 * math.sin(3 * i)) for i, (x, y) in enumerate(ring)]], "closed": True}}


# -- buildings -----------------------------------------------------------------
def lots(plan: dict[str, Any], world: World) -> list[tuple[str, int, float, float]]:
    """(name, front index, distance along, width) for every lot."""
    lo, hi = plan["place"]["lots"]
    out = []
    for f, front in enumerate(world.fronts):
        rng = _rng(plan, "lots", f)
        count = max(1, round(front.length / ((lo + hi) / 2)))
        widths = [rng.uniform(lo, hi) for _ in range(count)]
        k = front.length / sum(widths)
        at = 0.0
        for i, w in enumerate(widths):
            out.append((f"lot{f}-{i}", f, at, w * k))
            at += w * k
    return out


def _houses(plan: dict[str, Any], world: World) -> None:
    n = len(plan["eras"])
    for name, f, along, width in lots(plan, world):
        front = world.fronts[f]
        x, y = front.place(along, 0.0)
        cx, cy = front.place(along + width / 2, -LOT_DEPTH / 2)
        era = 0
        while era < n:
            style = STYLES[plan["eras"][era]["style"]]
            rng = _rng(plan, name, era)
            eras = [era]
            keep = plan["eras"][era]["keep"]
            while eras[-1] + 1 < n and _rng(plan, name, "keep", era, eras[-1]).random() < keep:
                eras.append(eras[-1] + 1)
            key = f"{name}-e{era}"
            parts = []
            for part, mesh in houses.DESIGNS[plan["eras"][era]["style"]](width - 0.04, LOT_DEPTH, rng):
                world.meshes[f"{key}-{part}"] = mesh
                parts.append(Part(part, f"{key}-{part}"))
            world.things.append(Thing(key, "building", tuple(eras), (x, y, 0.0), front.turn, parts,
                                      tuple(rng.choice(style["tints"])), centre=(cx, cy)))
            era = eras[-1] + 1


# -- furniture -----------------------------------------------------------------
def _maker(name: str, variant: int, plan: dict[str, Any], era: int) -> tuple[str, Callable[[], Mesh]]:
    rng = _rng(plan, "mesh", name, variant)
    style = plan["eras"][era]["style"]
    source = vehicles if PROP_RULES.get(name, {}).get("source") == "vehicles" or name in TRAFFIC else props
    make = getattr(source, name)
    if name == "tree":
        leaf = STYLES[style]["tree_leaf"]
        return f"tree-{leaf}-{variant}", lambda: make(rng, rng.uniform(5.6, 7.6), rng.uniform(1.9, 2.5), leaf=leaf)
    if name == "person":
        look = "old" if style == "brick" else "new"
        return f"person-{look}-{variant}", lambda: make(rng, look)
    if name == "block":
        look = SKYLINE["block"][style]
        return f"block-{look}-{variant}", lambda: make(rng, look)
    return f"{name}-{variant}", lambda: make(rng)


def _street_props(plan: dict[str, Any], world: World, era: int) -> None:
    taken: list[tuple[float, float, float]] = []
    if plan["place"]["bridge"] is not None and world.water:
        for x in (-1, 1):
            taken.append((x * (plan["place"]["width"] / 2 + 2.5), plan["place"]["bridge"], 4.6))
    if plan["place"]["type"] == "square" and plan["place"]["landmark"]:
        taken.append((0.0, 0.0, 5.0))
    reach = plan["place"]["side"]
    runs = [f for f in world.fronts if f.length > 14.0]
    total = sum(f.length for f in runs)
    tints = STYLES[plan["eras"][era]["style"]]["tints"]
    for name, count in plan["eras"][era]["props"].items():
        rule = PROP_RULES[name]
        if "water" in rule:
            continue
        rng = _rng(plan, "props", era, name)
        for i in range(count):
            for attempt in range(14):
                d = (i + 0.5) / count * total if rule.get("even") else rng.uniform(0, total)
                if rule.get("even"):
                    d += attempt * 0.7
                front = runs[-1]
                for f in runs:
                    if d <= f.length:
                        front = f
                        break
                    d -= f.length
                x, y = front.place(d, reach * rng.uniform(*rule["out"]))
                clear = min(f.gap(x, y) for f in world.fronts) > rule["room"] * 0.5
                if clear and all(math.hypot(x - a, y - b) > rule["room"] + r for a, b, r in taken):
                    break
            else:
                continue                                   # no room left for this one
            taken.append((x, y, rule["room"]))
            turn = rng.uniform(0, math.tau) if rule.get("turn") == "any" else front.turn + math.radians(rule.get("turn", 0))
            variant = rng.randrange(rule.get("variants", 6))
            mesh_key, make = _maker(name, variant, plan, era)
            _add_single(world, f"{name}-e{era}-{i}", rule["kind"], (era,), (x, y, 0.0), turn, mesh_key, make,
                        tint=tuple(rng.choice(tints)), scale=rng.uniform(0.85, 1.1) if rule["kind"] in ("tree", "plant") else 1.0)


def _water_props(plan: dict[str, Any], world: World, era: int) -> None:
    if not world.water:
        return
    taken: list[tuple[float, float, float]] = []
    if plan["place"]["bridge"] is not None:
        taken += [(s * plan["place"]["width"] / 2, plan["place"]["bridge"], 3.2) for s in (-1, 1)]
    tints = STYLES[plan["eras"][era]["style"]]["tints"]
    for name, count in plan["eras"][era]["props"].items():
        rule = PROP_RULES[name]
        if "water" not in rule:
            continue
        rng = _rng(plan, "water", era, name)
        for i in range(count):
            for _ in range(14):
                side = rng.choice((-1, 1))
                y = rng.uniform(4.0 if rule["kind"] == "boat" else -4.0, plan["place"]["length"] - 5)
                x = side * (world.water.x1 - rule["water"])
                if all(a * side < 0 or abs(y - b) > rule["room"] + r for a, b, r in taken):
                    break
            else:
                continue
            taken.append((x, y, rule["room"]))
            mesh_key, make = _maker(name, rng.randrange(rule.get("variants", 3)), plan, era)
            turn = (math.pi if rng.random() < 0.5 else 0.0) if rule["kind"] == "boat" else side * -math.pi / 2
            _add_single(world, f"{name}-e{era}-{i}", rule["kind"], (era,), (x, y, WATER), turn, mesh_key, make,
                        tint=tuple(rng.choice(tints)), floats=rule["kind"] == "boat")


def _skyline(plan: dict[str, Any], world: World, era: int) -> None:
    for name, count in plan["eras"][era]["skyline"].items():
        rng = _rng(plan, "skyline", era, name)
        for i in range(count):
            front = world.fronts[i % len(world.fronts)]
            rows = max(1, math.ceil(count / len(world.fronts)))
            along = front.length * ((i // len(world.fronts)) + rng.uniform(0.25, 0.75)) / rows
            x, y = front.place(along, -LOT_DEPTH - rng.uniform(9, 14) - (12 if name != "block" else 0))
            if min(f.gap(x, y) for f in world.fronts) < LOT_DEPTH + 7:
                continue
            mesh_key, make = _maker(name, rng.randrange(5), plan, era)
            _add_single(world, f"sky-{name}-e{era}-{i}", "building", (era,), (x, y, 0.0), front.turn, mesh_key, make)


def _traffic(plan: dict[str, Any], world: World, era: int) -> None:
    tints = STYLES[plan["eras"][era]["style"]]["tints"]
    used: dict[tuple[str, int], int] = {}
    for name, count in plan["eras"][era]["traffic"].items():
        rule = TRAFFIC[name]
        lane = world.lanes.get(rule["lane"])
        if not lane:
            continue
        rng = _rng(plan, "traffic", era, name)
        for i in range(count):
            which = (i + era) % len(lane["paths"])
            slot = used.get((rule["lane"], which), 0)
            used[(rule["lane"], which)] = slot + 1
            path = [tuple(p) for p in lane["paths"][which]]
            length = sum(math.dist(a, b) for a, b in zip(path, path[1:] + ([path[0]] if lane.get("closed") else [])))
            mesh_key, make = _maker(name, rng.randrange(2), plan, era)
            _add_single(world, f"move-{name}-e{era}-{i}", "boat" if rule["lane"] == "water" else "vehicle", (era,), (0, 0, 0), 0.0, mesh_key, make,
                        tint=tuple(rng.choice(tints)), floats=rule["lane"] == "water",
                        mover=Mover(path, rule["speed"], (0.16 + 0.27 * slot + rng.uniform(0, 0.05)) * length % length, bool(lane.get("closed"))))
    for i, own in enumerate(plan["movers"]):
        if plan["eras"][era]["name"] != own["era"]:
            continue
        rng = _rng(plan, "mover", i)
        mesh_key, make = _maker(own["kind"], rng.randrange(2), plan, era)
        wet = TRAFFIC[own["kind"]]["lane"] == "water"
        _add_single(world, f"own-{own['kind']}-{i}", "boat" if wet else "vehicle", (era,), (0, 0, 0), 0.0, mesh_key, make,
                    tint=tuple(own.get("tint") or rng.choice(tints)), floats=wet,
                    mover=Mover([tuple(p) for p in own["path"]], own["speed"], own["offset"], own["closed"]))


def _hand_placed(plan: dict[str, Any], world: World, era: int) -> None:
    for i, own in enumerate(plan["eras"][era]["objects"]):
        rng = _rng(plan, "own", era, i)
        x, y = own["at"][:2]
        z = own["at"][2] if len(own["at"]) > 2 else 0.0
        more = {"tint": tuple(own.get("tint") or rng.choice(STYLES[plan["eras"][era]["style"]]["tints"])), "scale": own["scale"]}
        eras = tuple(range(era, era + own["for_eras"]))
        turn = math.radians(own["turn"])
        if own["kind"] == "blend":                         # the stage swaps this box for the user's object
            w, d, h = own["size"]
            box = Mesh()
            box.box(-w / 2, w / 2, -d / 2, d / 2, 0, h, "tint")
            _add_single(world, f"blend-e{era}-{i}", "own", eras, (x, y, z), turn, f"blend|{own['file']}|{own['object']}", lambda: box, **more)
            continue
        mesh_key, make = _maker(own["kind"], 90 + i, plan, era)
        kind = PROP_RULES.get(own["kind"], {}).get("kind", "building")
        _add_single(world, f"own-{own['kind']}-e{era}-{i}", kind, eras, (x, y, z), turn, mesh_key, make, **more)
