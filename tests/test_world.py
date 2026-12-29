"""Buildings, streets, seeds, light, weather, the loop and the clearance check."""
import math
import random

import pytest

from timeshift import houses, props, vehicles, weather
from timeshift.clearance import box_distance, check_camera, describe
from timeshift.looks import PRESETS, RANGES, blend, look_at_time, resolve, sun_direction
from timeshift.mesh import Mesh, rounded, wall
from timeshift.place import build_world, lots
from timeshift.plan import check_plan
from timeshift.shot import Shot
from timeshift.world import Front, local_to_world, world_to_local

SHAPES = {**{f"house {k}": lambda rng, f=f: [m for _, m in f(8.0, 11.0, rng)] for k, f in houses.DESIGNS.items()},
          **{n: lambda rng, f=getattr(m, n): [f(rng)] for m, names in (
              (props, "gas_lamp street_lamp garden_lamp tree shrub reeds bench bollard cargo handcart person cafe bed smokestack block turbine clock_tower fountain arch_bridge"),
              (vehicles, "barge rowboat tourboat ferry car van cart drone")) for n in names.split()}}


@pytest.mark.parametrize("name", sorted(SHAPES))
def test_generators_give_sound_meshes_and_repeat(name):
    first, again = SHAPES[name](random.Random(4)), SHAPES[name](random.Random(4))
    for a, b in zip(first, again, strict=True):
        assert a.verts == b.verts and a.faces == b.faces and a.mats == b.mats
        assert len(a) > 0 and len(a.faces) == len(a.mats) == len(a.smooth)
        assert all(math.isfinite(c) for v in a.verts for c in v)
        assert all(0 <= i < len(a.verts) for f in a.faces for i in f)
        assert all(len(set(f)) == len(f) >= 3 for f in a.faces)


def test_every_material_a_generator_uses_exists():
    text = (__import__("pathlib").Path(__file__).parent.parent / "stage" / "materials.py").read_text()
    known = text[text.index("RECIPES = {"):]
    used = {m for make in SHAPES.values() for s in range(6) for mesh in make(random.Random(s)) for m in mesh.mats}
    assert not [m for m in used if f'"{m}":' not in known]


@pytest.mark.parametrize("design", sorted(houses.DESIGNS))
def test_storeys_stack_and_stay_on_their_lot(design):
    for seed in range(12):
        parts = houses.DESIGNS[design](7.0, 11.0, random.Random(seed))
        tops = [m.bounds()[1][2] for _, m in parts]
        assert tops == sorted(tops) and 6 < tops[-1] < 32
        for _, m in parts:
            lo, hi = m.bounds()
            assert lo[0] > -0.3 and hi[0] < 7.3 and lo[1] > -2.2 and hi[1] < 11.6


def test_walls_refuse_openings_that_overlap():
    with pytest.raises(ValueError):
        wall(Mesh(), 0, 5, 0, 3, [(1, 3, 1, 2), (2.5, 4, 1, 2)], "brick")
    m = Mesh()
    wall(m, 0, 4, 0, 3, [(1, 2, 1, 2)], "brick")
    front = sum(_area(m, f) for f in m.faces if all(abs(m.verts[i][1]) < 1e-9 for i in f))
    assert front == pytest.approx(4 * 3 - 1)


def _area(m, f):
    p = [m.verts[i] for i in f]
    return abs(sum(p[i][0] * p[(i + 1) % len(p)][2] - p[(i + 1) % len(p)][0] * p[i][2] for i in range(len(p)))) / 2


def test_rounded_corners_stay_inside():
    pts = rounded(0, 4, 0, 2, 9)
    assert all(-1e-9 <= x <= 4 + 1e-9 and -1e-9 <= y <= 2 + 1e-9 for x, y in pts)


