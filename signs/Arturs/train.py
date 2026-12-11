"""Pilnais treniņš: visi eksperimenti ar visiem treniņa datiem.

    python train.py              # visi eksperimenti (E1-E5), ~30 min uz CPU
    python train.py E4 E5        # tikai norādītie

Katram eksperimentam saglabā svarus models/<E>.pt (nav repozitorijā) un vēsturi
report/experiments.json. Treniņa līknes (report/training_curves.png) tiek pārzīmētas katras
epohas beigās. Labāko modeli izvēlas pēc validācijas precizitātes (testa kopu te nelieto)
un nokopē uz models/best.pt.
"""
import json
import shutil
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402

from common import (MODELS, MODELS_DIR, REPORT_DIR, Normalizer, class_weights_for, fit,  # noqa: E402
                    get_splits, load_images, set_seed)

EXPERIMENTS = [
    {"name": "E1", "title": "Bāze: 2 Conv2D, 32×32, viss attēls", "model": "base", "roi": False},
    {"name": "E2", "title": "+ zīmes izgriešana pēc Roi", "model": "base", "roi": True},
    {"name": "E3", "title": "+ 5 Conv2D ar BatchNorm un Dropout", "model": "better", "roi": True},
    {"name": "E4", "title": "+ augmentācija (pagrieziens, mērogs, nobīde, spilgtums)", "model": "better",
     "roi": True, "aug": True},
    {"name": "E5", "title": "+ klašu svari", "model": "better", "roi": True, "aug": True, "weights": True},
]
EPOCHS = 15
SIZE = 32
RESULTS = REPORT_DIR / "experiments.json"


def overfit_epoch(hist):
    """Epoha, pēc kuras sākas pārmācīšanās: validācijas loss ir mazākais pirmajos 70 % epohu
    un līdz beigām pieaug vismaz par 5 %, kamēr treniņa loss turpina kristies. Citādi None."""
    losses = [h["val_loss"] for h in hist]
    k = int(np.argmin(losses))
    if k < 0.7 * len(losses) and losses[-1] > 1.05 * losses[k] and hist[-1]["train_loss"] < hist[k]["train_loss"]:
        return hist[k]["epoch"]
    return None


def plot_curves(results, path, current=None):
    """Treniņa un validācijas loss un accuracy visiem eksperimentiem; atzīmē pārmācīšanās sākumu."""
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 4.8))
    cmap = plt.get_cmap("tab10")
    for k, (name, r) in enumerate(results.items()):
        hist, c = r["history"], cmap(k)
        ep = [h["epoch"] for h in hist]
        label = f"{name}" + (" (trenējas…)" if name == current else "")
        a1.plot(ep, [h["train_loss"] for h in hist], "--", color=c, lw=1)
        a1.plot(ep, [h["val_loss"] for h in hist], "-", color=c, lw=1.8, label=label)
        a2.plot(ep, [h["train_acc"] * 100 for h in hist], "--", color=c, lw=1)
        a2.plot(ep, [h["val_acc"] * 100 for h in hist], "-", color=c, lw=1.8, label=label)
        oe = overfit_epoch(hist) if name != current else None
        if oe is not None:
            v = hist[oe - 1]["val_loss"]
            a1.plot([oe], [v], "o", ms=9, mfc="none", mec=c, mew=2)
            a1.annotate(f"{name}: pārmācīšanās\nno {oe}. epohas", (oe, v), xytext=(6, 14),
                        textcoords="offset points", fontsize=8, color=c)
    a1.set(title="Loss (raustīta līnija — treniņš, pilna — validācija)", xlabel="epoha", ylabel="loss",
           yscale="log")
    a2.set(title="Precizitāte (raustīta — treniņš, pilna — validācija)", xlabel="epoha", ylabel="%",
           ylim=(80, 100.5))
    for a in (a1, a2):
        a.grid(alpha=0.3)
        a.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def load_results():
    if RESULTS.exists():
        return json.loads(RESULTS.read_text(encoding="utf-8"))
    return {"experiments": {}}


