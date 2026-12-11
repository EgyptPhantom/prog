"""Pilnais treniņš: visi eksperimenti ar visiem treniņa datiem, labākā modeļa izvēle pēc VALIDĀCIJAS kopas.

    python signs/nikita/train.py              # visi eksperimenti (~10–15 min ar Apple GPU)
    python signs/nikita/train.py --only E5    # tikai viens eksperiments
    python signs/nikita/train.py --epochs 2   # ātrā pārbaude

Saglabā:
  weights/<ID>.pt               modeļa svari (Git tos neliek)
  report/experiments.json       eksperimentu tabula un treniņa vēsture
  report/training_curves.png    līknes, atjaunojas katras epohas beigās
Testa kopu šeit NELIETO — tā ir tikai evaluate.py.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import torch  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (REPORT_DIR, SEED, WEIGHTS_DIR, channel_stats, device, get_splits, images_array,  # noqa: E402
                    to_tensor, train_model)

BASE = dict(model="baseline", size=32, roi=False, batch=128, lr=1e-3, epochs=15, seed=SEED)
EXPERIMENTS = [
    ("E0", "Bāze: 2×Conv2D, 32×32", dict(BASE)),
    ("E1", "+ BatchNorm, Dropout, 3 bloki", dict(BASE, model="improved")),
    ("E2", "+ Roi izgriešana", dict(BASE, model="improved", roi=True)),
    ("E3", "+ augmentācija (rotācija, nobīde, gaišums)", dict(BASE, model="improved", roi=True, augment=True)),
    ("E4", "+ klašu svari", dict(BASE, model="improved", roi=True, augment=True, class_weights=True)),
    ("E5", "+ OneCycle LR, label smoothing, 25 epohas",
     dict(BASE, model="improved", roi=True, augment=True, onecycle=True, smoothing=0.1, epochs=25, wd=1e-4)),
]


def plot_curves(all_hist, path):
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 4.5))
    for i, (exp_id, hist) in enumerate(all_hist.items()):
        color = f"C{i}"
        ep = range(1, len(hist["val_acc"]) + 1)
        a.plot(ep, hist["train_loss"], color=color, ls="--", lw=1)
        a.plot(ep, hist["val_loss"], color=color, lw=1.8, label=exp_id)
        b.plot(ep, hist["train_acc"], color=color, ls="--", lw=1)
        b.plot(ep, hist["val_acc"], color=color, lw=1.8, label=exp_id)
    a.set_title("Loss (raustīts — treniņš, nepārtraukts — validācija)")
    b.set_title("Accuracy (raustīts — treniņš, nepārtraukts — validācija)")
    for ax in (a, b):
        ax.set_xlabel("epoha")
        ax.legend(fontsize=8)
        ax.grid(alpha=0.3)
    a.set_yscale("log")
    b.set_ylim(0.8, 1.001)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def load_split(cfg, train_df, val_df, cache):
    key = (cfg["size"], cfg["roi"])
    if key not in cache:
        tr = images_array(train_df, *key)
        va = images_array(val_df, *key)
        mean, std = channel_stats(tr)
        cache[key] = (to_tensor(tr, mean, std), to_tensor(va, mean, std), mean, std)
    return cache[key]


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", help="tikai šis eksperiments, piem. E5")
    parser.add_argument("--epochs", type=int, help="epohu skaits visiem (ātrai pārbaudei)")
    args = parser.parse_args(argv)

    REPORT_DIR.mkdir(exist_ok=True)
    WEIGHTS_DIR.mkdir(exist_ok=True)
    out_json = REPORT_DIR / "experiments.json"
    # ar --only pārējos eksperimentus paņem no iepriekšējās palaišanas, citādi sāk no nulles
    saved = json.loads(out_json.read_text(encoding="utf-8")) if args.only and out_json.exists() else {}
    if args.epochs:
        out_json = REPORT_DIR / "experiments_quick.json"     # ātrā pārbaude nepārraksta īstos rezultātus

    train_df, val_df, _ = get_splits()
    ytr = torch.tensor(train_df["ClassId"].to_numpy())
    yva = torch.tensor(val_df["ClassId"].to_numpy())
    print(f"Treniņš: {len(train_df)}, validācija: {len(val_df)} (dalīts pa sērijām), ierīce: {device()}")

    cache = {}
    for exp_id, name, cfg in EXPERIMENTS:
        if args.only and exp_id != args.only:
            continue
        cfg = dict(cfg, epochs=args.epochs or cfg["epochs"])
        print(f"\n== {exp_id}: {name}")
        xtr, xva, mean, std = load_split(cfg, train_df, val_df, cache)
        started = time.time()
        all_hist = {k: v["history"] for k, v in saved.items()}

        def on_epoch(epoch, model, hist, probs, exp_id=exp_id):
            plot_curves({**all_hist, exp_id: hist}, REPORT_DIR / "training_curves.png")

        state, hist = train_model(cfg, xtr, ytr, xva, yva, on_epoch=on_epoch)
        torch.save({"state": state, "cfg": cfg, "mean": mean, "std": std}, WEIGHTS_DIR / f"{exp_id}.pt")
        saved[exp_id] = {"name": name, "cfg": cfg, "history": hist, "best_val_acc": hist["best_val_acc"],
                         "best_epoch": hist["best_epoch"], "minutes": (time.time() - started) / 60}
        out_json.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  {exp_id}: labākā val acc {hist['best_val_acc']:.4f} ({hist['best_epoch']}. epohā)")

    print("\nEksperiments                                      val acc   epoha")
    for exp_id, r in saved.items():
        print(f"  {exp_id:<4} {r['name']:<44} {r['best_val_acc']:.4f}   {r['best_epoch']}")
    best = max(saved, key=lambda k: saved[k]["best_val_acc"])
    print(f"Labākais pēc validācijas: {best}. Tālāk: python signs/nikita/evaluate.py")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    main()
