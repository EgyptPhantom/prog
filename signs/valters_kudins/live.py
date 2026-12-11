"""Grafiskā vide: ātrs treniņš tiešraidē.

    python live.py

Atveras logs, kurā redzams, kā modelis mācās: loss un validācijas precizitātes līknes, epohas numurs
un 9 validācijas zīmes ar modeļa minējumu (zaļš rāmītis - pareizi, sarkans - kļūda).
Ātrs paraugs: katrs 8. treniņa attēls un 10 epohas (~1 min). Testa kopa šeit netiek lietota,
un šie skaitļi eksperimentu tabulā nenonāk - pilnais treniņš ir train.py.
"""
import time

import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn.functional as F

from common import (BLUE, CLASS_NAMES, DEVICE, GREEN, INK_2, ORANGE, RED, SEED, augment,
                    build_model, channel_stats, get_gtsrb_data, load_images, normalize,
                    seed_everything, setup_style, split_train_val, to_tensor)

EPOCHS = 10
BATCH = 64
DRAW_EVERY = 20  # pārzīmē līknes ik pēc tik partijām
CFG = dict(size=32, roi=True, channels=[32, 64, 128], batchnorm=True, dropout=0.4,
           augment=True)


def short(c, n=20):
    name = CLASS_NAMES[c]
    return name if len(name) <= n else name[:n - 1] + "…"


class LiveWindow:
    def __init__(self):
        plt.ion()
        self.fig = plt.figure(figsize=(14, 8))
        self.fig.canvas.manager.set_window_title("Ceļa zīmes: treniņš tiešraidē")
        gs = self.fig.add_gridspec(2, 2, width_ratios=[1.3, 1], hspace=0.35, wspace=0.15,
                                   left=0.06, right=0.98, top=0.88, bottom=0.08)
        self.ax_loss = self.fig.add_subplot(gs[0, 0])
        self.ax_acc = self.fig.add_subplot(gs[1, 0])
        sub = gs[:, 1].subgridspec(3, 3, hspace=0.55, wspace=0.15)
        self.ax_img = [self.fig.add_subplot(sub[r, c]) for r in range(3) for c in range(3)]
        self.title = self.fig.suptitle("Ielādē attēlus ...", x=0.02, ha="left",
                                       fontsize=15, fontweight="bold")
        self.sub = self.fig.text(0.02, 0.915, "", fontsize=10, color=INK_2)
        self._setup_axes()
        plt.show(block=False)
        plt.pause(0.05)

    def _setup_axes(self):
        for ax in self.ax_img:
            ax.set_xticks([])
            ax.set_yticks([])
            ax.grid(False)

    def set_status(self, title, sub=""):
        self.title.set_text(title)
        self.sub.set_text(sub)
        plt.pause(0.001)

    def draw_curves(self, steps, step_loss, ep_x, val_loss, val_acc, epochs):
        a = self.ax_loss
        a.clear()
        if step_loss:
            k = 10
            smooth = np.convolve(step_loss, np.ones(k) / k, mode="valid") if len(step_loss) > k else step_loss
            a.plot(steps[len(steps) - len(smooth):], smooth, color=BLUE, lw=2, label="treniņa loss")
        if val_loss:
            a.plot(ep_x, val_loss, "o-", color=ORANGE, lw=2, ms=6, mec="white", label="validācijas loss")
        a.set_title("Loss")
        a.set_xlim(0, epochs)
        a.set_xlabel("Epoha")
        a.legend(loc="upper right")
        b = self.ax_acc
        b.clear()
        if val_acc:
            b.plot(ep_x, val_acc, "o-", color=ORANGE, lw=2, ms=6, mec="white")
            b.annotate(f"{val_acc[-1]:.1%}", (ep_x[-1], val_acc[-1]), textcoords="offset points",
                       xytext=(0, 9), ha="center", fontsize=10)
        b.set_title("Validācijas precizitāte")
        b.set_xlim(0, epochs)
        b.set_ylim(0, 1.05)
        b.yaxis.set_major_formatter(plt.matplotlib.ticker.PercentFormatter(1.0))
        b.set_xlabel("Epoha")
        plt.pause(0.001)

    def draw_signs(self, imgs, proba, labels):
        for ax, img, p, y in zip(self.ax_img, imgs, proba, labels):
            ax.clear()
            ax.imshow(img)
            ax.set_xticks([])
            ax.set_yticks([])
            top = np.argsort(-p)[:2]
            ok = top[0] == y
            for s in ax.spines.values():
                s.set_visible(True)
                s.set_color(GREEN if ok else RED)
                s.set_linewidth(5)
            ax.set_title(f"{'✔' if ok else '✘'} {short(top[0])}: {p[top[0]]:.0%}", fontsize=9,
                         fontweight="normal", pad=3)
            ax.set_xlabel("" if ok else f"īstā: {short(y)}", fontsize=8, color=INK_2)
        plt.pause(0.001)


