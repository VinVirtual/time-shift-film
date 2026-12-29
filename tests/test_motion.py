"""Easing, the spline and the pace: nothing may jump."""
import math

import pytest

from timeshift.easing import EASES, smoother, window
from timeshift.spline import Pace, Path, Spline, dist

POINTS = [(0, 0, 1), (2, 9, 1), (1, 30, 1.5), (-3, 34, 6), (-3, 60, 9)]


@pytest.mark.parametrize("name", sorted(EASES))
def test_eases_run_from_0_to_1_without_a_jump(name):
    f = EASES[name]
    assert f(0) == 0 and f(1) == pytest.approx(1) and f(-3) == 0 and f(9) == pytest.approx(1)
    values = [f(i / 1000) for i in range(1001)]
    assert max(abs(b - a) for a, b in zip(values, values[1:])) < 0.0035


def test_smoother_starts_and_stops_with_no_speed_and_no_push():
    h = 1e-3
    for x in (0.0, 1.0):
        d = 1 if x == 0 else -1
        speed = abs(smoother(x + d * h) - smoother(x)) / h
        push = abs(smoother(x + 2 * d * h) - 2 * smoother(x + d * h) + smoother(x)) / h ** 2
        assert speed < 1e-4 and push < 0.1


def test_window():
    assert window(1, 2, 3) == 0 and window(5, 2, 3) == 1 and window(3.5, 2, 3) == 0.5
    assert window(2, 2, 0) == 1 and window(1.9, 2, 0) == 0


def test_spline_goes_through_its_points():
    s = Spline(POINTS)
    for knot, p in zip(s.knots, POINTS):
        assert s.at(knot) == pytest.approx(p)


@pytest.mark.parametrize("closed", [False, True])
def test_spline_has_no_corner_in_slope_or_bend(closed):
    s = Spline(POINTS, closed)
    h = 1e-4
    for k in s.knots[1:-1]:
        def slope(u):
            return [(b - a) / (2 * h) for a, b in zip(s.at(u - h), s.at(u + h))]

        def bend(u):
            return [(a - 2 * m + b) / h ** 2 for a, m, b in zip(s.at(u - h), s.at(u), s.at(u + h))]
        size = max(map(abs, bend(k)))
        assert slope(k - 2 * h) == pytest.approx(slope(k + 2 * h), abs=8 * h * size)
        assert bend(k - 2 * h) == pytest.approx(bend(k + 2 * h), abs=0.02 * size + 1)


def test_closed_spline_joins_smoothly():
    s = Spline([(10, 0, 5), (0, 10, 5), (-10, 0, 6), (0, -10, 5)], True)
    h = 1e-5
    assert s.at(0) == pytest.approx(s.at(1))
    out = [(b - a) / h for a, b in zip(s.at(0), s.at(h))]
    back = [(b - a) / h for a, b in zip(s.at(1 - h), s.at(1))]
    assert out == pytest.approx(back, abs=0.05)


def test_path_is_walked_at_an_even_speed_however_uneven_the_points():
    path = Path([(0, 0, 0), (0, 1, 0), (0, 2, 0.2), (5, 40, 3), (5, 42, 3)])
    steps = [dist(path.at(i / 400), path.at((i + 1) / 400)) for i in range(400)]
    assert max(steps) / min(steps) < 1.01
    assert sum(steps) == pytest.approx(path.length, rel=1e-3)


def test_straight_line_length_and_heading():
    path = Path([(0, 0, 0), (0, 10, 0)])
    assert path.length == pytest.approx(10)
    assert path.heading(0.5) == pytest.approx(0)
    assert Path([(0, 0, 0), (-10, 0, 0)]).heading(0.5) == pytest.approx(math.pi / 2)


@pytest.mark.parametrize("points,closed", [([(0, 0, 0)], False), ([(0, 0, 0), (0, 0, 0)], False), ([(0, 0, 0), (1, 1, 1)], True)])
def test_curves_that_cannot_be_drawn_are_refused(points, closed):
    with pytest.raises(ValueError):
        Spline(points, closed)


def test_pace_covers_the_whole_way_and_never_goes_back():
    pace = Pace([[0, 0.2], [0.3, 1], [0.7, 0], [1, 2]])
    values = [pace.progress(i / 5000) for i in range(5001)]
    assert values[0] == 0 and values[-1] == 1
    assert all(b >= a - 1e-12 for a, b in zip(values, values[1:]))


def test_pace_speed_and_progress_agree():
    pace = Pace([[0, 0.2], [0.3, 1], [1, 0.4]])
    h = 1e-4
    for i in range(1, 40):
        x = i / 40
        assert (pace.progress(x + h) - pace.progress(x - h)) / (2 * h) == pytest.approx(pace.speed(x), abs=2e-3)


@pytest.mark.parametrize("keys", [[[0.1, 1], [1, 1]], [[0, 1], [0.9, 1]], [[0, 1], [0.5, 1], [0.5, 2], [1, 1]], [[0, -1], [1, 1]], [[0, 0], [1, 0]]])
def test_bad_pace_is_refused(keys):
    with pytest.raises(ValueError):
        Pace(keys)


def test_camera_speed_in_a_shot_never_jumps(shot):
    dt = 1 / 240
    spots = [shot.camera(i * dt)[0] for i in range(int(shot.seconds / dt) + 1)]
    speed = [dist(a, b) / dt for a, b in zip(spots, spots[1:])]
    assert max(abs(b - a) for a, b in zip(speed, speed[1:])) < 0.02 * max(speed)


def test_camera_aim_never_jumps(shot):
    def aim(t):
        a, b = shot.camera(t)
        n = dist(a, b)
        return [(q - p) / n for p, q in zip(a, b)]
    dt = 1 / 240
    turns = [dist(aim(i * dt), aim((i + 1) * dt)) for i in range(int(shot.seconds / dt))]
    assert max(turns) < math.radians(1.0)
