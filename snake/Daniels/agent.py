"""Tabulas Q-learning aģents čūskas turnīram."""
import json
import random
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from snake_env import ACTIONS, DIRECTIONS, basic_features, next_cell

AGENT_NAME: str = "Daniels Q-learning"
TABLE_PATH = Path(__file__).resolve().with_name("q_table.json")
_RNG = random.Random(42)


def enhanced_features(view):
    """Pamatpazīmes papildina ar divu soļu apdraudējumu un ābola attālumu."""
    features = list(basic_features(view))
    for action in ACTIONS:
        first = next_cell(view, action)
        turn = {0: 0, 1: 1, 2: -1}[action]
        direction = (view.direction + turn) % 4
        dr, dc = DIRECTIONS[direction]
        second = (first[0] + dr, first[1] + dc)
        r, c = second
        dangerous = (
            not (0 <= r < view.height and 0 <= c < view.width)
            or second in view.walls
            or second in view.snake[:-1]
        )
        features.append(int(dangerous))

    head = view.snake[0]
    food = view.food or head
    distance = abs(food[0] - head[0]) + abs(food[1] - head[1])
    bucket = 0 if distance <= 2 else 1 if distance <= 5 else 2 if distance <= 9 else 3
    features.extend(int(bucket == index) for index in range(4))
    return tuple(features)


def state_key(features):
    return ",".join(str(value) for value in features)


def _load_table():
    data = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get("q_values"), dict):
        raise ValueError(f"Nederīgs Q tabulas formāts: {TABLE_PATH}")
    return data


_TABLE = _load_table()
Q_VALUES = _TABLE["q_values"]
FEATURE_MODE = _TABLE.get("feature_mode", "enhanced")
if FEATURE_MODE not in ("basic", "enhanced"):
    raise ValueError(f"Neatbalstīts pazīmju režīms: {FEATURE_MODE!r}")


def act(view) -> int:
    features = basic_features(view) if FEATURE_MODE == "basic" else enhanced_features(view)
    values = Q_VALUES.get(state_key(features), (0.0, 0.0, 0.0))
    best = max(values)
    choices = [action for action, value in enumerate(values) if value == best]
    return _RNG.choice(choices)