def main():
    seed_everything(SEED)
    setup_style()
    win = LiveWindow()

    train_df, _ = get_gtsrb_data()
    tr_df, va_df = split_train_val(train_df)
    tr_df = tr_df.iloc[::8]        # katrs 8. attēls (dati sakārtoti pa klasēm, tāpēc ne pirmie N)
    va_df = va_df.iloc[::4]
    win.set_status("Ielādē attēlus ...", f"{len(tr_df)} treniņa + {len(va_df)} validācijas attēli")
    a_tr = load_images(tr_df, CFG["size"], CFG["roi"], verbose=False)
    a_va = load_images(va_df, CFG["size"], CFG["roi"], verbose=False)
    mean, std = channel_stats(a_tr)
    x_tr, x_va = to_tensor(a_tr), to_tensor(a_va)
    y_tr = torch.tensor(tr_df.ClassId.to_numpy(), device=DEVICE)
    y_va = torch.tensor(va_df.ClassId.to_numpy(), device=DEVICE)

    # 9 validācijas zīmes no dažādām klasēm
    rng = np.random.default_rng(SEED)
    classes = rng.choice(np.unique(va_df.ClassId), 9, replace=False)
    show = np.array([rng.choice(np.where(va_df.ClassId.to_numpy() == c)[0]) for c in classes])

    model = build_model(CFG)
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)
    gen = torch.Generator(device=DEVICE).manual_seed(SEED)

    def validate():
        model.eval()
        with torch.no_grad():
            out = model(normalize(x_va, mean, std))
            loss = F.cross_entropy(out, y_va).item()
            proba = F.softmax(out, 1)
            acc = (proba.argmax(1) == y_va).float().mean().item()
        return loss, acc, proba[show].cpu().numpy()

    steps, step_loss, ep_x, val_loss, val_acc = [], [], [], [], []
    _, acc0, p = validate()
    win.draw_signs(a_va[show], p, y_va[show].tolist())
    win.draw_curves(steps, step_loss, ep_x, val_loss, val_acc, EPOCHS)

    n = len(x_tr)
    nb = (n + BATCH - 1) // BATCH
    t0 = time.time()
    for epoch in range(1, EPOCHS + 1):
        model.train()
        perm = torch.randperm(n, device=DEVICE, generator=gen)
        for b, i in enumerate(range(0, n, BATCH)):
            idx = perm[i:i + BATCH]
            x = augment(normalize(x_tr[idx], mean, std), gen)
            loss = F.cross_entropy(model(x), y_tr[idx])
            opt.zero_grad()
            loss.backward()
            opt.step()
            steps.append(epoch - 1 + (b + 1) / nb)
            step_loss.append(loss.item())
            if b % DRAW_EVERY == 0:
                win.set_status(f"Epoha {epoch}/{EPOCHS}",
                               f"partija {b + 1}/{nb} · {len(tr_df)} treniņa attēli (katrs 8.) · "
                               f"{DEVICE.type.upper()} · {time.time() - t0:.0f} s")
                win.draw_curves(steps, step_loss, ep_x, val_loss, val_acc, EPOCHS)
        vl, va, p = validate()
        ep_x.append(epoch)
        val_loss.append(vl)
        val_acc.append(va)
        win.draw_curves(steps, step_loss, ep_x, val_loss, val_acc, EPOCHS)
        win.draw_signs(a_va[show], p, y_va[show].tolist())
        print(f"epoha {epoch}/{EPOCHS}: val loss {vl:.3f}, val acc {va:.2%}")

    win.set_status(f"Gatavs! Validācijas precizitāte {val_acc[-1]:.1%} pēc {EPOCHS} epohām",
                   f"sākumā (nejauši svari): {acc0:.1%} · {time.time() - t0:.0f} s · "
                   f"pilnais treniņš: python train.py · aizver logu, lai beigtu")
    plt.ioff()
    plt.show()


if __name__ == "__main__":
    main()
