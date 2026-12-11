import sys
from pathlib import Path

import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from torch.utils.data import DataLoader

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from signs.load_data import CLASS_NAMES, get_gtsrb_data, split_train_val
from signs.Pauls.signs_common import GtsrbDataset, SEED, TrafficSignCNN, seed_everything


def denormalize(tensor):
    mean = np.array([0.3337, 0.3064, 0.3171])
    std = np.array([0.2672, 0.2564, 0.2629])
    image = tensor.cpu().numpy().transpose(1, 2, 0)
    return np.clip(image * std + mean, 0, 1)


def main():
    seed_everything(SEED)
    train_df, _ = get_gtsrb_data()
    train_df, val_df = split_train_val(train_df, seed=SEED)
    train_df = train_df.iloc[::8].reset_index(drop=True)
    val_df = val_df.sample(n=9, random_state=SEED).reset_index(drop=True)

    train_dataset = GtsrbDataset(train_df, roi=True, augment=True)
    val_dataset = GtsrbDataset(val_df, roi=True, augment=False)
    train_loader = DataLoader(train_dataset, batch_size=128, shuffle=True,
                              generator=torch.Generator().manual_seed(SEED), num_workers=0)
    val_loader = DataLoader(val_dataset, batch_size=9, shuffle=False, num_workers=0)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = TrafficSignCNN(dropout=0.25, batch_norm=True).to(device)
    criterion = torch.nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    plt.ion()
    fig = plt.figure(figsize=(14, 8))
    gs = fig.add_gridspec(3, 4)
    loss_ax = fig.add_subplot(gs[:1, :2])
    acc_ax = fig.add_subplot(gs[1:2, :2])
    image_axes = [fig.add_subplot(gs[r, c]) for r in range(3) for c in range(2, 4)]
    epoch_text = fig.add_subplot(gs[2, :2])
    epoch_text.axis("off")
    history = {"train_loss": [], "val_accuracy": []}
    val_images, val_targets = next(iter(val_loader))

    for epoch in range(1, 15):
        model.train()
        train_loss = 0.0
        for images, targets in train_loader:
            images, targets = images.to(device), targets.to(device)
            optimizer.zero_grad()
            outputs = model(images)
            loss = criterion(outputs, targets)
            loss.backward()
            optimizer.step()
            train_loss += loss.item() * len(targets)

        model.eval()
        correct = 0
        with torch.no_grad():
            logits = model(val_images.to(device))
            probabilities = logits.softmax(dim=1)
            predictions = probabilities.argmax(dim=1).cpu()
            correct = (predictions == val_targets).sum().item()
        val_accuracy = correct / len(val_targets)
        history["train_loss"].append(train_loss / len(train_loader.dataset))
        history["val_accuracy"].append(val_accuracy)

        loss_ax.clear()
        loss_ax.plot(history["train_loss"], label="Treniņa loss")
        loss_ax.set_title("Loss")
        loss_ax.legend()
        acc_ax.clear()
        acc_ax.plot(history["val_accuracy"], color="green", label="Validācijas accuracy")
        acc_ax.set_ylim(0, 1)
        acc_ax.set_title("Validācijas precizitāte")
        acc_ax.legend()
        epoch_text.clear()
        epoch_text.axis("off")
        epoch_text.text(0, 0.5, f"Epoha: {epoch}/14\nValidācijas precizitāte: {val_accuracy:.1%}",
                        fontsize=16, va="center")

        for ax, image, target, prediction, probability in zip(
                image_axes, val_images, val_targets, predictions, probabilities):
            ax.clear()
            ax.imshow(denormalize(image))
            confidence = probability[prediction].item()
            correct_guess = prediction.item() == target.item()
            ax.set_title(f"{CLASS_NAMES[prediction.item()]}\n{confidence:.1%}", fontsize=8)
            ax.set_xticks([])
            ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_edgecolor("green" if correct_guess else "red")
                spine.set_linewidth(4)
        fig.suptitle("GTSRB tiešsaistes treniņš", fontsize=16)
        fig.canvas.draw()
        fig.canvas.flush_events()
        plt.pause(0.1)

    plt.ioff()
    plt.show()


if __name__ == "__main__":
    main()
