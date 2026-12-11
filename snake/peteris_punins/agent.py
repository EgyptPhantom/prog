"""Turnīra aģents: čūska, kas spēlē ar iemācītu Q tabulu.

Aģentā nav ne ceļa meklēšanas, ne ar roku rakstītu noteikumu "kur iet". Tas tikai:
  1. pārvērš redzamo laukumu stāvoklī (pazīmju virknē),
  2. paskatās Q tabulā (q_table.json), kurš gājiens šajā stāvoklī treniņā deva lielāko atalgojumu,
  3. izvēlas to.
Tabulu aizpilda train.py ar Q-learning. Ja tabulas nav vai tā ir tukša, čūska nav gudrāka par nejaušo.

Importējot treniņš nesākas: tabulu ielādē no faila blakus pirmajā act() izsaukumā.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from snake_env import ACTIONS, DIRECTIONS, basic_features, is_deadly, next_cell  # noqa: E402

AGENT_NAME = "Peteris Punins (Q-learning)"
HERE = Path(__file__).resolve().parent
Q_TABLE_FILE = HERE / "q_table.json"


# ---------------------------------------------------------------- pazīmes
# Katra funkcija pārvērš view par īsu skaitļu virkni (tuple), kas ir Q tabulas atslēga.
# Pazīmes tikai apraksta situāciju. Ko ar to darīt, čūska iemācās pati.

def _sign(x):
    return (x > 0) - (x < 0)


def food_relative(view):
    """Ābola puse attiecībā pret čūskas skatu: (priekšā +1 / aizmugurē -1 / 0, pa labi +1 / pa kreisi -1 / 0)."""
    if view.food is None:
        return 0, 0
    (hr, hc), (fr, fc) = view.snake[0], view.food
    fwd, right = DIRECTIONS[view.direction], DIRECTIONS[(view.direction + 1) % 4]
    dr, dc = fr - hr, fc - hc
    return _sign(dr * fwd[0] + dc * fwd[1]), _sign(dr * right[0] + dc * right[1])


def danger(view):
    """3 bīstamības biti: vai nākamā šūna taisni / pa labi / pa kreisi nogalina."""
    return tuple(int(is_deadly(view, next_cell(view, a))) for a in ACTIONS)


def obstacle_distance(view, cap=3):
    """Cik šūnu līdz tuvākajam šķērslim taisni / pa labi / pa kreisi (1 = blakus, cap = tālu)."""
    head, body = view.snake[0], frozenset(view.snake[:-1])
    out = []
    for turn in (0, 1, -1):
        dr, dc = DIRECTIONS[(view.direction + turn) % 4]
        r, c = head
        dist = 0
        while dist < cap:
            r, c = r + dr, c + dc
            dist += 1
            if (not (0 <= r < view.height and 0 <= c < view.width)
                    or (r, c) in view.walls or (r, c) in body):
                break
        else:
            dist = cap
        out.append(dist)
    return tuple(out)


def dead_end(view):
    """3 strupceļa biti: vai pēc gājiena taisni / pa labi / pa kreisi čūska nonāk kabatā,
    kurā ir mazāk brīvu šūnu nekā tās garums (tur tā neizbēgami iestrēgs).

    Tā ir tikai pazīme ("aiz stūra ir strupceļš", RULES.md 5.4): tā neizvēlas gājienu un nesaka,
    kā tikt līdz ābolam. Vai no strupceļa jāizvairās, čūska iemācās pati no -10 par nāvi.
    """
    body = frozenset(view.snake[:-1])
    need = len(view.snake)
    out = []
    for a in ACTIONS:
        start = next_cell(view, a)
        if is_deadly(view, start):
            out.append(1)
            continue
        seen, stack = {start}, [start]
        while stack and len(seen) < need:  # skaita tikai līdz čūskas garumam
            r, c = stack.pop()
            for dr, dc in DIRECTIONS:
                cell = (r + dr, c + dc)
                if (cell not in seen and 0 <= cell[0] < view.height and 0 <= cell[1] < view.width
                        and cell not in view.walls and cell not in body):
                    seen.add(cell)
                    stack.append(cell)
        out.append(int(len(seen) < need))
    return tuple(out)


def food_blocked(view):
    """2 biti: vai taisnā līnijā ābola virzienā (uz priekšu / uz sāniem) pirms ābola līmeņa ir šķērslis.
    Piemēram, ābols priekšā, bet starp galvu un ābola rindu ir siena: (1, 0)."""
    if view.food is None:
        return 0, 0
    (hr, hc), (fr, fc) = view.snake[0], view.food
    body = frozenset(view.snake[:-1])
    out = []
    for turn in (0, 1):
        axis = DIRECTIONS[(view.direction + turn) % 4]
        along = (fr - hr) * axis[0] + (fc - hc) * axis[1]
        step = _sign(along)
        if step == 0 or (turn == 0 and step < 0):   # ābols nav šajā virzienā (vai ir aiz muguras)
            out.append(0)
            continue
        dr, dc = axis[0] * step, axis[1] * step
        blocked = any((hr + dr * k, hc + dc * k) in view.walls or (hr + dr * k, hc + dc * k) in body
                      for k in range(1, abs(along) + 1))
        out.append(int(blocked))
    return tuple(out)


def features_basic(view):
    """Bāzes pazīmes no snake_env: 11 biti."""
    return basic_features(view)


def features_relative(view):
    """Briesmas + ābola puse pret skatu (bez absolūtā virziena): 3 + 2 pazīmes."""
    return danger(view) + food_relative(view)


def features_distance(view):
    """Attālums līdz šķērslim 3 virzienos (1..3) + ābola puse pret skatu."""
    return obstacle_distance(view) + food_relative(view)


def features_full(view):
    """Attālums līdz šķērslim + strupceļi + ābola puse pret skatu."""
    return obstacle_distance(view) + dead_end(view) + food_relative(view)


def features_blocked(view):
    """Kā full, plus vai ceļš ābola virzienā ir aizšķērsots."""
    return obstacle_distance(view) + dead_end(view) + food_relative(view) + food_blocked(view)


def features_no_dead_end(view):
    """Kā blocked, bet bez strupceļa bitiem (eksperimentam: cik tie dod)."""
    return obstacle_distance(view) + food_relative(view) + food_blocked(view)


FEATURE_SETS = {
    "basic": features_basic,
    "relative": features_relative,
    "distance": features_distance,
    "full": features_full,
    "blocked": features_blocked,
    "no_dead_end": features_no_dead_end,
}


def state_key(state):
    """Stāvokļa atslēga JSON failam, piemēram, '1,0,0,1,-1'."""
    return ",".join(map(str, state))


# ---------------------------------------------------------------- aģents turnīram
_table = None
_features = None


def _load():
    global _table, _features
    if Q_TABLE_FILE.exists():
        data = json.loads(Q_TABLE_FILE.read_text(encoding="utf-8"))
        _table, _features = data["q"], FEATURE_SETS[data["features"]]
    else:
        _table, _features = {}, features_full


def act(view):
    """Labākais gājiens pēc Q tabulas (bez izpētes). Nezināmā stāvoklī: taisni."""
    if _table is None:
        _load()
    values = _table.get(state_key(_features(view)))
    if values is None:
        return 0
    return max(ACTIONS, key=lambda a: values[a])
