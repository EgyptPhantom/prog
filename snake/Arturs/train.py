"""Q-learning kodols, eksperimentu iestatījumi un pilnais treniņš.

    python train.py          # trenē labāko aģentu un saglabā q_table.json

Q tabula ir vārdnīca: stāvoklis (virkne) -> [Q(taisni), Q(pa labi), Q(pa kreisi)].
Atjaunošana pēc katra soļa:  Q(s,a) <- Q(s,a) + alfa * (r + gamma * max Q(s',a') - Q(s,a)),
spēles beigās bez gamma * max locekļa.

Sēklas: aģenta nejaušība `random.Random(42)`; treniņa spēlēm vides sēklas no 1000.
Turnīra sēklas 42-61 tiek lietotas tikai vērtēšanai.
"""
import json
import random
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snake_env import ACTIONS, SEED, SnakeEnv, is_deadly, next_cell  # noqa: E402

from agent import BEST_FEATURES, FEATURE_SETS, TABLE_PATH, state_key  # noqa: E402

MAPS = ["karte_1", "karte_2", "karte_3"]
OWN_MAP = f"../{HERE.name}/karte"        # sava karte; ceļš relatīvi pret snake/maps/
MAP_LABELS = {"karte_1": "karte_1", "karte_2": "karte_2", "karte_3": "karte_3", OWN_MAP: "sava"}
TRAIN_SEED0 = 1000
EVAL_SEEDS = range(SEED, SEED + 20)       # turnīra sēklas 42-61
MAX_STEPS = 5000                          # kā turnīrā


def make_env(map_name, seed):
    return SnakeEnv(map_name, seed)


@dataclass
class Config:
    name: str
    title: str
    features: str = "basic"
    maps: list = field(default_factory=lambda: ["karte_1"])
    games: int = 3000
    alpha: float = 0.1
    alpha_end: float = 0.1            # alfa samazinās lineāri līdz šim
    gamma: float = 0.9
    eps_start: float = 1.0
    eps_end: float = 0.01
    eps_decay: float = 0.6            # kurā treniņa daļā ε sasniedz eps_end
    shaping: float = 0.0              # papildu atalgojums treniņā par tuvošanos ābolam

    def eps(self, game):
        t = min(1.0, game / max(1, self.games * self.eps_decay))
        return self.eps_start + (self.eps_end - self.eps_start) * t

    def alpha_at(self, game):
        t = min(1.0, game / max(1, self.games))
        return self.alpha + (self.alpha_end - self.alpha) * t


EXPERIMENTS = [
    Config("E1", "Bāze: basic_features, karte_1"),
    Config("E2", "Bāze, treniņš visās 3 kartēs", maps=MAPS),
    Config("E3", "Savas pazīmes: attālumi līdz šķērslim", features="attalumi", maps=MAPS),
    Config("E4", "+ strupceļa biti", features="strupcels", maps=MAPS),
    Config("E5", "+ α samazināšana 0,1→0,01, γ 0,95", features="strupcels", maps=MAPS,
           alpha_end=0.01, gamma=0.95),
    Config("E6", "E5 + atalgojums par tuvošanos ābolam", features="strupcels", maps=MAPS,
           alpha_end=0.01, gamma=0.95, shaping=0.1),
    Config("E7", "E5 + ilgāks treniņš (30 000 spēles)", features="strupcels", maps=MAPS,
           alpha_end=0.01, gamma=0.95, games=30000),
]
BEST = "E7"


class QAgent:
    """Q tabula un gājiena izvēle ar ε-mantkārīgo politiku."""

    def __init__(self, features="basic", seed=SEED):
        self.feature_name = features
        self.feature_fn = FEATURE_SETS[features]
        self.q = {}
        self.rng = random.Random(seed)

    def state(self, view):
        return state_key(self.feature_fn(view))

    def values(self, s):
        v = self.q.get(s)
        if v is None:
            v = self.q[s] = [0.0, 0.0, 0.0]
        return v

    def greedy(self, s):
        v = self.q.get(s)
        if v is None:
            return 0
        return max(ACTIONS, key=lambda a: v[a])

    def choose(self, s, eps):
        if self.rng.random() < eps:
            return self.rng.choice(ACTIONS)
        return self.greedy(s)

    def update(self, s, a, r, s2, done, alpha, gamma):
        q = self.values(s)
        target = r if done else r + gamma * max(self.values(s2))
        q[a] += alpha * (target - q[a])

    def to_json(self):
        return {"features": self.feature_name,
                "q": {s: [round(x, 4) for x in v] for s, v in sorted(self.q.items())}}

    def copy_table(self):
        return {s: list(v) for s, v in self.q.items()}


