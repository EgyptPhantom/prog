"""Pilnais treniņš: eksperimenti, labākās Q tabulas saglabāšana un atskaite.

    python train.py                 treniņš + atskaite
    python train.py --report-only   tikai atskaite no saglabātajiem rezultātiem
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from agent import TABLE_PATH, best_action, state_key  # noqa: E402  (agent pievieno arī mapi snake)
from snake_env import ACTIONS, SEED, SnakeEnv, is_deadly, next_cell  # noqa: E402

REPORT = HERE / "report"
OWN_MAP = "../kristers_kalnins/karte"          # savā kartē netrenējam: tā ir pārneses pārbaudei
MAPS = ("karte_1", "karte_2", "karte_3", OWN_MAP)
EPISODES = 3000
SNAPSHOTS = (10, 100, 1000)

# Katrs eksperiments pievieno tieši vienu izmaiņu iepriekšējam
BASE = dict(features="basic", alpha=0.1, gamma=0.9, decay=False, maps=("karte_1",), shaping=False)
EXPERIMENTS = [("Bāzes", BASE)]
for _name, _change in (("+ ε samazināšana", {"decay": True}),
                       ("+ savas pazīmes", {"features": "own"}),
                       ("+ treniņš 3 kartēs", {"maps": ("karte_1", "karte_2", "karte_3")}),
                       ("+ atalgojuma palīgs", {"shaping": True})):
    EXPERIMENTS.append((_name, {**EXPERIMENTS[-1][1], **_change}))


def distance(view):
    (r, c), food = view.snake[0], view.food
    return 0 if food is None else abs(r - food[0]) + abs(c - food[1])


class Learner:
    """Q-learning ar tabulu. step() veic vienu soli; kad spēle beidzas, sāk nākamo."""

    def __init__(self, cfg, maps=None):
        self.cfg = cfg
        self.rng = random.Random(SEED)
        self.q = {}
        self.envs = [SnakeEnv(m, seed=1000 + i) for i, m in enumerate(maps or cfg["maps"])]  # seed ārpus 42-61
        self.episode = 0
        self.scores = []
        self._start()

    def _start(self):
        self.env = self.envs[self.episode % len(self.envs)]
        self.view = self.env.reset()
        self.state = state_key(self.view, self.cfg["features"])

    @property
    def epsilon(self):
        return max(0.001, 0.995 ** self.episode) if self.cfg["decay"] else 0.1

    def step(self):
        """Atgriež True, ja šis solis pabeidza spēli."""
        values = self.q.setdefault(self.state, [0.0, 0.0, 0.0])
        if self.rng.random() < self.epsilon:
            action = self.rng.choice(ACTIONS)          # izpēte
        else:
            action = best_action(values)               # labākais zināmais
        before, score = distance(self.view), self.env.score
        self.view, reward, done = self.env.step(action)
        if self.cfg["shaping"] and not done and self.env.score == score:
            reward += 0.1 if distance(self.view) < before else -0.15   # tikai treniņā
        state = state_key(self.view, self.cfg["features"])
        future = 0.0 if done else self.cfg["gamma"] * max(self.q.get(state, (0.0,)))
        values[action] += self.cfg["alpha"] * (reward + future - values[action])
        self.state = state
        if done:
            self.scores.append(self.env.score)
            self.episode += 1
            self._start()
        return done


def train(cfg, episodes=EPISODES):
    learner, snapshots = Learner(cfg), {}
    while learner.episode < episodes:
        if learner.step() and learner.episode in SNAPSHOTS:
            snapshots[learner.episode] = {k: list(v) for k, v in learner.q.items()}
    return learner, snapshots


def greedy(q, features):
    return lambda view: best_action(q.get(state_key(view, features), (0.0, 0.0, 0.0)))


def play(act, map_name, seed):
    """Viena spēle bez izpētes. Atgriež (āboli, nāves iemesls, nāves šūna, apmeklētās šūnas)."""
    env = SnakeEnv(map_name, seed)
    view, path = env.view(), [env.view().snake[0]]
    for _ in range(5000):
        action = act(view)
        cell = next_cell(view, action)
        deadly = is_deadly(view, cell)
        after, _, done = env.step(action)
        if done:
            if deadly:
                inside = 0 <= cell[0] < view.height and 0 <= cell[1] < view.width
                wall = cell in view.walls or not inside
                return env.score, "siena" if wall else "ķermenis", cell, path
            if env.food is None:
                return env.score, "uzvara", cell, path
            return env.score, "riņķošana", cell, path
        view = after
        path.append(view.snake[0])
    return env.score, "soļu limits", view.snake[0], path


def mean_score(act, map_name, first_seed=SEED, games=20):
    return sum(play(act, map_name, first_seed + i)[0] for i in range(games)) / games


def run():
    REPORT.mkdir(exist_ok=True)
    rng = random.Random(SEED)
    results = {"random": {m: mean_score(lambda v: rng.choice(ACTIONS), m) for m in MAPS}, "experiments": []}
    best, learners = None, {}
    for name, cfg in EXPERIMENTS:
        learner, snapshots = train(cfg)
        learners[name] = learner
        act = greedy(learner.q, cfg["features"])
        # Labāko izvēlamies pēc atsevišķiem seed (200-219), nevis pēc turnīra seed
        check = sum(mean_score(act, m, 200) for m in MAPS[:3]) / 3
        scores = {m: mean_score(act, m) for m in MAPS}
        results["experiments"].append(dict(name=name, scores=scores, check=check,
                                           curve=learner.scores, states=len(learner.q)))
        print(f"{name:24} " + "  ".join(f"{s:5.1f}" for s in scores.values())
              + f"   izvēlei {check:.1f}   stāvokļi {len(learner.q)}", flush=True)
        if best is None or check > best[0]:
            best = (check, name, cfg, learner, snapshots)
    check, name, cfg, learner, snapshots = best
    TABLE_PATH.write_text(json.dumps({"features": cfg["features"], "q": learner.q}))
    act = greedy(learner.q, cfg["features"])
    results["best"] = name
    base_act = greedy(learners["Bāzes"].q, "basic")
    results["deaths"], results["base_deaths"], results["places"] = {}, {}, {}
    for m in MAPS:
        games = [play(act, m, 300 + i) for i in range(100)]
        results["deaths"][m] = Counter(g[1] for g in games)
        results["places"][m] = [g[2] if g[1] != "riņķošana" else g[3][-1] for g in games]
        results["base_deaths"][m] = Counter(play(base_act, m, 300 + i)[1] for i in range(100))
    open_map = learners["+ savas pazīmes"]          # trenēta tikai karte_1
    results["unseen"] = {m: unseen_share(open_map.q, "own", m) for m in MAPS[:3]}
    print("Neredzēti stāvokļi (trenēts karte_1):", {m: f"{v:.1%}" for m, v in results["unseen"].items()})
    results["snapshots"] = {}
    for n, q in snapshots.items():
        score, _, _, path = play(greedy(q, cfg["features"]), "karte_1", SEED)
        results["snapshots"][n] = dict(score=score, path=path,
                                       mean=mean_score(greedy(q, cfg["features"]), "karte_1"))
    (REPORT / "results.json").write_text(json.dumps(results))
    print("Labākais:", name)


def unseen_share(q, features, map_name):
    """Cik liela daļa testa gājienu notiek stāvoklī, kura Q tabulā nav."""
    seen = []

    def act(view):
        key = state_key(view, features)
        seen.append(key not in q)
        return greedy(q, features)(view)

    for i in range(100):
        play(act, map_name, 300 + i)
    return sum(seen) / len(seen)


def build_report():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    res = json.loads((REPORT / "results.json").read_text())
    label = dict(zip(MAPS, ("karte_1", "karte_2", "karte_3", "mana karte")))
    experiments = res["experiments"]
    best = next(e for e in experiments if e["name"] == res["best"])
    figures = []

    def save(fig, file, title, text):
        fig.tight_layout()
        fig.savefig(REPORT / file, dpi=110)
        plt.close(fig)
        figures.append((file, title, text))

    def walls_of(ax, m):
        env = SnakeEnv(m)
        grid = [[(r, c) in env.walls for c in range(env.width)] for r in range(env.height)]
        ax.imshow(grid, cmap="Greys", vmin=0, vmax=1.6)
        ax.set_xticks([])
        ax.set_yticks([])
        return env

    def tail(curve):
        return sum(curve[-100:]) / 100

    fig, axes = plt.subplots(len(experiments), 1, figsize=(10, 12), sharex=True, sharey=True)
    for ax, e in zip(axes, experiments):
        curve = e["curve"]
        ax.plot(curve, ".", ms=1, color="#bbb")
        ax.plot([sum(curve[max(0, i - 99):i + 1]) / (i + 1 - max(0, i - 99)) for i in range(len(curve))])
        ax.set_title(e["name"])
        ax.set_ylabel("āboli")
    axes[-1].set_xlabel("spēle")
    save(fig, "1_macisanas.png", "Mācīšanās līkne",
         "Pēdējo 100 treniņa spēļu vidējais: "
         + "; ".join(f"{e['name']} {tail(e['curve']):.1f}" for e in experiments)
         + ". Eksperimentiem ar 3 kartēm vidējais ietver arī grūtākās kartes, tāpēc to tieši salīdzināt nevar.")

    snaps = res["snapshots"]
    fig, axes = plt.subplots(1, len(snaps), figsize=(12, 4.4))
    for ax, (n, s) in zip(axes, snaps.items()):
        walls_of(ax, MAPS[0])
        rows, cols = zip(*s["path"])
        ax.plot(cols, rows, color="green", lw=1, alpha=0.5)
        ax.plot(cols[0], rows[0], "bo")
        ax.plot(cols[-1], rows[-1], "rx", ms=12, mew=3)
        ax.set_title(f"pēc {n} spēlēm: {s['score']} āboli")
    save(fig, "2_pirms_pec.png", "Pirms un pēc",
         "Galvas ceļš vienā spēlē kartē karte_1 (seed 42, zils = sākums, sarkans = beigas). Vidēji 20 spēlēs: "
         + ", ".join(f"pēc {n} spēlēm {s['mean']:.1f}" for n, s in snaps.items()) + " āboli.")

    agents = (("Nejaušais", res["random"]), ("Bāzes", experiments[0]["scores"]),
              (f"Labākais ({res['best']})", best["scores"]))
    fig, ax = plt.subplots(figsize=(10, 5))
    for k, (name, scores) in enumerate(agents):
        bars = ax.bar([i + (k - 1) * 0.27 for i in range(len(MAPS))], [scores[m] for m in MAPS], 0.27, label=name)
        ax.bar_label(bars, fmt="%.1f", fontsize=8)
    ax.set_xticks(range(len(MAPS)), [label[m] for m in MAPS])
    ax.set_ylabel("vidējie āboli (20 spēles, seed 42-61)")
    ax.legend()
    save(fig, "3_salidzinajums.png", "Salīdzinājums",
         "Labākais aģents visās kartēs pārspēj bāzes aģentu, lielākais ieguvums ir karte_2: "
         + ", ".join(f"{label[m]} {experiments[0]['scores'][m]:.1f} → {best['scores'][m]:.1f}" for m in MAPS)
         + ". Savā kartē neviens aģents nav trenēts, un tur rezultāts ir viszemākais.")

    fig, ax = plt.subplots(figsize=(11, 5))
    colors = {"riņķošana": "C0", "siena": "C1", "ķermenis": "C2", "uzvara": "C3", "soļu limits": "C4"}
    causes = sorted({c for key in ("base_deaths", "deaths") for d in res[key].values() for c in d})
    for key, shift, hatch in (("base_deaths", -0.2, "//"), ("deaths", 0.2, None)):
        bottom = [0] * len(MAPS)
        for cause in causes:
            values = [res[key][m].get(cause, 0) for m in MAPS]
            ax.bar([i + shift for i in range(len(MAPS))], values, 0.38, bottom=bottom, color=colors[cause],
                   hatch=hatch, label=cause if key == "deaths" else None)
            bottom = [a + b for a, b in zip(bottom, values)]
    ax.set_xticks(range(len(MAPS)), [label[m] for m in MAPS])
    ax.set_ylabel("spēles no 100 (svītrots = bāzes, pilns = labākais)")
    ax.legend(loc="upper left", bbox_to_anchor=(1, 1))
    loops = lambda key: ", ".join(f"{label[m]} {res[key][m].get('riņķošana', 0)}" for m in MAPS)
    save(fig, "4_naves.png", "Nāves iemesli",
         f"Kartēs ar sienām bāzes aģents visbiežāk iet bojā riņķojot (no 100 spēlēm: {loops('base_deaths')}). "
         f"Labākajam aģentam riņķošana: {loops('deaths')}; atklātākās kartēs tas galvenokārt ietriecas savā ķermenī.")

    fig, axes = plt.subplots(1, len(MAPS), figsize=(14, 4))
    for ax, m in zip(axes, MAPS):
        env = walls_of(ax, m)
        counts = Counter(tuple(p) for p in res["places"][m])
        for (r, c), n in counts.items():
            if 0 <= r < env.height and 0 <= c < env.width:
                ax.add_patch(plt.Rectangle((c - .5, r - .5), 1, 1, color="red",
                                           alpha=0.2 + 0.8 * n / max(counts.values())))
        ax.set_title(label[m])
    save(fig, "5_siltumkarte.png", "Siltumkarte",
         "karte_3 daudzas spēles beidzas kabatā starp abām vertikālajām sienām, un kartēs karte_1 līdz karte_3 "
         "izceļas viena šūna apakšējā labajā stūrī. Triecienam iekrāsota šūna, kurā čūska ietriecās, "
         "riņķošanai: galvas vieta.")

    body = "".join(f"<h2>{i}. attēls: {t}</h2><p>{x}</p><img src='{f}' alt='{t}'>"
                   for i, (f, t, x) in enumerate(figures, 1))
    (REPORT / "report.html").write_text(
        "<!doctype html><html lang='lv'><meta charset='utf-8'><title>Čūskas atskaite</title>"
        "<style>body{font-family:sans-serif;max-width:900px;margin:auto;padding:16px}img{max-width:100%}</style>"
        "<h1>Čūska, kas mācās: atskaite</h1><p>Mācīšanās gaita ir 1. attēlā, spēles piemēri 2. attēlā, "
        "aģentu salīdzinājums 3. attēlā, nāves iemesli un vietas 4. un 5. attēlā.</p>" + body, encoding="utf-8")


if __name__ == "__main__":
    if "--report-only" not in sys.argv:
        run()
    build_report()
