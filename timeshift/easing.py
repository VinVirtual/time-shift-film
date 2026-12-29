"""Easing curves. Each maps 0..1 to 0..1 and is clamped outside."""

from __future__ import annotations


def clamp01(x: float) -> float:
    return 0.0 if x <= 0.0 else 1.0 if x >= 1.0 else x


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def linear(x: float) -> float:
    return clamp01(x)


def smooth(x: float) -> float:
    """No jump in speed at either end."""
    x = clamp01(x)
    return x * x * (3.0 - 2.0 * x)


def smoother(x: float) -> float:
    """No jump in speed or in acceleration at either end."""
    x = clamp01(x)
    return x * x * x * (x * (6.0 * x - 15.0) + 10.0)


def ease_in(x: float) -> float:
    x = clamp01(x)
    return x * x * x


def ease_out(x: float) -> float:
    x = 1.0 - clamp01(x)
    return 1.0 - x * x * x


def settle(x: float) -> float:
    """Arrives a little high, then settles. Starts and ends without a jump."""
    x = clamp01(x)
    return smoother(x) + 0.35 * (x * (1.0 - x)) ** 2 * x * 4.0


EASES = {
    "linear": linear,
    "smooth": smooth,
    "smoother": smoother,
    "in": ease_in,
    "out": ease_out,
    "settle": settle,
}


def window(t: float, start: float, length: float) -> float:
    """Where t is inside [start, start + length], as 0..1."""
    if length <= 0.0:
        return 1.0 if t >= start else 0.0
    return clamp01((t - start) / length)
