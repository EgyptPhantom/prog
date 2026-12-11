"""Shared GTSRB utilities for the Daniels assignment."""
from __future__ import annotations
import random
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.utils.data import Dataset
from PIL import Image, ImageEnhance

SEED = 42
IMAGE_SIZE = 32
NUM_CLASSES = 43

def seed_everything(seed: int = SEED) -> None:
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    if torch.cuda.is_available(): torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False

def load_arrays(frame, data_dir: Path, size: int = IMAGE_SIZE):
    xs = np.empty((len(frame), 3, size, size), dtype=np.float32)
    ys = frame["ClassId"].to_numpy(dtype=np.int64, copy=True)
    paths = frame["Path"].tolist()
    for i, rel in enumerate(paths):
        with Image.open(data_dir / rel) as image:
            image = image.convert("RGB").resize((size, size), Image.Resampling.BILINEAR)
            xs[i] = np.asarray(image, dtype=np.float32).transpose(2, 0, 1) / 255.0
    return torch.from_numpy(xs), torch.from_numpy(ys), paths

class SignDataset(Dataset):
    def __init__(self, images, labels, augment=False):
        self.images, self.labels, self.augment = images, labels, augment
    def __len__(self): return len(self.labels)
    def __getitem__(self, index):
        x = self.images[index]
        if self.augment:
            # Neliela rotācija, nobīde un mēroga maiņa; spoguļošana netiek izmantota.
            angle = random.uniform(-12, 12) * np.pi / 180
            scale = random.uniform(0.90, 1.10)
            tx, ty = random.uniform(-0.08, 0.08), random.uniform(-0.08, 0.08)
            c, s = np.cos(angle) / scale, np.sin(angle) / scale
            theta = torch.tensor([[c, -s, tx], [s, c, ty]], dtype=x.dtype)
            grid = nn.functional.affine_grid(theta.unsqueeze(0), (1, *x.shape), align_corners=False)
            x = nn.functional.grid_sample(x.unsqueeze(0), grid, padding_mode="border", align_corners=False)[0]
            x = (x * random.uniform(0.85, 1.15)).clamp(0, 1)
        return x, self.labels[index]

class SignCNN(nn.Module):
    def __init__(self, batch_norm=True, dropout=0.25):
        super().__init__()
        def block(cin, cout, pool=True):
            layers = [nn.Conv2d(cin, cout, 3, padding=1, bias=not batch_norm)]
            if batch_norm: layers.append(nn.BatchNorm2d(cout))
            layers.append(nn.ReLU(inplace=True))
            if pool: layers.append(nn.MaxPool2d(2))
            return layers
        self.features = nn.Sequential(*block(3, 32), *block(32, 64), *block(64, 128, pool=False))
        self.pool = nn.AdaptiveAvgPool2d((4, 4))
        self.classifier = nn.Sequential(nn.Flatten(), nn.Linear(128 * 16, 256), nn.ReLU(inplace=True), nn.Dropout(dropout), nn.Linear(256, NUM_CLASSES))
    def forward(self, x): return self.classifier(self.pool(self.features(x)))

