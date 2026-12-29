"""A smooth curve through points, walked at a chosen speed.

The curve is a cubic spline with continuous first and second derivatives, open
or closed. Path re-times it by length, so the speed is what the pace says and
not a side effect of how far apart the points are.
"""

from __future__ import annotations

import bisect
import math
from typing import Sequence

from .easing import smoother

Vec = tuple[float, float, float]


def dist(a: Sequence[float], b: Sequence[float]) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def _solve(matrix: list[list[float]], rhs: list[list[float]]) -> list[list[float]]:
    """Gaussian elimination with pivoting. Small systems only."""
    n = len(matrix)
    rows = [list(matrix[i]) + list(rhs[i]) for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(rows[r][col]))
        if abs(rows[pivot][col]) < 1e-12:
            raise ValueError("the points do not define a curve")
        rows[col], rows[pivot] = rows[pivot], rows[col]
        for r in range(col + 1, n):
            k = rows[r][col] / rows[col][col]
            if k:
                rows[r] = [a - k * b for a, b in zip(rows[r], rows[col])]
    out: list[list[float]] = [[] for _ in range(n)]
    width = len(rhs[0])
    for r in range(n - 1, -1, -1):
        out[r] = [
            (rows[r][n + d] - sum(rows[r][c] * out[c][d] for c in range(r + 1, n))) / rows[r][r]
            for d in range(width)
        ]
    return out


class Spline:
    """C2 cubic spline. knots run 0..1 by chord length unless given."""

    def __init__(self, points: Sequence[Sequence[float]], closed: bool = False,
                 knots: Sequence[float] | None = None):
        pts = [tuple(float(c) for c in p) for p in points]
        if closed and dist(pts[0], pts[-1]) > 1e-9:
            pts.append(pts[0])
        if len(pts) < 2:
            raise ValueError("a curve needs at least two points")
        if closed and len(pts) < 4:
            raise ValueError("a closed curve needs at least three different points")
        if knots is None:
            run = [0.0]
            for a, b in zip(pts, pts[1:]):
                step = dist(a, b)
                if step < 1e-9:
                    raise ValueError("two points next to each other are the same")
                run.append(run[-1] + step)
            knots = [k / run[-1] for k in run]
        if len(knots) != len(pts):
            raise ValueError("one knot is needed for each point")
        self.points, self.knots, self.closed = pts, list(knots), closed
        self.second = self._second_derivatives()

    def _second_derivatives(self) -> list[list[float]]:
        p, k = self.points, self.knots
        n = len(p) - 1
        dim = len(p[0])
        h = [k[i + 1] - k[i] for i in range(n)]
        if n == 1:
            return [[0.0] * dim, [0.0] * dim]

        def slope(i: int, d: int) -> float:
            return (p[i + 1][d] - p[i][d]) / h[i]

        if not self.closed:
            size = n + 1
            m = [[0.0] * size for _ in range(size)]
            r = [[0.0] * dim for _ in range(size)]
            m[0][0] = m[n][n] = 1.0
            for i in range(1, n):
                m[i][i - 1], m[i][i], m[i][i + 1] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
                r[i] = [6 * (slope(i, d) - slope(i - 1, d)) for d in range(dim)]
            return _solve(m, r)
        m = [[0.0] * n for _ in range(n)]
        r = []
        for i in range(n):
            prev = (i - 1) % n
            m[i][prev] += h[prev]
            m[i][i] += 2 * (h[prev] + h[i])
            m[i][(i + 1) % n] += h[i]
            r.append([6 * (slope(i, d) - slope(prev, d)) for d in range(dim)])
        s = _solve(m, r)
        return s + [s[0]]

    def at(self, u: float) -> tuple[float, ...]:
        u = u % 1.0 if self.closed and not 0.0 <= u <= 1.0 else min(1.0, max(0.0, u))
        k = self.knots
        i = min(len(k) - 2, max(0, bisect.bisect_right(k, u) - 1))
        h = k[i + 1] - k[i]
        a, b = (k[i + 1] - u) / h, (u - k[i]) / h
        p, q = self.points[i], self.points[i + 1]
        s, t = self.second[i], self.second[i + 1]
        return tuple(
            a * p[d] + b * q[d] + ((a ** 3 - a) * s[d] + (b ** 3 - b) * t[d]) * h * h / 6.0
            for d in range(len(p))
        )


