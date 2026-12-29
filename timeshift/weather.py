"""Rain, snow and drifting petals: small pieces in a box that travels with the camera.

Positions are fixed in the world and wrap round the box, so the camera moves
through them. In a loop every piece falls a whole number of boxes.
"""

from __future__ import annotations

import math
import random
from functools import lru_cache
from typing import Sequence

from .easing import smooth

SIZE = (26.0, 26.0, 12.0)
KINDS = {                 # pieces at full strength, fall m/s, sideways sway m, half length m, half width m
    "rain": (2600, 9.0, 0.0, 0.22, 0.004),
    "snow": (2200, 1.1, 0.35, 0.018, 0.018),
    "petals": (420, 0.55, 0.6, 0.035, 0.022),
}


@lru_cache(maxsize=None)
def _seeds(kind: str) -> list[tuple[float, ...]]:
    rng = random.Random(f"weather:{kind}")
    return [tuple(rng.random() for _ in range(6)) for _ in range(KINDS[kind][0])]


def fall_speed(kind: str, seconds: float | None) -> float:
    """In a loop, the nearest speed that brings every piece back to its start."""
    speed = KINDS[kind][1]
    if not seconds:
        return speed
    return max(1, round(speed * seconds / SIZE[2])) * SIZE[2] / seconds


def pieces(kind: str, amount: float, eye: Sequence[float], t: float, loop_seconds: float | None = None) -> list[tuple[float, ...]]:
    """(x, y, z, turn, size) for each piece in the air. size fades to 0 at the walls of the box."""
    count, _, sway, _, _ = KINDS[kind]
    fall = fall_speed(kind, loop_seconds)
    out = []
    for i, (a, b, c, d, e, f) in enumerate(_seeds(kind)):
        born = min(1.0, max(0.0, amount * count - i))      # pieces come one by one, never all at once
        if born <= 0.0:
            break
        turns = 1 + int(3 * f)
        w = math.tau * turns / loop_seconds if loop_seconds else 0.5 + f
        raw = (a * SIZE[0] + sway * math.sin(w * t + d * math.tau), b * SIZE[1] + sway * math.cos(w * t + e * math.tau),
               c * SIZE[2] - fall * t)
        p, fade = [], 1.0
        for k in range(3):
            u = (raw[k] - eye[k]) / SIZE[k] % 1.0
            fade *= smooth(min(u, 1.0 - u) * 8.0)
            p.append(eye[k] + (u - 0.5) * SIZE[k])
        near = smooth((math.dist(p, eye) - 0.5) / 1.0)     # nothing right on the lens
        out.append((*p, d * math.tau + w * t, born * fade * near))
    return out
