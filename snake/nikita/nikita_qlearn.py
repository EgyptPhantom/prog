"""Q-learning kodols: pazīmes, Q tabula, treniņš un novērtēšana.

Tikai Python standarta bibliotēka, lai aģents turnīrā strādātu bez papildu pakotnēm.
Aģents NEPLĀNO ceļu: pazīmes tikai apraksta tuvāko apkārtni, bet lēmumu pieņem Q tabula.
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snake_env import ACTIONS, DIRECTIONS, SnakeEnv, basic_features, is_deadly, next_cell  # noqa: E402

SNAKE_DIR = HERE.parent
TOURNAMENT_MAPS = ("karte_1", "karte_2", "karte_3")
TOURNAMENT_SEEDS = range(42, 62)          # tikai vērtēšanai, treniņā netiek lietotas
TRAIN_SEED_OFFSET = 100_000               # treniņa spēļu sēklas: 100000, 100001, ...
DEV_SEEDS = range(2000, 2020)             # eksperimentu salīdzināšanai (nav turnīra sēklas)
MAX_STEPS = 5000


# ---------------------------------------------------------------------------
# Kartes
# ---------------------------------------------------------------------------

def make_env(map_name, seed):
    """Karte pēc nosaukuma no snake/maps vai ceļš uz .txt failu (piemēram, mana karte.txt)."""
    path = Path(map_name)
    if path.suffix == ".txt":
        import snake_env
        old = snake_env.MAPS_DIR
        try:
            snake_env.MAPS_DIR = path.resolve().parent
            return SnakeEnv(path.stem, seed)
        finally:
            snake_env.MAPS_DIR = old
    return SnakeEnv(map_name, seed)


def map_label(map_name):
    return "mana karte" if str(map_name).endswith(".txt") else str(map_name)


OWN_MAP = str(HERE / "karte.txt")


# ---------------------------------------------------------------------------
# Pazīmes
# ---------------------------------------------------------------------------

def _free_space(view, start, limit):
    """Cik brīvu šūnu var sasniegt no `start`, ja galva pārvietojas uz turieni (līdz `limit`).

    Tā ir tikai pazīme "vai tur ir strupceļš": tiek skaitīta vieta, nevis meklēts ceļš uz ābolu.
    Aste pēc gājiena pavirzās, tāpēc to neuzskata par šķērsli.
    """
    blocked = set(view.walls)
    blocked.update(view.snake[:-1])
    seen = {start}
    stack = [start]
    h, w = view.height, view.width
    while stack and len(seen) < limit:
        r, c = stack.pop()
        for dr, dc in DIRECTIONS:
            cell = (r + dr, c + dc)
            if (cell not in seen and 0 <= cell[0] < h and 0 <= cell[1] < w
                    and cell not in blocked):
                seen.add(cell)
                stack.append(cell)
    return len(seen)


def _rel_food(view):
    """Ābola stāvoklis čūskas koordinātās: (priekšā/aizmugurē, pa labi/pa kreisi), katrs -1, 0 vai 1."""
    if view.food is None:
        return 0, 0
    (hr, hc), (fr, fc) = view.snake[0], view.food
    dr, dc = fr - hr, fc - hc
    fwd_r, fwd_c = DIRECTIONS[view.direction]
    right_r, right_c = DIRECTIONS[(view.direction + 1) % 4]
    fwd = dr * fwd_r + dc * fwd_c
    side = dr * right_r + dc * right_c
    sign = lambda x: (x > 0) - (x < 0)
    return sign(fwd), sign(side)


def _ahead_distance(view):
    """Brīvo šūnu skaits taisni uz priekšu līdz šķērslim: 0, 1 vai 2 (= 2 un vairāk)."""
    dr, dc = DIRECTIONS[view.direction]
    r, c = view.snake[0]
    body = set(view.snake[:-1])
    for dist in range(3):
        r, c = r + dr, c + dc
        if not (0 <= r < view.height and 0 <= c < view.width) or (r, c) in view.walls or (r, c) in body:
            return dist
    return 2


def rich_features(view):
    """Manas pazīmes (relatīvas pret čūskas virzienu, tāpēc der jebkurai kartei).

    * 3 briesmas (taisni, pa labi, pa kreisi) — tāpat kā basic_features;
    * 3 strupceļi: vai pēc šīs darbības pieejamās vietas ir mazāk nekā čūskas garums;
    * ābols priekšā/aizmugurē un pa labi/pa kreisi (9 varianti);
    * brīvais attālums taisni uz priekšu (0, 1, 2+).
    """
    length = len(view.snake)
    danger, trap = [], []
    for action in ACTIONS:
        cell = next_cell(view, action)
        dead = is_deadly(view, cell)
        danger.append(int(dead))
        trap.append(1 if dead else int(_free_space(view, cell, length + 1) <= length))
    fwd, side = _rel_food(view)
    return tuple(danger + trap + [fwd, side, _ahead_distance(view)])


def _space_and_tail(view, start, limit):
    """Pieejamo šūnu skaits (līdz limit) un vai pieejama čūskas aste pēc gājiena.

    Ja aste ir sasniedzama, čūska no šīs vietas nav ieslēgta: aste ar laiku atbrīvo ceļu.
    Arī šī ir tikai pazīme — gājienu neizvēlas pēc tās, to dara Q tabula.
    """
    tail = view.snake[-1]
    blocked = set(view.walls)
    blocked.update(view.snake[:-1])
    seen, stack = {start}, [start]
    h, w = view.height, view.width
    tail_seen = False
    while stack:
        r, c = stack.pop()
        for dr, dc in DIRECTIONS:
            cell = (r + dr, c + dc)
            if cell == tail and len(view.snake) > 3:
                tail_seen = True
            if (cell not in seen and 0 <= cell[0] < h and 0 <= cell[1] < w
                    and cell not in blocked):
                seen.add(cell)
                stack.append(cell)
        if len(seen) >= limit and tail_seen:
            break
    return len(seen), tail_seen


def safe_features(view, hunger=0):
    """Uzlabotās pazīmes: katrai darbībai drošības līmenis + ābola virziens + attālums uz priekšu.

    drošība: 0 — nāve uzreiz, 1 — ieslēgta kabatā (vietas mazāk par garumu un aste nav pieejama),
             2 — šaurs (vietas mazāk par 2× garumu), 3 — brīvs.
    """
    length = len(view.snake)
    safety = []
    for action in ACTIONS:
        cell = next_cell(view, action)
        if is_deadly(view, cell):
            safety.append(0)
            continue
        space, tail = _space_and_tail(view, cell, 2 * length + 2)
        if space <= length and not tail:
            safety.append(1)
        elif space < 2 * length and not tail:
            safety.append(2)
        else:
            safety.append(3)
    fwd, side = _rel_food(view)
    return tuple(safety + [fwd, side, _ahead_distance(view)])


def hungry_features(view, hunger=0):
    """safe_features + 1 bits: vai čūska jau ilgi (≥ 1/4 no brīvajām šūnām) nav ēdusi — riņķo."""
    free = view.height * view.width - len(view.walls)
    return safe_features(view) + (int(hunger * 4 >= free),)


def _distances(view, cap=3):
    """Brīvo šūnu skaits līdz šķērslim taisni / pa labi / pa kreisi (0..cap)."""
    (hr, hc), body = view.snake[0], set(view.snake[:-1])
    out = []
    for turn in (0, 1, -1):
        dr, dc = DIRECTIONS[(view.direction + turn) % 4]
        r, c, d = hr, hc, 0
        while d < cap:
            r, c = r + dr, c + dc
            if not (0 <= r < view.height and 0 <= c < view.width) or (r, c) in view.walls or (r, c) in body:
                break
            d += 1
        out.append(d)
    return out


def full_features(view, hunger=0):
    """Labākās pazīmes: drošība 3 virzienos, attālums līdz šķērslim 3 virzienos, ābola virziens, izsalkums."""
    safety = list(safe_features(view)[:3])
    fwd, side = _rel_food(view)
    free = view.height * view.width - len(view.walls)
    return tuple(safety + _distances(view) + [fwd, side, int(hunger * 4 >= free)])


class HungerTracker:
    """Skaita soļus kopš pēdējā ābola, skatoties tikai uz secīgiem `view` (vide to tieši nedod).

    Jauna spēle: galva nav pārvietojusies no iepriekšējās vietas. Ābols: čūska kļuvusi garāka.
    """

    def __init__(self):
        self.prev = None
        self.steps = 0

    def update(self, view):
        prev = self.prev
        if prev is None or len(view.snake) < 2 or view.snake[1] != prev.snake[0]:
            self.steps = 0
        elif len(view.snake) > len(prev.snake):
            self.steps = 0
        else:
            self.steps += 1
        self.prev = view
        return self.steps


FEATURES = {"basic": lambda view, hunger=0: basic_features(view),
            "rich": lambda view, hunger=0: rich_features(view),
            "safe": safe_features, "hungry": hungry_features, "full": full_features}


# ---------------------------------------------------------------------------
# Q tabula
# ---------------------------------------------------------------------------

def state_key(state):
    return ",".join(str(x) for x in state)


class QTable:
    def __init__(self, features="basic", table=None):
        self.features_name = features
        self.features = FEATURES[features]
        self.q = table if table is not None else {}

    def values(self, state):
        return self.q.setdefault(state, [0.0, 0.0, 0.0])

    def best_action(self, state):
        values = self.q.get(state)
        if values is None:
            return 0
        best = max(values)
        return values.index(best)     # vienādiem — pirmais (taisni), tas ir deterministiski

    def to_json(self):
        return {"features": self.features_name,
                "q": {state_key(s): [round(v, 5) for v in vals] for s, vals in self.q.items()}}

    @classmethod
    def from_json(cls, data):
        table = {tuple(int(x) for x in key.split(",")): list(vals) for key, vals in data["q"].items()}
        return cls(data["features"], table)

    def save(self, path):
        Path(path).write_text(json.dumps(self.to_json(), separators=(",", ":")), encoding="utf-8")

    @classmethod
    def load(cls, path):
        return cls.from_json(json.loads(Path(path).read_text(encoding="utf-8")))

    def copy(self):
        return QTable(self.features_name, {s: list(v) for s, v in self.q.items()})


# ---------------------------------------------------------------------------
# Treniņš
# ---------------------------------------------------------------------------

def _distance(view):
    if view.food is None:
        return 0
    (hr, hc), (fr, fc) = view.snake[0], view.food
    return abs(hr - fr) + abs(hc - fc)


def train(config, on_game=None, snapshots=()):
    """Trenē vienu Q tabulu.

    config: features, maps, episodes, alpha, gamma, eps_start, eps_end, eps_decay_frac,
            alpha_end, shaping (atalgojums par tuvošanos ābolam, tikai treniņā), seed.
    on_game(game_nr, apples, eps) izsauc pēc katras spēles.
    Atgriež (QTable, āboli pa spēlēm, {spēles_nr: QTable kopija}).
    """
    rng = random.Random(config.get("seed", 42))
    table = QTable(config["features"])
    maps = list(config["maps"])
    episodes = config["episodes"]
    alpha0, alpha_end = config["alpha"], config.get("alpha_end", config["alpha"])
    gamma = config["gamma"]
    eps0, eps_end = config["eps_start"], config["eps_end"]
    decay_games = max(1, int(episodes * config.get("eps_decay_frac", 0.0)))
    shaping = config.get("shaping", 0.0)
    envs = {m: make_env(m, 0) for m in maps}
    history, saved = [], {}
    snapshots = set(snapshots)

    for game in range(episodes):
        frac = min(1.0, game / decay_games) if config.get("eps_decay_frac") else 1.0
        eps = eps0 + (eps_end - eps0) * frac if config.get("eps_decay_frac") else eps0
        alpha = alpha0 + (alpha_end - alpha0) * game / max(1, episodes - 1)
        env = envs[maps[game % len(maps)]]
        env.rng.seed(TRAIN_SEED_OFFSET + config.get("seed", 42) * 1000 + game)
        view = env.reset()
        state = table.features(view, 0)
        for _ in range(MAX_STEPS):
            if rng.random() < eps:
                action = rng.randrange(3)
            else:
                action = table.best_action(state)
            old_dist = _distance(view)
            view, reward, done = env.step(action)
            if shaping and not done and reward < 1:
                reward += shaping if _distance(view) < old_dist else -shaping
            new_state = table.features(view, env.hunger)
            qs = table.values(state)
            target = reward if done else reward + gamma * max(table.values(new_state))
            qs[action] += alpha * (target - qs[action])
            state = new_state
            if done:
                break
        history.append(env.score)
        if on_game:
            on_game(game + 1, env.score, eps)
        if game + 1 in snapshots:
            saved[game + 1] = table.copy()
    return table, history, saved


# ---------------------------------------------------------------------------
# Novērtēšana
# ---------------------------------------------------------------------------

def death_reason(env, view_before, action):
    """Kāpēc čūska nomira: 'siena', 'ķermenis' vai 'bads' (riņķošana bez ābola)."""
    cell = next_cell(view_before, action)
    r, c = cell
    if not (0 <= r < env.height and 0 <= c < env.width) or cell in env.walls:
        return "siena", cell
    if cell in view_before.snake[:-1]:
        return "ķermenis", cell
    return "bads", env.snake[0]


def play_game(policy, map_name, seed, record=False, max_steps=MAX_STEPS):
    """Viena spēle ar politiku policy(view) -> darbība.

    Atgriež dict: apples, steps, reason ('siena'/'ķermenis'/'bads'/'uzvara'/'limits'), cell, frames.
    """
    env = make_env(map_name, seed)
    view = env.view()
    frames = [view] if record else None
    for step in range(max_steps):
        action = policy(view)
        new_view, _, done = env.step(action)
        if record:
            frames.append(new_view)
        if done:
            if env.food is None:
                return dict(apples=env.score, steps=step + 1, reason="uzvara", cell=None, frames=frames)
            reason, cell = death_reason(env, view, action)
            return dict(apples=env.score, steps=step + 1, reason=reason, cell=cell, frames=frames)
        view = new_view
    return dict(apples=env.score, steps=max_steps, reason="limits", cell=None, frames=frames)


def greedy_policy(table):
    """Politika bez nejaušības: labākā darbība pēc Q tabulas (izsalkumu skaita pati)."""
    tracker = HungerTracker()
    return lambda view: table.best_action(table.features(view, tracker.update(view)))


def random_policy(seed=42):
    rng = random.Random(seed)
    return lambda view: rng.randrange(3)


def evaluate(policy_factory, maps, seeds=TOURNAMENT_SEEDS):
    """Vidējie āboli katrā kartē + visas spēļu detaļas."""
    out = {}
    for m in maps:
        games = [play_game(policy_factory(), m, s) for s in seeds]
        out[map_label(m)] = games
    return out


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0
