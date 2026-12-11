"""Pilnais treniņš: Q-learning ar labāko atrasto iestatījumu, saglabā q_table.json.

    python train.py                 # labākais iestatījums (skat. BEST)
    python train.py --episodes 500  # ātrs mēģinājums

Šeit ir arī mācīšanās kodols (QLearner, play_episode, train, evaluate), ko lieto live.py un report.py.

Kā čūska mācās (RULES.md 3. nodaļa):
  - stāvoklis s = pazīmes(view)
  - ar varbūtību ε gājiens ir nejaušs (izpēte), citādi labākais pēc Q tabulas
  - pēc katra soļa: Q(s,a) <- Q(s,a) + α·(r + γ·max Q(s',a') - Q(s,a)), beigās γ·max Q(s',a') vietā ir 0
Nekur nav pateikts, kur jāiet: viss, ko čūska "zina", ir skaitļi Q tabulā, kas sakrājas no atalgojuma.
"""
import argparse
import json
import random
import sys
import time
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from agent import FEATURE_SETS, Q_TABLE_FILE, state_key  # noqa: E402
from snake_env import ACTIONS, REWARD_FOOD, SEED, SnakeEnv, next_cell  # noqa: E402

TOURNAMENT_SEEDS = range(42, 62)  # tikai vērtēšanai, treniņā nekad
TRAIN_SEED_BASE = 1000            # treniņa spēļu sēklas: 1000, 1001, ...
VALIDATION_SEEDS = range(500, 510)  # kontrolpunktu pārbaudei (arī ne turnīra sēklas)
MAX_STEPS = 5000                  # tāpat kā turnīrā
BASE_MAPS = ("karte_1", "karte_2", "karte_3")
OWN_MAP = "../peteris_punins/karte"  # snake_env meklē mapē maps/, tāpēc ceļš ar ../
MAP_LABELS = {"karte_1": "karte_1", "karte_2": "karte_2", "karte_3": "karte_3", OWN_MAP: "sava karte"}


@dataclass
class Config:
    name: str = "eksperiments"
    features: str = "basic"
    maps: tuple = ("karte_1", "karte_2", "karte_3")
    episodes: int = 3000
    alpha: float = 0.1
    alpha_end: float = None    # ja dots, α lineāri samazinās līdz šim (tāpat kā ε)
    gamma: float = 0.9
    eps_start: float = 1.0
    eps_end: float = 0.01
    eps_decay: float = 0.6     # kurā treniņa daļā ε nokrīt līdz eps_end (0 = ε visu laiku eps_start)
    shaping: bool = False      # treniņa atalgojums: +0.1 tuvojoties ābolam, -0.1 attālinoties
    checkpoint: int = 0        # ik pēc N spēlēm pārbauda tabulu uz validācijas sēklām un patur labāko
    seed: int = SEED
    note: str = field(default="", compare=False)


# Labākais iestatījums pēc report.py eksperimentiem (skat. README.md)
BEST = Config(name="labākais", features="blocked", maps=BASE_MAPS, episodes=6000,
              alpha=0.1, alpha_end=0.01, gamma=0.9, eps_start=1.0, eps_end=0.01, eps_decay=0.6,
              shaping=False, checkpoint=250)


class QLearner:
    """Q tabula: vārdnīca stāvoklis -> [Q(taisni), Q(pa labi), Q(pa kreisi)]."""

    def __init__(self, features="full", alpha=0.1, gamma=0.9, seed=SEED):
        self.feature_name = features
        self.features = FEATURE_SETS[features]
        self.alpha, self.gamma = alpha, gamma
        self.rng = random.Random(seed)
        self.q = {}

    def values(self, state):
        if state not in self.q:
            self.q[state] = [0.0, 0.0, 0.0]
        return self.q[state]

    def best(self, state):
        values = self.q.get(state)
        if values is None:
            return 0
        return max(ACTIONS, key=lambda a: values[a])

    def choose(self, state, eps):
        if self.rng.random() < eps:
            return self.rng.choice(ACTIONS)        # izpēte
        return self.best(state)                     # izmantošana

    def update(self, state, action, reward, next_state, done):
        values = self.values(state)
        future = 0.0 if done else self.gamma * max(self.values(next_state))
        values[action] += self.alpha * (reward + future - values[action])

    def act(self, view):
        """Turnīra režīms: bez izpētes, bez mācīšanās."""
        return self.best(self.features(view))

    def to_json(self, config=None):
        return {
            "features": self.feature_name,
            "config": asdict(config) if config else None,
            "states": len(self.q),
            "q": {state_key(s): vals for s, vals in sorted(self.q.items())},  # pilna precizitāte: noapaļošana maina izvēli
        }


def epsilon(cfg, episode):
    """ε lineāri samazinās no eps_start līdz eps_end pirmajās eps_decay·episodes spēlēs."""
    if cfg.eps_decay <= 0:
        return cfg.eps_start
    progress = min(1.0, episode / (cfg.eps_decay * cfg.episodes))
    return cfg.eps_start + (cfg.eps_end - cfg.eps_start) * progress


def _distance(cell, food):
    return abs(cell[0] - food[0]) + abs(cell[1] - food[1]) if food else 0