def save_results(data):
    RESULTS.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def prepare(train_df, val_df, roi):
    x_tr = load_images(train_df, SIZE, roi, "train")
    x_va = load_images(val_df, SIZE, roi, "val")
    norm = Normalizer(x_tr)
    y_tr = torch.tensor(train_df["ClassId"].values)
    y_va = torch.tensor(val_df["ClassId"].values)
    return norm(x_tr), y_tr, norm(x_va), y_va, norm


def run(cfg, data, results):
    name = cfg["name"]
    x_tr, y_tr, x_va, y_va, norm = data
    set_seed()
    model = MODELS[cfg["model"]](SIZE)
    weights = class_weights_for(y_tr.numpy()) if cfg.get("weights") else None
    print(f"{name}: {cfg['title']}  ({sum(p.numel() for p in model.parameters()):,} parametri)")

    def on_epoch(hist):
        h = hist[-1]
        print(f"  {name} epoha {h['epoch']:2d}/{EPOCHS}: train loss {h['train_loss']:.3f} acc {h['train_acc']:.2%}"
              f" | val loss {h['val_loss']:.3f} acc {h['val_acc']:.2%} | {h['seconds']:.0f} s", flush=True)
        shown = {**{k: v for k, v in results["experiments"].items() if k != name}, name: {"history": hist}}
        plot_curves(dict(sorted(shown.items())), REPORT_DIR / "training_curves.png", current=name)

    t0 = time.perf_counter()
    hist = fit(model, x_tr, y_tr, x_va, y_va, epochs=EPOCHS, aug=cfg.get("aug", False),
               class_weights=weights, on_epoch=on_epoch)
    best = max(hist, key=lambda h: h["val_acc"])
    torch.save({"config": cfg, "size": SIZE, "state": model.state_dict(), "norm": norm.state()},
               MODELS_DIR / f"{name}.pt")
    results["experiments"][name] = {"config": cfg, "history": hist, "best_epoch": best["epoch"],
                                    "val_acc": best["val_acc"], "val_loss": best["val_loss"],
                                    "overfit_epoch": overfit_epoch(hist),
                                    "minutes": (time.perf_counter() - t0) / 60}
    print(f"  {name}: labākā epoha {best['epoch']}, validācijas precizitāte {best['val_acc']:.2%}")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")   # vecāka konsole var nemācēt ā, ē, ķ
    wanted = [a.upper() for a in sys.argv[1:]] or [c["name"] for c in EXPERIMENTS]
    MODELS_DIR.mkdir(exist_ok=True)
    REPORT_DIR.mkdir(exist_ok=True)
    train_df, val_df, _ = get_splits()
    print(f"Treniņam {len(train_df)}, validācijai {len(val_df)} attēli (dalīts pa sērijām, seed 42)")
    results = load_results()
    data = {}
    for cfg in EXPERIMENTS:
        if cfg["name"] not in wanted:
            continue
        if cfg["roi"] not in data:
            data[cfg["roi"]] = prepare(train_df, val_df, cfg["roi"])
        run(cfg, data[cfg["roi"]], results)
        save_results(results)

    exps = results["experiments"]
    best = max(exps, key=lambda k: exps[k]["val_acc"])
    results["best"] = best
    save_results(results)
    shutil.copy(MODELS_DIR / f"{best}.pt", MODELS_DIR / "best.pt")
    plot_curves(dict(sorted((k, v) for k, v in exps.items())), REPORT_DIR / "training_curves.png")
    print("\n| Eksperiments | Labākā epoha | Validācijas precizitāte |")
    for k in sorted(exps):
        print(f"| {k} {exps[k]['config']['title']} | {exps[k]['best_epoch']} | {exps[k]['val_acc']:.2%} |")
    print(f"\nLabākais pēc validācijas: {best} -> models/best.pt")


if __name__ == "__main__":
    main()
