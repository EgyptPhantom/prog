import random
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch.utils.data import Dataset
from torchvision import transforms

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from signs.load_data import CLASS_NAMES, DATA_DIR, NUM_CLASSES

SEED = 42
IMAGE_SIZE = 32


def seed_everything(seed=SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


class GtsrbDataset(Dataset):
    def __init__(self, dataframe, image_size=IMAGE_SIZE, roi=True, augment=False):
        self.dataframe = dataframe.reset_index(drop=True)
        self.image_size = image_size
        self.roi = roi
        self.augment = augment

        if augment:
            self.transform = transforms.Compose([
                transforms.RandomRotation(degrees=10),
                transforms.ColorJitter(brightness=0.25, contrast=0.25),
                transforms.RandomAffine(degrees=0, translate=(0.08, 0.08), scale=(0.92, 1.08)),
                transforms.Resize((image_size, image_size)),
                transforms.ToTensor(),
                transforms.Normalize((0.3337, 0.3064, 0.3171), (0.2672, 0.2564, 0.2629)),
            ])
        else:
            self.transform = transforms.Compose([
                transforms.Resize((image_size, image_size)),
                transforms.ToTensor(),
                transforms.Normalize((0.3337, 0.3064, 0.3171), (0.2672, 0.2564, 0.2629)),
            ])

    def __len__(self):
        return len(self.dataframe)

    def __getitem__(self, index):
        row = self.dataframe.iloc[index]
        with Image.open(DATA_DIR / row["Path"]).convert("RGB") as image:
            if self.roi:
                x1, y1, x2, y2 = int(row["Roi.X1"]), int(row["Roi.Y1"]), int(row["Roi.X2"]), int(row["Roi.Y2"])
                image = image.crop((x1, y1, x2 + 1, y2 + 1))
            image_tensor = self.transform(image)
        return image_tensor, int(row["ClassId"])


class TrafficSignCNN(torch.nn.Module):
    def __init__(self, dropout=0.25, batch_norm=True, channels=(64, 128, 256)):
        super().__init__()
        c1, c2, c3 = channels
        def conv_block(in_channels, out_channels):
            layers = [
                torch.nn.Conv2d(in_channels, out_channels, kernel_size=3, padding=1),
            ]
            if batch_norm:
                layers.append(torch.nn.BatchNorm2d(out_channels))
            layers.extend([torch.nn.ReLU(inplace=True),
                           torch.nn.Conv2d(out_channels, out_channels, kernel_size=3, padding=1)])
            if batch_norm:
                layers.append(torch.nn.BatchNorm2d(out_channels))
            layers.extend([torch.nn.ReLU(inplace=True),
                           torch.nn.MaxPool2d(2)])
            return torch.nn.Sequential(*layers)

        self.features = torch.nn.Sequential(
            conv_block(3, c1),
            conv_block(c1, c2),
            conv_block(c2, c3),
        )
        self.pool = torch.nn.AdaptiveAvgPool2d((2, 2))
        self.classifier = torch.nn.Sequential(
            torch.nn.Flatten(),
            torch.nn.Linear(c3 * 2 * 2, 512),
            torch.nn.ReLU(inplace=True),
            torch.nn.Dropout(dropout),
            torch.nn.Linear(512, NUM_CLASSES),
        )

    def forward(self, x):
        x = self.features(x)
        x = self.pool(x)
        return self.classifier(x)
