"""Čūskas aģents turnīram — Valters Kudiņš.

Aģents tikai nolasa iemācīto Q tabulu (q_table.json) un katrā stāvoklī izvēlas darbību ar lielāko
Q vērtību. Stratēģija nav ierakstīta kodā: to atrada treniņš (train.py).

Pazīmes (stāvoklis) šeit ir vienā vietā, lai treniņš un turnīrs tās rēķinātu vienādi.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snake_env import ACTIONS, DIRECTIONS, basic_features, is_deadly, next_cell  # noqa: E402

AGENT_NAME = "Valters Kudins"
Q_FILE = HERE / "q_table.json"


# ---------------------------------------------------------------------------
# Pazīmes
# ---------------------------------------------------------------------------
def free_area(view, start, limit):
    """Cik brīvu šūnu var sasniegt no `start` (līdz `limit`), ja galva pārvietojas uz `start`.

    Tā ir tikai pazīme ("vai tur ir strupceļš?"), nevis ceļa meklēšana uz ābolu.
    """
    blocked = set(view.snake[:-1]) | view.walls      # aste pavirzīsies, tāpēc tā nav šķērslis
    blocked.add(start)
    seen, stack = {start}, [start]
    while stack and len(seen) < limit:
        r, c = stack.pop()
        for dr, dc in DIRECTIONS:
            n = (r + dr, c + dc)
            if n in seen or n in blocked or not (0 <= n[0] < view.height and 0 <= n[1] < view.width):
                continue
            seen.add(n)
            stack.append(n)
    return len(seen)


def sign(x):
    return (x > 0) - (x < 0)


def plus_features(view):
    """Uzlabotās pazīmes (9 skaitļi):

    - 3 briesmas: taisni, pa labi, pa kreisi (kā basic_features);
    - 3 strupceļi: vai pēc gājiena tajā virzienā čūskai paliek mazāk brīvas vietas nekā tās garums;
    - ābols attiecībā pret kustības virzienu: priekšā/aizmugurē (-1, 0, 1) un pa labi/kreisi (-1, 0, 1).

    Virziens ir relatīvs (nevis "augšā/lejā"), tāpēc to pašu situāciju, pagrieztu uz citu pusi,
    čūska atpazīst kā vienu stāvokli un mācās 4 reizes ātrāk.
    """
    danger, trap = [], []
    need = len(view.snake)
    for a in ACTIONS:
        cell = next_cell(view, a)
        d = is_deadly(view, cell)
        danger.append(int(d))
        trap.append(0 if d else int(free_area(view, cell, need) < need))
    (hr, hc), (fr, fc) = view.snake[0], view.food or view.snake[0]
    dr, dc = DIRECTIONS[view.direction]
    rr, rc = DIRECTIONS[(view.direction + 1) % 4]   # "pa labi" no kustības virziena
    ahead = sign((fr - hr) * dr + (fc - hc) * dc)
    right = sign((fr - hr) * rr + (fc - hc) * rc)
    return tuple(danger + trap + [ahead, right])


FEATURES = {"basic": basic_features, "plus": plus_features}


def state_key(features):
    return ",".join(map(str, features))


# ---------------------------------------------------------------------------
# Turnīra aģents
# ---------------------------------------------------------------------------
def load_table(path=Q_FILE):
    """Atgriež (pazīmju nosaukums, Q tabula)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data["features"], data["q"]
    except (OSError, ValueError, KeyError):
        return "plus", {}


_FEATURE_NAME, _Q = load_table()
_FEATURE_FN = FEATURES.get(_FEATURE_NAME, plus_features)


def act(view):
    q = _Q.get(state_key(_FEATURE_FN(view)))
    if not q:
        return 0
    return max(ACTIONS, key=lambda a: q[a])