class Pace:
    """Relative speed over the shot, given as [time 0..1, speed] pairs.

    Between two pairs the speed follows a curve with no corner, so neither the
    speed nor the acceleration ever jumps. progress(x) is the distance covered.
    """

    STEPS = 2000

    def __init__(self, keys: Sequence[Sequence[float]] | None = None):
        keys = [tuple(map(float, k)) for k in (keys or [(0.0, 1.0), (1.0, 1.0)])]
        if keys[0][0] != 0.0 or keys[-1][0] != 1.0:
            raise ValueError("the pace must start at time 0 and end at time 1")
        if any(b[0] <= a[0] for a, b in zip(keys, keys[1:])):
            raise ValueError("the pace times must increase")
        if any(k[1] < 0 for k in keys) or all(k[1] == 0 for k in keys):
            raise ValueError("pace speeds must not be negative and not all zero")
        self.keys = keys
        table = [0.0]
        for i in range(self.STEPS):
            a, b = i / self.STEPS, (i + 1) / self.STEPS
            table.append(table[-1] + (self._raw(a) + 4 * self._raw((a + b) / 2) + self._raw(b)) / 6 / self.STEPS)
        self.total = table[-1]
        self.table = [v / self.total for v in table]

    def _raw(self, x: float) -> float:
        for (t0, v0), (t1, v1) in zip(self.keys, self.keys[1:]):
            if x <= t1:
                return v0 + (v1 - v0) * smoother((x - t0) / (t1 - t0))
        return self.keys[-1][1]

    def speed(self, x: float) -> float:
        """Speed at time x, where 1 is the average over the shot."""
        return self._raw(min(1.0, max(0.0, x))) / self.total

    def progress(self, x: float) -> float:
        if x <= 0.0:
            return 0.0
        if x >= 1.0:
            return 1.0
        pos = x * self.STEPS
        i = int(pos)
        f, h = pos - i, 1.0 / self.STEPS
        y0, y1 = self.table[i], self.table[i + 1]
        m0, m1 = self.speed(i * h) * h, self.speed((i + 1) * h) * h
        return ((2 * f ** 3 - 3 * f * f + 1) * y0 + (f ** 3 - 2 * f * f + f) * m0
                + (3 * f * f - 2 * f ** 3) * y1 + (f ** 3 - f * f) * m1)


class Path:
    """A spline walked by length."""

    STEPS = 3000

    def __init__(self, points: Sequence[Sequence[float]], closed: bool = False):
        self.spline = Spline(points, closed)
        self.closed = closed
        run, last = [0.0], self.spline.at(0.0)
        for i in range(1, self.STEPS + 1):
            now = self.spline.at(i / self.STEPS)
            run.append(run[-1] + dist(last, now))
            last = now
        self.run, self.length = run, run[-1]

    def knob(self, fraction: float) -> float:
        """The spline parameter after this fraction of the length."""
        if self.closed and not 0.0 <= fraction <= 1.0:
            fraction %= 1.0
        want = min(1.0, max(0.0, fraction)) * self.length
        i = min(self.STEPS - 1, max(0, bisect.bisect_right(self.run, want) - 1))
        gap = self.run[i + 1] - self.run[i]
        return (i + ((want - self.run[i]) / gap if gap > 0 else 0.0)) / self.STEPS

    def at(self, fraction: float) -> tuple[float, ...]:
        return self.spline.at(self.knob(fraction))

    def heading(self, fraction: float) -> float:
        """Direction of travel on the ground, radians, 0 along +y, positive to the left."""
        e = 1e-3
        lo, hi = (fraction - e, fraction + e) if self.closed else (max(0, fraction - e), min(1, fraction + e))
        a, b = self.at(lo), self.at(hi)
        return math.atan2(-(b[0] - a[0]), b[1] - a[1])
