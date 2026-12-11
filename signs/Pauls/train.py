import argparse
import copy
import json
import sys
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import accuracy_score
from torch.utils.data import DataLoader

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from signs.load_data import get_gtsrb_data, split_train_val
from signs.Pauls.signs_common import GtsrbDataset, SEED, TrafficSignCNN, seed_everything


def evaluate(model, loader, criterion, device):
    model.eval()
    loss_total = 0.0
    predictions = []
    labels = []
    with torch.no_grad():
        for images, targets in loader:
            images, targets = images.to(device), targets.to(device)
            outputs = model(images)
            loss_total += criterion(outputs, targets).item() * len(targets)
            predictions.extend(outputs.argmax(dim=1).cpu().numpy())
            labels.extend(targets.cpu().numpy())
    loss = loss_total / len(loader.dataset)
    accuracy = accuracy_score(labels, predictions)
    return loss, accuracy


def train_one(config, train_df, val_df, epochs, batch_size, device):
    seed_everything(SEED)
    train_dataset = GtsrbDataset(train_df, roi=config["roi"], augment=config["augment"])
    val_dataset = GtsrbDataset(val_df, roi=config["roi"], augment=False)
    generator = torch.Generator().manual_seed(SEED)
    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True,
                              generator=generator, num_workers=0)
    val_loader = DataLoader(val_dataset, batch_size=batch_size, shuffle=False, num_workers=0)

    model = TrafficSignCNN(dropout=config["dropout"], batch_norm=config["batch_norm"]).to(device)
    if config["class_weights"]:
        counts = train_df["ClassId"].value_counts().reindex(range(43), fill_value=1).sort_index()
        weights = torch.tensor((counts.sum() / (43 * counts)).values, dtype=torch.float32)
        criterion = torch.nn.CrossEntropyLoss(weight=weights.to(device))
    else:
        criterion = torch.nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    history = {"train_loss": [], "train_accuracy": [], "val_loss": [], "val_accuracy": [], "learning_rate": []}
    best_accuracy = 0.0
    best_state = None
    for epoch in range(1, epochs + 1):
        model.train()
        epoch_loss = 0.0
        train_predictions = []
        train_labels = []
        for images, targets in train_loader:
            images, targets = images.to(device), targets.to(device)
            optimizer.zero_grad()
            outputs = model(images)
            loss = criterion(outputs, targets)
            loss.backward()
            optimizer.step()
            epoch_loss += loss.item() * len(targets)
            train_predictions.extend(outputs.argmax(dim=1).detach().cpu().numpy())
            train_labels.extend(targets.detach().cpu().numpy())
        train_loss = epoch_loss / len(train_loader.dataset)
        train_accuracy = accuracy_score(train_labels, train_predictions)
        val_loss, val_accuracy = evaluate(model, val_loader, criterion, device)
        scheduler.step()
        history["train_loss"].append(train_loss)
        history["train_accuracy"].append(train_accuracy)
        history["val_loss"].append(val_loss)
        history["val_accuracy"].append(val_accuracy)
        history["learning_rate"].append(optimizer.param_groups[0]["lr"])
        if val_accuracy > best_accuracy:
            best_accuracy = val_accuracy
            best_state = copy.deepcopy(model.state_dict())
        print(f"{config['name']} ep {epoch:2d}/{epochs}: train_acc={train_accuracy:.4f}, val_acc={val_accuracy:.4f}, val_loss={val_loss:.4f}")
    model.load_state_dict(best_state)
    return model, history, best_accuracy


CONFIGS = [
    {"name": "baseline", "roi": True, "augment": False, "dropout": 0.25, "batch_norm": True, "class_weights": False},
    {"name": "augmentation", "roi": True, "augment": True, "dropout": 0.25, "batch_norm": True, "class_weights": False},
    {"name": "batchnorm_dropout", "roi": True, "augment": False, "dropout": 0.45, "batch_norm": True, "class_weights": False},
    {"name": "roi_class_weights", "roi": True, "augment": True, "dropout": 0.35, "batch_norm": True, "class_weights": True},
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--batch-size", type=int, default=128)
    args = parser.parse_args()
    seed_everything(SEED)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Izmanto ierīci: {device}")
    train_df, test_df = get_gtsrb_data()
    train_df, val_df = split_train_val(train_df, seed=SEED)
    (HERE / "report").mkdir(parents=True, exist_ok=True)

    results = {}
    for config in CONFIGS:
        model, history, best_accuracy = train_one(config, train_df, val_df, args.epochs, args.batch_size, device)
        weight_path = HERE / "weights" / f"{config['name']}.pt"
        weight_path.parent.mkdir(parents=True, exist_ok=True)
        torch.save(model.state_dict(), weight_path)
        np.savez(HERE / "report" / f"{config['name']}_history.npz", **history)
        results[config["name"]] = {"accuracy": best_accuracy, "history": history}
        print(f"Labākā {config['name']} validācijas precizitāte: {best_accuracy:.4f}")

    best_name = max(results, key=lambda name: results[name]["accuracy"])
    best_config = next(config for config in CONFIGS if config["name"] == best_name)
    (HERE / "best_config.json").write_text(json.dumps({"name": best_name, "accuracy": results[best_name]["accuracy"],
                                                      "dropout": best_config["dropout"],
                                                      "batch_norm": best_config["batch_norm"],
                                                      "roi": best_config["roi"]},
                                                      indent=2, ensure_ascii=False), encoding="utf-8")
    (HERE / "report").mkdir(parents=True, exist_ok=True)
    (HERE / "report" / "experiments.json").write_text(json.dumps(results, indent=2, ensure_ascii=False),
                                                       encoding="utf-8")
    print(f"Labākais eksperiments: {best_name}")


if __name__ == "__main__":
    main()
