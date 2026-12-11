"""Q-learning treniņš un eksperimentu salīdzinājums; izmanto tikai standarta bibliotēku."""
import json
import random
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from agent import FEATURE_SETS, Q_TABLE_FILE, state_key  # noqa: E402
from snake_env import ACTIONS, DIRECTIONS, REWARD_DEATH, REWARD_FOOD, SEED, SnakeEnv, next_cell  # noqa: E402

BASE_MAPS = ("karte_1", "karte_2", "karte_3")
OWN_MAP = "../martins_vaivods/karte"
ALL_MAPS = BASE_MAPS + (OWN_MAP,)
MAP_LABELS = {
    "karte_1": "karte_1",
    "karte_2": "karte_2",
    "karte_3": "karte_3",
    OWN_MAP: "Martins karte",
}
MAX_STEPS = 5000
TRAIN_SEED_BASE = 1000
VALIDATION_SEEDS = range(500, 510)
DEV_SEEDS = range(2000, 2020)
TOURNAMENT_SEEDS = range(42, 62)
SNAPSHOT_EPISODES = (10, 100, 1000)
BEST_NAME = "E6 Labākais"


@dataclass
class Config:
    name: str
    features: str
    maps: tuple
    episodes: int
    alpha: float = 0.1
    alpha_end: float = None
    gamma: float = 0.9
    eps_start: float = 1.0
    eps_end: float = 0.01
    eps_decay: float = 0.6
    shaping: bool = False
    checkpoint: int = 0
    seed: int = SEED
    note: str = ""


EXPERIMENTS = [
    Config(
        "E1 Bāze",
        "basic",
        ("karte_1",),
        1500,
        eps_start=0.1,
        eps_end=0.1,
        eps_decay=0,
        note="basic_features, tikai karte_1, ε = 0,1",
    ),
    Config(
        "E2 ε samazināšana",
        "basic",
        ("karte_1",),
        1500,
        note="basic_features, ε no 1 līdz 0,01",
    ),
    Config(
        "E3 Relatīvās pazīmes",
        "relative",
        ("karte_1",),
        2000,
        note="Briesmas un ābola virziens attiecībā pret čūsku",
    ),
    Config(
        "E4 Attālums un strupceļi",
        "full",
        ("karte_1",),
        2000,
        note="Attālums līdz šķērslim un brīvā laukuma pazīmes",
    ),
    Config(
        "E5 Treniņš trīs kartēs",
        "full",
        BASE_MAPS,
        3000,
        note="E4 pazīmes, trenējas trīs standarta kartēs",
    ),
    Config(
        BEST_NAME,
        "blocked",
        BASE_MAPS,
        6000,
        alpha_end=0.01,
        checkpoint=250,
        note="E5 + aizšķērsota ābola pazīmes, ilgāks treniņš un α samazināšana",
    ),
]


class QLearner:
    """Q tabula: stāvokļa pazīmes -> vērtības trim relatīvajām darbībām."""

    def __init__(self, features="basic", alpha=0.1, gamma=0.9, seed=SEED):
        self.feature_name = features
        self.features = FEATURE_SETS[features]
        self.alpha = alpha
        self.gamma = gamma
        self.rng = random.Random(seed)
        self.q = {}
        self.checkpoints = []

    def values(self, state):
        return self.q.setdefault(state, [0.0, 0.0, 0.0])

    def best(self, state):
        values = self.q.get(state)
        return 0 if values is None else max(ACTIONS, key=lambda action: values[action])

    def choose(self, state, epsilon):
        if self.rng.random() < epsilon:
            return self.rng.choice(ACTIONS)
        return self.best(state)

    def update(self, state, action, reward, next_state, done):
        future = 0.0 if done else self.gamma * max(self.values(next_state))
        values = self.values(state)
        values[action] += self.alpha * (reward + future - values[action])

    def act(self, view):
        return self.best(self.features(view))

    def serialized(self, config=None):
        return {
            "features": self.feature_name,
            "config": asdict(config) if config else None,
            "states": len(self.q),
            "q": {state_key(state): values for state, values in sorted(self.q.items())},
        }


def epsilon(config, episode):
    if config.eps_decay <= 0:
        return config.eps_start
    progress = min(1.0, episode / (config.eps_decay * config.episodes))
    return config.eps_start + (config.eps_end - config.eps_start) * progress


def _distance(cell, food):
    if food is None:
        return 0
    return abs(cell[0] - food[0]) + abs(cell[1] - food[1])


def classify_end(env, before, action, reward, done, steps):
    if not done:
        return ("limits", env.snake[0]) if steps >= MAX_STEPS else (None, None)
    if reward == REWARD_FOOD and env.food is None:
        return "uzvara", env.snake[0]
    if env.hunger > len(env.free):
        return "riņķošana", env.snake[0]
    cell = next_cell(before, action)
    row, col = cell
    if (
        not (0 <= row < env.height and 0 <= col < env.width)
        or cell in env.walls
    ):
        return "siena", before.snake[0]
    return "ķermenis", before.snake[0]