def test_same_seed_same_world_other_seed_other_world(small):
    a, b = build_world(check_plan(small)), build_world(check_plan(small))
    assert [(t.key, t.at, t.turn, t.tint, t.eras) for t in a.things] == [(t.key, t.at, t.turn, t.tint, t.eras) for t in b.things]
    assert all(a.meshes[k].verts == b.meshes[k].verts for k in a.meshes)
    small["seed"] = 4
    c = build_world(check_plan(small))
    assert [t.at for t in a.things] != [t.at for t in c.things]


def test_adding_lamps_does_not_move_the_houses(small):
    a = build_world(check_plan(small))
    small["eras"][0]["props"] = {"gas_lamp": 3}
    b = build_world(check_plan(small))
    pick = [[(t.key, t.at, t.eras) for t in w.things if t.kind == "building"] for w in (a, b)]
    assert pick[0] == pick[1]


@pytest.mark.parametrize("place", ["canal", "street", "square"])
def test_every_place_fills_its_lots_in_every_era(small, place):
    small["place"] = {"type": place}
    plan = check_plan(small)
    world = build_world(plan)
    names = lots(plan, world)
    for f, front in enumerate(world.fronts):
        assert sum(w for _, k, _, w in names if k == f) == pytest.approx(front.length)
    for name, *_ in names:
        eras = sorted(e for t in world.things if t.key.startswith(name + "-e") for e in t.eras)
        assert eras == [0, 1, 2]


def test_street_furniture_does_not_overlap(shot):
    for era in range(3):
        spots = [t.at for t in shot.world.things if t.eras == (era,) and t.kind in ("tree", "lamp", "prop", "person") and not t.mover]
        assert min(math.dist(a, b) for i, a in enumerate(spots) for b in spots[i + 1:]) > 0.8


def test_place_and_measure_turn_together():
    p = local_to_world((3, 4, 1), 0.7, (2, -1, 5))
    assert world_to_local((3, 4, 1), 0.7, p) == pytest.approx((2, -1, 5))
    front = Front(-14, 0, math.pi / 2, 50)
    assert front.place(10, 2) == pytest.approx((-12, 10))
    assert front.gap(-12, 10) == pytest.approx(2)


# -- light and weather --------------------------------------------------------
@pytest.mark.parametrize("name", sorted(PRESETS))
def test_presets_are_complete_and_in_range(name):
    look = resolve(name)
    assert all(lo <= look[k] <= hi for k, (lo, hi) in RANGES.items())
    x, y, z = sun_direction(look)
    assert math.hypot(x, y, z) == pytest.approx(1) and z > 0


def test_the_sun_takes_the_short_way_round():
    a, b = resolve({"sun_azimuth": 350.0}), resolve({"sun_azimuth": 20.0})
    assert blend(a, b, 0.5)["sun_azimuth"] == pytest.approx(365.0)


def test_light_and_sky_never_pop(shot):
    last = shot.look(0)
    for i in range(1, shot.plan["frames"] * 4):
        now = shot.look(i / 96)
        for k, (lo, hi) in RANGES.items():
            step = abs(now[k] - last[k])
            step = min(step, abs(step - 360)) if k == "sun_azimuth" else step
            assert step <= 0.02 * (hi - lo), (k, i)
        last = now


def test_look_is_the_eras_own_outside_the_changes(shot):
    assert look_at_time(shot.looks, shot.changes, 0) == shot.looks[0]
    assert shot.look(shot.changes[0].end)["haze"] == pytest.approx(shot.looks[1]["haze"])
    assert shot.look(shot.seconds) == shot.looks[2]


@pytest.mark.parametrize("kind", sorted(weather.KINDS))
def test_weather_grows_piece_by_piece_and_loops(kind):
    eye = (1.0, 2.0, 3.0)
    assert weather.pieces(kind, 0, eye, 1.0) == []
    few, more = weather.pieces(kind, 0.1, eye, 1.0), weather.pieces(kind, 0.2, eye, 1.0)
    assert len(few) < len(more) and few[:-1] == more[:len(few) - 1]
    start, end = weather.pieces(kind, 0.1, eye, 0.0, 7.0), weather.pieces(kind, 0.1, eye, 7.0, 7.0)
    for a, b in zip(start, end, strict=True):
        assert b[4] == pytest.approx(a[4], abs=1e-6)
        assert a[4] < 1e-6 or a[:3] == pytest.approx(b[:3], abs=1e-6)


