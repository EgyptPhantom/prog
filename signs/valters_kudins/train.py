"""Pilnais treniņš: datu izpēte, bāzes modelis un eksperimenti.

    python train.py              # visi eksperimenti (~15 min ar GPU)
    python train.py --epochs 3   # ātra pārbaude, vai viss strādā

Saglabā:
    models/<eksperiments>.pt, models/best.pt   svari (Git tos ignorē)
    report/class_counts.png, report/class_examples.png   datu izpēte
    report/training_curves.png        treniņa līknes; atjaunojas katras epohas beigās
    report/training_curves_baseline.png
    report/experiments.png, report/experiments.json
Modeli izvēlas TIKAI pēc validācijas kopas. Testa kopu lieto evaluate.py.
"""
import argparse
import copy
import json
import shutil
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402

from common import (AXIS, BLUE, CLASS_NAMES, DATA_DIR, DEVICE, GREEN, INK_2,  # noqa: E402
                    MODEL_DIR, NUM_CLASSES, ORANGE, REPORT_DIR, SEED, augment,
                    build_model, channel_stats, get_gtsrb_data, load_images, normalize,
                    seed_everything, setup_style, split_train_val, to_tensor)

BASE = dict(size=32, roi=False, channels=[32, 64, 128], batchnorm=False, dropout=0.0,
            augment=False, class_weights=False, epochs=25, lr=1e-3, batch=128)

# Katrs eksperiments pieliek vienu izmaiņu iepriekšējam (kumulatīvi), izņemot pēdējos divus,
# kas pārbauda vēl divas idejas uz labākā līdz tam modeļa.
EXPERIMENTS = [
    ("1. Bāze: 3x Conv2D, 32x32", {}),
    ("2. + Roi izgriešana", dict(roi=True)),
    ("3. + BatchNorm", dict(roi=True, batchnorm=True)),
    ("4. + Dropout 0.4", dict(roi=True, batchnorm=True, dropout=0.4)),
    ("5. + augmentācija", dict(roi=True, batchnorm=True, dropout=0.4, augment=True)),
    ("6. + klašu svari", dict(roi=True, batchnorm=True, dropout=0.4, augment=True,
                              class_weights=True)),
    ("7. 48x48 attēli", dict(size=48, roi=True, batchnorm=True, dropout=0.4, augment=True)),
]


# ---------------------------------------------------------------------------
# 1. Datu izpēte
# ---------------------------------------------------------------------------
def plot_class_counts(train_df):
    counts = train_df["ClassId"].value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(9, 10))
    y = np.arange(NUM_CLASSES)
    ax.barh(y, counts.values, color=BLUE, height=0.7)
    ax.set_yticks(y, [f"{i}: {n}" for i, n in enumerate(CLASS_NAMES)], fontsize=8)
    ax.invert_yaxis()
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    for yi, v in zip(y, counts.values):
        ax.text(v + 15, yi, str(v), va="center", fontsize=7, color=INK_2)
    ax.set_xlabel("Attēlu skaits treniņa datos")
    ax.set_title(f"Klašu lielums: no {counts.min()} līdz {counts.max()} attēliem "
                 f"({counts.max() / counts.min():.0f}x atšķirība)")
    fig.savefig(REPORT_DIR / "class_counts.png")
    plt.close(fig)


