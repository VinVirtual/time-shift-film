"""Every object fully old before and fully new after, whatever the shape of the change."""
import pytest

from timeshift.change import EFFECTS, GONE, WHOLE, Change, part_amount, pose, presence, sequence_order
from timeshift.plan import PlanError, check_plan
from timeshift.shot import Shot


def era_at(shot, t):
    """The era number when no change is running, else None."""
    for i, c in enumerate(shot.changes):
        if t <= c.start:
            return i
        if t < c.end:
            return None
    return len(shot.changes) % len(shot.plan["eras"])


@pytest.mark.parametrize("which", ["shot", "loop_shot"])
def test_only_the_right_era_stands_outside_a_change(which, request):
    s = request.getfixturevalue(which)
    moments = [0.0, s.seconds] + [x for c in s.changes for x in (c.start, c.end)]
    for t in moments:
        era = era_at(s, t)
        assert era is not None
        for thing in s.world.things:
            if thing.mover:
                continue
            poses = s.thing_state(thing, t).poses
            assert poses == [WHOLE if era in thing.eras else GONE] * len(poses), (thing.key, t)


@pytest.mark.parametrize("shape", ["front", "radius", "sequence"])
def test_each_shape_covers_every_object_inside_its_time(small, shape):
    small["changes"][0]["shape"] = shape
    small["changes"][0]["jitter"] = 0.6
    s = Shot(check_plan(small))
    c = s.changes[0]
    begins = [s.starts[t.key][0] for t in s.world.things]
    assert min(begins) >= c.start and max(begins) + c.object_seconds <= c.end + 1e-9
    assert max(begins) - min(begins) > 0.5 * (c.last_start - c.start)


def test_the_ground_changes_inside_the_same_time(shot):
    for c in shot.changes:
        for x in range(-60, 61, 12):
            for y in range(-60, 161, 12):
                assert c.start <= c.start_time(x, y) <= c.last_start + 1e-9


def test_a_front_reaches_near_things_first_at_its_speed():
    c = Change(1.0, 9.0, "front", 1.0, (0, 0), (0, 1), 10.0, 100.0)
    assert c.start_time(5, -20) == 1.0
    assert c.start_time(-7, 20) == pytest.approx(3.0)
    assert c.start_time(0, 40) - c.start_time(0, 30) == pytest.approx(1.0)


def test_a_radius_grows_the_same_in_every_direction():
    c = Change(0.0, 9.0, "radius", 1.0, (2, 3), (0, 1), 10.0, 100.0)
    assert c.start_time(2, 3) == 0
    assert c.start_time(22, 3) == pytest.approx(c.start_time(2, -17)) == pytest.approx(2.0)


def test_sequence_order_is_seeded_and_even():
    spots = [(f"lot{i}", float(i * 8), 0.0) for i in range(9)]
    a = sequence_order(spots, 4)
    assert a == sequence_order(list(reversed(spots)), 4)
    assert a != sequence_order(spots, 5)
    assert sorted(s for _, _, s in a) == pytest.approx([i / 8 for i in range(9)])


def test_in_a_sequence_a_lot_changes_as_one(small):
    small["changes"][0].update(shape="sequence", jitter=0)
    s = Shot(check_plan(small))
    lots = {}
    for t in s.world.things:
        if t.key.startswith("lot"):
            lots.setdefault(t.key.rsplit("-", 1)[0], set()).add(round(s.starts[t.key][0], 6))
    assert all(len(v) == 1 for v in lots.values())
    assert len({next(iter(v)) for v in lots.values()}) == len(lots)


def test_things_in_both_eras_never_move():
    c = Change(1, 3, "front", 1.0)
    for t in (0, 1.2, 1.8, 2.9, 5):
        assert presence((0, 1), 2, [c], [1.0], t).how == "in"
    assert presence((2,), 3, [c, Change(4, 6, "front", 1.0)], [1.0, 4.0], 1.5).how == "out"


@pytest.mark.parametrize("how", ["enter", "leave"])
@pytest.mark.parametrize("count", [1, 2, 6])
def test_parts_start_and_end_clean_and_never_turn_back(how, count):
    for i in range(count):
        run = [part_amount(how, k / 200, i, count) for k in range(201)]
        assert (run[0], run[-1]) == ((0, 1) if how == "enter" else (1, 0))
        pairs = list(zip(run, run[1:]))
        assert all(b >= a for a, b in pairs) if how == "enter" else all(b <= a for a, b in pairs)


def test_new_buildings_rise_from_the_ground_and_old_ones_go_from_the_top():
    assert part_amount("enter", 0.6, 0, 5) > part_amount("enter", 0.6, 4, 5)
    assert part_amount("leave", 0.3, 0, 5) > part_amount("leave", 0.3, 4, 5)


@pytest.mark.parametrize("effect", EFFECTS)
def test_effects_meet_the_whole_object_without_a_pop(effect):
    assert pose(effect, 1.0, 10.0) is WHOLE and pose(effect, 0.0, 10.0) is GONE
    near = pose(effect, 0.999, 10.0, 1)
    assert near.drop < 0.01 and near.dissolve < 0.01 and abs(near.tilt) < 0.01
    assert near.squash > 0.99 and near.scale > 0.99 and near.shrink > 0.99
    far = pose(effect, 0.001, 10.0)
    hidden = far.drop > 9.9 or far.dissolve > 0.99 or far.squash < 0.01 or far.scale < 0.01
    assert hidden


def test_unknown_effect_is_refused():
    with pytest.raises(ValueError):
        pose("teleport", 0.5, 1.0)


def test_poses_move_little_from_frame_to_frame(shot):
    for thing in shot.world.things[::7]:
        last = None
        for i in range(shot.plan["frames"] * 4):
            now = shot.thing_state(thing, i / 96).poses[-1]
            if last and last.visible and now.visible:
                assert abs(now.dissolve - last.dissolve) < 0.1 and abs(now.scale - last.scale) < 0.12
            last = now


def test_a_moving_thing_changes_when_the_front_reaches_it(shot):
    c = shot.changes[0]
    movers = [t for t in shot.world.things if t.mover and t.eras == (0,)]
    assert movers
    for m in movers:
        t = shot.starts[m.key][0]
        assert c.start <= t <= c.last_start
        if c.start < t < c.last_start:
            x, y, _ = shot.mover_at(m, t)[0]
            assert c.start_time(x, y) == pytest.approx(t, abs=0.05)
        assert not any(p.visible for p in shot.thing_state(m, c.end).poses)


def test_a_front_too_slow_to_finish_is_reported(small):
    small["changes"][1] = {"start": 3.2, "speed": 5, "shape": "front"}
    with pytest.raises(PlanError, match=r"changes\[1\]: ends at .* m/s it needs"):
        Shot(check_plan(small))


def test_a_front_that_runs_into_the_next_change_is_reported(small):
    small["changes"][0] = {"start": 0.8, "speed": 30, "shape": "front"}
    with pytest.raises(PlanError, match=r"changes\[1\]: starts at 3.2 s, before"):
        Shot(check_plan(small))
