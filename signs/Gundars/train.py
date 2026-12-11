"""Pilnais treniņš: bāzes modelis un 4 uzlabojumi, katrs pievienots iepriekšējam.

    python signs/Gundars/train.py              # visi eksperimenti
    python signs/Gundars/train.py --epochs 3   # ātra pārbaude

Labāko eksperimentu un epohu izvēlas pēc VALIDĀCIJAS precizitātes. Testa kopu šis skripts
neielādē. Rezultāti:
    artifacts/<eksperiments>.pt   labākās epohas svari (nav repozitorijā)
    artifacts/best.pt             labākais eksperiments
    report/experiments.json       visu eksperimentu līknes un rezultāti
    report/training_curves.png    līknes, atjaunojas katras epohas beigās
"""
import argparse
import shutil
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402

from common import (ARTIFACTS, REPORT, SEED, SignNet, channel_stats, evaluate_loss_acc,  # noqa: E402
                    load_splits, save_json, seed_everything, to_tensor, train_epoch)

# Katrs nākamais eksperiments = iepriekšējais + viens uzlabojums
EXPERIMENTS = [
    {"name": "baseline", "title": "Bāzes CNN (2 Conv2D, viss attēls)",
     "roi": False, "small": True, "batch_norm": False, "dropout": 0.0, "augment": False, "class_weights": False},
    {"name": "roi", "title": "+ zīmes izgriešana pēc Roi",
     "roi": True, "small": True, "batch_norm": False, "dropout": 0.0, "augment": False, "class_weights": False},
    {"name": "deep_bn_dropout", "title": "+ 6 Conv2D, BatchNorm, Dropout",
     "roi": True, "small": False, "batch_norm": True, "dropout": 0.3, "augment": False, "class_weights": False},
    {"name": "augment", "title": "+ augmentācija (pagrieziens, mērogs, nobīde, spilgtums)",
     "roi": True, "small": False, "batch_norm": True, "dropout": 0.3, "augment": True, "class_weights": False},
    {"name": "class_weights", "title": "+ klašu svari zaudējumu funkcijā",
     "roi": True, "small": False, "batch_norm": True, "dropout": 0.3, "augment": True, "class_weights": True},
]


def overfit_epoch(history):
    """Epoha, kurā validācijas loss ir mazākais. Pēc tās tas vairs nekrītas: sākas pārmācīšanās."""
    val_loss = history["val_loss"]
    best = int(np.argmin(val_loss))
    return best + 1 if best < len(val_loss) - 1 else None


