"""Turnīra aģents: izvēlas gājienu pēc iemācītās Q tabulas (q_table.json)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from snake_env import ACTIONS, DIRECTIONS, basic_features, is_deadly, next_cell

AGENT_NAME = "Kristera cuska"
TABLE_PATH = Path(__file__).with_name("q_table.json")


def trapped(view, cell):
    """Vai šūna ved strupceļā: no tās sasniedzamo brīvo šūnu ir mazāk nekā čūskas garums."""
    if is_deadly(view, cell):
        return True
    body = set(view.snake[:-1])
    seen, todo = {cell}, [cell]
    while todo and len(seen) < len(view.snake):
        r, c = todo.pop()
        for dr, dc in DIRECTIONS:
            n = (r + dr, c + dc)
            if (n not in seen and n not in body and n not in view.walls
                    and 0 <= n[0] < view.height and 0 <= n[1] < view.width):
                seen.add(n)
                todo.append(n)
    return len(seen) < len(view.snake)


def own_features(view):
    """basic_features (11) + briesmas 2 šūnas uz priekšu katrā pusē (3) + strupceļi (3)."""
    hr, hc = view.snake[0]
    far, pocket = [], []
    for action in ACTIONS:
        r, c = next_cell(view, action)
        far.append(int(is_deadly(view, (2 * r - hr, 2 * c - hc))))
        pocket.append(int(trapped(view, (r, c))))
    return basic_features(view) + tuple(far) + tuple(pocket)


FEATURES = {"basic": basic_features, "own": own_features}


def state_key(view, features):
    return "".join(map(str, FEATURES[features](view)))


def best_action(values):
    return max(ACTIONS, key=values.__getitem__)


_table = json.loads(TABLE_PATH.read_text()) if TABLE_PATH.exists() else {"features": "own", "q": {}}


def act(view):
    return best_action(_table["q"].get(state_key(view, _table["features"]), (0.0, 0.0, 0.0)))