def play_episode(
    env,
    policy,
    learner=None,
    eps=0.0,
    shaping=False,
    on_step=None,
    reset=True,
    max_steps=MAX_STEPS,
):
    view = env.reset() if reset else env.view()
    state = learner.features(view) if learner is not None else None
    for steps in range(1, max_steps + 1):
        before = view
        action = learner.choose(state, eps) if learner is not None and policy is None else policy(view)
        next_view, reward, done = env.step(action)
        next_state = learner.features(next_view) if learner is not None else None
        if learner is not None and policy is None:
            train_reward = reward
            if shaping and not done and reward < 0:
                was_closer = _distance(next_view.snake[0], next_view.food) < _distance(
                    view.snake[0], view.food
                )
                train_reward += 0.1 if was_closer else -0.1
            learner.update(state, action, train_reward, next_state, done)
            state = next_state
        view = next_view
        if on_step is not None:
            on_step(env, view)
        if done or steps == max_steps:
            reason, cell = classify_end(env, before, action, reward, done, steps)
            return {"score": env.score, "steps": steps, "death": reason, "cell": cell}
    raise RuntimeError("Spēle beidzās bez rezultāta.")


def evaluate(policy, map_name, seeds=TOURNAMENT_SEEDS):
    outcomes = []
    for seed in seeds:
        env = SnakeEnv(map_name, seed=seed)
        outcomes.append(play_episode(env, policy, reset=False))
    return outcomes


def _mean(values):
    values = list(values)
    return sum(values) / len(values) if values else 0.0


def train(config, on_episode=None):
    learner = QLearner(
        config.features, config.alpha, config.gamma, config.seed
    )
    envs = [
        SnakeEnv(map_name, seed=TRAIN_SEED_BASE + index)
        for index, map_name in enumerate(config.maps)
    ]
    history = []
    best_validation = -1.0
    best_q = None

    for episode in range(config.episodes):
        map_index = episode % len(envs)
        env = envs[map_index]
        current_epsilon = epsilon(config, episode)
        if config.alpha_end is not None:
            fraction = episode / max(1, config.episodes - 1)
            learner.alpha = config.alpha + (config.alpha_end - config.alpha) * fraction
        result = play_episode(
            env, None, learner=learner, eps=current_epsilon, shaping=config.shaping
        )
        result.update(
            episode=episode + 1,
            epsilon=current_epsilon,
            map=config.maps[map_index],
        )
        history.append(result)
        if on_episode is not None:
            on_episode(learner, result)

        if config.checkpoint and (episode + 1) % config.checkpoint == 0:
            score = _mean(
                outcome["score"]
                for map_name in config.maps
                for outcome in evaluate(learner.act, map_name, VALIDATION_SEEDS)
            )
            learner.checkpoints.append((episode + 1, score))
            if score > best_validation:
                best_validation = score
                best_q = {state: list(values) for state, values in learner.q.items()}

    if best_q is not None:
        learner.q = best_q
    return learner, history


def _write_json(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    started = time.time()
    all_results = []
    snapshots = {}
    baseline_data = None
    best_learner = None
    best_config = None

    for config in EXPERIMENTS:
        print(
            f"{config.name}: {config.episodes} spēles, "
            f"kartes={', '.join(config.maps)}",
            flush=True,
        )
        config_started = time.time()
        capture_snapshots = config.name == BEST_NAME
        progress_history = []

        def capture(learner, result):
            episode_number = result["episode"]
            if capture_snapshots and episode_number in SNAPSHOT_EPISODES:
                snapshots[str(episode_number)] = {
                    state_key(state): list(values)
                    for state, values in learner.q.items()
                }
            if episode_number % max(1, config.episodes // 10) == 0:
                recent = progress_history[-100:]
                average = _mean(item["score"] for item in recent)
                print(
                    f"  spēle {episode_number}/{config.episodes}, "
                    f"ε={result['epsilon']:.3f}, pēdējo 100 vidējais={average:.1f}",
                    flush=True,
                )

        def record(learner, result):
            progress_history.append(result)
            capture(learner, result)

        learner, history = train(config, on_episode=record)
        dev_scores = {
            map_name: [
                outcome["score"]
                for outcome in evaluate(learner.act, map_name, DEV_SEEDS)
            ]
            for map_name in ALL_MAPS
        }
        result_data = {
            "config": asdict(config),
            "scores": [item["score"] for item in history],
            "train_deaths": dict(Counter(item["death"] for item in history)),
            "checkpoints": learner.checkpoints,
            "states": len(learner.q),
            "seconds": round(time.time() - config_started, 1),
            "dev_scores": dev_scores,
        }
        all_results.append(result_data)
        mean_score = _mean(
            score for map_name in BASE_MAPS for score in dev_scores[map_name]
        )
        print(
            f"  Pabeigts: {mean_score:.1f} āboli vidēji trīs kartēs "
            f"({result_data['seconds']:.0f} s)",
            flush=True,
        )
        if config.name == EXPERIMENTS[0].name:
            baseline_data = learner.serialized(config)
        if config.name == BEST_NAME:
            best_learner, best_config = learner, config
            snapshots["final"] = {
                state_key(state): list(values)
                for state, values in learner.q.items()
            }

    if best_learner is None or best_config is None or baseline_data is None:
        raise RuntimeError("Treniņš neizveidoja vajadzīgās Q tabulas.")

    _write_json(Q_TABLE_FILE, best_learner.serialized(best_config))
    _write_json(HERE / "baseline_q.json", baseline_data)
    _write_json(HERE / "snapshots.json", snapshots)
    _write_json(HERE / "training_results.json", {"experiments": all_results})
    print(
        f"Labākā tabula saglabāta: {Q_TABLE_FILE.name} "
        f"({len(best_learner.q)} stāvokļi)"
    )
    print(f"Treniņš pabeigts {time.time() - started:.0f} sekundēs.")


if __name__ == "__main__":
    main()
