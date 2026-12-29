"""Light, sky, weather and air for each era, and the blend between two of them."""

from __future__ import annotations

import math
from typing import Any

from .easing import lerp, smoother

# Every field a look can set, with (lowest, highest). Colours are linear RGB.
RANGES: dict[str, tuple[float, float]] = {
    "sun_elevation": (2.0, 90.0),     # degrees above the horizon
    "sun_azimuth": (-360.0, 720.0),   # degrees, 0 is +y, 90 is +x
    "sun_strength": (0.0, 20.0),
    "sun_size": (0.2, 20.0),          # degrees across, larger means softer shadows
    "sky_strength": (0.0, 5.0),
    "cloud": (0.0, 1.0),
    "haze": (0.0, 1.0),               # share of light lost over 100 m
    "wet": (0.0, 1.0),
    "lamps": (0.0, 1.0),
    "windows": (0.0, 1.0),
    "rain": (0.0, 1.0),
    "snow": (0.0, 1.0),
    "petals": (0.0, 1.0),
    "exposure": (-4.0, 4.0),
}
COLOURS = ("sun_color", "sky_zenith", "sky_horizon", "cloud_color", "haze_color", "water_color")

_BASE: dict[str, Any] = {
    "sun_elevation": 40.0, "sun_azimuth": 210.0, "sun_strength": 4.0, "sun_size": 0.8, "sky_strength": 1.0,
    "cloud": 0.35, "haze": 0.15, "wet": 0.0, "lamps": 0.0, "windows": 0.25, "rain": 0.0, "snow": 0.0, "petals": 0.0,
    "exposure": 0.55, "sun_color": [1.0, 0.93, 0.83], "sky_zenith": [0.10, 0.24, 0.55], "sky_horizon": [0.50, 0.66, 0.85],
    "cloud_color": [0.95, 0.95, 0.97], "haze_color": [0.55, 0.67, 0.82], "water_color": [0.025, 0.05, 0.045],
}

PRESETS: dict[str, dict[str, Any]] = {
    "misty-morning": {
        "sun_elevation": 15.0, "sun_azimuth": 52.0, "sun_strength": 4.5, "sun_size": 2.5, "sky_strength": 0.8, "cloud": 0.35,
        "haze": 0.34, "wet": 0.55, "lamps": 0.8, "windows": 0.7, "exposure": 0.72, "sun_color": [1.0, 0.76, 0.50],
        "sky_zenith": [0.24, 0.34, 0.50], "sky_horizon": [0.92, 0.74, 0.55], "cloud_color": [1.0, 0.86, 0.72],
        "haze_color": [0.72, 0.64, 0.56], "water_color": [0.035, 0.036, 0.022]},
    "clear-noon": {
        "sun_elevation": 47.0, "sun_azimuth": 145.0, "sun_strength": 4.6, "sun_size": 0.6, "sky_strength": 0.95, "cloud": 0.45,
        "haze": 0.13, "windows": 0.12, "sky_zenith": [0.07, 0.20, 0.52], "sky_horizon": [0.42, 0.62, 0.86]},
    "overcast": {
        "sun_elevation": 50.0, "sun_strength": 0.7, "sun_size": 14.0, "cloud": 1.0, "haze": 0.3, "wet": 0.3, "lamps": 0.2,
        "windows": 0.4, "sky_zenith": [0.42, 0.46, 0.52], "sky_horizon": [0.62, 0.66, 0.70], "cloud_color": [0.70, 0.73, 0.77],
        "haze_color": [0.60, 0.64, 0.68]},
    "rainy": {
        "sun_elevation": 45.0, "sun_strength": 0.3, "sun_size": 18.0, "cloud": 1.0, "haze": 0.45, "wet": 1.0, "lamps": 0.8,
        "windows": 0.6, "rain": 0.8, "sky_zenith": [0.26, 0.30, 0.36], "sky_horizon": [0.42, 0.47, 0.52],
        "cloud_color": [0.45, 0.49, 0.54], "haze_color": [0.42, 0.47, 0.52]},
    "snowfall": {
        "sun_elevation": 28.0, "sun_strength": 0.6, "sun_size": 16.0, "cloud": 1.0, "haze": 0.5, "wet": 0.2, "lamps": 0.7,
        "windows": 0.6, "snow": 0.8, "sky_zenith": [0.50, 0.55, 0.63], "sky_horizon": [0.72, 0.76, 0.81],
        "cloud_color": [0.78, 0.81, 0.86], "haze_color": [0.70, 0.75, 0.80]},
    "golden-evening": {
        "sun_elevation": 25.0, "sun_azimuth": 212.0, "sun_strength": 6.0, "sun_size": 1.0, "sky_strength": 0.85, "cloud": 0.5,
        "haze": 0.12, "lamps": 0.45, "windows": 0.45, "exposure": 0.6, "petals": 0.35, "sun_color": [1.0, 0.74, 0.46],
        "sky_zenith": [0.09, 0.25, 0.55], "sky_horizon": [0.80, 0.72, 0.62], "cloud_color": [1.0, 0.86, 0.72],
        "haze_color": [0.76, 0.69, 0.60], "water_color": [0.015, 0.055, 0.045]},
}


def resolve(look: str | dict[str, Any]) -> dict[str, Any]:
    """A preset name, or fields with an optional "preset", to a full look."""
    if isinstance(look, str):
        look = {"preset": look}
    own = {k: v for k, v in look.items() if k != "preset"}
    return {**_BASE, **PRESETS.get(look.get("preset", ""), {}), **own}


def blend(a: dict[str, Any], b: dict[str, Any], w: float) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in a:
        if key in COLOURS:
            out[key] = [lerp(x, y, w) for x, y in zip(a[key], b[key])]
        elif key == "sun_azimuth":                         # the short way round
            turn = (b[key] - a[key] + 180.0) % 360.0 - 180.0
            out[key] = a[key] + turn * w
        else:
            out[key] = lerp(a[key], b[key], w)
    return out


def sun_direction(look: dict[str, Any]) -> tuple[float, float, float]:
    """Unit vector from the ground to the sun."""
    e, a = math.radians(look["sun_elevation"]), math.radians(look["sun_azimuth"])
    return (math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))


def look_at_time(looks: list[dict[str, Any]], changes: list[Any], t: float) -> dict[str, Any]:
    """The look at time t. Changes never overlap, so at most one blend is active."""
    now = looks[0]
    for i, change in enumerate(changes):
        if t <= change.start:
            break
        after = looks[(i + 1) % len(looks)]
        w = smoother((t - change.start) / (change.end - change.start))
        if w < 1.0:
            return blend(now, after, w)
        now = after
    return dict(now)
