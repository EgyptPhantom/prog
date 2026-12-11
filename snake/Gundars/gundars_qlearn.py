"""Q-learning kodols: pazīmes, Q tabula, treniņa un vērtēšanas cikls.

To lieto agent.py, train.py un live.py. Aģents mācās tikai no atalgojuma: gājienu izvēlas
Q tabula, nevis ar roku rakstīti noteikumi vai ceļa meklēšana.
"""
import json
import random
import sys
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import snake_env  # noqa: E402
from snake_env import (ACTIONS, DIRECTIONS, REWARD_DEATH, SEED, SnakeEnv, basic_features,  # noqa: E402
                       is_deadly, map_names, next_cell)

OWN_MAP = HERE / "karte.txt"
OWN_MAP_NAME = "Gundars (sava)"
TOURNAMENT_SEEDS = range(SEED, SEED + 20)     # 42–61: tikai gala vērtēšanai
VALIDATION_SEEDS = range(900, 920)            # labākā eksperimenta izvēlei
TRAIN_SEED_BASE = 10_000                      # treniņa spēles: 10000, 10001, ...
MAX_STEPS = 5000                              # kā turnīrā


# ---------------------------------------------------------------- vide

def make_env(map_name, seed):
    """SnakeEnv kopīgajām kartēm un arī savai kartei (tā nav mapē maps/)."""
    if map_name != OWN_MAP_NAME:
        return SnakeEnv(map_name, seed)
    original = snake_env.MAPS_DIR
    snake_env.MAPS_DIR = OWN_MAP.parent      # load_map lasa no MAPS_DIR
    try:
        return SnakeEnv(OWN_MAP.stem, seed)
    finally:
        snake_env.MAPS_DIR = original


def all_maps():
    return map_names() + [OWN_MAP_NAME]


# ---------------------------------------------------------------- pazīmes

def _cell_after(view, action, steps):
    turn = {0: 0, 1: 1, 2: -1}[action]
    dr, dc = DIRECTIONS[(view.direction + turn) % 4]
    return view.snake[0][0] + dr * steps, view.snake[0][1] + dc * steps


def free_space(view, start, limit):
    """Cik brīvu šūnu var sasniegt no start (skaita līdz limit). Tikai pazīme — gājienu neizvēlas."""
    if is_deadly(view, start):
        return 0
    blocked = set(view.snake[:-1]) | view.walls
    seen, queue = {start}, deque([start])
    while queue and len(seen) < limit:
        r, c = queue.popleft()
        for dr, dc in DIRECTIONS:
            cell = (r + dr, c + dc)
            if (cell not in seen and cell not in blocked
                    and 0 <= cell[0] < view.height and 0 <= cell[1] < view.width):
                seen.add(cell)
                queue.append(cell)
    return len(seen)


def full_features(view):
    """17 pazīmes: 11 bāzes + 3 'siena pēc 2 soļiem' + 3 'strupceļš'.

    Strupceļš: aiz šī gājiena ir mazāk brīvu šūnu nekā čūskas garums — tur čūska iesprūst.
    """
    features = list(basic_features(view))
    features += [int(is_deadly(view, _cell_after(view, a, 2))) for a in ACTIONS]
    length = len(view.snake)
    features += [int(free_space(view, next_cell(view, a), length) < length) for a in ACTIONS]
    return tuple(features)


FEATURES = {"basic": basic_features, "full": full_features}


def state_key(features):
    return "".join(map(str, features))


# ---------------------------------------------------------------- aģents

class QAgent:
    def __init__(self, features="basic", alpha=0.1, gamma=0.9, seed=SEED):
        self.feature_name = features
        self.features = FEATURES[features]
        self.alpha, self.gamma = alpha, gamma
        self.q = {}
        self.rng = random.Random(seed)

    def values(self, state):
        return self.q.setdefault(state, [0.0, 0.0, 0.0])

    def greedy(self, state):
        values = self.q.get(state, (0.0, 0.0, 0.0))
        best = max(values)
        return self.rng.choice([a for a in ACTIONS if values[a] == best])

    def choose(self, state, epsilon):
        if self.rng.random() < epsilon:
            return self.rng.choice(ACTIONS)    # izpēte
        return self.greedy(state)              # izmantošana

    def update(self, state, action, reward, next_state, done):
        """Q(s,a) ← Q(s,a) + α · (r + γ · max Q(s',a') − Q(s,a)); beigās γ·max Q = 0."""
        q = self.values(state)
        future = 0.0 if done else self.gamma * max(self.q.get(next_state, (0.0, 0.0, 0.0)))
        q[action] += self.alpha * (reward + future - q[action])

    def to_json(self):
        return {"features": self.feature_name, "alpha": self.alpha, "gamma": self.gamma,
                "states": len(self.q), "q": {k: [round(v, 4) for v in vals] for k, vals in sorted(self.q.items())}}

    @classmethod
    def from_json(cls, data):
        agent = cls(data["features"], data["alpha"], data["gamma"])
        agent.q = {k: list(v) for k, v in data["q"].items()}
        return agent

    def copy(self):
        clone = QAgent(self.feature_name, self.alpha, self.gamma)
        clone.q = {k: list(v) for k, v in self.q.items()}
        return clone