def plot_class_examples(train_df, per_class=5):
    from PIL import Image
    rng = np.random.default_rng(SEED)
    cols = 4
    rows = int(np.ceil(NUM_CLASSES / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(13, rows * 1.05))
    for ax in axes.flat:
        ax.axis("off")
    for c, ax in zip(range(NUM_CLASSES), axes.flat):
        paths = train_df.loc[train_df.ClassId == c, "Path"].to_numpy()
        pick = rng.choice(paths, per_class, replace=False)
        tiles = []
        for p in pick:
            with Image.open(DATA_DIR / p) as im:
                tiles.append(np.asarray(im.convert("RGB").resize((48, 48))))
                tiles.append(np.full((48, 3, 3), 255, np.uint8))
        ax.imshow(np.hstack(tiles[:-1]))
        ax.set_title(f"{c}: {CLASS_NAMES[c]}", fontsize=8, fontweight="normal", pad=2)
    fig.suptitle("5 nejauši treniņa attēli no katras klases", x=0.01, ha="left",
                 fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "class_examples.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Treniņa līknes
# ---------------------------------------------------------------------------
def overfit_epoch(h):
    """Epoha ar mazāko validācijas loss. Ja pēc tās val loss aug, tur sākas pārmācīšanās."""
    i = int(np.argmin(h["val_loss"]))
    rising = h["val_loss"][-1] > h["val_loss"][i] * 1.10 and i < len(h["val_loss"]) - 1
    return i + 1, rising


def plot_curves(h, title, path, total_epochs=None):
    ep = np.arange(1, len(h["train_loss"]) + 1)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.3))
    a1.plot(ep, h["train_loss"], color=BLUE, lw=2, label="treniņš")
    a1.plot(ep, h["val_loss"], color=ORANGE, lw=2, label="validācija")
    a2.plot(ep, h["train_acc"], color=BLUE, lw=2, label="treniņš")
    a2.plot(ep, h["val_acc"], color=ORANGE, lw=2, label="validācija")
    a1.set_title("Loss")
    a2.set_title("Accuracy")
    a1.set_yscale("log")
    lo = min(min(h["val_acc"]), min(h["train_acc"]))
    a2.set_ylim(max(0.0, lo - 0.02) if len(ep) > 1 else 0, 1.005)
    best = int(np.argmax(h["val_acc"]))
    a2.plot(best + 1, h["val_acc"][best], "o", color=ORANGE, ms=8, mec="white", mew=2)
    a2.annotate(f"labākā val: {h['val_acc'][best]:.2%}\n(epoha {best + 1})",
                (best + 1, h["val_acc"][best]), textcoords="offset points", xytext=(0, -38),
                ha="center", fontsize=9, color=INK_2)
    if len(ep) > 2:
        oe, rising = overfit_epoch(h)
        if rising:
            for a in (a1, a2):
                a.axvline(oe, color=INK_2, lw=1, ls="--")
            a1.annotate(f"pārmācīšanās sākas\n(val loss min., epoha {oe})", (oe, h["val_loss"][oe - 1]),
                        textcoords="offset points", xytext=(8, 30), fontsize=9, color=INK_2)
    for a in (a1, a2):
        a.set_xlabel("Epoha")
        a.set_xlim(0.5, (total_epochs or len(ep)) + 0.5)
        a.legend(loc="center right")
    fig.suptitle(title, x=0.01, ha="left", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Treniņš
# ---------------------------------------------------------------------------
def evaluate_split(model, x, y, mean, std, batch=1024):
    model.eval()
    loss, correct = 0.0, 0
    with torch.no_grad():
        for i in range(0, len(x), batch):
            out = model(normalize(x[i:i + batch], mean, std))
            loss += F.cross_entropy(out, y[i:i + batch], reduction="sum").item()
            correct += (out.argmax(1) == y[i:i + batch]).sum().item()
    return loss / len(x), correct / len(x)


def train_one(name, cfg, data, curve_path):
    seed_everything(SEED)
    x_tr, y_tr, x_va, y_va, mean, std = data
    model = build_model(cfg)
    opt = torch.optim.Adam(model.parameters(), lr=cfg["lr"])
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=cfg["epochs"])
    gen = torch.Generator(device=DEVICE).manual_seed(SEED)
    weight = None
    if cfg["class_weights"]:
        counts = torch.bincount(y_tr, minlength=NUM_CLASSES).float()
        weight = counts.sum() / (NUM_CLASSES * counts)  # retām klasēm lielāks svars

    h = dict(train_loss=[], train_acc=[], val_loss=[], val_acc=[])
    best_acc, best_state, best_epoch = -1, None, 0
    n, bs = len(x_tr), cfg["batch"]
    t0 = time.time()
    for epoch in range(1, cfg["epochs"] + 1):
        model.train()
        perm = torch.randperm(n, device=DEVICE, generator=gen)
        tot_loss, tot_ok = 0.0, 0
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            x = normalize(x_tr[idx], mean, std)
            if cfg["augment"]:
                x = augment(x, gen)
            y = y_tr[idx]
            out = model(x)
            loss = F.cross_entropy(out, y, weight=weight)
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot_loss += loss.item() * len(idx)
            tot_ok += (out.argmax(1) == y).sum().item()
        sched.step()
        vl, va = evaluate_split(model, x_va, y_va, mean, std)
        h["train_loss"].append(tot_loss / n)
        h["train_acc"].append(tot_ok / n)
        h["val_loss"].append(vl)
        h["val_acc"].append(va)
        if va > best_acc:
            best_acc, best_epoch = va, epoch
            best_state = copy.deepcopy(model.state_dict())
        print(f"  epoha {epoch:2d}/{cfg['epochs']}: train loss {h['train_loss'][-1]:.4f} "
              f"acc {h['train_acc'][-1]:.4f} | val loss {vl:.4f} acc {va:.4f}")
        plot_curves(h, f"Treniņa līknes: {name} (epoha {epoch}/{cfg['epochs']})", curve_path,
                    cfg["epochs"])

    params = sum(p.numel() for p in model.parameters())
    return dict(name=name, cfg=cfg, history=h, best_val_acc=best_acc, best_epoch=best_epoch,
                overfit_epoch=overfit_epoch(h)[0], overfit_rising=overfit_epoch(h)[1],
                params=params, seconds=round(time.time() - t0, 1),
                mean=mean, std=std), best_state


