"""Pilnais treniņš: visi eksperimenti, labākā Q tabula -> q_table.json, dati atskaitei -> report/results.json.

    python snake/nikita/train.py           # ~10 min (eksperimenti paralēli)
    python snake/nikita/train.py --fast    # ātrā pārbaude (mazāk spēļu)

Treniņa spēlēm sēklas ir 100000+ (sk. nikita_qlearn.train), eksperimentus salīdzina ar izstrādes sēklām 2000–2019,
un turnīra sēklas 42–61 tiek lietotas tikai gala salīdzinājumam. Pēc tam: python snake/nikita/report.py
"""
import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from nikita_qlearn import (DEV_SEEDS, OWN_MAP, TOURNAMENT_MAPS, TOURNAMENT_SEEDS, QTable, evaluate,  # noqa: E402
                           greedy_policy, map_label, mean, random_policy, train)

ALL_MAPS = ["karte_1", "karte_2", "karte_3", "karte_4", "karte_5"]   # mana karte treniņā NAV (pārnese)
EVAL_MAPS = list(TOURNAMENT_MAPS) + [OWN_MAP]
SNAPSHOTS = (10, 100, 1000)

BASE = dict(features="basic", maps=["karte_1"], episodes=3000, alpha=0.1, gamma=0.9, eps_start=0.1, eps_end=0.1,
            seed=42)
EXPERIMENTS = [
    ("E1", "Bāze: basic_features, karte_1, ε=0,1", BASE),
    ("E2", "+ ε samazināšana 1 → 0,01", dict(BASE, eps_start=1.0, eps_end=0.01, eps_decay_frac=0.6)),
    ("E3", "+ treniņš 5 kartēs", dict(BASE, maps=ALL_MAPS, episodes=6000, eps_start=1.0, eps_end=0.01,
                                       eps_decay_frac=0.6)),
    ("E4", "+ savas pazīmes: drošība/strupceļš, relatīvs ābols",
     dict(BASE, features="safe", maps=ALL_MAPS, episodes=15000, eps_start=1.0, eps_end=0.01, eps_decay_frac=0.6,
          gamma=0.95, alpha_end=0.01)),
    ("E5", "+ izsalkuma pazīme, ilgāks treniņš",
     dict(BASE, features="hungry", maps=ALL_MAPS, episodes=25000, eps_start=1.0, eps_end=0.01, eps_decay_frac=0.6,
          gamma=0.95, alpha_end=0.01, seed=3)),
]


def run_experiment(args):
    exp_id, name, cfg = args
    started = time.time()
    table, history, snaps = train(cfg, snapshots=SNAPSHOTS)
    dev = evaluate(lambda: greedy_policy(table), EVAL_MAPS, seeds=DEV_SEEDS)
    dev_means = {m: mean(g["apples"] for g in games) for m, games in dev.items()}
    return {"id": exp_id, "name": name, "cfg": {k: v for k, v in cfg.items() if k != "maps"},
            "maps": [map_label(m) for m in cfg["maps"]], "history": history, "states": len(table.q),
            "dev": dev_means, "dev_mean3": mean(dev_means[m] for m in TOURNAMENT_MAPS),
            "minutes": (time.time() - started) / 60, "table": table.to_json(),
            "snapshots": {str(k): v.to_json() for k, v in snaps.items()}}


def summarize(games):
    """Spēļu saraksts -> vidējie āboli, nāves iemesli, nāves šūnas."""
    reasons = {}
    for g in games:
        reasons[g["reason"]] = reasons.get(g["reason"], 0) + 1
    return {"mean": mean(g["apples"] for g in games), "apples": [g["apples"] for g in games],
            "reasons": reasons, "cells": [g["cell"] for g in games if g["cell"]]}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", action="store_true", help="10× mazāk spēļu (pārbaudei)")
    args = parser.parse_args(argv)
    exps = [(i, n, dict(c, episodes=max(200, c["episodes"] // 10)) if args.fast else c) for i, n, c in EXPERIMENTS]

    print(f"{len(exps)} eksperimenti paralēli ...")
    with Pool(min(len(exps), 5)) as pool:
        results = {}
        for r in pool.imap_unordered(run_experiment, exps):
            results[r["id"]] = r
            print(f"  {r['id']} {r['name']:<52} dev vidēji {r['dev_mean3']:5.1f}  "
                  f"stāvokļi {r['states']:>4}  {r['minutes']:.1f} min", flush=True)
    results = dict(sorted(results.items()))
    best_id = max(results, key=lambda k: results[k]["dev_mean3"])
    best = QTable.from_json(results[best_id]["table"])
    base = QTable.from_json(results["E1"]["table"])
    (HERE / "q_table.json").write_text(json.dumps(results[best_id]["table"], separators=(",", ":")),
                                       encoding="utf-8")
    print(f"Labākais pēc izstrādes sēklām: {best_id}. Saglabāts q_table.json")

    # Gala salīdzinājums ar turnīra sēklām (bez treniņa)
    maps = EVAL_MAPS + ["karte_4", "karte_5"]
    final = {}
    for label, factory in (("Nejaušais", lambda: random_policy(42)), ("Bāze E1", lambda: greedy_policy(base)),
                           (f"Labākais {best_id}", lambda: greedy_policy(best))):
        final[label] = {m: summarize(g) for m, g in evaluate(factory, maps, seeds=TOURNAMENT_SEEDS).items()}
        print(f"  {label:<14}" + "".join(f"{m}: {final[label][m]['mean']:5.1f}  " for m in final[label]))

    out = HERE / "report"
    out.mkdir(exist_ok=True)
    for r in results.values():
        if r["id"] != best_id:
            r.pop("snapshots")
        r.pop("table")
    data = {"best": best_id, "experiments": results, "final": final, "fast": args.fast}
    (out / "results.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print("Tālāk: python snake/nikita/report.py")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    main()
