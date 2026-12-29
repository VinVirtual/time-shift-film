"""Reads a plan, fills in what is left out and says clearly what is wrong with it."""

from __future__ import annotations

import copy
import difflib
import json
import math
from pathlib import Path
from typing import Any, Iterable

from .change import DEFAULT_EFFECTS, EFFECTS, SHAPES
from .easing import EASES  # noqa: F401  (re-exported for people who script plans)
from .looks import COLOURS, PRESETS, RANGES
from .styles import HAND_PLACED, PROP_RULES, SKYLINE, STYLES, TRAFFIC

MAX_FRAMES = 3600
MAX_PLAN_BYTES = 2_000_000
KINDS = sorted({r["kind"] for r in PROP_RULES.values()} | set(DEFAULT_EFFECTS) | {"building", "own"})
MATERIALS = ("brick", "limewash", "plaster", "concrete", "panel", "stone", "stonework", "timber", "timber_dark", "tile", "slate",
             "frame", "metal", "metal_dark", "leaf", "leaf_autumn", "flower", "canvas", "cloth", "copper", "glass")
PLACES = {
    "canal": {"width": 13.0, "side": 8.0, "length": 84.0, "lots": [6.0, 10.0], "bridge": 40.0, "landmark": 27.0},
    "street": {"width": 9.0, "side": 5.0, "length": 90.0, "lots": [6.5, 11.0], "bridge": None, "landmark": 27.0},
    "square": {"width": 0.0, "side": 13.0, "length": 54.0, "lots": [7.0, 11.0], "bridge": None, "landmark": 24.0},
}


class PlanError(ValueError):
    def __init__(self, problems: Iterable[str]):
        self.problems = list(problems)
        super().__init__("\n".join(self.problems))


class _Checker:
    def __init__(self) -> None:
        self.problems: list[str] = []

    def say(self, where: str, text: str) -> None:
        self.problems.append(f"{where}: {text}" if where else text)

    def table(self, value: Any, where: str, known: Iterable[str]) -> dict[str, Any]:
        if not isinstance(value, dict):
            self.say(where, "should be an object, like { ... }")
            return {}
        known = list(known)
        for key in value:
            if key not in known and not key.startswith("_"):
                near = difflib.get_close_matches(key, known, 1)
                self.say(where, f'"{key}" is not a setting' + (f'. Did you mean "{near[0]}"?' if near else f". Known: {', '.join(known)}"))
        return {k: v for k, v in value.items() if k in known}

    def number(self, value: Any, where: str, low: float, high: float, fallback: float = 0.0, whole: bool = False) -> float:
        bad = isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
        if bad or (whole and value != int(value)):
            self.say(where, f"should be a {'whole ' if whole else ''}number, not {json.dumps(value, default=str)[:40]}")
            return fallback
        if not low <= value <= high:
            self.say(where, f"is {value:g}, but must be between {low:g} and {high:g}")
            return fallback
        return int(value) if whole else float(value)

    def choice(self, value: Any, where: str, options: Iterable[str], fallback: str) -> str:
        options = list(options)
        if value in options and isinstance(value, str):
            return value
        near = difflib.get_close_matches(str(value), options, 1)
        self.say(where, f'"{value}" is not one of {", ".join(options)}' + (f'. Did you mean "{near[0]}"?' if near else ""))
        return fallback

    def vector(self, value: Any, where: str, sizes: tuple[int, ...], low: float = -5000, high: float = 5000) -> list[float] | None:
        if not isinstance(value, (list, tuple)) or len(value) not in sizes:
            self.say(where, f"should be a list of {' or '.join(map(str, sizes))} numbers")
            return None
        before = len(self.problems)
        out = [self.number(v, f"{where}[{i}]", low, high) for i, v in enumerate(value)]
        return out if len(self.problems) == before else None


TOP = {"title": "", "seed": 1, "fps": 24, "seconds": 8.0, "size": [960, 540], "loop": False,
       "place": {"type": "canal"}, "eras": None, "changes": None, "camera": None, "movers": [], "render": {}}
RENDER = {"samples": 24, "threads": 3, "motion_blur": 0.35, "bounces": 4, "denoise": True}


