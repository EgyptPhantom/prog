"""Train three reproducible CNN configurations; the test set is never read here."""
from __future__ import annotations
import argparse, json, random, sys, time
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from load_data import DATA_DIR, get_gtsrb_data, split_train_val
from common import SEED, SignCNN, SignDataset, load_arrays, seed_everything

HERE = Path(__file__).resolve().parent

def accuracy(logits, labels): return (logits.argmax(1) == labels).float().mean().item()

def run_experiment(name, train_x, train_y, val_x, val_y, *, batch_norm, dropout, augment, class_weights, epochs, device, out_dir):
    seed_everything(SEED)
    gen = torch.Generator().manual_seed(SEED)
    train_loader = DataLoader(SignDataset(train_x, train_y, augment), batch_size=128, shuffle=True, generator=gen, num_workers=0)
    val_loader = DataLoader(SignDataset(val_x, val_y), batch_size=256, shuffle=False, num_workers=0)
    model = SignCNN(batch_norm=batch_norm, dropout=dropout).to(device)
    weights = None
    if class_weights:
        counts = torch.bincount(train_y, minlength=43).float()
        weights = (len(train_y) / (43 * counts.clamp_min(1))).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    criterion = nn.CrossEntropyLoss(weight=weights)
    history = {"train_loss": [], "val_loss": [], "train_accuracy": [], "val_accuracy": []}
    best_acc, best_epoch, best_state = -1.0, 0, None
    for epoch in range(1, epochs + 1):
        start = time.time(); model.train(); sum_loss = 0.0; correct = 0; seen = 0
        for xb, yb in train_loader:
            xb, yb = xb.to(device), yb.to(device)
            optimizer.zero_grad(set_to_none=True); logits = model(xb); loss = criterion(logits, yb)
            loss.backward(); optimizer.step()
            sum_loss += loss.item() * len(yb); correct += (logits.argmax(1) == yb).sum().item(); seen += len(yb)
        history["train_loss"].append(sum_loss / seen); history["train_accuracy"].append(correct / seen)
        model.eval(); vloss = 0.0; vcorrect = 0; vseen = 0
        with torch.no_grad():
            for xb, yb in val_loader:
                xb, yb = xb.to(device), yb.to(device); logits = model(xb)
                vloss += nn.functional.cross_entropy(logits, yb, reduction="sum").item()
                vcorrect += (logits.argmax(1) == yb).sum().item(); vseen += len(yb)
        va = vcorrect / vseen; history["val_loss"].append(vloss / vseen); history["val_accuracy"].append(va)
        print(f"{name} | epoha {epoch}/{epochs}: train acc {history['train_accuracy'][-1]:.4f}, val acc {va:.4f}, {time.time()-start:.1f}s", flush=True)
        if va > best_acc:
            best_acc, best_epoch = va, epoch
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        if epoch > best_epoch + 4: break
    model.load_state_dict(best_state)
    torch.save({"state_dict": best_state, "config": {"name": name, "batch_norm": batch_norm, "dropout": dropout, "augment": augment, "class_weights": class_weights, "image_size": 32, "seed": SEED}, "best_epoch": best_epoch, "best_val_accuracy": best_acc}, out_dir / f"{name}.pt")
    return {"name": name, "best_epoch": best_epoch, "best_val_accuracy": best_acc, "history": history, "config": {"batch_norm": batch_norm, "dropout": dropout, "augment": augment, "class_weights": class_weights}}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--epochs", type=int, default=12, help="maksimālais epohu skaits katram eksperimentam")
    p.add_argument("--output-dir", type=Path, default=HERE / "artifacts")
    args = p.parse_args(); args.output_dir.mkdir(parents=True, exist_ok=True)
    seed_everything(SEED); device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    train_df, _test_df = get_gtsrb_data()  # testa etiķetes netiek lietotas
    tr, va = split_train_val(train_df, seed=SEED)
    print(f"Ierīce: {device}; train={len(tr)}, val={len(va)}; testi netiek izmantoti.", flush=True)
    train_x, train_y, _ = load_arrays(tr, DATA_DIR); val_x, val_y, _ = load_arrays(va, DATA_DIR)
    specs = [
        ("baseline", False, 0.0, False, False),
        ("batchnorm_dropout", True, 0.30, False, False),
        ("augmentation", True, 0.30, True, False),
        ("augmentation_classweights", True, 0.30, True, True),
    ]
    results = []
    for name, bn, drop, aug, cw in specs:
        results.append(run_experiment(name, train_x, train_y, val_x, val_y, batch_norm=bn, dropout=drop, augment=aug, class_weights=cw, epochs=args.epochs, device=device, out_dir=args.output_dir))
    winner = max(results, key=lambda x: x["best_val_accuracy"])
    result = {"seed": SEED, "device": str(device), "train_count": len(tr), "val_count": len(va), "winner": winner["name"], "experiments": results}
    (args.output_dir / "results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Labākā validācijas konfigurācija: {winner['name']} ({winner['best_val_accuracy']:.4f}); palaid evaluate.py gala testa novērtējumam.")

if __name__ == "__main__": main()
