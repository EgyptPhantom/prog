"""Kopīgais kods: datu sagatavošana, modeļi, augmentācija un treniņa cikls.

Lieto live.py, train.py un evaluate.py. Visur seed = 42.
"""
import os
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from load_data import CLASS_NAMES, DATA_DIR, get_gtsrb_data, split_train_val  # noqa: E402,F401

SEED = 42
NUM_CLASSES = 43
CACHE_DIR = DATA_DIR / "cache_arturs"         # data/ nav repozitorijā (.gitignore)
MODELS_DIR = HERE / "models"                   # *.pt nav repozitorijā (.gitignore)
REPORT_DIR = HERE / "report"

torch.set_num_threads(max(1, min(8, os.cpu_count() or 1)))


def set_seed(seed=SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


# ================================================================ dati
def _load_one(row, size, roi):
    with Image.open(DATA_DIR / row.Path) as img:
        img = img.convert("RGB")
        if roi:
            # Roi.X2/Y2 ir ieskaitot; atstāj 1 pikseļa malu, ja attēls to atļauj
            rx1, ry1, rx2, ry2 = row[2], row[3], row[4], row[5]   # Roi.X1, Roi.Y1, Roi.X2, Roi.Y2
            x1, y1 = max(0, rx1 - 1), max(0, ry1 - 1)
            x2, y2 = min(img.width, rx2 + 2), min(img.height, ry2 + 2)
            img = img.crop((x1, y1, x2, y2))
        img = img.resize((size, size), Image.BILINEAR)
        return np.asarray(img, dtype=np.uint8)


def load_images(df, size=32, roi=False, name=None):
    """Attēli kā uint8 masīvs (N, size, size, 3). Ar `name` rezultātu saglabā kešā diskā."""
    path = CACHE_DIR / f"{name}_{size}_{'roi' if roi else 'full'}.npz" if name else None
    if path is not None and path.exists():
        data = np.load(path)
        if len(data["x"]) == len(df):
            return data["x"]
    t0 = time.perf_counter()
    x = np.stack([_load_one(row, size, roi) for row in df.itertuples(index=False)])
    if path is not None:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        np.savez(path, x=x)
        print(f"  {name}: {len(x)} attēli nolasīti {time.perf_counter() - t0:.0f} s, saglabāti kešā")
    return x


def get_splits():
    """(train_df, val_df, test_df) — validācija dalīta pa sērijām ar seed 42."""
    train_df, test_df = get_gtsrb_data()
    train_df, val_df = split_train_val(train_df)
    return train_df, val_df, test_df


class Normalizer:
    """Katra krāsu kanāla vidējais un std no treniņa kopas."""

    def __init__(self, x_uint8=None, mean=None, std=None):
        if x_uint8 is not None:
            x = x_uint8.reshape(-1, 3).astype(np.float64) / 255
            mean, std = x.mean(0), x.std(0)
        self.mean = torch.tensor(mean, dtype=torch.float32).view(1, 3, 1, 1)
        self.std = torch.tensor(std, dtype=torch.float32).view(1, 3, 1, 1)

    def __call__(self, x_uint8):
        x = torch.from_numpy(np.ascontiguousarray(x_uint8)).permute(0, 3, 1, 2).float() / 255
        return (x - self.mean) / self.std

    def state(self):
        return {"mean": self.mean.flatten().tolist(), "std": self.std.flatten().tolist()}


# ================================================================ modeļi
class BaseCNN(nn.Module):
    """Bāzes modelis: 2 konvolūcijas slāņi + 2 pilnie slāņi."""

    def __init__(self, size=32):
        super().__init__()
        self.conv1 = nn.Conv2d(3, 32, 3, padding=1)
        self.conv2 = nn.Conv2d(32, 64, 3, padding=1)
        self.fc1 = nn.Linear(64 * (size // 4) ** 2, 256)
        self.fc2 = nn.Linear(256, NUM_CLASSES)

    def forward(self, x):
        x = F.max_pool2d(F.relu(self.conv1(x)), 2)
        x = F.max_pool2d(F.relu(self.conv2(x)), 2)
        return self.fc2(F.relu(self.fc1(x.flatten(1))))


class BetterCNN(nn.Module):
    """3 konvolūciju bloki ar BatchNorm un Dropout."""

    def __init__(self, size=32, dropout=True):
        super().__init__()
        p = (0.1, 0.2, 0.3, 0.5) if dropout else (0, 0, 0, 0)

        def block(cin, cout, n, drop):
            layers = []
            for k in range(n):
                layers += [nn.Conv2d(cin if k == 0 else cout, cout, 3, padding=1, bias=False),
                           nn.BatchNorm2d(cout), nn.ReLU(inplace=True)]
            return nn.Sequential(*layers, nn.MaxPool2d(2), nn.Dropout(drop))

        self.features = nn.Sequential(block(3, 32, 2, p[0]), block(32, 64, 2, p[1]), block(64, 128, 1, p[2]))
        self.head = nn.Sequential(nn.Flatten(), nn.Linear(128 * (size // 8) ** 2, 256, bias=False),
                                  nn.BatchNorm1d(256), nn.ReLU(inplace=True), nn.Dropout(p[3]),
                                  nn.Linear(256, NUM_CLASSES))
        self.conv1 = self.features[0][0]           # pirmais Conv2d (filtru redzei)

    def forward(self, x):
        return self.head(self.features(x))


MODELS = {"base": BaseCNN, "better": BetterCNN}


def first_conv(model):
    return model.conv1


# ================================================================ augmentācija
def augment(x, gen):
    """Nejauša pagriešana ±12°, mērogs 0,9–1,1, nobīde ±2 px, spilgtums un kontrasts.

    Spoguļošanu nelieto: tā mainītu nozīmi, piemēram, "pa labi" -> "pa kreisi".
    """
    n = x.shape[0]
    u = lambda lo, hi: lo + (hi - lo) * torch.rand(n, generator=gen)  # noqa: E731
    ang = u(-12, 12) * np.pi / 180
    scale = u(0.9, 1.1)
    tx, ty = u(-0.12, 0.12), u(-0.12, 0.12)          # ±2 px pie 32 px (koordinātas -1..1)
    cos, sin = torch.cos(ang) / scale, torch.sin(ang) / scale
    theta = torch.stack([torch.stack([cos, -sin, tx], 1), torch.stack([sin, cos, ty], 1)], 1)
    grid = F.affine_grid(theta, x.shape, align_corners=False)
    x = F.grid_sample(x, grid, padding_mode="border", align_corners=False)
    bright = u(-0.4, 0.4).view(n, 1, 1, 1)           # normalizētās vienībās
    contrast = u(0.7, 1.3).view(n, 1, 1, 1)
    mean = x.mean((1, 2, 3), keepdim=True)
    return (x - mean) * contrast + mean + bright


# ================================================================ treniņš
def predict_proba(model, x, batch=1024):
    model.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(x), batch):
            out.append(F.softmax(model(x[i:i + batch]), 1))
    return torch.cat(out)


def evaluate_loss_acc(model, x, y, batch=1024):
    model.eval()
    loss, correct = 0.0, 0
    with torch.no_grad():
        for i in range(0, len(x), batch):
            logits = model(x[i:i + batch])
            loss += F.cross_entropy(logits, y[i:i + batch], reduction="sum").item()
            correct += (logits.argmax(1) == y[i:i + batch]).sum().item()
    return loss / len(x), correct / len(x)


def fit(model, x_tr, y_tr, x_va, y_va, epochs=12, lr=1e-3, batch=128, aug=False, class_weights=None,
        on_batch=None, on_epoch=None, stop=None):
    """Trenē ar Adam un kosinusa lr grafiku. Saglabā svarus no epohas ar labāko validācijas precizitāti.

    on_batch(epoch, i, n_batches, loss), on_epoch(history) — atzvani attēlošanai.
    Atgriež vēsturi: saraksts ar dict katrai epohai.
    """
    gen = torch.Generator().manual_seed(SEED)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    steps = epochs * ((len(x_tr) + batch - 1) // batch)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=steps, pct_start=0.15)
    weight = torch.tensor(class_weights, dtype=torch.float32) if class_weights is not None else None
    history, best_acc, best_state = [], -1.0, None
    for epoch in range(1, epochs + 1):
        t0 = time.perf_counter()
        model.train()
        perm = torch.randperm(len(x_tr), generator=gen)
        n_batches = (len(x_tr) + batch - 1) // batch
        run_loss, run_correct, seen = 0.0, 0, 0
        for i in range(n_batches):
            idx = perm[i * batch:(i + 1) * batch]
            xb, yb = x_tr[idx], y_tr[idx]
            if aug:
                xb = augment(xb, gen)
            logits = model(xb)
            loss = F.cross_entropy(logits, yb, weight=weight)
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
            run_loss += loss.item() * len(yb)
            run_correct += (logits.argmax(1) == yb).sum().item()
            seen += len(yb)
            if on_batch:
                on_batch(epoch, i + 1, n_batches, loss.item())
            if stop is not None and stop():
                return history
        val_loss, val_acc = evaluate_loss_acc(model, x_va, y_va)
        history.append({"epoch": epoch, "train_loss": run_loss / seen, "train_acc": run_correct / seen,
                        "val_loss": val_loss, "val_acc": val_acc, "seconds": time.perf_counter() - t0})
        if val_acc > best_acc:
            best_acc = val_acc
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        if on_epoch:
            on_epoch(history)
    if best_state is not None:
        model.load_state_dict(best_state)
    return history


def class_weights_for(y, power=0.5):
    """Retākām klasēm lielāks svars: (vidējais / klases lielums) ^ power."""
    counts = np.bincount(y, minlength=NUM_CLASSES).astype(float)
    w = (counts.mean() / counts) ** power
    return (w / w.mean()).tolist()
