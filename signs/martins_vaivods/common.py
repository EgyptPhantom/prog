"""Shared data, model, and training helpers for the GTSRB assignment."""
import random
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from load_data import CLASS_NAMES, DATA_DIR, NUM_CLASSES, get_gtsrb_data, split_train_val  # noqa: E402

SEED = 42
HERE = Path(__file__).resolve().parent
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
IMAGE_SIZE = 32

MEAN = torch.tensor([0.34, 0.31, 0.32]).view(1, 3, 1, 1)
STD = torch.tensor([0.27, 0.26, 0.27]).view(1, 3, 1, 1)


def set_seed(seed=SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def load_images(frame, size=IMAGE_SIZE, crop_roi=False):
    """Load a dataframe's images into a uint8 tensor shaped (N, 3, size, size)."""
    images = np.empty((len(frame), size, size, 3), dtype=np.uint8)
    resampling = getattr(Image, "Resampling", Image)
    for i, (_, row) in enumerate(frame.iterrows()):
        with Image.open(DATA_DIR / row["Path"]) as source:
            image = source.convert("RGB")
            if crop_roi:
                width, height = image.size
                left = max(0, min(int(row["Roi.X1"]), width - 1))
                top = max(0, min(int(row["Roi.Y1"]), height - 1))
                right = max(left + 1, min(int(row["Roi.X2"]) + 1, width))
                bottom = max(top + 1, min(int(row["Roi.Y2"]) + 1, height))
                image = image.crop((left, top, right, bottom))
            image = image.resize((size, size), resampling.BILINEAR)
            images[i] = np.asarray(image, dtype=np.uint8)
    return torch.from_numpy(images).permute(0, 3, 1, 2).contiguous()


def normalize(images):
    return (images - MEAN) / STD


def augment(images, generator):
    """Apply mild geometric and brightness changes; never mirror traffic signs."""
    count = len(images)
    angles = (torch.rand(count, generator=generator) - 0.5) * np.deg2rad(20)
    scales = 1 + (torch.rand(count, generator=generator) - 0.5) * 0.2
    tx = (torch.rand(count, generator=generator) - 0.5) * 0.16
    ty = (torch.rand(count, generator=generator) - 0.5) * 0.16
    cosine, sine = torch.cos(angles) / scales, torch.sin(angles) / scales
    theta = torch.stack(
        (
            torch.stack((cosine, -sine, tx), dim=1),
            torch.stack((sine, cosine, ty), dim=1),
        ),
        dim=1,
    )
    grid = F.affine_grid(theta, images.shape, align_corners=False)
    images = F.grid_sample(
        images, grid, padding_mode="border", align_corners=False
    )
    brightness = 1 + (torch.rand(count, 1, 1, 1, generator=generator) - 0.5) * 0.3
    return (images * brightness).clamp(0, 1)


class SignNet(nn.Module):
    """Three-layer CNN trained from scratch."""

    def __init__(self, batchnorm=False, dropout=0.0):
        super().__init__()
        layers = []
        input_channels = 3
        for output_channels in (32, 64, 128):
            layers.append(nn.Conv2d(input_channels, output_channels, 3, padding=1))
            if batchnorm:
                layers.append(nn.BatchNorm2d(output_channels))
            layers.extend((nn.ReLU(inplace=True), nn.MaxPool2d(2)))
            input_channels = output_channels
        self.features = nn.Sequential(*layers)
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Dropout(dropout),
            nn.Linear(128 * 4 * 4, 256),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout),
            nn.Linear(256, NUM_CLASSES),
        )

    def forward(self, images):
        return self.classifier(self.features(images))


def make_model(batchnorm=False, dropout=0.0):
    set_seed()
    return SignNet(batchnorm=batchnorm, dropout=dropout).to(DEVICE)


def train_epoch(
    model,
    optimizer,
    images,
    labels,
    generator,
    augment_data=False,
    class_weights=None,
    batch_size=128,
):
    model.train()
    order = torch.randperm(len(images), generator=generator)
    total_loss = 0.0
    correct = 0
    weights = class_weights.to(DEVICE) if class_weights is not None else None

    for start in range(0, len(images), batch_size):
        indices = order[start : start + batch_size]
        batch = images[indices].float() / 255.0
        if augment_data:
            batch = augment(batch, generator)
        batch = normalize(batch).to(DEVICE)
        targets = labels[indices].to(DEVICE)

        logits = model(batch)
        loss = F.cross_entropy(logits, targets, weight=weights)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()

        total_loss += loss.item() * len(indices)
        correct += (logits.argmax(dim=1) == targets).sum().item()

    return total_loss / len(images), correct / len(images)


@torch.no_grad()
def predict(model, images, batch_size=256):
    model.eval()
    probabilities = []
    for start in range(0, len(images), batch_size):
        batch = images[start : start + batch_size].float() / 255.0
        logits = model(normalize(batch).to(DEVICE))
        probabilities.append(torch.softmax(logits, dim=1).cpu())
    return torch.cat(probabilities, dim=0)


def evaluate_split(model, images, labels, batch_size=256):
    model.eval()
    total_loss = 0.0
    correct = 0
    with torch.no_grad():
        for start in range(0, len(images), batch_size):
            batch = images[start : start + batch_size].float() / 255.0
            targets = labels[start : start + batch_size].to(DEVICE)
            logits = model(normalize(batch).to(DEVICE))
            total_loss += F.cross_entropy(logits, targets, reduction="sum").item()
            correct += (logits.argmax(dim=1) == targets).sum().item()
    return total_loss / len(images), correct / len(images)
