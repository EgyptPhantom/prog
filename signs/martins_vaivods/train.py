"""Train CNN experiments using training and validation data only.

Run from any directory with:
    python signs/martins_vaivods/train.py
"""
import json
import time

import numpy as np
import torch

from common import (
    DEVICE,
    HERE,
    IMAGE_SIZE,
    NUM_CLASSES,
    SEED,
    evaluate_split,
    get_gtsrb_data,
    load_images,
    make_model,
    set_seed,
    split_train_val,
    train_epoch,
)

EPOCHS = 15
EXPERIMENTS = [
    ("Bāzes CNN", {}),
    ("+ Roi izgriešana", {"roi": True}),
    ("+ BatchNorm", {"roi": True, "batchnorm": True}),
    ("+ Dropout", {"roi": True, "batchnorm": True, "dropout": 0.3}),
    (
        "+ Augmentācija un klašu svari",
        {
            "roi": True,
            "batchnorm": True,
            "dropout": 0.3,
            "augment": True,
            "class_weights": True,
        },
    ),
]


def main():
    set_seed()
    train_df, _ = get_gtsrb_data()
    train_df, val_df = split_train_val(train_df, seed=SEED)
    y_train = torch.tensor(train_df["ClassId"].to_numpy(), dtype=torch.long)
    y_val = torch.tensor(val_df["ClassId"].to_numpy(), dtype=torch.long)

    image_cache = {}
    class_counts = np.bincount(y_train.numpy(), minlength=NUM_CLASSES)
    class_weights = torch.tensor(
        class_counts.sum() / (NUM_CLASSES * class_counts), dtype=torch.float32
    )
    results = []
    histories = {}
    best = None

    for name, config in EXPERIMENTS:
        roi = config.get("roi", False)
        if roi not in image_cache:
            image_cache[roi] = (
                load_images(train_df, IMAGE_SIZE, crop_roi=roi),
                load_images(val_df, IMAGE_SIZE, crop_roi=roi),
            )
        x_train, x_val = image_cache[roi]
        model = make_model(
            batchnorm=config.get("batchnorm", False),
            dropout=config.get("dropout", 0.0),
        )
        optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
        generator = torch.Generator().manual_seed(SEED)
        history = {
            "train_loss": [],
            "val_loss": [],
            "train_acc": [],
            "val_acc": [],
        }
        best_accuracy = -1.0
        best_epoch = 0
        best_state = None
        started = time.time()

        for epoch in range(1, EPOCHS + 1):
            train_loss, train_accuracy = train_epoch(
                model,
                optimizer,
                x_train,
                y_train,
                generator,
                augment_data=config.get("augment", False),
                class_weights=class_weights if config.get("class_weights") else None,
            )
            val_loss, val_accuracy = evaluate_split(model, x_val, y_val)
            for key, value in zip(
                history,
                (train_loss, val_loss, train_accuracy, val_accuracy),
            ):
                history[key].append(value)

            if val_accuracy > best_accuracy:
                best_accuracy = val_accuracy
                best_epoch = epoch
                best_state = {
                    key: value.detach().cpu().clone()
                    for key, value in model.state_dict().items()
                }
            print(
                f"[{name}] epoha {epoch}/{EPOCHS}: "
                f"loss {train_loss:.3f}/{val_loss:.3f}, "
                f"accuracy {train_accuracy:.3f}/{val_accuracy:.3f}",
                flush=True,
            )

        histories[name] = history
        results.append(
            {
                "name": name,
                "config": config,
                "val_acc": best_accuracy,
                "best_epoch": best_epoch,
                "seconds": round(time.time() - started),
            }
        )
        print(f"==> {name}: labākā val accuracy {best_accuracy:.4f}", flush=True)

        if best is None or best_accuracy > best["val_acc"]:
            best = {
                "name": name,
                "config": config,
                "val_acc": best_accuracy,
                "best_epoch": best_epoch,
                "size": IMAGE_SIZE,
            }
            torch.save(best_state, HERE / "best.pt")

    (HERE / "results.json").write_text(
        json.dumps({"results": results, "best": best}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (HERE / "curves.json").write_text(
        json.dumps(histories, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Labākais modelis: {best['name']} ({best['val_acc']:.2%})")
    print(f"Svari: {HERE / 'best.pt'}")


if __name__ == "__main__":
    main()
