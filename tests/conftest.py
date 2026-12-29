import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SMALL = {
    "seed": 3, "seconds": 6, "fps": 24, "size": [320, 180],
    "place": {"type": "canal", "length": 60, "bridge": 30},
    "eras": [{"name": "old", "style": "brick"}, {"name": "new", "style": "modern"}, {"name": "later", "style": "garden"}],
    "changes": [{"start": 0.8, "seconds": 1.8, "shape": "front"}, {"start": 3.2, "seconds": 2.0, "shape": "radius", "from": [0, 60]}],
    "camera": {"points": [[0, -6, -0.3], [0.5, 10, -0.2], [0, 29, -0.35], [0, 42, 3.0]]},
}
ROUND = {
    "seed": 5, "seconds": 5, "fps": 24, "size": [320, 180], "loop": True, "place": {"type": "square", "length": 60},
    "eras": [{"name": "old", "style": "brick"}, {"name": "later", "style": "garden", "look": {"preset": "golden-evening", "rain": 0.3}}],
    "changes": [{"start": 0.6, "seconds": 1.6, "shape": "radius"}, {"start": 2.8, "seconds": 1.8, "shape": "sequence"}],
    "camera": {"points": [[11, 0, 9], [0, 11, 9], [-11, 0, 9], [0, -11, 9]], "look": [0, 0, 8]},
}


@pytest.fixture
def small():
    return copy.deepcopy(SMALL)


@pytest.fixture
def ring():
    return copy.deepcopy(ROUND)


@pytest.fixture(scope="session")
def shot():
    from timeshift.plan import check_plan
    from timeshift.shot import Shot
    return Shot(check_plan(SMALL))


@pytest.fixture(scope="session")
def loop_shot():
    from timeshift.plan import check_plan
    from timeshift.shot import Shot
    return Shot(check_plan(ROUND))
