"""Grafiskā vide: ātrs treniņš tiešraidē (1–2 minūtes).

    python signs/nikita/live.py

Logā: loss un validācijas precizitātes līkne, epohas numurs un 9 validācijas zīmes ar modeļa minējumu
(zaļš rāmītis — pareizi, sarkans — kļūda). Treniņam tiek ņemts katrs 8. attēls (train_df.iloc[::8]),
nevis pirmie N, jo dati ir sakārtoti pa klasēm. Testa kopa šeit netiek lietota.
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CLASS_NAMES, SEED, channel_stats, device, get_splits, images_array, to_tensor, train_model  # noqa: E402

CFG = dict(model="improved", size=32, roi=True, augment=True, batch=64, lr=1e-3, epochs=12, seed=SEED)
N_SHOW = 9


def main():
    plt.ion()
    fig = plt.figure(figsize=(14, 7.5))
    fig.canvas.manager.set_window_title("Ceļa zīmes — treniņš tiešraidē")
    grid = fig.add_gridspec(3, 5, width_ratios=[1.4, 1.4, 1, 1, 1])
    ax_loss = fig.add_subplot(grid[0:1, 0:2])
    ax_acc = fig.add_subplot(grid[1:3, 0:2])
    ax_img = [fig.add_subplot(grid[i // 3, 2 + i % 3]) for i in range(N_SHOW)]
    title = fig.suptitle("Ielādē datus… (pirmajā reizē ~30 s)", fontsize=14)
    for ax in ax_img:
        ax.axis("off")
    plt.show(block=False)
    plt.pause(0.1)

    train_df, val_df, _ = get_splits()
    train_df = train_df.iloc[::8].reset_index(drop=True)     # katrs 8. attēls — visas klases
    raw_tr = images_array(train_df, CFG["size"], CFG["roi"])
    raw_va = images_array(val_df, CFG["size"], CFG["roi"])
    mean, std = channel_stats(raw_tr)
    xtr, xva = to_tensor(raw_tr, mean, std), to_tensor(raw_va, mean, std)
    ytr = torch.tensor(train_df["ClassId"].to_numpy())
    yva = torch.tensor(val_df["ClassId"].to_numpy())
    show = np.random.default_rng(SEED).choice(len(val_df), N_SHOW, replace=False)
    title.set_text(f"Treniņš: {len(train_df)} attēli (katrs 8.), validācija: {len(val_df)}, ierīce: {device()}")
    plt.pause(0.05)

    def on_epoch(epoch, model, hist, probs):
        ep = range(1, epoch + 1)
        ax_loss.clear()
        ax_loss.plot(ep, hist["train_loss"], "o-", label="treniņš")
        ax_loss.plot(ep, hist["val_loss"], "o-", label="validācija")
        ax_loss.set_title("Loss")
        ax_loss.legend(fontsize=8)
        ax_loss.grid(alpha=0.3)
        ax_acc.clear()
        ax_acc.plot(ep, hist["val_acc"], "o-", color="C2", label="validācija")
        ax_acc.plot(ep, hist["train_acc"], "--", color="C1", label="treniņš")
        ax_acc.set_ylim(0, 1)
        ax_acc.set_xlabel("epoha")
        ax_acc.set_title(f"Precizitāte: val {hist['val_acc'][-1]:.1%}")
        ax_acc.legend(fontsize=8, loc="lower right")
        ax_acc.grid(alpha=0.3)
        for ax, i in zip(ax_img, show):
            ax.clear()
            ax.imshow(raw_va[i])
            p = probs[i]
            guess = int(p.argmax())
            ok = guess == int(yva[i])
            ax.set_title(f"{CLASS_NAMES[guess][:20]}\n{float(p[guess]):.0%}", fontsize=8,
                         color="green" if ok else "red")
            for side in ax.spines.values():
                side.set_edgecolor("green" if ok else "red")
                side.set_linewidth(4)
            ax.set_xticks([])
            ax.set_yticks([])
        title.set_text(f"Epoha {epoch}/{CFG['epochs']} — val precizitāte {hist['val_acc'][-1]:.1%}")
        fig.canvas.draw_idle()
        plt.pause(0.05)

    train_model(CFG, xtr, ytr, xva, yva, on_epoch=on_epoch)
    title.set_text(title.get_text() + "  ✓ gatavs (aizver logu)")
    plt.ioff()
    plt.show()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    main()
