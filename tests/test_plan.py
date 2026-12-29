"""The plan checker fails early, says where, and lists everything at once."""
import json

import pytest

from timeshift.plan import MAX_PLAN_BYTES, PlanError, check_plan, load_plan


def problems(plan, folder=None):
    with pytest.raises(PlanError) as err:
        check_plan(plan, folder)
    return "\n".join(err.value.problems)


def test_a_small_plan_is_filled_in(small):
    plan = check_plan(small)
    assert plan["frames"] == 144 and plan["render"]["samples"] == 24
    assert plan["eras"][1]["ground"] == "asphalt" and plan["changes"][0]["enter"] == "rise"
    assert plan["place"]["lots"] == [6.0, 10.0]


def test_checking_does_not_touch_the_input(small):
    before = json.dumps(small)
    check_plan(small)
    assert json.dumps(small) == before


@pytest.mark.parametrize("path,value,message", [
    (("fps",), "24", "fps: should be a whole number"),
    (("fps",), 0, "fps: is 0, but must be between 1 and 60"),
    (("seconds",), float("nan"), "seconds: should be a number"),
    (("seconds",), True, "seconds: should be a number"),
    (("size",), [321, 180], "size: width and height must be even"),
    (("seed",), 1.5, "seed: should be a whole number"),
    (("loop",), "yes", "loop: should be true or false"),
    (("place", "type"), "cannal", 'Did you mean "canal"'),
    (("place", "bridge"), 500, "place.bridge: is 500"),
    (("place", "lots"), [12, 6], "place.lots: the first number"),
    (("eras", 0, "style"), "bricks", 'eras[0].style: "bricks" is not one of'),
    (("eras", 0, "look"), "sunny", "eras[0].look"),
    (("eras", 0, "look"), {"haze": 3}, "eras[0].look.haze: is 3"),
    (("eras", 0, "look"), {"sun_colour": [1, 1, 1]}, 'Did you mean "sun_color"'),
    (("eras", 0, "props"), {"tree": -1}, "eras[0].props.tree"),
    (("eras", 1, "materials"), {"brick": {"color": [2, 0, 0]}}, "materials.brick.color[0]"),
    (("eras", 1, "name"), "old", "two eras have the same name"),
    (("changes", 0, "shape"), "wave", 'changes[0].shape: "wave" is not one of front, radius, sequence'),
    (("changes", 0, "speed"), 20, 'give "seconds" or "speed", not both'),
    (("changes", 0, "object_seconds"), 4, "but each object alone needs"),
    (("changes", 0, "direction"), [0, 0], "must not be [0, 0]"),
    (("changes", 1, "start"), 1.0, "changes[1]: starts at 1 s, before the change ahead of it ends at 2.6 s"),
    (("changes", 1, "seconds"), 9, "changes[1]: ends at 12.2 s, but the shot is 6 s long"),
    (("changes", 0, "effects"), {"tree": {"enter": "explode"}}, "changes[0].effects.tree.enter"),
    (("camera", "points"), [[0, 0, 1]], "camera.points: needs at least 2 points"),
    (("camera", "points"), [[0, 0, 1], [0, 0, 1], [0, 5, 1]], "camera.points[1]: is the same as the point before it"),
    (("camera", "points"), [[0, 0, 1], [0, 5]], "camera.points[1]: should be a list of 3 numbers"),
    (("camera", "look"), [[0, 0, 0]], "camera.look: should be"),
    (("camera", "pace"), [[0, 1], [0.5, 1]], "camera.pace: times must start at 0"),
    (("render",), {"gpu": True}, 'render: "gpu" is not a setting'),
    (("movers",), [{"kind": "car", "era": "never", "path": [[0, 0, 0], [0, 9, 0]]}], "movers[0].era"),
    (("movers",), [{"kind": "car", "era": "old", "path": []}], "movers[0].path: needs at least 2 points"),
])
def test_mistakes_are_named(small, path, value, message):
    spot = small
    for key in path[:-1]:
        spot = spot[key]
    spot[path[-1]] = value
    assert message in problems(small)


def test_all_mistakes_are_listed_at_once(small):
    small["fps"], small["size"] = 0, [3, 3]
    small["camera"]["lense"] = 30
    text = problems(small)
    assert "fps" in text and "size" in text and 'Did you mean "lens"' in text


def test_missing_parts(small):
    assert "eras: a plan needs a list of 2 to 6 eras" in problems({})
    del small["changes"][0]
    assert "3 eras need 2 changes" in problems(small)


def test_a_loop_needs_a_way_back_and_matching_speeds(ring):
    ring["camera"]["pace"] = [[0, 1], [1, 2]]
    assert "first and last speed must match" in problems(ring)
    ring["camera"].pop("pace")
    ring["changes"].pop()
    assert "one back to the first because loop is on" in problems(ring)


def test_too_many_frames(small):
    small.update(seconds=300, fps=60)
    assert "The limit is 3600" in problems(small)


def own(small, **more):
    small["eras"][0]["objects"] = [{"kind": "blend", "at": [0, 0], "object": "Boat", "size": [1, 2, 1], **more}]
    return small


def test_blend_files_must_be_inside_the_plan_folder(small, tmp_path):
    inside = tmp_path / "film"
    inside.mkdir()
    (tmp_path / "secret.blend").write_bytes(b"x")
    (inside / "boat.blend").write_bytes(b"x")
    assert "must be inside the plan's own folder" in problems(own(small, file="../secret.blend"), inside)
    assert "must be inside the plan's own folder" in problems(own(small, file=str(tmp_path / "secret.blend")), inside)
    (inside / "link.blend").symlink_to(tmp_path / "secret.blend")
    assert "must be inside the plan's own folder" in problems(own(small, file="link.blend"), inside)
    assert "no file called" in problems(own(small, file="ship.blend"), inside)
    assert "should name a .blend file" in problems(own(small, file="boat.py"), inside)
    assert check_plan(own(small, file="boat.blend"), inside)["eras"][0]["objects"][0]["file"] == "boat.blend"


def test_files_that_are_not_plans(tmp_path):
    with pytest.raises(PlanError, match="no plan at"):
        load_plan(tmp_path)
    p = tmp_path / "plan.json"
    p.write_text("{ nope")
    with pytest.raises(PlanError, match="not valid JSON"):
        load_plan(tmp_path)
    p.write_text("[1]")
    with pytest.raises(PlanError, match="should be a JSON object"):
        load_plan(p)
    p.write_text(" " * (MAX_PLAN_BYTES + 1))
    with pytest.raises(PlanError, match="not a plan"):
        load_plan(p)