def death_cause(view, action, env):
    """Kāpēc spēle beidzās: siena, ķermenis, riņķošana (bads) vai uzvara."""
    if env.food is None:
        return "uzvara"
    head = next_cell(view, action)
    if not is_deadly(view, head):
        return "riņķošana"
    r, c = head
    if not (0 <= r < view.height and 0 <= c < view.width) or head in view.walls:
        return "siena"
    return "ķermenis"


def play_game(agent, env, eps=0.0, learn=None, max_steps=MAX_STEPS, on_step=None):
    """Izspēlē vienu spēli. `learn` = (alfa, gamma, shaping) treniņam vai None.

    Atgriež (āboli, soļi, nāves iemesls, nāves šūna).
    """
    view = env.reset()
    s = agent.state(view)
    cause, cell = "limits", None
    for step in range(1, max_steps + 1):
        a = agent.choose(s, eps)
        old_view = view
        view, r, done = env.step(a)
        if learn is not None:
            alpha, gamma, shaping = learn
            if shaping and not done and r < 1 and old_view.food:
                (hr, hc), (fr, fc) = old_view.snake[0], old_view.food
                (nr, nc) = view.snake[0]
                closer = abs(fr - nr) + abs(fc - nc) < abs(fr - hr) + abs(fc - hc)
                r += shaping if closer else -shaping
            s2 = None if done else agent.state(view)
            agent.update(s, a, r, s2, done, alpha, gamma)
        else:
            s2 = None if done else agent.state(view)
        if on_step:
            on_step(view)
        if done:
            cause = death_cause(old_view, a, env)
            cell = next_cell(old_view, a)
            return env.score, step, cause, cell
        s = s2
    return env.score, max_steps, cause, cell


def evaluate(agent, maps, seeds, max_steps=MAX_STEPS):
    """Vidēji āboli katrā kartē ar ε = 0. Atgriež {karte: vidējais}."""
    return {m: sum(play_game(agent, make_env(m, sd), max_steps=max_steps)[0] for sd in seeds) / len(seeds)
            for m in maps}


def train(cfg, snapshots=(), log=None):
    """Trenē aģentu pēc iestatījumiem. Atgriež (aģents, āboli katrā spēlē, momentuzņēmumi).

    `snapshots` — spēļu skaiti, pēc kuriem saglabāt tabulas kopiju (attēliem "pirms un pēc").
    """
    agent = QAgent(cfg.features)
    envs = {m: make_env(m, TRAIN_SEED0) for m in cfg.maps}
    scores, saved = [], {}
    for game in range(cfg.games):
        if game in snapshots:
            saved[game] = agent.copy_table()
        env = envs[cfg.maps[game % len(cfg.maps)]]
        env.rng.seed(TRAIN_SEED0 + game)          # katrai treniņa spēlei sava sēkla
        score, *_ = play_game(agent, env, cfg.eps(game),
                              (cfg.alpha_at(game), cfg.gamma, cfg.shaping))
        scores.append(score)
        if log and (game + 1) % 2000 == 0:
            log(f"  {cfg.name}: spēle {game + 1}/{cfg.games}, ε {cfg.eps(game):.2f}, "
                f"pēdējās 100 spēlēs vidēji {sum(scores[-100:]) / 100:.1f} āboli")
    if cfg.games in snapshots:
        saved[cfg.games] = agent.copy_table()
    return agent, scores, saved


def config(name):
    return next(c for c in EXPERIMENTS if c.name == name)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # vecāka konsole var nemācēt ε, ā, ē
    cfg = config(BEST)
    print(f"Treniņš: {cfg.name} — {cfg.title}, {cfg.games} spēles kartēs {', '.join(cfg.maps)}")
    t0 = time.perf_counter()
    agent, scores, _ = train(cfg, log=print)
    print(f"Gatavs {time.perf_counter() - t0:.0f} s, stāvokļi tabulā: {len(agent.q)}")
    with open(TABLE_PATH, "w", encoding="utf-8") as f:
        json.dump(agent.to_json(), f, ensure_ascii=False, separators=(",", ":"))
    print(f"Saglabāts {TABLE_PATH.name}")
    res = evaluate(agent, MAPS + [OWN_MAP], EVAL_SEEDS)
    print("Turnīra sēklas 42–61: " + ", ".join(f"{MAP_LABELS[m]} {v:.1f}" for m, v in res.items()))


if __name__ == "__main__":
    main()
