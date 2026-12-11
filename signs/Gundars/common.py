"""Kopīgās funkcijas: datu ielāde, augmentācija, CNN modelis un treniņa cikls.

Visus trīs skriptus (live.py, train.py, evaluate.py) var palaist no jebkuras mapes.
"""
import json
import random
import sys
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from load_data import CLASS_NAMES, DATA_DIR, NUM_CLASSES, get_gtsrb_data, split_train_val  # noqa: E402

SEED = 42
IMAGE_SIZE = 32
ARTIFACTS = HERE / "artifacts"   # kešs un svari (nav repozitorijā)
REPORT = HERE / "report"         # atskaite (ir repozitorijā)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")  # vecāka Windows konsole var nemācēt ā, ē, ķ


def seed_everything(seed=SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


# ---------------------------------------------------------------- dati

def load_image(rel_path, roi=None, size=IMAGE_SIZE):
    """Nolasa attēlu, pēc izvēles izgriež zīmi pēc Roi un pārveido size×size."""
    with Image.open(DATA_DIR / rel_path) as image:
        image = image.convert("RGB")
        if roi is not None:
            image = image.crop(roi)
        return np.asarray(image.resize((size, size), Image.Resampling.BILINEAR), dtype=np.uint8)


def roi_box(row):
    # Roi.X2/Y2 ir pēdējais zīmes pikselis, PIL crop vajag "nākamo"
    return (int(row["Roi.X1"]), int(row["Roi.Y1"]), int(row["Roi.X2"]) + 1, int(row["Roi.Y2"]) + 1)


def to_array(frame, use_roi):
    """DataFrame -> (N, 3, 32, 32) uint8 masīvs un (N,) klases."""
    images = np.stack([
        load_image(row["Path"], roi_box(row) if use_roi else None)
        for _, row in frame.iterrows()
    ]).transpose(0, 3, 1, 2)
    return np.ascontiguousarray(images), frame["ClassId"].to_numpy(dtype=np.int64)


def load_splits(use_roi, with_test=False):
    """Atgriež {'train': (x, y), 'val': (x, y)[, 'test': (x, y)]} no keša vai no PNG failiem."""
    train_df, test_df = get_gtsrb_data()
    train_df, val_df = split_train_val(train_df)  # seed=42, dala pa sērijām
    frames = {"train": train_df, "val": val_df}
    if with_test:
        frames["test"] = test_df
    ARTIFACTS.mkdir(exist_ok=True)
    out = {}
    for name, frame in frames.items():
        cache = ARTIFACTS / f"{name}_{'roi' if use_roi else 'full'}_{IMAGE_SIZE}.npz"
        if cache.exists():
            data = np.load(cache)
            out[name] = (data["x"].copy(), data["y"].copy())
            continue
        print(f"Nolasa {name} attēlus ({len(frame)}, Roi={use_roi}) ...", flush=True)
        x, y = to_array(frame, use_roi)
        np.savez(cache, x=x, y=y)
        out[name] = (x, y)
    return out, frames


# Normalizācija: vidējais un standartnovirze pa kanāliem (rēķina no treniņa datiem)
def channel_stats(x_uint8):
    x = x_uint8.astype(np.float32) / 255.0
    return x.mean(axis=(0, 2, 3)).tolist(), x.std(axis=(0, 2, 3)).tolist()


def to_tensor(x_uint8, mean, std):
    x = torch.from_numpy(x_uint8).float().div_(255.0)
    return (x - torch.tensor(mean).view(1, 3, 1, 1)) / torch.tensor(std).view(1, 3, 1, 1)


def augment(x, generator):
    """Nejauša pagriešana, mērogs, nobīde un spilgtums/kontrasts visai partijai.

    Spoguļošanu neizmanto: "pa labi" kļūtu par "pa kreisi".
    """
    n = x.shape[0]

    def uniform(low, high):
        return torch.rand(n, generator=generator) * (high - low) + low

    angle = uniform(-12, 12) * np.pi / 180
    scale = uniform(0.9, 1.1)
    tx, ty = uniform(-0.1, 0.1), uniform(-0.1, 0.1)
    cos, sin = torch.cos(angle) / scale, torch.sin(angle) / scale
    theta = torch.stack([torch.stack([cos, -sin, tx], 1), torch.stack([sin, cos, ty], 1)], 1)
    grid = F.affine_grid(theta, x.shape, align_corners=False)
    x = F.grid_sample(x, grid, padding_mode="border", align_corners=False)
    brightness = uniform(-0.4, 0.4).view(n, 1, 1, 1)
    contrast = uniform(0.7, 1.3).view(n, 1, 1, 1)
    mean = x.mean(dim=(1, 2, 3), keepdim=True)
    return (x - mean) * contrast + mean + brightness


# ---------------------------------------------------------------- modelis

class SignNet(nn.Module):
    """Mūsu pašu CNN.

    small=True  — bāzes modelis: 2 Conv2D slāņi, bez BatchNorm un Dropout.
    small=False — 3 bloki pa 2 Conv2D slāņiem, pēc izvēles BatchNorm un Dropout.
    """

    def __init__(self, small=False, batch_norm=True, dropout=0.3):
        super().__init__()
        self.config = {"small": small, "batch_norm": batch_norm, "dropout": dropout}

        def conv(cin, cout):
            layers = [nn.Conv2d(cin, cout, 3, padding=1, bias=not batch_norm)]
            if batch_norm:
                layers.append(nn.BatchNorm2d(cout))
            return layers + [nn.ReLU(inplace=True)]

        if small:
            self.features = nn.Sequential(
                *conv(3, 32), nn.MaxPool2d(2),         # 32 -> 16
                *conv(32, 64), nn.MaxPool2d(2),        # 16 -> 8
            )
            flat, hidden = 64 * 8 * 8, 128
        else:
            self.features = nn.Sequential(
                *conv(3, 32), *conv(32, 32), nn.MaxPool2d(2),       # 32 -> 16
                *conv(32, 64), *conv(64, 64), nn.MaxPool2d(2),      # 16 -> 8
                *conv(64, 128), *conv(128, 128), nn.MaxPool2d(2),   # 8 -> 4
            )
            flat, hidden = 128 * 4 * 4, 256
        self.classifier = nn.Sequential(
            nn.Flatten(), nn.Dropout(dropout), nn.Linear(flat, hidden), nn.ReLU(inplace=True),
            nn.Dropout(dropout), nn.Linear(hidden, NUM_CLASSES),
        )

    def forward(self, x):
        return self.classifier(self.features(x))

    def first_conv(self):
        return self.features[0]

    def first_feature_maps(self, x):
        """Pirmā Conv2D slāņa izeja pēc ReLU (un BatchNorm, ja ir)."""
        for layer in self.features:
            x = layer(x)
            if isinstance(layer, nn.ReLU):
                return x
        raise RuntimeError("Nav ReLU slāņa")


# ---------------------------------------------------------------- treniņš

def iterate(x, y, batch_size, generator=None):
    order = torch.randperm(len(y), generator=generator) if generator is not None else torch.arange(len(y))
    for start in range(0, len(y), batch_size):
        index = order[start:start + batch_size]
        yield x[index], y[index]


@torch.no_grad()
def predict(model, x, batch_size=512):
    """Atgriež varbūtības (N, 43)."""
    model.eval()
    return torch.cat([F.softmax(model(x[i:i + batch_size]), dim=1) for i in range(0, len(x), batch_size)])


@torch.no_grad()
def evaluate_loss_acc(model, x, y, batch_size=512):
    model.eval()
    loss, correct = 0.0, 0
    for xb, yb in iterate(x, y, batch_size):
        out = model(xb)
        loss += F.cross_entropy(out, yb, reduction="sum").item()
        correct += (out.argmax(1) == yb).sum().item()
    return loss / len(y), correct / len(y)


def train_epoch(model, optimizer, x, y, generator, use_augment, class_weights=None,
                batch_size=128, on_batch=None):
    """Viena epoha. Atgriež (vidējais loss, accuracy) treniņa datos."""
    model.train()
    total_loss, correct, seen = 0.0, 0, 0
    for step, (xb, yb) in enumerate(iterate(x, y, batch_size, generator)):
        if use_augment:
            xb = augment(xb, generator)
        out = model(xb)
        loss = F.cross_entropy(out, yb, weight=class_weights)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        total_loss += loss.item() * len(yb)
        correct += (out.argmax(1) == yb).sum().item()
        seen += len(yb)
        if on_batch is not None:
            on_batch(step, total_loss / seen, correct / seen)
    return total_loss / seen, correct / seen


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))
