"""Pilnais treniņš: nejaušais aģents, bāzes Q tabula un 4 uzlabojumi.

    python snake/Gundars/train.py              # visi eksperimenti (~10 min)
    python snake/Gundars/train.py --games 300  # ātra pārbaude

Labāko eksperimentu izvēlas pēc validācijas spēlēm (seed 900–919); turnīra spēles (seed 42–61)
izmanto tikai gala salīdzinājumam. Treniņa spēlēm seed ir 10000+.
Rezultāti:
    q_table.json              labākā aģenta Q tabula (to lieto agent.py)
    report/results.json       līknes un rezultāti atskaitei
    artifacts/snapshots.json  labākā aģenta tabula pēc 10, 100, 1000 spēlēm
Pēc tam: python snake/Gundars/report.py
"""
import argparse
import time
from statistics import mean

from gundars_qlearn import (HERE, TOURNAMENT_SEEDS, VALIDATION_SEEDS, QAgent, Trainer, all_maps, evaluate,
                            greedy_policy, linear_decay, random_policy, save_json)

SNAPSHOTS = (10, 100, 1000)

# Katrs nākamais = iepriekšējais + viens uzlabojums
EXPERIMENTS = [
    {"name": "base", "title": "Bāzes Q tabula (basic, karte_1, ε=0,1)",
     "features": "basic", "maps": ["karte_1"], "decay": False, "shaping": 0.0},
    {"name": "decay", "title": "+ ε samazināšana 1 → 0,01",
     "features": "basic", "maps": ["karte_1"], "decay": True, "shaping": 0.0},
    {"name": "features", "title": "+ savas pazīmes (siena pēc 2 soļiem, strupceļš)",
     "features": "full", "maps": ["karte_1"], "decay": True, "shaping": 0.0},
    {"name": "multimap", "title": "+ treniņš visās 5 kartēs",
     "features": "full", "maps": ["karte_1", "karte_2", "karte_3", "karte_4", "karte_5"],
     "decay": True, "shaping": 0.0},
    {"name": "shaping", "title": "+ atalgojums par tuvošanos ābolam (±0,1)",
     "features": "full", "maps": ["karte_1", "karte_2", "karte_3", "karte_4", "karte_5"],
     "decay": True, "shaping": 0.1},
]
ALPHA, GAMMA = 0.1, 0.9


def summarize(results):
    return {m: mean(g["apples"] for g in games) for m, games in results.items()}


def run(exp, games):
    agent = QAgent(exp["features"], ALPHA, GAMMA)
    schedule = linear_decay(1.0, 0.01, int(games * 0.7)) if exp["decay"] else (lambda game: 0.1)
    trainer = Trainer(agent, exp["maps"], schedule, exp["shaping"])
    snapshots = {}
    start = time.time()
    for target in sorted(set(SNAPSHOTS) | {games}):
        if target > games:
            break
        trainer.play_games(target - trainer.game)
        if target in SNAPSHOTS:
            snapshots[target] = agent.copy().to_json()
        print(f"  {exp['name']}: {trainer.game}/{games} spēles, pēdējās 100 vidēji "
              f"{mean(trainer.scores[-100:]):.1f} āboli, {len(agent.q)} stāvokļi, {time.time() - start:.0f}s",
              flush=True)
    seconds = time.time() - start
    policy = greedy_policy(agent)
    validation = summarize(evaluate(policy, all_maps(), VALIDATION_SEEDS))
    tournament = evaluate(policy, all_maps(), TOURNAMENT_SEEDS)
    return agent, snapshots, {**exp, "scores": trainer.scores, "states": len(agent.q), "seconds": seconds,
                              "validation": validation, "validation_mean": mean(validation.values()),
                              "tournament": tournament, "tournament_means": summarize(tournament)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=20000)
    args = parser.parse_args()
    (HERE / "report").mkdir(exist_ok=True)
    (HERE / "artifacts").mkdir(exist_ok=True)

    print("Nejaušais aģents ...", flush=True)
    rand = evaluate(random_policy(), all_maps(), TOURNAMENT_SEEDS)
    results = [{"name": "random", "title": "Nejaušais aģents", "scores": [], "tournament": rand,
                "tournament_means": summarize(rand), "validation_mean": None}]
    agents, snapshots = {}, {}
    for exp in EXPERIMENTS:
        print(f"\n=== {exp['title']}", flush=True)
        agent, snaps, result = run(exp, args.games)
        agents[exp["name"]], snapshots[exp["name"]] = agent, snaps
        results.append(result)
        print(f"  validācija {result['validation_mean']:.2f}, turnīrs "
              + ", ".join(f"{m}: {v:.1f}" for m, v in result["tournament_means"].items()), flush=True)

    best = max(results[1:], key=lambda r: r["validation_mean"])
    save_json(HERE / "q_table.json", agents[best["name"]].to_json())
    save_json(HERE / "artifacts" / "snapshots.json", snapshots[best["name"]])
    save_json(HERE / "report" / "results.json", {"best": best["name"], "games": args.games, "alpha": ALPHA,
                                                 "gamma": GAMMA, "experiments": results})
    print(f"\n{'Eksperiments':<52}{'valid.':>8}{'turnīrs':>9}")
    for r in results:
        val = f"{r['validation_mean']:.2f}" if r["validation_mean"] is not None else "—"
        print(f"{r['title']:<52}{val:>8}{mean(r['tournament_means'].values()):>9.2f}")
    print(f"\nLabākais pēc validācijas: {best['title']} -> q_table.json")


if __name__ == "__main__":
    main()