def classify_death(env, before, action, reward, done, steps):
    """Kāpēc spēle beidzās: (iemesls, galvas šūna brīdī, kad tā beidzās)."""
    if not done:
        return ("limits", env.snake[0]) if steps >= MAX_STEPS else (None, None)
    if reward == REWARD_FOOD and env.food is None:
        return "uzvara", env.snake[0]
    if env.hunger > len(env.free):
        return "riņķošana", env.snake[0]
    r, c = cell = next_cell(before, action)
    if not (0 <= r < env.height and 0 <= c < env.width) or cell in env.walls:
        return "siena", before.snake[0]
    return "ķermenis", before.snake[0]


def play_episode(env, policy, learner=None, eps=0.0, shaping=False, on_step=None, max_steps=MAX_STEPS,
                 reset=True):
    """Izspēlē vienu spēli. policy(view) -> darbība; ja policy ir None, spēlē learner ar ε un mācās
    pēc katra soļa. reset=False jaunai videi (kā turnīrā: reset() vēlreiz patērētu nejaušo ābolu)."""
    view = env.reset() if reset else env.view()
    state = learner.features(view) if learner else None
    steps, reason, cell = 0, None, None
    while True:
        action = learner.choose(state, eps) if policy is None else policy(view)
        new_view, reward, done = env.step(action)
        steps += 1
        if learner is not None and policy is None:
            new_state = learner.features(new_view)
            train_reward = reward
            if shaping and not done and reward < 0:   # tikai treniņā, vides atalgojums nemainās
                closer = _distance(new_view.snake[0], new_view.food) < _distance(view.snake[0], view.food)
                train_reward += 0.1 if closer else -0.1
            learner.update(state, action, train_reward, new_state, done)
            state = new_state
        reason, cell = classify_death(env, view, action, reward, done, steps)
        view = new_view
        if on_step:
            on_step(env, view)
        if done or steps >= max_steps:
            break
    return {"score": env.score, "steps": steps, "death": reason, "cell": cell}


def train(cfg, on_episode=None, learner=None):
    """Trenē Q tabulu. Kartes mainās pa kārtai. Atgriež (learner, vēsture)."""
    learner = learner or QLearner(cfg.features, cfg.alpha, cfg.gamma, cfg.seed)
    envs = [SnakeEnv(m, seed=TRAIN_SEED_BASE + i) for i, m in enumerate(cfg.maps)]
    history, best_score, best_q = [], -1.0, None
    learner.checkpoints = []
    for episode in range(cfg.episodes):
        env = envs[episode % len(envs)]
        eps = epsilon(cfg, episode)
        if cfg.alpha_end is not None:
            learner.alpha = cfg.alpha + (cfg.alpha_end - cfg.alpha) * episode / cfg.episodes
        result = play_episode(env, None, learner, eps, cfg.shaping)
        result.update(episode=episode, eps=eps, map=cfg.maps[episode % len(envs)])
        history.append(result)
        if on_episode:
            on_episode(learner, result)
        if cfg.checkpoint and (episode + 1) % cfg.checkpoint == 0:
            # Agrā apstāšanās: pārbauda pašreizējo tabulu (ε=0) uz validācijas sēklām treniņa kartēs
            score = mean(r["score"] for m in cfg.maps for r in evaluate(learner.act, m, VALIDATION_SEEDS))
            learner.checkpoints.append((episode + 1, score))
            if score > best_score:
                best_score, best_q = score, {s: list(v) for s, v in learner.q.items()}
    if best_q is not None:
        learner.q = best_q
    return learner, history


def evaluate(policy, map_name, seeds=TOURNAMENT_SEEDS):
    """Spēlē kā turnīrā (tās pašas sēklas, bez izpētes). Atgriež rezultātu sarakstu."""
    results = []
    for seed in seeds:
        env = SnakeEnv(map_name, seed)
        results.append(play_episode(env, policy, reset=False))
    return results


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def save(learner, cfg, path=Q_TABLE_FILE):
    path.write_text(json.dumps(learner.to_json(cfg), ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--episodes", type=int, default=BEST.episodes)
    args = parser.parse_args()
    cfg = replace(BEST, episodes=args.episodes)

    print(f"Treniņš: pazīmes={cfg.features}, kartes={cfg.maps}, spēles={cfg.episodes}, "
          f"α={cfg.alpha}, γ={cfg.gamma}, ε {cfg.eps_start}->{cfg.eps_end}")
    started = time.time()

    def progress(learner, result):
        e = result["episode"] + 1
        if e % max(1, cfg.episodes // 10) == 0:
            print(f"  spēle {e:>5}: ε={result['eps']:.3f}, stāvokļi={len(learner.q)}, "
                  f"pēdējo 100 vidējais={mean(r['score'] for r in history_ref[-100:]):.1f}")

    history_ref = []

    def on_episode(learner, result):
        history_ref.append(result)
        progress(learner, result)

    learner, _ = train(cfg, on_episode)
    save(learner, cfg)
    print(f"Saglabāts {Q_TABLE_FILE.name}: {len(learner.q)} stāvokļi, {time.time() - started:.0f} s")

    print("Vērtēšana (turnīra sēklas 42-61, ε=0):")
    for m in BASE_MAPS + (OWN_MAP,):
        scores = [r["score"] for r in evaluate(learner.act, m)]
        print(f"  {MAP_LABELS[m]:<11} {mean(scores):5.1f} ābolu (max {max(scores)})")


if __name__ == "__main__":
    main()
