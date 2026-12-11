"""B. Pilnais treniņš un eksperimenti (tikai validācija, testa kopu nelieto).

    python signs/peteris/train.py
Saglabā: best.pt (svari, nav Git), results.json (eksperimentu tabula), curves.json (līknes).
"""
import json
import time

import numpy as np
import torch

from common import (DEVICE, HERE, NUM_CLASSES, SEED, evaluate_split, get_gtsrb_data, load_images, make_model,
                    set_seed, split_train_val, train_epoch)

EPOCHS = 15
SIZE = 32

# Katrs eksperiments pievieno vienu uzlabojumu iepriekšējam
EXPERIMENTS = [
    ("0. Bāzes CNN (3 Conv)", dict()),
    ("1. + BatchNorm", dict(batchnorm=True)),
    ("2. + Augmentācija", dict(batchnorm=True, augment=True)),
    ("3. + Dropout 0.3", dict(batchnorm=True, augment=True, dropout=0.3)),
    ("4. + Klašu svari", dict(batchnorm=True, augment=True, dropout=0.3, class_weights=True)),
    ("5. + Roi izgriešana", dict(batchnorm=True, augment=True, dropout=0.3, class_weights=True, roi=True)),
]


def main():
    train_df, _ = get_gtsrb_data()
    train_df, val_df = split_train_val(train_df)
    y_tr, y_va = torch.tensor(train_df["ClassId"].values), torch.tensor(val_df["ClassId"].values)
    counts = np.bincount(y_tr.numpy(), minlength=NUM_CLASSES)
    weights = torch.tensor(counts.sum() / (NUM_CLASSES * counts), dtype=torch.float32)
    cache = {}
    results, curves, best = [], {}, None

    for name, cfg in EXPERIMENTS:
        roi = cfg.get("roi", False)
        if roi not in cache:
            cache[roi] = (load_images(train_df, SIZE, roi), load_images(val_df, SIZE, roi))
        x_tr, x_va = cache[roi]
        model = make_model(dropout=cfg.get("dropout", 0.0), batchnorm=cfg.get("batchnorm", False), size=SIZE)
        opt = torch.optim.Adam(model.parameters(), 1e-3)
        gen = torch.Generator().manual_seed(SEED)
        hist = {"train_loss": [], "val_loss": [], "train_acc": [], "val_acc": []}
        best_acc, best_state, best_epoch = -1, None, 0
        t0 = time.time()
        for epoch in range(1, EPOCHS + 1):
            tl, ta = train_epoch(model, opt, x_tr, y_tr, gen, do_augment=cfg.get("augment", False),
                                 class_weights=weights if cfg.get("class_weights") else None)
            vl, va = evaluate_split(model, x_va, y_va)
            for k, v in zip(hist, (tl, vl, ta, va)):
                hist[k].append(v)
            if va > best_acc:
                best_acc, best_epoch = va, epoch
                best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            print(f"[{name}] epoha {epoch}: loss {tl:.3f}/{vl:.3f} acc {ta:.3f}/{va:.3f}", flush=True)
        curves[name] = hist
        results.append(dict(name=name, val_acc=best_acc, best_epoch=best_epoch, seconds=round(time.time() - t0)))
        print(f"==> {name}: val acc {best_acc:.4f} (epoha {best_epoch})", flush=True)
        if best is None or best_acc > best["val_acc"]:
            best = dict(name=name, cfg=cfg, val_acc=best_acc, best_epoch=best_epoch, size=SIZE)
            torch.save(best_state, HERE / "best.pt")

    (HERE / "results.json").write_text(json.dumps(dict(results=results, best=best), indent=2, ensure_ascii=False),
                                       encoding="utf-8")
    (HERE / "curves.json").write_text(json.dumps(curves), encoding="utf-8")
    print("Labākais:", best["name"], f"{best['val_acc']:.4f}")


if __name__ == "__main__":
    main()