# -- the loop -----------------------------------------------------------------
def test_a_loop_ends_where_it_began(loop_shot):
    a, b = loop_shot.state(0.0), loop_shot.state(loop_shot.seconds)
    assert a["camera"] == pytest.approx(b["camera"], abs=1e-6)
    assert a["target"] == pytest.approx(b["target"], abs=1e-6)
    assert a["ripple"] == pytest.approx(b["ripple"], abs=1e-6)
    for k in a["look"]:
        assert a["look"][k] == pytest.approx(b["look"][k]) or k == "sun_azimuth"
    assert sun_direction(a["look"]) == pytest.approx(sun_direction(b["look"]))
    for x, y in zip(a["things"], b["things"], strict=True):
        assert x.poses == y.poses, x.thing.key
        if any(p.visible for p in x.poses):
            assert x.at == pytest.approx(y.at, abs=1e-5), x.thing.key
            assert math.cos(x.turn - y.turn) == pytest.approx(1)


def test_a_loop_joins_at_the_same_speed(loop_shot):
    h = 1e-3
    s = loop_shot
    out = [(b - a) / h for a, b in zip(s.camera(0)[0], s.camera(h)[0])]
    back = [(b - a) / h for a, b in zip(s.camera(s.seconds - h)[0], s.camera(s.seconds)[0])]
    assert out == pytest.approx(back, abs=0.05)


def test_a_loop_has_no_double_frame(loop_shot):
    last = loop_shot.time_of(loop_shot.plan["frames"] - 1)
    assert last == pytest.approx(loop_shot.seconds - 1 / 24)


def test_looking_ahead_works_in_a_loop(ring):
    ring["camera"]["look"] = "ahead"
    s = Shot(check_plan(ring))
    assert s.camera(0)[1] == pytest.approx(s.camera(s.seconds)[1], abs=1e-6)


# -- clearance ----------------------------------------------------------------
def test_box_distance():
    box = ((0, 0, 0), (2, 2, 2))
    assert box_distance((1, 1, 1), box) == 0
    assert box_distance((5, 1, 1), box) == 3
    assert box_distance((3, 3, 3), box) == pytest.approx(math.sqrt(3))


def test_a_clear_path_has_no_hits(shot):
    assert check_camera(shot) == []


def test_flying_into_a_house_is_found_with_a_frame_and_a_point(small):
    small["camera"]["points"][2] = [16, 29, 3]
    s = Shot(check_plan(small))
    hits = check_camera(s)
    assert any(h.thing.startswith("lot") and h.distance == 0 for h in hits)
    assert any("camera is inside" in line and "camera.points[2]" in line for line in describe(s, hits))


def test_the_bridge_is_open_underneath_but_not_beside(small):
    small["camera"]["points"][2] = [5.6, 29, -0.35]
    assert "bridge" in [h.thing for h in check_camera(Shot(check_plan(small)))]
    small["camera"]["points"][2] = [0, 30, 1.6]
    assert "bridge" in [h.thing for h in check_camera(Shot(check_plan(small)))]


def test_diving_under_water_is_found(small):
    small["camera"]["points"][1] = [0, 10, -1.5]
    assert "the water" in [h.thing for h in check_camera(Shot(check_plan(small)))]


def test_a_boat_only_counts_in_its_own_era(small):
    small["movers"] = [{"kind": "barge", "era": "later", "path": [[0, -10, -1.6], [0, 20, -1.6]], "speed": 0, "offset": 8}]
    assert "own-barge-0" not in [h.thing for h in check_camera(Shot(check_plan(small)))]
    small["movers"][0]["era"] = "old"
    assert "own-barge-0" in [h.thing for h in check_camera(Shot(check_plan(small)))]