def plot_curves(results, path):
    """Treniņa un validācijas loss un accuracy visiem eksperimentiem."""
    fig, axes = plt.subplots(2, 2, figsize=(13, 8.5))
    colors = plt.cm.tab10.colors
    for i, result in enumerate(results):
        h, color = result["history"], colors[i % 10]
        epochs = range(1, len(h["train_loss"]) + 1)
        label = result["title"]
        axes[0, 0].plot(epochs, h["train_loss"], "--", color=color, alpha=0.7)
        axes[0, 0].plot(epochs, h["val_loss"], "-", color=color, label=label)
        axes[0, 1].plot(epochs, np.array(h["train_acc"]) * 100, "--", color=color, alpha=0.7)
        axes[0, 1].plot(epochs, np.array(h["val_acc"]) * 100, "-", color=color, label=label)
        over = overfit_epoch(h)
        if over:
            axes[0, 0].plot(over, h["val_loss"][over - 1], "o", color=color, markersize=9,
                            markerfacecolor="none", markeredgewidth=2)

    axes[0, 0].set(title="Loss (pārtraukta — treniņš, pilna — validācija)", xlabel="Epoha", ylabel="Cross-entropy")
    axes[0, 0].set_yscale("log")
    axes[0, 1].set(title="Accuracy (pārtraukta — treniņš, pilna — validācija)", xlabel="Epoha", ylabel="%",
                   ylim=(60, 100.5))
    axes[0, 1].legend(fontsize=8, loc="lower right")
    for ax in axes[0]:
        ax.grid(alpha=0.3)

    # Apakšā — labākā eksperimenta līknes atsevišķi ar pārmācīšanās atzīmi
    best = max(results, key=lambda r: r["best_val_acc"])
    h = best["history"]
    epochs = np.arange(1, len(h["train_loss"]) + 1)
    over = overfit_epoch(h)
    for ax, key, ylabel in ((axes[1, 0], "loss", "Cross-entropy"), (axes[1, 1], "acc", "Accuracy, %")):
        scale = 100 if key == "acc" else 1
        ax.plot(epochs, np.array(h[f"train_{key}"]) * scale, "o-", label="Treniņš")
        ax.plot(epochs, np.array(h[f"val_{key}"]) * scale, "s-", label="Validācija")
        if over:
            ax.axvline(over, color="red", linestyle=":", linewidth=2)
            ax.axvspan(over, epochs[-1], color="red", alpha=0.07, label=f"Pārmācīšanās no {over}. epohas")
        ax.set(title=f"{key.capitalize()}: {best['title']}", xlabel="Epoha", ylabel=ylabel)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def run_experiment(exp, epochs, results):
    seed_everything(SEED)
    data, _ = load_splits(exp["roi"])
    (x_tr, y_tr), (x_va, y_va) = data["train"], data["val"]
    mean, std = channel_stats(x_tr)
    x_tr, x_va = to_tensor(x_tr, mean, std), to_tensor(x_va, mean, std)
    y_tr, y_va = torch.from_numpy(y_tr), torch.from_numpy(y_va)

    model = SignNet(small=exp["small"], batch_norm=exp["batch_norm"], dropout=exp["dropout"])
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)
    generator = torch.Generator().manual_seed(SEED)
    weights = None
    if exp["class_weights"]:
        counts = torch.bincount(y_tr, minlength=43).float()
        weights = (counts.mean() / counts).sqrt()  # retām klasēm lielāks svars (mīkstināts ar sqrt)

    history = {k: [] for k in ("train_loss", "train_acc", "val_loss", "val_acc", "seconds")}
    result = {**exp, "history": history, "best_val_acc": 0.0, "best_epoch": 0,
              "parameters": sum(p.numel() for p in model.parameters()), "mean": mean, "std": std}
    results.append(result)
    print(f"\n=== {exp['title']}  ({result['parameters']:,} parametri)", flush=True)

    for epoch in range(1, epochs + 1):
        start = time.time()
        tr_loss, tr_acc = train_epoch(model, optimizer, x_tr, y_tr, generator, exp["augment"], weights)
        va_loss, va_acc = evaluate_loss_acc(model, x_va, y_va)
        scheduler.step()
        for key, value in zip(history, (tr_loss, tr_acc, va_loss, va_acc, time.time() - start)):
            history[key].append(value)
        mark = ""
        if va_acc > result["best_val_acc"]:
            result["best_val_acc"], result["best_epoch"], mark = va_acc, epoch, "  *"
            torch.save({"state_dict": model.state_dict(), "config": model.config, "roi": exp["roi"],
                        "mean": mean, "std": std, "experiment": exp["name"], "epoch": epoch},
                       ARTIFACTS / f"{exp['name']}.pt")
        print(f"{epoch:2d}/{epochs}  loss {tr_loss:.4f}/{va_loss:.4f}  "
              f"acc {tr_acc * 100:.2f}%/{va_acc * 100:.2f}%  {history['seconds'][-1]:.0f}s{mark}", flush=True)
        # Līknes un rezultāti atjaunojas katras epohas beigās
        plot_curves(results, REPORT / "training_curves.png")
        save_json(REPORT / "experiments.json", results)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--only", nargs="*", help="eksperimentu nosaukumi")
    args = parser.parse_args()
    ARTIFACTS.mkdir(exist_ok=True)
    REPORT.mkdir(exist_ok=True)
    # Vispirms nolasa visus attēlus kešā (pirms PyTorch sāk trenēt)
    for use_roi in (False, True):
        load_splits(use_roi)

    results = []
    for exp in EXPERIMENTS:
        if not args.only or exp["name"] in args.only:
            run_experiment(exp, args.epochs, results)

    best = max(results, key=lambda r: r["best_val_acc"])
    shutil.copy(ARTIFACTS / f"{best['name']}.pt", ARTIFACTS / "best.pt")
    print("\nEksperiments                                             val acc   epoha")
    for r in results:
        print(f"{r['title']:<56} {r['best_val_acc'] * 100:6.2f}%  {r['best_epoch']:>4}")
    print(f"\nLabākais pēc validācijas: {best['title']} -> artifacts/best.pt")


if __name__ == "__main__":
    main()
