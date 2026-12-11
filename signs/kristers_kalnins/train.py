"""Pilnais treniņš: eksperimenti, labākā modeļa svari un treniņa līknes.  Palaišana: python train.py

Modeli un epohu izvēlas tikai pēc validācijas kopas. Testa kopu šeit nelieto.
"""
import json
import time

import matplotlib

matplotlib.use("Agg")
import torch

from common import (DEVICE, NUM_CLASSES, REPORT, WEIGHTS, SignNet, get_gtsrb_data, load_images, plot_curves,
                    seed_everything, split_train_val, train_epoch, validate)

EPOCHS = 20
# Katrs eksperiments pieliek vienu uzlabojumu iepriekšējam
EXPERIMENTS = [
    ("1. Bāzes modelis", dict()),
    ("2. + Roi izgriešana", dict(roi=True)),
    ("3. + BatchNorm", dict(roi=True, batchnorm=True)),
    ("4. + Dropout 0.5", dict(roi=True, batchnorm=True, dropout=0.5)),
    ("5. + augmentācija", dict(roi=True, batchnorm=True, dropout=0.5, augment=True)),
    ("6. + klašu svari", dict(roi=True, batchnorm=True, dropout=0.5, augment=True, weights=True)),
]


def main():
    REPORT.mkdir(exist_ok=True)
    train_df, _ = get_gtsrb_data()
    train_df, val_df = split_train_val(train_df)
    data = {}
    for roi in (False, True):
        print(f"Ielādē attēlus (roi={roi})...", flush=True)
        data[roi] = (load_images(train_df, roi, "train"), load_images(val_df, roi, "val"))

    results, best_acc = [], 0
    for name, cfg in EXPERIMENTS:
        seed_everything()
        start = time.time()
        (x, y), (vx, vy) = data[cfg.get("roi", False)]
        model = SignNet(cfg.get("batchnorm", False), cfg.get("dropout", 0.0)).to(DEVICE)
        optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
        # mācīšanās soli pakāpeniski samazina
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, EPOCHS)
        weight = None
        if cfg.get("weights"):  # retām klasēm lielāks svars
            counts = torch.bincount(y, minlength=NUM_CLASSES).float()
            weight = (len(y) / (NUM_CLASSES * counts)).sqrt().to(DEVICE)
        rng = torch.Generator().manual_seed(42)
        history = {k: [] for k in ("train_loss", "train_acc", "val_loss", "val_acc")}
        results.append({"name": name, "config": cfg, "history": history})
        for epoch in range(1, EPOCHS + 1):
            train = train_epoch(model, optimizer, x, y, rng, cfg.get("augment", False), weight)
            val = validate(model, vx, vy)
            scheduler.step()
            for key, value in zip(history, (*train, *val)):
                history[key].append(value)
            if val[1] > best_acc:
                best_acc = val[1]
                torch.save({"state": model.state_dict(), "config": cfg, "name": name, "epoch": epoch}, WEIGHTS)
            results[-1].update(best_val_acc=max(history["val_acc"]),
                               best_epoch=history["val_acc"].index(max(history["val_acc"])) + 1)
            (REPORT / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False), "utf-8")
            plot_curves([(name, history)], REPORT / "training_curves.png")
            print(f"{name} | epoha {epoch:2} | loss {train[0]:.4f}/{val[0]:.4f} | "
                  f"acc {train[1]:.2%}/{val[1]:.2%}", flush=True)
        print(f"== {name}: labākā validācija {results[-1]['best_val_acc']:.2%}, {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
