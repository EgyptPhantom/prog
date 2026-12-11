"""Q-learning Snake agent for the shared tournament."""

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from snake_env import ACTIONS, DIRECTIONS, MAPS_DIR, basic_features, is_deadly, next_cell

HERE = Path(__file__).resolve().parent
TABLE_PATH = HERE / "q_table.json"
MAP_TABLES_DIR = HERE / "q_tables"
AGENT_NAME = "Ervins Q-learning"
_MAP_SIGNATURES = None
_MAP_Q_TABLES = {}


def _map_signature_from_file(path):
    rows = path.read_text(encoding="utf-8").split()
    if not rows or len({len(row) for row in rows}) != 1:
        raise ValueError(f"{path.name}: invalid map dimensions")
    walls = frozenset(
        (r, c)
        for r, row in enumerate(rows)
        for c, mark in enumerate(row)
        if mark == "#"
    )
    return len(rows), len(rows[0]), walls


def map_name_from_view(view):
    global _MAP_SIGNATURES
    if _MAP_SIGNATURES is None:
        signatures = {}
        map_files = [(path.stem, path) for path in MAPS_DIR.glob("*.txt")]
        own_map = HERE / "karte.txt"
        if own_map.is_file():
            map_files.append(("Ervins", own_map))
        for name, path in map_files:
            signature = _map_signature_from_file(path)
            if signature in signatures:
                raise RuntimeError(
                    f"Maps {signatures[signature]!r} and {name!r} have indistinguishable layouts."
                )
            signatures[signature] = name
        _MAP_SIGNATURES = signatures

    signature = (view.height, view.width, frozenset(view.walls))
    try:
        return _MAP_SIGNATURES[signature]
    except KeyError as error:
        raise ValueError("The agent cannot identify the current Snake map.") from error


def map_table_path(map_name, tables_dir=None):
    if not map_name or Path(map_name).name != map_name:
        raise ValueError(f"Invalid map name: {map_name!r}")
    return Path(tables_dir or MAP_TABLES_DIR) / f"{map_name}.json"


