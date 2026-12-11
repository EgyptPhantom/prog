"""Pilnie eksperimenti ar atsevišķu validāciju pa fizisko zīmju sērijām."""
import argparse
import time

import numpy as np
import torch
from sklearn.metrics import f1_score
from torch.nn import functional as F

from model import (HERE, REPORT, SEED, Images, atomic_json, get_gtsrb_data,
                   make_model, setup, split_train_val)


def run_epoch(net, data, batches, optimizer=None, augment=False):
    training = optimizer is not None
    net.train(training)
    loss_sum = torch.zeros((), device=data.labels.device)
    correct = torch.zeros_like(loss_sum)
    predictions, truth = [], []
    with torch.set_grad_enabled(training):
        for indices in batches:
            x, y = data.batch(indices, augment)
            if training:
                optimizer.zero_grad(set_to_none=True)
            logits = net(x)
            loss = F.cross_entropy(logits, y)
            if training:
                loss.backward()
                optimizer.step()
            guesses = logits.detach().argmax(1)
            loss_sum += loss.detach() * len(y)
            correct += (guesses == y).sum()
            if not training:
                predictions.append(guesses)
                truth.append(y)
    n = len(data.labels)
    metrics = {"loss": loss_sum.item()/n, "accuracy": correct.item()/n}
    if not training:
        metrics["macro_f1"] = float(f1_score(torch.cat(truth).cpu(), torch.cat(predictions).cpu(),
                                              labels=np.arange(43), average="macro", zero_division=0))
    return metrics


def overfit_start(rows):
    # Pirmās divas secīgās epohas, kur treniņa zudums ir zemāks, bet
    # validācijas zudums ir augstāks par iepriekšējās labākās epohas zudumu.
    best = rows[0]
    streak = 0
    for row in rows[1:]:
        if row["val_loss"] < best["val_loss"]:
            best = row
            streak = 0
        elif row["train_loss"] < best["train_loss"]:
            streak += 1
            if streak == 2:
                return row["epoch"] - 1
        else:
            streak = 0
    return None


def draw_curves(histories, path):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    fig = Figure(figsize=(10, 2.8 * len(histories)), layout="constrained")
    FigureCanvasAgg(fig)
    axes = fig.subplots(len(histories), 2, squeeze=False)
    for (name, rows), (left, right) in zip(histories.items(), axes):
        epochs = [r["epoch"] for r in rows]
        for ax, metric, title in ((left, "loss", "Zudums"), (right, "accuracy", "Precizitāte")):
            for part, label, color in (("train", "Treniņš", "#136e65"), ("val", "Validācija", "#b25224")):
                ax.plot(epochs, [r[part+"_"+metric] for r in rows], label=label, color=color)
            onset = overfit_start(rows)
            if onset:
                ax.axvline(onset, ls=":", color="#913b61", label="Pārmācīšanās pazīme")
            ax.set(title=f"{name} · {title}", xlabel="Epoha")
            ax.legend(fontsize=8)
    fig.savefig(path, dpi=115)


def main(quick=False):
    device = setup()
    # Testa metadatus atgriež kopīgais ielādētājs; treniņā tos neizmantojam.
    train_df, _ = get_gtsrb_data()
    train_df, val_df = split_train_val(train_df)
    out = HERE / ".quick" if quick else REPORT
    out.mkdir(exist_ok=True)
    if quick:
        train_df, val_df = train_df.iloc[::8], val_df.iloc[::8]
    print(f"Ierīce: {device}; treniņš {len(train_df)}, validācija {len(val_df)}", flush=True)
    settings = [("Bāzes CNN", "baseline", False, False),
                ("BN + Dropout", "improved", False, False),
                ("+ augmentācija", "improved", True, False),
                ("+ ROI", "improved", True, True)]
    histories, results = {}, []
    best_key = (-1, -1)
    last_roi = None
    for name, arch, aug, roi in settings:
        setup()
        start = time.perf_counter()
        if roi != last_roi:
            training, validation = Images(train_df, roi, device), Images(val_df, roi, device)
            last_roi = roi
        cfg = dict(name=name, architecture=arch, augment=aug, roi=roi, seed=SEED, size=32)
        net = make_model(cfg, device)
        epochs = 2 if quick else 22
        optimizer = torch.optim.AdamW(net.parameters(), lr=0.0015, weight_decay=0.0002)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, epochs, eta_min=0.00012)
        train_batches = training.batches(256, shuffle=True)
        val_batches = validation.batches(512)
        rows = histories[name] = []
        best_loss = float("inf")
        for epoch in range(1, epochs+1):
            t = run_epoch(net, training, train_batches, optimizer, aug)
            v = run_epoch(net, validation, val_batches)
            scheduler.step()
            row = dict(epoch=epoch, train_loss=t["loss"], train_accuracy=t["accuracy"],
                       val_loss=v["loss"], val_accuracy=v["accuracy"], val_macro_f1=v["macro_f1"])
            rows.append(row)
            atomic_json(out / "history.json", histories)
            draw_curves(histories, out / "curves.png")
            print(f"{name} {epoch:2d}/{epochs}: val_loss={v['loss']:.4f}, "
                  f"accuracy={v['accuracy']:.4f}, F1={v['macro_f1']:.4f}", flush=True)
            if v["loss"] < best_loss:
                best_loss, best_row = v["loss"], row
                weights = {k: tensor.detach().cpu().clone() for k, tensor in net.state_dict().items()}
            elif epoch - best_row["epoch"] >= 5:
                break
        result = dict(**cfg, best_epoch=best_row["epoch"], epochs=len(rows),
                      val_loss=best_loss, val_accuracy=best_row["val_accuracy"],
                      val_macro_f1=best_row["val_macro_f1"], seconds=round(time.perf_counter()-start, 2))
        results.append(result)
        atomic_json(out / "experiments.json", results)
        key = (result["val_accuracy"], result["val_macro_f1"])
        if key > best_key:
            best_key = key
            target = (out if quick else HERE) / "best_model.pt"
            temp = target.with_suffix(".tmp.pt")
            torch.save({"config": result, "weights": weights}, temp)
            temp.replace(target)
            atomic_json(out / "config.json", result)
    print("Eksperiments          Accuracy   Macro F1   Epoha/labākā   Sekundes")
    for r in results:
        print(f"{r['name']:<21} {r['val_accuracy']:.4f}    {r['val_macro_f1']:.4f}    "
              f"{r['epochs']:2}/{r['best_epoch']:<2}           {r['seconds']:.1f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="atsevišķs saīsināts izmēģinājums")
    main(parser.parse_args().quick)
