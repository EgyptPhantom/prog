"""Turnīra aģents: Q tabula ar savām pazīmēm.

Aģents nemeklē ceļu un nesatur ar roku rakstītu stratēģiju. Tas tikai pārvērš `view`
stāvoklī (pazīmēs) un izvēlas gājienu ar lielāko Q vērtību, ko čūska iemācījās treniņā
(`train.py`). Tabula tiek ielādēta no `q_table.json` blakus šim failam pirmajā gājienā.
"""
import json
import sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from snake_env import ACTIONS, DIRECTIONS, basic_features, is_deadly  # noqa: E402

AGENT_NAME = "Arturs Q"
HERE = Path(__file__).resolve().parent
TABLE_PATH = HERE / "q_table.json"

TURN = {0: 0, 1: 1, 2: -1}          # taisni, pa labi, pa kreisi


def _sign(x):
    return (x > 0) - (x < 0)


def free_space(view, start, limit):
    """Cik brīvu šūnu var sasniegt no `start` (ne vairāk par `limit`). Tikai pazīmei."""
    blocked = set(view.snake[:-1]) | view.walls
    h, w = view.height, view.width
    seen, todo = {start}, deque([start])
    while todo and len(seen) < limit:
        r, c = todo.popleft()
        for dr, dc in DIRECTIONS:
            cell = (r + dr, c + dc)
            if (cell not in seen and 0 <= cell[0] < h and 0 <= cell[1] < w
                    and cell not in blocked):
                seen.add(cell)
                todo.append(cell)
    return len(seen)


def features(view, trap=True):
    """Savas pazīmes (visas relatīvi pret čūskas skatu, tāpēc nav vajadzīgs virziens):

    * 3 attālumi līdz šķērslim taisni / pa labi / pa kreisi: 1 (blakus), 2 vai 3 (tālāk);
    * 3 strupceļa biti: vai pēc gājiena čūska nonāk kabatā, kur brīvo šūnu ir mazāk par tās garumu;
    * ābols priekšā / tajā pašā līmenī / aizmugurē un pa labi / taisni / pa kreisi.
    """
    (hr, hc) = view.snake[0]
    dists, traps = [], []
    for action in ACTIONS:
        dr, dc = DIRECTIONS[(view.direction + TURN[action]) % 4]
        dist, cell = 1, (hr + dr, hc + dc)
        while dist < 3 and not is_deadly(view, cell):
            dist += 1
            cell = (cell[0] + dr, cell[1] + dc)
        dists.append(dist)
        if trap:
            first = (hr + dr, hc + dc)
            if is_deadly(view, first):
                traps.append(1)
            else:
                size = len(view.snake)
                traps.append(int(free_space(view, first, size + 1) < size))
    food = view.food or view.snake[0]
    fr, fc = food[0] - hr, food[1] - hc
    ar, ac = DIRECTIONS[view.direction]                    # uz priekšu
    rr, rc = DIRECTIONS[(view.direction + 1) % 4]          # pa labi
    ahead = _sign(fr * ar + fc * ac) + 1
    right = _sign(fr * rr + fc * rc) + 1
    return tuple(dists + traps + [ahead, right])


def state_key(state):
    """Stāvoklis kā īsa virkne (JSON atslēgai)."""
    return "".join(str(x) for x in state)


FEATURE_SETS = {
    "basic": basic_features,
    "attalumi": lambda view: features(view, trap=False),
    "strupcels": features,
}
BEST_FEATURES = "strupcels"

_table = None


def load_table(path=TABLE_PATH):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data["features"], data["q"]


def act(view):
    global _table
    if _table is None:
        _table = load_table()
    feature_name, q = _table
    values = q.get(state_key(FEATURE_SETS[feature_name](view)))
    if values is None:              # stāvoklis treniņā nav redzēts
        return 0
    return max(ACTIONS, key=lambda a: values[a])