def load_plan(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    if path.is_dir():
        path = path / "plan.json"
    if not path.is_file():
        raise PlanError([f"no plan at {path}"])
    if path.stat().st_size > MAX_PLAN_BYTES:
        raise PlanError([f"{path.name} is over {MAX_PLAN_BYTES // 1_000_000} MB, which is not a plan"])
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as err:
        raise PlanError([f"{path.name} is not valid JSON: {err}"]) from err
    return check_plan(raw, path.parent)


def check_plan(raw: Any, folder: Path | None = None) -> dict[str, Any]:
    """Returns the full plan, or raises PlanError with every problem found."""
    c = _Checker()
    if not isinstance(raw, dict):
        raise PlanError(["the plan should be a JSON object"])
    given = c.table(copy.deepcopy(raw), "plan", TOP)
    plan = {**copy.deepcopy(TOP), **given}
    plan["title"] = str(plan["title"])[:120]
    plan["seed"] = c.number(plan["seed"], "seed", -1e9, 1e9, 1, True)
    plan["fps"] = c.number(plan["fps"], "fps", 1, 60, 24, True)
    plan["seconds"] = c.number(plan["seconds"], "seconds", 0.5, 300, 8.0)
    size = c.vector(plan["size"], "size", (2,), 64, 4096) or [960, 540]
    if any(s % 2 or s != int(s) for s in size):
        c.say("size", "width and height must be even whole numbers, or the video cannot be encoded")
    plan["size"] = [int(s) for s in size]
    if not isinstance(plan["loop"], bool):
        c.say("loop", "should be true or false")
        plan["loop"] = False
    frames = round(plan["fps"] * plan["seconds"])
    if frames > MAX_FRAMES:
        c.say("seconds", f"makes {frames} frames. The limit is {MAX_FRAMES}")
    plan["frames"] = max(1, frames)
    plan["seconds"] = plan["frames"] / plan["fps"]
    plan["place"] = _place(c, plan["place"])
    plan["eras"] = _eras(c, plan["eras"], folder)
    plan["changes"] = _changes(c, plan)
    plan["camera"] = _camera(c, plan)
    plan["movers"] = _movers(c, plan)
    render = {**RENDER, **c.table(plan["render"], "render", RENDER)}
    render["samples"] = c.number(render["samples"], "render.samples", 1, 4096, 24, True)
    render["threads"] = c.number(render["threads"], "render.threads", 1, 64, 3, True)
    render["bounces"] = c.number(render["bounces"], "render.bounces", 1, 32, 4, True)
    render["motion_blur"] = c.number(render["motion_blur"], "render.motion_blur", 0, 1, 0.35)
    if not isinstance(render["denoise"], bool):
        c.say("render.denoise", "should be true or false")
    plan["render"] = render
    if c.problems:
        raise PlanError(c.problems)
    return plan


def _place(c: _Checker, raw: Any) -> dict[str, Any]:
    own = c.table(raw, "place", ["type", *PLACES["canal"]])
    kind = c.choice(own.get("type", "canal"), "place.type", PLACES, "canal")
    out = {"type": kind, **PLACES[kind], **{k: v for k, v in own.items() if k != "type"}}
    out["width"] = c.number(out["width"], "place.width", 0 if kind == "square" else 6, 60, PLACES[kind]["width"])
    out["side"] = c.number(out["side"], "place.side", 3.0, 30, PLACES[kind]["side"])
    out["length"] = c.number(out["length"], "place.length", 30, 400, PLACES[kind]["length"])
    lots = c.vector(out["lots"], "place.lots", (2,), 5, 30)
    if lots and lots[0] > lots[1]:
        c.say("place.lots", "the first number is the narrowest lot and must not be larger than the second")
    out["lots"] = lots or PLACES[kind]["lots"]
    if out["bridge"] is not None:
        if kind != "canal":
            c.say("place.bridge", "only a canal has a bridge")
        out["bridge"] = c.number(out["bridge"], "place.bridge", 0, max(1.0, out["length"] - 8), 40.0)
    if out["landmark"] is not None:
        out["landmark"] = c.number(out["landmark"], "place.landmark", 12, 80, 26.0)
    return out


def _eras(c: _Checker, raw: Any, folder: Path | None) -> list[dict[str, Any]]:
    if not isinstance(raw, list) or not 2 <= len(raw) <= 6:
        c.say("eras", "a plan needs a list of 2 to 6 eras")
        return []
    out = []
    for i, item in enumerate(raw):
        where = f"eras[{i}]"
        own = c.table(item, where, ["name", "style", "look", "ground", "keep", "props", "skyline", "traffic", "materials", "objects"])
        style = c.choice(own.get("style", "brick"), f"{where}.style", STYLES, "brick")
        base = STYLES[style]
        era = {"name": str(own.get("name", f"era {i + 1}"))[:60], "style": style}
        era["look"] = _look(c, own.get("look", base["look"]), f"{where}.look")
        era["ground"] = c.choice(own.get("ground", base["ground"]), f"{where}.ground", ("cobble", "asphalt", "garden", "paving"), "cobble")
        era["keep"] = c.number(own.get("keep", base["keep"]), f"{where}.keep", 0, 1)
        for field, known in (("props", PROP_RULES), ("skyline", SKYLINE), ("traffic", TRAFFIC)):
            counts = c.table(own.get(field, {}), f"{where}.{field}", known)
            merged = {**base[field], **counts}
            era[field] = {k: int(c.number(v, f"{where}.{field}.{k}", 0, 200, 0, True)) for k, v in merged.items()}
        era["materials"] = _materials(c, own.get("materials", {}), f"{where}.materials")
        era["objects"] = _objects(c, own.get("objects", []), f"{where}.objects", folder, len(raw) - i)
        out.append(era)
    names = [e["name"] for e in out]
    if len(set(names)) != len(names):
        c.say("eras", "two eras have the same name")
    return out


def _look(c: _Checker, raw: Any, where: str) -> dict[str, Any]:
    if isinstance(raw, str):
        return {"preset": c.choice(raw, where, PRESETS, "clear-noon")}
    own = c.table(raw, where, ["preset", *RANGES, *COLOURS])
    if "preset" in own:
        own["preset"] = c.choice(own["preset"], f"{where}.preset", PRESETS, "clear-noon")
    for key, value in list(own.items()):
        if key in RANGES:
            own[key] = c.number(value, f"{where}.{key}", *RANGES[key])
        elif key in COLOURS:
            own[key] = c.vector(value, f"{where}.{key}", (3,), 0, 4) or [1, 1, 1]
    return own


def _materials(c: _Checker, raw: Any, where: str) -> dict[str, Any]:
    out = {}
    for name, value in c.table(raw, where, MATERIALS).items():
        own = c.table(value, f"{where}.{name}", ["color", "roughness"])
        if "color" in own:
            own["color"] = c.vector(own["color"], f"{where}.{name}.color", (3,), 0, 1) or [1, 1, 1]
        if "roughness" in own:
            own["roughness"] = c.number(own["roughness"], f"{where}.{name}.roughness", 0, 1)
        out[name] = own
    return out


def _objects(c: _Checker, raw: Any, where: str, folder: Path | None, eras_left: int) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        c.say(where, "should be a list")
        return []
    out = []
    for i, item in enumerate(raw[:500]):
        w = f"{where}[{i}]"
        own = c.table(item, w, ["kind", "at", "turn", "scale", "tint", "for_eras", "file", "object", "size"])
        kind = c.choice(own.get("kind"), f"{w}.kind", [*HAND_PLACED, "blend"], "tree")
        obj: dict[str, Any] = {"kind": kind, "at": c.vector(own.get("at"), f"{w}.at", (2, 3)) or [0, 0]}
        obj["turn"] = c.number(own.get("turn", 0), f"{w}.turn", -360, 360)
        obj["scale"] = c.number(own.get("scale", 1), f"{w}.scale", 0.01, 100, 1)
        obj["for_eras"] = c.number(own.get("for_eras", 1), f"{w}.for_eras", 1, eras_left, 1, True)
        if "tint" in own:
            obj["tint"] = c.vector(own["tint"], f"{w}.tint", (3,), 0, 1)
        if kind == "blend":
            obj["file"], obj["object"] = _blend_file(c, own, w, folder)
            obj["size"] = c.vector(own.get("size"), f"{w}.size", (3,), 0.01, 500) or [1, 1, 1]
        out.append(obj)
    return out


def _blend_file(c: _Checker, own: dict[str, Any], w: str, folder: Path | None) -> tuple[str, str]:
    name = own.get("file")
    if not isinstance(name, str) or not name.endswith(".blend"):
        c.say(f"{w}.file", "should name a .blend file next to the plan")
        return "", ""
    if folder is not None:
        path, root = (folder / name).resolve(), folder.resolve()
        if root not in path.parents:
            c.say(f"{w}.file", "must be inside the plan's own folder")
        elif not path.is_file():
            c.say(f"{w}.file", f"no file called {name} next to the plan")
    if not isinstance(own.get("object"), str) or not own["object"]:
        c.say(f"{w}.object", "should be the name of the object inside the .blend file")
        return name, ""
    return name, own["object"]


def _changes(c: _Checker, plan: dict[str, Any]) -> list[dict[str, Any]]:
    raw, eras = plan["changes"], len(plan["eras"])
    if not eras:
        return []
    want = eras if plan["loop"] else eras - 1
    if not isinstance(raw, list) or len(raw) != want:
        why = "one after each era, and one back to the first because loop is on" if plan["loop"] else "one between each two eras"
        c.say("changes", f"{eras} eras need {want} change{'s' if want > 1 else ''}: {why}")
        return []
    out, before = [], 0.0
    fields = ["start", "seconds", "speed", "shape", "from", "direction", "object_seconds", "jitter", "enter", "leave", "effects", "seed"]
    for i, item in enumerate(raw):
        w = f"changes[{i}]"
        own = c.table(item, w, fields)
        ch: dict[str, Any] = {"shape": c.choice(own.get("shape", "front"), f"{w}.shape", SHAPES, "front")}
        if "start" not in own:
            c.say(w, 'needs a "start" in seconds')
        ch["start"] = c.number(own.get("start", 0), f"{w}.start", 0, plan["seconds"])
        if "seconds" in own and "speed" in own:
            c.say(w, 'give "seconds" or "speed", not both: one follows from the other')
        if "speed" in own and ch["shape"] == "sequence":
            c.say(w, 'a sequence has no speed. Give "seconds" instead')
        ch["object_seconds"] = c.number(own.get("object_seconds", 1.0), f"{w}.object_seconds", 0.05, 60, 1.0)
        ch["speed"] = c.number(own["speed"], f"{w}.speed", 0.1, 5000, 30.0) if "speed" in own else None
        ch["seconds"] = None if ch["speed"] else c.number(own.get("seconds", 2.5), f"{w}.seconds", 0.1, 300, 2.5)
        if ch["seconds"] and ch["seconds"] < ch["object_seconds"]:
            c.say(w, f"lasts {ch['seconds']:g} s, but each object alone needs object_seconds = {ch['object_seconds']:g} s")
        ch["from"] = c.vector(own.get("from", [0, 0]), f"{w}.from", (2,)) or [0, 0]
        ch["direction"] = c.vector(own.get("direction", [0, 1]), f"{w}.direction", (2,)) or [0, 1]
        if math.hypot(*ch["direction"]) < 1e-6:
            c.say(f"{w}.direction", "must not be [0, 0]")
            ch["direction"] = [0, 1]
        ch["jitter"] = c.number(own.get("jitter", 0.12), f"{w}.jitter", 0, 10)
        ch["seed"] = c.number(own.get("seed", plan["seed"] + i), f"{w}.seed", -1e9, 1e9, 1, True)
        ch["enter"] = c.choice(own.get("enter", "rise"), f"{w}.enter", EFFECTS, "rise")
        ch["leave"] = c.choice(own.get("leave", "dissolve"), f"{w}.leave", EFFECTS, "dissolve")
        ch["effects"] = {}
        for kind, ways in c.table(own.get("effects", {}), f"{w}.effects", KINDS).items():
            ways = c.table(ways, f"{w}.effects.{kind}", ["enter", "leave"])
            ch["effects"][kind] = {k: c.choice(v, f"{w}.effects.{kind}.{k}", EFFECTS, "dissolve") for k, v in ways.items()}
        if ch["start"] < before:
            c.say(w, f"starts at {ch['start']:g} s, before the change ahead of it ends at {before:g} s")
        if ch["seconds"]:
            before = ch["start"] + ch["seconds"]
            if before > plan["seconds"] + 1e-6:
                c.say(w, f"ends at {before:g} s, but the shot is {plan['seconds']:g} s long")
        out.append(ch)
    return out


def _camera(c: _Checker, plan: dict[str, Any]) -> dict[str, Any]:
    own = c.table(plan["camera"] if plan["camera"] is not None else {}, "camera", ["points", "look", "lens", "pace", "clearance", "min_height"])
    out: dict[str, Any] = {}
    points = own.get("points")
    need = 3 if plan["loop"] else 2
    if not isinstance(points, list) or len(points) < need:
        c.say("camera.points", f"needs at least {need} points, each [x, y, z] in metres")
        points = []
    out["points"] = [p for p in (c.vector(p, f"camera.points[{i}]", (3,)) for i, p in enumerate(points[:200])) if p]
    for i, (a, b) in enumerate(zip(out["points"], out["points"][1:])):
        if math.dist(a, b) < 0.01:
            c.say(f"camera.points[{i + 1}]", "is the same as the point before it")
    look = own.get("look", "ahead")
    if look == "ahead":
        out["look"] = "ahead"
    elif isinstance(look, list) and look and not isinstance(look[0], list):
        spot = c.vector(look, "camera.look", (3,))
        out["look"] = [spot] * len(out["points"]) if spot else "ahead"
    elif isinstance(look, list) and len(look) == len(points):
        out["look"] = [c.vector(p, f"camera.look[{i}]", (3,)) or [0, 0, 0] for i, p in enumerate(look)]
    else:
        c.say("camera.look", 'should be "ahead", one spot [x, y, z], or one spot for each camera point')
        out["look"] = "ahead"
    if isinstance(out["look"], list):
        for i, (p, q) in enumerate(zip(out["points"], out["look"])):
            if math.dist(p, q) < 0.5:
                c.say(f"camera.look[{i}]", "is less than half a metre from the camera itself")
    out["lens"] = c.number(own.get("lens", 28), "camera.lens", 8, 300, 28)
    pace = own.get("pace", [[0, 1], [1, 1]] if plan["loop"] else [[0, 0.25], [0.18, 1], [0.8, 1], [1, 0.25]])
    if not isinstance(pace, list) or len(pace) < 2:
        c.say("camera.pace", "should be a list of [time 0..1, speed] pairs")
        pace = [[0, 1], [1, 1]]
    out["pace"] = [k for k in (c.vector(k, f"camera.pace[{i}]", (2,), 0, 1000) for i, k in enumerate(pace)) if k]
    if len(out["pace"]) >= 2:
        times = [k[0] for k in out["pace"]]
        if times[0] != 0 or times[-1] != 1 or any(b <= a for a, b in zip(times, times[1:])):
            c.say("camera.pace", "times must start at 0, end at 1 and increase")
        if all(k[1] == 0 for k in out["pace"]):
            c.say("camera.pace", "every speed is 0, so the camera would never move")
        if plan["loop"] and out["pace"][0][1] != out["pace"][-1][1]:
            c.say("camera.pace", "in a loop the first and last speed must match, or the join shows")
    out["clearance"] = c.number(own.get("clearance", 0.5), "camera.clearance", 0, 50, 0.5)
    out["min_height"] = c.number(own.get("min_height", 0.4), "camera.min_height", 0.05, 50, 0.4)
    return out


def _movers(c: _Checker, plan: dict[str, Any]) -> list[dict[str, Any]]:
    if not isinstance(plan["movers"], list):
        c.say("movers", "should be a list")
        return []
    out = []
    names = [e["name"] for e in plan["eras"]]
    for i, item in enumerate(plan["movers"][:200]):
        w = f"movers[{i}]"
        own = c.table(item, w, ["kind", "era", "path", "speed", "offset", "closed", "tint"])
        m: dict[str, Any] = {"kind": c.choice(own.get("kind"), f"{w}.kind", TRAFFIC, "car")}
        m["era"] = c.choice(own.get("era"), f"{w}.era", names, "") if names else ""
        path = own.get("path")
        if not isinstance(path, list) or len(path) < 2:
            c.say(f"{w}.path", "needs at least 2 points, each [x, y, z]")
            path = []
        m["path"] = [p for p in (c.vector(p, f"{w}.path[{k}]", (3,)) for k, p in enumerate(path)) if p]
        m["speed"] = c.number(own.get("speed", TRAFFIC[m["kind"]]["speed"]), f"{w}.speed", 0, 200, 1)
        m["offset"] = c.number(own.get("offset", 0), f"{w}.offset", 0, 10000)
        m["closed"] = bool(own.get("closed", False))
        if m["closed"] and len(path) < 3:
            c.say(f"{w}.path", "a closed path needs at least 3 points")
        if own.get("tint") is not None:
            m["tint"] = c.vector(own["tint"], f"{w}.tint", (3,), 0, 1)
        out.append(m)
    return out
