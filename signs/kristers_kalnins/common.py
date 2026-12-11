"""Kopīgais kods: attēlu ielāde, CNN modelis, augmentācija, treniņš."""
import math
import random
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch import nn
from torch.nn import functional as F

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from load_data import CLASS_NAMES, DATA_DIR, NUM_CLASSES, get_gtsrb_data, split_train_val  # noqa: E402

SEED = 42
SIZE = 32
BATCH = 128
REPORT = HERE / "report"
WEIGHTS = HERE / "model.pt"
DEVICE = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"


def seed_everything():
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)


def read_image(row, roi):
    with Image.open(DATA_DIR / row["Path"]) as image:
        image = image.convert("RGB")
        if roi:  # izgriež zīmi, atmet fonu
            image = image.crop((row["Roi.X1"], row["Roi.Y1"], row["Roi.X2"] + 1, row["Roi.Y2"] + 1))
        return np.asarray(image.resize((SIZE, SIZE), Image.BILINEAR)).transpose(2, 0, 1)


def load_images(df, roi, cache=None, tick=None):
    """Atgriež (attēli uint8 N×3×32×32, klases). Ja dots cache vārds, saglabā diskā."""
    path = DATA_DIR.parent / f"{cache}_{'roi' if roi else 'full'}.npy" if cache else None
    if path and path.exists():
        x = np.load(path)
    else:
        rows = df.to_dict("records")
        x = np.empty((len(rows), 3, SIZE, SIZE), np.uint8)
        for i, row in enumerate(rows):
            x[i] = read_image(row, roi)
            if tick and i % 500 == 0:
                tick(i, len(rows))
        if path:
            np.save(path, x)
    return torch.from_numpy(x.copy()), torch.tensor(df["ClassId"].to_numpy())


def prepare(x):
    """uint8 -> skaitļi ap nulli (normalizācija)."""
    return (x.float() / 255 - 0.5) / 0.25


def augment(x, rng):
    """Katram attēlam savs nejaušs pagrieziens, mērogs, nobīde un gaišums. Bez spoguļošanas."""
    n = len(x)
    r = torch.rand(n, 6, generator=rng) * 2 - 1  # -1..1
    angle = r[:, 0] * math.radians(15)
    scale = 1 + r[:, 1] * 0.12
    cos, sin = angle.cos() * scale, angle.sin() * scale
    theta = torch.stack([cos, -sin, r[:, 2] * 0.15, sin, cos, r[:, 3] * 0.15], 1).view(n, 2, 3).to(x.device)
    grid = F.affine_grid(theta, list(x.shape), align_corners=False)
    x = F.grid_sample(x, grid, padding_mode="border", align_corners=False)
    contrast = (1 + r[:, 4] * 0.3).view(n, 1, 1, 1).to(x.device)
    light = (r[:, 5] * 0.6).view(n, 1, 1, 1).to(x.device)
    return x * contrast + light


class SignNet(nn.Module):
    """3 konvolūcijas bloki un 2 pilnie slāņi."""

    def __init__(self, batchnorm=False, dropout=0.0):
        super().__init__()
        layers, channels = [], 3
        for out in (32, 64, 128):
            layers.append(nn.Conv2d(channels, out, 3, padding=1))
            if batchnorm:
                layers.append(nn.BatchNorm2d(out))
            layers += [nn.ReLU(), nn.MaxPool2d(2)]
            channels = out
        self.features = nn.Sequential(*layers)
        self.head = nn.Sequential(nn.Flatten(), nn.Linear(128 * 4 * 4, 256), nn.ReLU(),
                                  nn.Dropout(dropout), nn.Linear(256, NUM_CLASSES))

    def forward(self, x):
        return self.head(self.features(x))


@torch.no_grad()
def predict(model, x):
    """Varbūtības (N×43) uz CPU."""
    model.eval()
    return torch.cat([model(prepare(b.to(DEVICE))).softmax(1).cpu() for b in x.split(512)])


def train_epoch(model, optimizer, x, y, rng, use_augment=False, weight=None, batch=BATCH, on_batch=None):
    """Viena epoha. Atgriež (vidējais loss, accuracy) treniņa datiem."""
    model.train()
    total_loss = correct = 0
    order = torch.randperm(len(x), generator=rng)
    for step, index in enumerate(order.split(batch)):
        images, labels = prepare(x[index].to(DEVICE)), y[index].to(DEVICE)
        if use_augment:
            images = augment(images, rng)
        logits = model(images)
        loss = F.cross_entropy(logits, labels, weight=weight)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        total_loss += loss.item() * len(index)
        correct += (logits.argmax(1) == labels).sum().item()
        if on_batch:
            on_batch(step, loss.item())
    return total_loss / len(x), correct / len(x)


def validate(model, x, y):
    p = predict(model, x)
    loss = F.nll_loss(p.clamp_min(1e-12).log(), y).item()
    return loss, (p.argmax(1) == y).float().mean().item()


def plot_curves(runs, path):
    """runs: [(nosaukums, vēsture)]. Katrai rindai loss un accuracy, atzīmēts pārmācīšanās sākums."""
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(len(runs), 2, figsize=(12, 4 * len(runs)), squeeze=False)
    for row, (name, h) in zip(axes, runs):
        epochs = range(1, len(h["val_loss"]) + 1)
        best = int(np.argmin(h["val_loss"])) + 1
        for ax, key, title in zip(row, ("loss", "acc"), ("Loss", "Accuracy")):
            ax.plot(epochs, h[f"train_{key}"], label="treniņš")
            ax.plot(epochs, h[f"val_{key}"], label="validācija")
            ax.axvline(best, color="gray", linestyle="--", label=f"mazākais val. loss: {best}. epoha")
            ax.set_title(f"{name}: {title}")
            ax.set_xlabel("epoha")
            ax.legend()
        row[0].set_yscale("log")
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)
