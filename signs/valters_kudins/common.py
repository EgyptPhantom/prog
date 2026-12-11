"""Kopīgās funkcijas failiem live.py, train.py un evaluate.py.

Šeit ir: ceļi, seed, attēlu ielāde (ar kešu), normalizācija, augmentācija un CNN modelis.
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

HERE = Path(__file__).resolve().parent
SIGNS_DIR = HERE.parent                      # uzdevuma mape signs/ ar load_data.py
sys.path.insert(0, str(SIGNS_DIR))
from load_data import (CLASS_NAMES, DATA_DIR, NUM_CLASSES,  # noqa: E402,F401
                       get_gtsrb_data, split_train_val)

SEED = 42
CACHE_DIR = HERE / "data"      # .gitignore: data/
MODEL_DIR = HERE / "models"    # .gitignore: *.pt
REPORT_DIR = HERE / "report"
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# Krāsas (vienota palete visiem grafikiem)
GREEN = "#008a17"
RED = "#ec4647"
BLUE = "#257de0"
ORANGE = "#f47230"
INK = "#191919"
INK_2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"


def seed_everything(seed=SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def setup_style():
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "font.family": ["Segoe UI", "DejaVu Sans", "sans-serif"],
        "font.size": 10,
        "text.color": INK,
        "axes.labelcolor": INK_2,
        "axes.edgecolor": AXIS,
        "axes.titlecolor": INK,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "axes.axisbelow": True,
        "xtick.color": INK_2,
        "ytick.color": INK_2,
        "legend.frameon": False,
        "figure.dpi": 100,
        "savefig.dpi": 130,
        "savefig.bbox": "tight",
        "savefig.facecolor": "white",
    })


# ---------------------------------------------------------------------------
# Attēlu ielāde
# ---------------------------------------------------------------------------
def load_images(df, size, roi, cache_name=None, verbose=True):
    """Ielādē attēlus kā uint8 masīvu (N, size, size, 3).

    roi=True: izgriež zīmi pēc Roi rāmīša (bez fona).
    cache_name: ja dots, rezultāts tiek saglabāts data/ mapē un nākamreiz nolasīts uzreiz.
    """
    cache = None
    if cache_name:
        cache = CACHE_DIR / f"{cache_name}_{size}_{'roi' if roi else 'full'}.npy"
        if cache.exists():
            arr = np.load(cache)
            if len(arr) == len(df):
                return arr
    out = np.empty((len(df), size, size, 3), dtype=np.uint8)
    boxes = df[["Roi.X1", "Roi.Y1", "Roi.X2", "Roi.Y2"]].to_numpy()
    for i, (path, box) in enumerate(zip(df["Path"], boxes)):
        if verbose and i % 2000 == 0:
            print(f"  ielādē attēlus {i}/{len(df)}", end="\r", flush=True)
        with Image.open(DATA_DIR / path) as im:
            im = im.convert("RGB")
            if roi:
                x1, y1, x2, y2 = box
                im = im.crop((x1, y1, x2 + 1, y2 + 1))
            out[i] = np.asarray(im.resize((size, size), Image.BILINEAR))
    if verbose:
        print(f"  ielādēti {len(df)} attēli ({size}x{size}, {'Roi' if roi else 'viss kadrs'})")
    if cache:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        np.save(cache, out)
    return out


def to_tensor(arr):
    """uint8 (N, H, W, 3) -> uint8 tensors (N, 3, H, W) uz GPU/CPU."""
    return torch.from_numpy(arr).permute(0, 3, 1, 2).contiguous().to(DEVICE)


def channel_stats(arr):
    x = arr.reshape(-1, 3).astype(np.float64) / 255
    return x.mean(0).tolist(), x.std(0).tolist()


def normalize(x_uint8, mean, std):
    m = torch.tensor(mean, device=x_uint8.device).view(1, 3, 1, 1)
    s = torch.tensor(std, device=x_uint8.device).view(1, 3, 1, 1)
    return (x_uint8.float() / 255 - m) / s


def augment(x, gen):
    """Nejauša pagriešana (±12°), mērogs (±10%), nobīde (±10%), spilgtums un kontrasts.

    Spoguļošanu neizmanto: "pa labi" kļūtu par "pa kreisi".
    Katram attēlam partijā ir savi nejaušie parametri (affine_grid uz GPU).
    """
    b = x.shape[0]

    def r(scale):
        return (torch.rand(b, device=x.device, generator=gen) * 2 - 1) * scale

    ang = r(math.radians(12))
    zoom = 1 + r(0.10)
    tx, ty = r(0.10), r(0.10)
    cos, sin = torch.cos(ang) / zoom, torch.sin(ang) / zoom
    theta = torch.stack([torch.stack([cos, -sin, tx], 1), torch.stack([sin, cos, ty], 1)], 1)
    grid = F.affine_grid(theta, list(x.shape), align_corners=False)
    x = F.grid_sample(x, grid, padding_mode="border", align_corners=False)
    contrast = (1 + r(0.3)).view(b, 1, 1, 1)
    bright = r(0.3).view(b, 1, 1, 1)
    return x * contrast + bright


# ---------------------------------------------------------------------------
# Modelis
# ---------------------------------------------------------------------------
class SignNet(nn.Module):
    """CNN: 3 bloki (Conv2D 3x3 -> [BatchNorm] -> ReLU -> MaxPool), tad 2 pilnīgi savienoti slāņi."""

    def __init__(self, size=32, channels=(32, 64, 128), batchnorm=False, dropout=0.0,
                 n_classes=NUM_CLASSES):
        super().__init__()
        layers, c_in = [], 3
        for c in channels:
            layers.append(nn.Conv2d(c_in, c, kernel_size=3, padding=1))
            if batchnorm:
                layers.append(nn.BatchNorm2d(c))
            layers += [nn.ReLU(inplace=True), nn.MaxPool2d(2)]
            c_in = c
        self.features = nn.Sequential(*layers)
        side = size // 2 ** len(channels)
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Dropout(dropout),
            nn.Linear(channels[-1] * side * side, 256),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout),
            nn.Linear(256, n_classes),
        )

    def forward(self, x):
        return self.classifier(self.features(x))

    def first_layer_maps(self, x):
        """Pirmā Conv2D bloka izeja (pēc ReLU, pirms MaxPool) - "filtru redze"."""
        for layer in self.features:
            if isinstance(layer, nn.MaxPool2d):
                return x
            x = layer(x)
        return x


def build_model(cfg):
    return SignNet(size=cfg["size"], channels=tuple(cfg["channels"]),
                   batchnorm=cfg["batchnorm"], dropout=cfg["dropout"]).to(DEVICE)


@torch.no_grad()
def predict_proba(model, x_uint8, mean, std, batch=1024):
    model.eval()
    out = []
    for i in range(0, len(x_uint8), batch):
        out.append(F.softmax(model(normalize(x_uint8[i:i + batch], mean, std)), 1))
    return torch.cat(out).cpu().numpy()


def load_checkpoint(path):
    ck = torch.load(path, map_location=DEVICE, weights_only=False)
    model = build_model(ck["cfg"])
    model.load_state_dict(ck["state"])
    model.eval()
    return model, ck
