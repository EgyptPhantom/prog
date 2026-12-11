"""Q-learning kodols: aģents, viena spēle, treniņš un vērtēšana. Izmanto train.py un live.py."""
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import snake_env  # noqa: E402
from snake_env import ACTIONS, SnakeEnv, is_deadly, next_cell  # noqa: E402
from agent import FEATURES, state_key  # noqa: E402

MAX_STEPS = 5000                                  # kā turnīrā
EVAL_SEEDS = range(42, 62)                        # turnīra spēles (treniņā netiek izmantotas)
TRAIN_SEED0 = 100_000                             # treniņa spēlēm: 100000, 100001, ...
MAPS = ["karte_1", "karte_2", "karte_3"]
OWN_MAP = "karte"                                 # mana karte: valters_kudins/karte.txt


def make_env(map_name, seed):
    """Kartes no snake/maps/ vai mana karte (karte.txt šajā mapē)."""
    if map_name != OWN_MAP:
        return SnakeEnv(map_name, seed)
    old = snake_env.MAPS_DIR
    snake_env.MAPS_DIR = HERE                     # load_map nolasa MAPS_DIR izsaukuma brīdī
    try:
        return SnakeEnv(OWN_MAP, seed)
    finally:
        snake_env.MAPS_DIR = old


class QAgent:
    def __init__(self, features="basic", alpha=0.1, gamma=0.9, eps_start=0.1, eps_end=0.1,
                 eps_decay=1.0, seed=42):
        self.feature_name = features
        self.features = FEATURES[features]
        self.alpha, self.gamma = alpha, gamma
        self.eps, self.eps_end, self.eps_decay = eps_start, eps_end, eps_decay
        self.q = {}
        self.rng = random.Random(seed)

    def state(self, view):
        return state_key(self.features(view))

    def values(self, s):
        if s not in self.q:
            self.q[s] = [0.0, 0.0, 0.0]
        return self.q[s]

    def choose(self, s, explore=True):
        if explore and self.rng.random() < self.eps:
            return self.rng.choice(ACTIONS)           # izpēte
        q = self.values(s)
        return max(ACTIONS, key=lambda a: q[a])       # labākā zināmā darbība

    def update(self, s, a, r, s2, done):
        """Q(s,a) <- Q(s,a) + α · (r + γ · max Q(s',a') − Q(s,a))."""
        q = self.values(s)
        future = 0.0 if done else self.gamma * max(self.values(s2))
        q[a] += self.alpha * (r + future - q[a])

    def end_episode(self):
        self.eps = max(self.eps_end, self.eps * self.eps_decay)

    def to_json(self):
        return {"features": self.feature_name, "q": self.q}


def _dist(view):
    if view.food is None:
        return 0
    (hr, hc), (fr, fc) = view.snake[0], view.food
    return abs(hr - fr) + abs(hc - fc)


def death_cause(env, view, action, reward, done):
    if not done or reward > 0:
        return "uzvara" if done else None
    if env.hunger > len(env.free):
        return "riņķošana"
    r, c = next_cell(view, action)
    if not (0 <= r < view.height and 0 <= c < view.width) or (r, c) in view.walls:
        return "siena"
    return "ķermenis"


def play(env, policy, agent=None, shaping=0.0, frames=None):
    """Viena spēle no env pašreizējā stāvokļa (jauna vai tikko reset() vide), kā turnīrā.
    policy(view) -> darbība. Ja `agent` dots, tas mācās pēc katra soļa.

    Atgriež vārdnīcu: score, steps, cause ('siena', 'ķermenis', 'riņķošana', 'uzvara', 'limits'),
    death (galvas pēdējā šūna, kur čūska gāja bojā).
    """
    view = env.view()                     # turnīrs arī sāk no tikko izveidotas vides bez reset()
    s = agent.state(view) if agent else None
    cause, death = "limits", None
    for step in range(1, MAX_STEPS + 1):
        if frames is not None:
            frames.append(view)
        if agent:
            a = agent.choose(s)
        else:
            a = policy(view)
        view2, r, done = env.step(a)
        if agent:
            train_r = r
            if shaping and not done:                     # cits atalgojums treniņā: tuvāk ābolam
                train_r += shaping if _dist(view2) < _dist(view) else -shaping
            s2 = agent.state(view2)
            agent.update(s, a, train_r, s2, done)
            s = s2
        if done:
            cause = death_cause(env, view, a, r, done)
            if cause != "uzvara":
                death = next_cell(view, a) if cause != "riņķošana" else view.snake[0]
            break
        view = view2
    if frames is not None:
        frames.append(env.view())
    if agent:
        agent.end_episode()
    return {"score": env.score, "steps": step, "cause": cause, "death": death}


def train(agent, maps, episodes, shaping=0.0, callback=None):
    """Trenē `episodes` spēles, maiņus pa kartēm. Atgriež ābolu skaitu katrā spēlē."""
    scores = []
    envs = {m: make_env(m, TRAIN_SEED0) for m in maps}
    for ep in range(episodes):
        m = maps[ep % len(maps)]
        env = envs[m]
        env.rng.seed(TRAIN_SEED0 + ep)                # katrai spēlei sava, bet atkārtojama sēkla
        env.reset()
        res = play(env, None, agent=agent, shaping=shaping)
        scores.append(res["score"])
        if callback:
            callback(ep, agent, res)
    return scores


def greedy_policy(agent):
    return lambda view: agent.choose(agent.state(view), explore=False)


def evaluate(policy, map_name, seeds=EVAL_SEEDS):
    """Spēles ar fiksētām sēklām (kā turnīrā). Atgriež rezultātu sarakstu."""
    return [play(make_env(map_name, seed), policy) for seed in seeds]


def random_policy(seed=42):
    rng = random.Random(seed)
    return lambda view: rng.choice(ACTIONS)


__all__ = ["QAgent", "train", "evaluate", "play", "make_env", "greedy_policy", "random_policy",
           "MAPS", "OWN_MAP", "EVAL_SEEDS", "is_deadly"]
