"""Kopīgais kods: datu sagatavošana, CNN modelis, treniņa cikls."""
import random
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from load_data import CLASS_NAMES, DATA_DIR, NUM_CLASSES, get_gtsrb_data, split_train_val  # noqa: E402,F401

SEED = 42
HERE = Path(__file__).resolve().parent
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# Zīmes, kuras nedrīkst spoguļot horizontāli (spoguļošana maina nozīmi vai padara zīmi nederīgu).
# Vienkāršības labad augmentācijā spoguļošanu nelieto vispār.


def set_seed(seed=SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def load_images(df, size=32, crop_roi=False):
    """Ielādē attēlus kā uint8 tensoru (N, 3, size, size)."""
    out = np.empty((len(df), size, size, 3), dtype=np.uint8)
    for i, row in enumerate(df.itertuples(index=False)):
        img = Image.open(DATA_DIR / row.Path).convert("RGB")
        if crop_roi:
            img = img.crop((row[2], row[3], row[4] + 1, row[5] + 1))  # Roi.X1, Y1, X2, Y2
        out[i] = np.asarray(img.resize((size, size), Image.BILINEAR))
    return torch.from_numpy(out).permute(0, 3, 1, 2).contiguous()


MEAN = torch.tensor([0.34, 0.31, 0.32]).view(1, 3, 1, 1)
STD = torch.tensor([0.27, 0.26, 0.27]).view(1, 3, 1, 1)


def normalize(x_uint8):
    return ((x_uint8.float() / 255.0) - MEAN) / STD


def augment(x, gen):
    """Viegla augmentācija partijai (N,3,H,W): nobīde, mērogs, rotācija, spilgtums. BEZ spoguļošanas."""
    n = x.shape[0]
    angle = (torch.rand(n, generator=gen) - 0.5) * 2 * np.deg2rad(12)
    scale = 1 + (torch.rand(n, generator=gen) - 0.5) * 0.2
    tx = (torch.rand(n, generator=gen) - 0.5) * 0.2
    ty = (torch.rand(n, generator=gen) - 0.5) * 0.2
    cos, sin = torch.cos(angle) / scale, torch.sin(angle) / scale
    theta = torch.stack([torch.stack([cos, -sin, tx], 1), torch.stack([sin, cos, ty], 1)], 1)
    grid = F.affine_grid(theta, x.shape, align_corners=False)
    x = F.grid_sample(x, grid, padding_mode="border", align_corners=False)
    bright = 1 + (torch.rand(n, 1, 1, 1, generator=gen) - 0.5) * 0.4
    return x * bright


class SignNet(nn.Module):
    """CNN: bāzes variants (batchnorm=False, dropout=0) vai uzlabots."""

    def __init__(self, widths=(32, 64, 128), dropout=0.0, batchnorm=False):
        super().__init__()
        layers, c_in = [], 3
        for c in widths:
            layers.append(nn.Conv2d(c_in, c, 3, padding=1))
            if batchnorm:
                layers.append(nn.BatchNorm2d(c))
            layers += [nn.ReLU(), nn.MaxPool2d(2)]
            c_in = c
        self.features = nn.Sequential(*layers)
        self.head = nn.Sequential(
            nn.Flatten(), nn.Dropout(dropout), nn.LazyLinear(256), nn.ReLU(),
            nn.Dropout(dropout), nn.Linear(256, NUM_CLASSES))

    def forward(self, x):
        return self.head(self.features(x))


def make_model(widths=(32, 64, 128), dropout=0.0, batchnorm=False, size=32):
    set_seed()
    model = SignNet(widths, dropout, batchnorm).to(DEVICE)
    model(torch.zeros(2, 3, size, size, device=DEVICE))  # inicializē LazyLinear
    return model


@torch.no_grad()
def predict(model, x_uint8, batch=512):
    model.eval()
    outs = []
    for i in range(0, len(x_uint8), batch):
        outs.append(F.softmax(model(normalize(x_uint8[i:i + batch]).to(DEVICE)), 1).cpu())
    return torch.cat(outs)


def train_epoch(model, opt, x, y, gen, batch=128, do_augment=False, class_weights=None):
    model.train()
    perm = torch.randperm(len(x), generator=gen)
    total_loss, correct = 0.0, 0
    w = class_weights.to(DEVICE) if class_weights is not None else None
    for i in range(0, len(x), batch):
        idx = perm[i:i + batch]
        xb = normalize(x[idx])
        if do_augment:
            xb = augment(xb, gen)
        xb, yb = xb.to(DEVICE), y[idx].to(DEVICE)
        out = model(xb)
        loss = F.cross_entropy(out, yb, weight=w)
        opt.zero_grad()
        loss.backward()
        opt.step()
        total_loss += loss.item() * len(idx)
        correct += (out.argmax(1) == yb).sum().item()
    return total_loss / len(x), correct / len(x)


def evaluate_split(model, x, y):
    probs = predict(model, x)
    loss = F.nll_loss(torch.log(probs + 1e-9), y).item()
    return loss, (probs.argmax(1) == y).float().mean().item()
