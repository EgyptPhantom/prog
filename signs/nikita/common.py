"""Kopīgais kods: datu sagatavošana, CNN modeļi, augmentācija, treniņa cikls.

Visi attēli tiek ielādēti atmiņā kā uint8 masīvi (32×32 vai cits izmērs). Pirmajā reizē tos nolasa no PNG
un saglabā kešā signs/data/cache_*.npz (mape data/ ir .gitignore), nākamreiz ielāde aizņem dažas sekundes.
"""
import hashlib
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
SIGNS_DIR = HERE.parent
sys.path.insert(0, str(SIGNS_DIR))
from load_data import CLASS_NAMES, DATA_DIR, NUM_CLASSES, SEED, get_gtsrb_data, split_train_val  # noqa: E402,F401

CACHE_DIR = SIGNS_DIR / "data"
WEIGHTS_DIR = HERE / "weights"          # *.pt ir .gitignore
REPORT_DIR = HERE / "report"


def seed_everything(seed=SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def device():
    if torch.backends.mps.is_available():
        return torch.device("mps")
    if torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device("cpu")


# ---------------------------------------------------------------------------
# Dati
# ---------------------------------------------------------------------------

def load_image(path, size, roi=None, margin=0.1):
    """Nolasa attēlu, pēc izvēles izgriež zīmi pēc Roi (ar nelielu malu) un pārveido size×size."""
    with Image.open(DATA_DIR / path) as img:
        img = img.convert("RGB")
        if roi is not None:
            x1, y1, x2, y2 = roi
            mx, my = int((x2 - x1) * margin), int((y2 - y1) * margin)
            img = img.crop((max(0, x1 - mx), max(0, y1 - my), min(img.width, x2 + mx + 1),
                            min(img.height, y2 + my + 1)))
        return np.asarray(img.resize((size, size), Image.BILINEAR), dtype=np.uint8)


def images_array(df, size, use_roi):
    """Visi df attēli kā (N, size, size, 3) uint8 masīvs, ar kešu diskā."""
    CACHE_DIR.mkdir(exist_ok=True)
    digest = hashlib.sha1("\n".join(df["Path"]).encode()).hexdigest()[:12]   # hash() mainās starp palaišanām
    key = f"{len(df)}_{digest}_{size}_{int(use_roi)}"
    cache = CACHE_DIR / f"cache_{key}.npy"
    if cache.exists():
        return np.load(cache, allow_pickle=False)     # allow_pickle=False: kešs nevar izpildīt kodu
    started = time.time()
    rois = df[["Roi.X1", "Roi.Y1", "Roi.X2", "Roi.Y2"]].to_numpy() if use_roi else [None] * len(df)
    arr = np.stack([load_image(p, size, roi) for p, roi in zip(df["Path"], rois)])
    np.save(cache, arr)
    print(f"  ielādēti {len(df)} attēli ({size}×{size}, roi={use_roi}) {time.time() - started:.0f}s")
    return arr


def get_splits():
    """(train_df, val_df, test_df) — validācija dalīta pa sērijām, seed=42."""
    train_df, test_df = get_gtsrb_data()
    train_df, val_df = split_train_val(train_df, seed=SEED)
    return train_df, val_df, test_df


def to_tensor(arr, mean, std):
    x = torch.from_numpy(arr).permute(0, 3, 1, 2).float() / 255.0
    return (x - mean.view(1, 3, 1, 1)) / std.view(1, 3, 1, 1)


def channel_stats(arr):
    x = arr.reshape(-1, 3).astype(np.float32) / 255.0
    return torch.tensor(x.mean(0)), torch.tensor(x.std(0))


# ---------------------------------------------------------------------------
# Augmentācija (uz GPU, visai partijai). BEZ spoguļošanas: "pa labi" nedrīkst kļūt par "pa kreisi".
# ---------------------------------------------------------------------------

def augment(x, gen, max_rot=12.0, max_shift=0.1, scale=(0.9, 1.1), brightness=0.3):
    n = x.shape[0]
    dev = x.device
    rnd = lambda *shape: torch.rand(*shape, generator=gen).to(dev)
    angle = (rnd(n) * 2 - 1) * max_rot * np.pi / 180
    s = scale[0] + rnd(n) * (scale[1] - scale[0])
    tx, ty = (rnd(n) * 2 - 1) * max_shift, (rnd(n) * 2 - 1) * max_shift
    cos, sin = torch.cos(angle) / s, torch.sin(angle) / s
    theta = torch.stack([torch.stack([cos, -sin, tx], 1), torch.stack([sin, cos, ty], 1)], 1)
    grid = F.affine_grid(theta, x.shape, align_corners=False)
    x = F.grid_sample(x, grid, padding_mode="border", align_corners=False)
    b = 1 + (rnd(n, 1, 1, 1) * 2 - 1) * brightness            # kontrasts/gaišums
    c = (rnd(n, 1, 1, 1) * 2 - 1) * brightness
    return x * b + c


# ---------------------------------------------------------------------------
# Modeļi
# ---------------------------------------------------------------------------

class BaselineCNN(nn.Module):
    """Bāzes modelis: 2 konvolūcijas slāņi + pilnīgi savienots slānis."""

    def __init__(self, size=32, num_classes=NUM_CLASSES):
        super().__init__()
        self.conv1 = nn.Conv2d(3, 32, 3, padding=1)
        self.conv2 = nn.Conv2d(32, 64, 3, padding=1)
        self.fc1 = nn.Linear(64 * (size // 4) ** 2, 128)
        self.fc2 = nn.Linear(128, num_classes)

    def forward(self, x):
        x = F.max_pool2d(F.relu(self.conv1(x)), 2)
        x = F.max_pool2d(F.relu(self.conv2(x)), 2)
        return self.fc2(F.relu(self.fc1(x.flatten(1))))


class ImprovedCNN(nn.Module):
    """3 bloki (Conv-BN-ReLU ×2 + MaxPool) + Dropout + globālā vidējošana."""

    def __init__(self, size=32, num_classes=NUM_CLASSES, batchnorm=True, dropout=0.3, width=32):
        super().__init__()
        norm = (lambda c: nn.BatchNorm2d(c)) if batchnorm else (lambda c: nn.Identity())
        layers, cin = [], 3
        for cout in (width, width * 2, width * 4):
            layers += [nn.Conv2d(cin, cout, 3, padding=1), norm(cout), nn.ReLU(inplace=True),
                       nn.Conv2d(cout, cout, 3, padding=1), norm(cout), nn.ReLU(inplace=True),
                       nn.MaxPool2d(2), nn.Dropout(dropout / 2)]
            cin = cout
        self.features = nn.Sequential(*layers)
        self.conv1 = layers[0]                 # pirmais Conv2d — "filtru redzei"
        self.head = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Dropout(dropout),
                                  nn.Linear(cin, 256), nn.ReLU(inplace=True), nn.Dropout(dropout),
                                  nn.Linear(256, num_classes))

    def forward(self, x):
        return self.head(self.features(x))


def build_model(cfg):
    if cfg["model"] == "baseline":
        return BaselineCNN(cfg["size"])
    return ImprovedCNN(cfg["size"], batchnorm=cfg.get("batchnorm", True), dropout=cfg.get("dropout", 0.3))


def first_conv(model):
    return model.conv1


# ---------------------------------------------------------------------------
# Treniņš
# ---------------------------------------------------------------------------

def class_weights(labels):
    counts = np.bincount(labels, minlength=NUM_CLASSES).astype(np.float32)
    w = counts.sum() / (NUM_CLASSES * np.maximum(counts, 1))
    return torch.tensor(w)


@torch.no_grad()
def predict(model, x, batch=1024, dev=None):
    """Softmax varbūtības (N, 43) uz CPU."""
    dev = dev or next(model.parameters()).device
    model.eval()
    out = [F.softmax(model(x[i:i + batch].to(dev)), 1).cpu() for i in range(0, len(x), batch)]
    return torch.cat(out)


def train_model(cfg, xtr, ytr, xva, yva, on_epoch=None, log=print):
    """Trenē modeli pēc cfg. Atgriež (labākā modeļa svari pēc val acc, vēsture)."""
    seed_everything(cfg.get("seed", SEED))
    dev = device()
    model = build_model(cfg).to(dev)
    opt = torch.optim.Adam(model.parameters(), lr=cfg.get("lr", 1e-3), weight_decay=cfg.get("wd", 0.0))
    epochs = cfg["epochs"]
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=cfg.get("lr", 1e-3) * 3, epochs=epochs,
                                                steps_per_epoch=(len(xtr) + cfg["batch"] - 1) // cfg["batch"]) \
        if cfg.get("onecycle") else None
    weight = class_weights(ytr.numpy()).to(dev) if cfg.get("class_weights") else None
    gen = torch.Generator().manual_seed(cfg.get("seed", SEED))
    hist = {"train_loss": [], "train_acc": [], "val_loss": [], "val_acc": []}
    best_acc, best_state = -1.0, None
    xtr_d, ytr_d = xtr.to(dev), ytr.to(dev)
    for epoch in range(1, epochs + 1):
        started = time.time()
        model.train()
        perm = torch.randperm(len(xtr), generator=gen).to(dev)
        tot_loss = torch.zeros((), device=dev)          # summē uz GPU: .item() katrā solī ir lēns
        tot_ok = torch.zeros((), device=dev)
        for i in range(0, len(xtr), cfg["batch"]):
            idx = perm[i:i + cfg["batch"]]
            xb, yb = xtr_d[idx], ytr_d[idx]
            if cfg.get("augment"):
                xb = augment(xb, gen)
            logits = model(xb)
            loss = F.cross_entropy(logits, yb, weight=weight, label_smoothing=cfg.get("smoothing", 0.0))
            opt.zero_grad()
            loss.backward()
            opt.step()
            if sched:
                sched.step()
            tot_loss += loss.detach() * len(idx)
            tot_ok += (logits.argmax(1) == yb).sum()
        probs = predict(model, xva, dev=dev)
        val_loss = F.nll_loss(torch.log(probs.clamp_min(1e-9)), yva).item()
        val_acc = (probs.argmax(1) == yva).float().mean().item()
        hist["train_loss"].append(tot_loss.item() / len(xtr))
        hist["train_acc"].append(tot_ok.item() / len(xtr))
        hist["val_loss"].append(val_loss)
        hist["val_acc"].append(val_acc)
        if val_acc > best_acc:
            best_acc = val_acc
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        log(f"    epoha {epoch:>2}/{epochs}: loss {hist['train_loss'][-1]:.3f} / val {val_loss:.3f}, "
            f"acc {hist['train_acc'][-1]:.3f} / val {val_acc:.4f}  ({time.time() - started:.1f}s)")
        if on_epoch:
            on_epoch(epoch, model, hist, probs)
    hist["best_epoch"] = int(np.argmax(hist["val_acc"])) + 1
    hist["best_val_acc"] = best_acc
    return best_state, hist
