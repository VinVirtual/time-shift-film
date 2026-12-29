"""What each building design brings with it: colours, street furniture and traffic."""

from __future__ import annotations

from typing import Any

# props: how many of each. A plan can change any of them per era.
STYLES: dict[str, dict[str, Any]] = {
    "brick": {
        "ground": "cobble", "look": "misty-morning", "tree_leaf": "leaf_autumn",
        "tints": [[0.05, 0.10, 0.08], [0.13, 0.03, 0.03], [0.04, 0.07, 0.13], [0.16, 0.12, 0.06], [0.35, 0.33, 0.28]],
        "props": {"gas_lamp": 12, "tree": 5, "person": 18, "cargo": 12, "handcart": 4, "bench": 2, "rowboat": 5},
        "skyline": {"block": 12, "smokestack": 3},
        "traffic": {"barge": 2, "cart": 2},
        "keep": 0.2,
    },
    "modern": {
        "ground": "asphalt", "look": "clear-noon", "tree_leaf": "leaf",
        "tints": [[0.55, 0.06, 0.04], [0.03, 0.17, 0.36], [0.75, 0.42, 0.06], [0.04, 0.22, 0.17], [0.75, 0.75, 0.73], [0.05, 0.05, 0.06]],
        "props": {"street_lamp": 8, "tree": 8, "person": 18, "car": 10, "van": 2, "cafe": 5, "bench": 6, "tourboat": 1},
        "skyline": {"block": 13},
        "traffic": {"tourboat": 1, "car": 3, "van": 1},
        "keep": 0.12,
    },
    "garden": {
        "ground": "garden", "look": "golden-evening", "tree_leaf": "leaf",
        "tints": [[0.80, 0.55, 0.18], [0.10, 0.35, 0.33], [0.62, 0.22, 0.12], [0.78, 0.74, 0.62]],
        "props": {"garden_lamp": 12, "tree": 26, "person": 20, "bed": 12, "shrub": 16, "bench": 8, "cafe": 3, "reeds": 18},
        "skyline": {"block": 11, "turbine": 4},
        "traffic": {"ferry": 2, "drone": 5},
        "keep": 0.0,
    },
}

# kind, distance out from the building line as a share of the way to the kerb, room needed (m)
PROP_RULES: dict[str, dict[str, Any]] = {
    "gas_lamp": {"kind": "lamp", "out": (0.82, 0.86), "room": 1.0, "even": True},
    "street_lamp": {"kind": "lamp", "out": (0.86, 0.9), "room": 1.0, "even": True, "turn": 180},
    "garden_lamp": {"kind": "lamp", "out": (0.80, 0.84), "room": 1.0, "even": True},
    "tree": {"kind": "tree", "out": (0.66, 0.74), "room": 1.7, "variants": 4},
    "person": {"kind": "person", "out": (0.12, 0.95), "room": 0.45, "turn": "any"},
    "cargo": {"kind": "prop", "out": (0.62, 0.85), "room": 1.2, "turn": "any"},
    "handcart": {"kind": "prop", "out": (0.2, 0.7), "room": 1.4, "turn": "any"},
    "bench": {"kind": "prop", "out": (0.88, 0.92), "room": 1.1},
    "car": {"kind": "vehicle", "out": (0.70, 0.71), "room": 2.3, "turn": 90, "source": "vehicles"},
    "van": {"kind": "vehicle", "out": (0.70, 0.71), "room": 2.6, "turn": 90, "source": "vehicles"},
    "cafe": {"kind": "prop", "out": (0.24, 0.28), "room": 1.7, "variants": 3},
    "bed": {"kind": "plant", "out": (0.62, 0.86), "room": 1.8, "variants": 4},
    "shrub": {"kind": "plant", "out": (0.10, 0.92), "room": 0.9, "variants": 4},
    "reeds": {"kind": "plant", "water": 1.0, "room": 2.0, "variants": 4},
    "rowboat": {"kind": "boat", "water": 1.5, "room": 2.6, "source": "vehicles", "variants": 3},
    "tourboat": {"kind": "boat", "water": 1.9, "room": 7.0, "source": "vehicles", "variants": 2},
    "ferry": {"kind": "boat", "water": 1.9, "room": 6.0, "source": "vehicles", "variants": 2},
    "barge": {"kind": "boat", "water": 1.9, "room": 6.4, "source": "vehicles", "variants": 2},
}

SKYLINE = {"block": {"brick": "old", "modern": "new", "garden": "green"}, "smokestack": {}, "turbine": {}}

# lane, metres a second, height above the lane
TRAFFIC: dict[str, dict[str, Any]] = {
    "barge": {"lane": "water", "speed": 1.3}, "rowboat": {"lane": "water", "speed": 0.9},
    "tourboat": {"lane": "water", "speed": 2.6}, "ferry": {"lane": "water", "speed": 3.0},
    "cart": {"lane": "road", "speed": 1.8}, "car": {"lane": "road", "speed": 6.5}, "van": {"lane": "road", "speed": 6.0},
    "drone": {"lane": "air", "speed": 5.0},
}

# Single objects a plan can place by hand.
HAND_PLACED = sorted(set(PROP_RULES) | {"fountain", "clock_tower", "smokestack", "turbine", "block"})