def _read_payload(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Cannot load the Q table at {path}: {error}") from error


def _validated_table(payload, path):
    try:
        feature_set = payload["features"]
        q_table = payload["q"]
    except (KeyError, TypeError) as error:
        raise ValueError(f"Invalid Q table format in {path}") from error
    if feature_set not in FEATURES or not isinstance(q_table, dict):
        raise ValueError(f"Invalid Q table format in {path}")
    return feature_set, q_table


def load_map_checkpoint(map_name, tables_dir=None):
    path = map_table_path(map_name, tables_dir)
    if not path.exists():
        feature_set, q_table = _load_table()
        return feature_set, q_table, None

    payload = _read_payload(path)
    feature_set, q_table = _validated_table(payload, path)
    best_score = payload.get("best_validation_score")
    if best_score is not None and (
        isinstance(best_score, bool) or not isinstance(best_score, (int, float))
    ):
        raise ValueError(f"Invalid validation score in {path}")
    return feature_set, q_table, best_score


def save_map_checkpoint(agent, map_name, validation_score, tables_dir=None):
    path = map_table_path(map_name, tables_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "agent_name": AGENT_NAME,
        "map": map_name,
        "features": agent.feature_set,
        "best_validation_score": validation_score,
        "q": agent.q,
    }
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    try:
        temporary_path.write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        temporary_path.replace(path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def save_map_checkpoint_if_improved(
    agent, map_name, validation_score, best_score, tables_dir=None
):
    if validation_score <= best_score:
        return best_score, False
    save_map_checkpoint(agent, map_name, validation_score, tables_dir)
    return validation_score, True


def extended_features(view):
    """Add two-step danger and reachable local space to the shared features."""
    head_r, head_c = view.snake[0]
    blocked = set(view.walls) | set(view.snake[:-1])
    two_step_danger = []
    trapped = []
    for action in ACTIONS:
        first = next_cell(view, action)
        dr, dc = first[0] - head_r, first[1] - head_c
        second = (first[0] + dr, first[1] + dc)
        two_step_danger.append(int(is_deadly(view, second)))
        if is_deadly(view, first):
            trapped.append(1)
            continue
        seen = {first}
        stack = [first]
        while stack and len(seen) < len(view.snake):
            r, c = stack.pop()
            for nr, nc in DIRECTIONS:
                cell = (r + nr, c + nc)
                if (
                    0 <= cell[0] < view.height
                    and 0 <= cell[1] < view.width
                    and cell not in blocked
                    and cell not in seen
                ):
                    seen.add(cell)
                    stack.append(cell)
        trapped.append(int(len(seen) < len(view.snake)))
    return basic_features(view) + tuple(two_step_danger) + tuple(trapped)


FEATURES = {
    "basic": basic_features,
    "extended": extended_features,
}


def state_key(view, feature_set="extended"):
    return ",".join(str(value) for value in FEATURES[feature_set](view))


class QAgent:
    """Tabular Q-learning policy; all movement choices come from learned Q values."""

    def __init__(
        self,
        feature_set="extended",
        alpha=0.1,
        gamma=0.9,
        epsilon=1.0,
        epsilon_min=0.02,
        epsilon_decay=0.997,
        seed=42,
    ):
        if feature_set not in FEATURES:
            raise ValueError(f"Unknown feature set: {feature_set}")
        self.feature_set = feature_set
        self.feature_fn = FEATURES[feature_set]
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.epsilon_min = epsilon_min
        self.epsilon_decay = epsilon_decay
        self.q = {}
        self.rng = random.Random(seed)

    def state(self, view):
        return ",".join(str(value) for value in self.feature_fn(view))

    def values(self, state):
        if state not in self.q:
            self.q[state] = [0.0, 0.0, 0.0]
        return self.q[state]

    def choose(self, state, explore=True):
        if explore and self.rng.random() < self.epsilon:
            return self.rng.choice(ACTIONS)
        values = self.q.get(state)
        if values is None:
            values = self.values(state) if explore else (0.0, 0.0, 0.0)
        best = max(values)
        choices = [action for action in ACTIONS if values[action] == best]
        return self.rng.choice(choices) if explore else choices[0]

    def update(self, state, action, reward, next_state, done):
        current = self.values(state)
        future = 0.0 if done else self.gamma * max(self.values(next_state))
        current[action] += self.alpha * (reward + future - current[action])

    def end_episode(self):
        self.epsilon = max(self.epsilon_min, self.epsilon * self.epsilon_decay)

    @classmethod
    def from_saved_table(
        cls,
        epsilon=0.05,
        epsilon_min=0.01,
        epsilon_decay=0.999,
        seed=42,
        table_path=TABLE_PATH,
    ):
        feature_set, q_table = _load_table(table_path)
        agent = cls(
            feature_set=feature_set,
            epsilon=epsilon,
            epsilon_min=epsilon_min,
            epsilon_decay=epsilon_decay,
            seed=seed,
        )
        agent.q = q_table
        return agent

    @classmethod
    def from_map_checkpoint(
        cls,
        map_name,
        epsilon=0.05,
        epsilon_min=0.01,
        epsilon_decay=0.999,
        seed=42,
    ):
        feature_set, q_table, best_score = load_map_checkpoint(map_name)
        agent = cls(
            feature_set=feature_set,
            epsilon=epsilon,
            epsilon_min=epsilon_min,
            epsilon_decay=epsilon_decay,
            seed=seed,
        )
        agent.q = q_table
        return agent, best_score


def _load_table(path=TABLE_PATH):
    payload = _read_payload(path)
    return _validated_table(payload, path)


def act(view):
    map_name = map_name_from_view(view)
    table_path = map_table_path(map_name, MAP_TABLES_DIR)
    if not table_path.is_file():
        table_path = TABLE_PATH
    stat = table_path.stat()
    version = (str(table_path), stat.st_mtime_ns, stat.st_size)
    cached = _MAP_Q_TABLES.get(map_name)
    if cached is None or cached[0] != version:
        feature_set, q_table = _load_table(table_path)
        _MAP_Q_TABLES[map_name] = version, feature_set, q_table
    else:
        _, feature_set, q_table = cached
    values = q_table.get(state_key(view, feature_set), (0.0, 0.0, 0.0))
    return max(ACTIONS, key=lambda action: values[action])
