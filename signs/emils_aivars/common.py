"""Kopīgās funkcijas ceļa zīmju klasifikācijai."""
import sys
import random
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from load_data import CLASS_NAMES, DATA_DIR, get_gtsrb_data, split_train_val

SEED = 42
SIZE = 32
DEVICE = torch.device('cuda' if torch.cuda.is_available() else
                      'mps' if torch.backends.mps.is_available() else 'cpu')


def seed_all():
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)


def read_images(df):
    images = np.empty((len(df), SIZE, SIZE, 3), dtype=np.uint8)
    for i, row in enumerate(df.itertuples(index=False)):
        with Image.open(DATA_DIR / row.Path) as im:
            images[i] = np.asarray(im.convert('RGB').resize((SIZE, SIZE), Image.Resampling.BILINEAR))
    x = torch.from_numpy(images).permute(0, 3, 1, 2).float().div_(255)
    return x, torch.tensor(df['ClassId'].to_numpy(), dtype=torch.long)


def loader(data, shuffle=False, batch=128):
    return DataLoader(TensorDataset(*data), batch_size=batch, shuffle=shuffle,
                      generator=torch.Generator().manual_seed(SEED))


class CNN(nn.Module):
    def __init__(self, bn=False, dropout=False):
        super().__init__()
        layers = []
        for a, b in [(3, 32), (32, 64), (64, 96)]:
            layers.append(nn.Conv2d(a, b, 3, padding=1))
            if bn:
                layers.append(nn.BatchNorm2d(b))
            layers.extend([nn.ReLU(), nn.MaxPool2d(2)])
        self.features = nn.Sequential(*layers)
        self.classifier = nn.Sequential(nn.Flatten(), nn.Linear(96 * 4 * 4, 128),
                                        nn.ReLU(), nn.Dropout(.35 if dropout else 0),
                                        nn.Linear(128, 43))

    def forward(self, x):
        return self.classifier(self.features(x))


def augment(x):
    # Nelielas nobīdes un spilgtuma izmaiņas, bez spoguļošanas.
    dx, dy = random.randint(-2, 2), random.randint(-2, 2)
    padded = torch.nn.functional.pad(x, (2, 2, 2, 2), mode='replicate')
    x = padded[:, :, 2+dy:2+dy+SIZE, 2+dx:2+dx+SIZE]
    return (x * random.uniform(.8, 1.2)).clamp(0, 1)


def epoch(model, batches, optimizer=None, use_aug=False):
    training = optimizer is not None
    model.train(training)
    loss_fn = nn.CrossEntropyLoss()
    total = correct = 0
    loss_sum = 0.0
    with torch.set_grad_enabled(training):
        for x, y in batches:
            if training and use_aug:
                x = augment(x)
            x, y = x.to(DEVICE), y.to(DEVICE)
            if training:
                optimizer.zero_grad()
            out = model(x)
            loss = loss_fn(out, y)
            if training:
                loss.backward()
                optimizer.step()
            total += len(y)
            loss_sum += loss.item() * len(y)
            correct += (out.argmax(1) == y).sum().item()
    return loss_sum / total, correct / total


@torch.no_grad()
def predict(model, data):
    model.eval()
    result = []
    for x, _ in loader(data, batch=256):
        result.append(model(x.to(DEVICE)).softmax(1).cpu())
    return torch.cat(result).numpy()
