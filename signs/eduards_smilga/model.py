"""Kopīga attēlu sagatavošana un divi no nulles apmācāmi tīkli."""
import hashlib
import json
import random
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from PIL import Image
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from load_data import CLASS_NAMES, DATA_DIR, get_gtsrb_data, split_train_val

HERE = Path(__file__).resolve().parent
REPORT = HERE / "report"
SEED = 42
SIZE = 32


def setup():
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    torch.set_num_threads(4)
    if torch.backends.mps.is_available():
        torch.mps.manual_seed(SEED)
        return torch.device("mps")
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def atomic_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def cached_images(frame, roi=False):
    # Secība un ROI ietilpst atslēgā: apakškopa nevar paņemt citas rindas masīvu.
    cols = ["Path", "Roi.X1", "Roi.Y1", "Roi.X2", "Roi.Y2"]
    key = hashlib.sha256(frame[cols].to_csv(index=False).encode()).hexdigest()[:16]
    path = DATA_DIR.parent / f"eduards_rgb{SIZE}_roi{int(roi)}_{key}.npy"
    if not path.exists():
        images = np.empty((len(frame), SIZE, SIZE, 3), dtype=np.uint8)
        for i, (name, x1, y1, x2, y2) in enumerate(frame[cols].itertuples(index=False, name=None)):
            with Image.open(DATA_DIR / name) as original:
                image = original.convert("RGB")
                if roi:
                    image = image.crop((x1, y1, x2+1, y2+1))
                images[i] = image.resize((SIZE, SIZE), Image.Resampling.BILINEAR)
        # Vienlaikus palaists live.py nekad nenolasīs daļēji uzrakstītu kešu.
        with NamedTemporaryFile(dir=path.parent, suffix=".npy", delete=False) as tmp:
            np.save(tmp, images)
        Path(tmp.name).replace(path)
    return np.load(path)


class Images:
    def __init__(self, frame, roi, device):
        self.rgb = torch.from_numpy(cached_images(frame, roi)).to(device)
        self.labels = torch.from_numpy(frame["ClassId"].to_numpy(dtype=np.int64, copy=True)).to(device)

    def batches(self, size, shuffle=False):
        generator = torch.Generator().manual_seed(SEED)
        return DataLoader(range(len(self.labels)), batch_size=size, shuffle=shuffle,
                          generator=generator, num_workers=0)

    def batch(self, indices, augment=False):
        indices = indices.to(self.rgb.device)
        x = self.rgb[indices].permute(0, 3, 1, 2).float().div_(255)
        # Uzlabo lokālo kontrastu arī stipri noēnotās zīmēs, saglabājot krāsu atšķirības.
        mean = x.mean((1, 2, 3), keepdim=True)
        std = x.std((1, 2, 3), keepdim=True, unbiased=False).clamp_min(0.10)
        x = (x - mean) / std
        if augment:
            x = augment_batch(x)
        return x, self.labels[indices]


def augment_batch(x):
    # Katram treniņa kadram sava rotācija, nobīde, mērogs, kontrasts un spilgtums.
    # Bultas virzienam ir nozīme, tādēļ spoguļošanu nelietojam.
    count = len(x)
    params = torch.rand(count, 6, device=x.device) * 2 - 1
    angle = params[:, 0] * np.deg2rad(12.0)
    scale = 1 + 0.10 * params[:, 1]
    a, b = torch.cos(angle)*scale, torch.sin(angle)*scale
    theta = torch.stack((a, -b, 0.12*params[:, 2], b, a, 0.12*params[:, 3]), dim=1)
    grid = F.affine_grid(theta.reshape(-1, 2, 3), x.size(), align_corners=False)
    x = F.grid_sample(x, grid, padding_mode="border", align_corners=False)
    return x * (1 + 0.22*params[:, 4, None, None, None]) + 0.22*params[:, 5, None, None, None]


class BaselineCNN(nn.Module):
    def __init__(self):
        super().__init__()
        self.features = nn.Sequential(nn.Conv2d(3, 24, 5, padding=2), nn.ReLU(), nn.MaxPool2d(2),
                                      nn.Conv2d(24, 48, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2))
        self.output = nn.Sequential(nn.Flatten(), nn.Linear(48*8*8, 128), nn.ReLU(), nn.Linear(128, 43))

    def forward(self, x):
        return self.output(self.features(x))


class ImprovedCNN(nn.Module):
    def __init__(self):
        super().__init__()
        layers = []
        channels = 3
        for width in (32, 64, 128):
            layers.extend([nn.Conv2d(channels, width, 3, padding=1, bias=False),
                           nn.BatchNorm2d(width), nn.ReLU(), nn.MaxPool2d(2)])
            channels = width
        self.features = nn.Sequential(*layers)
        self.output = nn.Sequential(nn.Flatten(), nn.Linear(128*4*4, 192), nn.ReLU(),
                                    nn.Dropout(0.30), nn.Linear(192, len(CLASS_NAMES)))

    def forward(self, x):
        return self.output(self.features(x))


def make_model(cfg, device):
    network = BaselineCNN() if cfg["architecture"] == "baseline" else ImprovedCNN()
    return network.to(device, memory_format=torch.channels_last)