# ---------------------------------------------------------------- spēles

def distance(view):
    if view.food is None:
        return 0
    (hr, hc), (fr, fc) = view.snake[0], view.food
    return abs(hr - fr) + abs(hc - fc)


class Trainer:
    """Viena treniņa spēle soli pa solim (live.py zīmē starp soļiem)."""

    def __init__(self, agent, maps, epsilon_schedule, shaping=0.0):
        self.agent, self.maps, self.epsilon_schedule, self.shaping = agent, maps, epsilon_schedule, shaping
        self.game = 0
        self.scores = []
        self.start_game()

    @property
    def epsilon(self):
        return self.epsilon_schedule(self.game)

    def start_game(self):
        self.map_name = self.maps[self.game % len(self.maps)]
        self.env = make_env(self.map_name, TRAIN_SEED_BASE + self.game)
        self.view = self.env.view()
        self.state = state_key(self.agent.features(self.view))
        self.steps = 0

    def step(self):
        """Viens gājiens ar Q atjaunošanu. Atgriež True, ja spēle beidzās."""
        action = self.agent.choose(self.state, self.epsilon)
        before = distance(self.view)
        view, reward, done = self.env.step(action)
        self.steps += 1
        done = done or self.steps >= MAX_STEPS
        if self.shaping and not done and reward < 1:   # papildu atalgojums tikai treniņā
            reward += self.shaping if distance(view) < before else -self.shaping
        next_state = state_key(self.agent.features(view))
        self.agent.update(self.state, action, reward, next_state, done)
        self.view, self.state = view, next_state
        if done:
            self.scores.append(self.env.score)
            self.game += 1
            self.start_game()
        return done

    def play_games(self, n):
        target = self.game + n
        while self.game < target:
            self.step()


def death_cause(env, view_before, action, reward, done, steps):
    """Kāpēc spēle beidzās: siena, ķermenis, riņķošana, uzvara vai soļu limits."""
    if not done:
        return "soļu limits" if steps >= MAX_STEPS else None
    if reward != REWARD_DEATH:
        return "uzvara"
    cell = next_cell(view_before, action)
    r, c = cell
    if not (0 <= r < view_before.height and 0 <= c < view_before.width) or cell in view_before.walls:
        return "siena"
    if cell in view_before.snake[:-1]:
        return "ķermenis"
    return "riņķošana"     # bada nāve: pārāk daudz soļu bez ābola


def play(policy, map_name, seed, record=False):
    """Viena spēle ar fiksētu politiku. Atgriež dict ar āboliem, nāves iemeslu un vietu."""
    env = make_env(map_name, seed)
    frames = [env.view()] if record else None
    for steps in range(1, MAX_STEPS + 1):
        view = env.view()
        action = policy(view)
        _, reward, done = env.step(action)
        if record:
            frames.append(env.view())
        cause = death_cause(env, view, action, reward, done, steps)
        if cause:
            return {"apples": env.score, "cause": cause, "where": list(view.snake[0]), "steps": steps,
                    "frames": frames}
    raise AssertionError("nevar notikt")


def evaluate(policy, maps, seeds):
    """{karte: [spēles rezultāts, ...]} — tās pašas spēles, ko turnīrs."""
    return {m: [{k: v for k, v in play(policy, m, s).items() if k != "frames"} for s in seeds] for m in maps}


def greedy_policy(agent):
    return lambda view: agent.greedy(state_key(agent.features(view)))


def random_policy(seed=SEED):
    rng = random.Random(seed)
    return lambda view: rng.choice(ACTIONS)


def linear_decay(start, end, games):
    return lambda game: max(end, start - (start - end) * game / games)


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))