def plot_experiments(results):
    names = [r["name"] for r in results]
    acc = np.array([r["best_val_acc"] for r in results])
    best = int(np.argmax(acc))
    fig, ax = plt.subplots(figsize=(9, 0.55 * len(names) + 1.4))
    y = np.arange(len(names))
    lo = max(0.0, np.floor((acc.min() - 0.01) * 100) / 100)
    ax.barh(y, acc - lo, left=lo, height=0.6,
            color=[GREEN if i == best else BLUE for i in range(len(names))])
    for yi, v in zip(y, acc):
        ax.text(v + 0.0005, yi, f"{v:.2%}", va="center", fontsize=9)
    ax.set_yticks(y, names)
    ax.invert_yaxis()
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(lo, 1.0)
    ax.axvline(0.95, color=INK_2, lw=1, ls="--")
    ax.text(0.9505, -0.75, "mērķis 95%", fontsize=8, color=INK_2)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_xlabel(f"Labākā validācijas precizitāte (x ass sākas pie {lo:.0%}); zaļš = izvēlētais modelis")
    ax.set_title("Eksperimentu salīdzinājums (validācijas kopa)")
    fig.savefig(REPORT_DIR / "experiments.png")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, help="epohu skaits visiem eksperimentiem (pārbaudei)")
    args = ap.parse_args()

    seed_everything(SEED)
    setup_style()
    REPORT_DIR.mkdir(exist_ok=True)
    MODEL_DIR.mkdir(exist_ok=True)
    print("Ierīce:", DEVICE, torch.cuda.get_device_name(0) if DEVICE.type == "cuda" else "")

    train_df, _ = get_gtsrb_data()
    tr_df, va_df = split_train_val(train_df)  # pa sērijām, seed=42
    print(f"Treniņam {len(tr_df)}, validācijai {len(va_df)} attēli")

    print("\n=== 1. Datu izpēte ===")
    plot_class_counts(train_df)
    plot_class_examples(train_df)
    print("  saglabāts: report/class_counts.png, report/class_examples.png")

    y_tr = torch.tensor(tr_df.ClassId.to_numpy(), device=DEVICE)
    y_va = torch.tensor(va_df.ClassId.to_numpy(), device=DEVICE)
    data_cache = {}

    results = []
    for name, change in EXPERIMENTS:
        cfg = dict(BASE, **change)
        if args.epochs:
            cfg["epochs"] = args.epochs
        print(f"\n=== {name} ===  {change or 'bāzes iestatījumi'}")
        key = (cfg["size"], cfg["roi"])
        if key not in data_cache:
            a_tr = load_images(tr_df, cfg["size"], cfg["roi"], "train")
            a_va = load_images(va_df, cfg["size"], cfg["roi"], "val")
            mean, std = channel_stats(a_tr)  # tikai no treniņa datiem
            data_cache[key] = (to_tensor(a_tr), y_tr, to_tensor(a_va), y_va, mean, std)
        res, state = train_one(name, cfg, data_cache[key], REPORT_DIR / "training_curves.png")
        slug = name.split(".")[0]
        torch.save(dict(cfg=cfg, state=state, mean=res["mean"], std=res["std"], name=name),
                   MODEL_DIR / f"exp{slug}.pt")
        res["file"] = f"exp{slug}.pt"
        results.append(res)
        print(f"  -> labākā val acc {res['best_val_acc']:.4f} (epoha {res['best_epoch']}), "
              f"{res['params']:,} parametri, {res['seconds']:.0f}s")
        if len(results) == 1:
            shutil.copy(REPORT_DIR / "training_curves.png",
                        REPORT_DIR / "training_curves_baseline.png")

    best = max(results, key=lambda r: r["best_val_acc"])
    shutil.copy(MODEL_DIR / best["file"], MODEL_DIR / "best.pt")
    plot_curves(best["history"], f"Treniņa līknes: izvēlētais modelis ({best['name']})",
                REPORT_DIR / "training_curves.png")
    plot_curves(results[0]["history"], f"Treniņa līknes: {results[0]['name']}",
                REPORT_DIR / "training_curves_baseline.png")
    plot_experiments(results)
    with open(REPORT_DIR / "experiments.json", "w", encoding="utf-8") as f:
        json.dump(dict(best=best["name"], results=results), f, ensure_ascii=False, indent=1)

    print("\n=== Eksperimentu tabula (validācija) ===")
    for r in results:
        mark = "  <- izvēlēts" if r is best else ""
        print(f"  {r['name']:<30} {r['best_val_acc']:.2%}  (epoha {r['best_epoch']}){mark}")
    print("\nSaglabāts: models/best.pt, report/experiments.png, report/experiments.json")
    print("Tālāk: python evaluate.py")


if __name__ == "__main__":
    main()
