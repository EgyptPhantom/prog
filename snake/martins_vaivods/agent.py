"""Turnīra aģents ar Q-learning tabulu; importēšana nesāk treniņu."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from snake_env import ACTIONS, DIRECTIONS, SEED, basic_features, is_deadly, next_cell  # noqa: E402

AGENT_NAME = "Martins Vaivods (Q-learning)"
HERE = Path(__file__).resolve().parent
Q_TABLE_FILE = HERE / "q_table.json"


def _sign(value):
    return (value > 0) - (value < 0)


def _food_relative(view):
    if view.food is None:
        return 0, 0
    (head_r, head_c), (food_r, food_c) = view.snake[0], view.food
    forward = DIRECTIONS[view.direction]
    right = DIRECTIONS[(view.direction + 1) % 4]
    delta_r, delta_c = food_r - head_r, food_c - head_c
    return (
        _sign(delta_r * forward[0] + delta_c * forward[1]),
        _sign(delta_r * right[0] + delta_c * right[1]),
    )


def _obstacle_distance(view, limit=3):
    """Attālums līdz šķērslim taisni, pa labi un pa kreisi (3 nozīmē 3+)."""
    head = view.snake[0]
    body = frozenset(view.snake[:-1])
    distances = []
    for turn in (0, 1, -1):
        delta_r, delta_c = DIRECTIONS[(view.direction + turn) % 4]
        row, col = head
        distance = limit
        for step in range(1, limit + 1):
            row += delta_r
            col += delta_c
            cell = (row, col)
            if (
                not (0 <= row < view.height and 0 <= col < view.width)
                or cell in view.walls
                or cell in body
            ):
                distance = step
                break
        distances.append(distance)
    return tuple(distances)


def _dead_end(view):
    """Trīs vietējas pazīmes: vai pēc gājiena paliek ne vairāk kā viena izeja."""
    turns = {0: 0, 1: 1, 2: -1}
    occupied = set(view.snake[:-1])
    flags = []
    for action in ACTIONS:
        start = next_cell(view, action)
        if is_deadly(view, start):
            flags.append(1)
            continue
        direction = (view.direction + turns[action]) % 4
        exits = 0
        for turn in (0, 1, -1):
            delta_r, delta_c = DIRECTIONS[(direction + turn) % 4]
            cell = start[0] + delta_r, start[1] + delta_c
            row, column = cell
            if (
                0 <= row < view.height
                and 0 <= column < view.width
                and cell not in view.walls
                and cell not in occupied
            ):
                exits += 1
        flags.append(int(exits <= 1))
    return tuple(flags)


def _food_blocked(view):
    """Vai taisnā rindā līdz ābolam ir siena vai ķermenis (uz priekšu/pa labi)."""
    if view.food is None:
        return 0, 0
    (head_r, head_c), (food_r, food_c) = view.snake[0], view.food
    body = frozenset(view.snake[:-1])
    delta_r, delta_c = food_r - head_r, food_c - head_c
    blocked = []
    for turn in (0, 1):
        axis_r, axis_c = DIRECTIONS[(view.direction + turn) % 4]
        distance = delta_r * axis_r + delta_c * axis_c
        if distance == 0 or (delta_r, delta_c) != (axis_r * distance, axis_c * distance):
            blocked.append(0)
            continue
        step_r, step_c = _sign(distance) * axis_r, _sign(distance) * axis_c
        obstructed = any(
            (head_r + step_r * step, head_c + step_c * step) in view.walls
            or (head_r + step_r * step, head_c + step_c * step) in body
            for step in range(1, abs(distance))
        )
        blocked.append(int(obstructed))
    return tuple(blocked)


def features_basic(view):
    return basic_features(view)


def features_relative(view):
    danger = tuple(int(is_deadly(view, next_cell(view, action))) for action in ACTIONS)
    return danger + _food_relative(view)


def features_full(view):
    return _obstacle_distance(view) + _dead_end(view) + _food_relative(view)


def features_blocked(view):
    return features_full(view) + _food_blocked(view)


FEATURE_SETS = {
    "basic": features_basic,
    "relative": features_relative,
    "full": features_full,
    "blocked": features_blocked,
}


def state_key(state):
    return ",".join(map(str, state))


_table = None
_features = None


def _load():
    global _table, _features
    if not Q_TABLE_FILE.exists():
        raise FileNotFoundError(f"Trūkst {Q_TABLE_FILE.name}; vispirms palaid train.py.")
    data = json.loads(Q_TABLE_FILE.read_text(encoding="utf-8"))
    _table = data["q"]
    _features = FEATURE_SETS[data["features"]]


def act(view):
    """Atgriež labāko iemācīto darbību (0 taisni, 1 pa labi, 2 pa kreisi)."""
    if _table is None:
        _load()
    values = _table.get(state_key(_features(view)))
    if values is None:
        return 0
    return max(ACTIONS, key=lambda action: values[action])
