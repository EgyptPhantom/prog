"""A. Grafiskā vide: ātrs treniņš tiešraidē (testa kopu nelieto).

    python signs/peteris/live.py
"""
import matplotlib.pyplot as plt
import numpy as np
import torch

from common import (CLASS_NAMES, DEVICE, SEED, evaluate_split, get_gtsrb_data, load_images, make_model,
                    predict, set_seed, split_train_val, train_epoch)

EPOCHS = 6
SIZE = 32


def main():
    set_seed()
    train_df, _ = get_gtsrb_data()
    train_df, val_df = split_train_val(train_df)
    train_df = train_df.iloc[::8].reset_index(drop=True)   # katrs 8. attēls (dati sakārtoti pa klasēm)
    val_df = val_df.iloc[::4].reset_index(drop=True)
    print(f"Treniņam {len(train_df)}, validācijai {len(val_df)} attēli, ierīce: {DEVICE}")

    x_tr, y_tr = load_images(train_df, SIZE), torch.tensor(train_df["ClassId"].values)
    x_va, y_va = load_images(val_df, SIZE), torch.tensor(val_df["ClassId"].values)

    model = make_model(batchnorm=True, dropout=0.2)
    opt = torch.optim.Adam(model.parameters(), 1e-3)
    gen = torch.Generator().manual_seed(SEED)
    shown = np.random.RandomState(SEED).choice(len(val_df), 9, replace=False)

    plt.ion()
    fig = plt.figure(figsize=(12, 6.5))
    gs = fig.add_gridspec(3, 5)
    ax_loss, ax_acc = fig.add_subplot(gs[0:2, 0:2]), fig.add_subplot(gs[2, 0:2])
    axes = [fig.add_subplot(gs[i // 3, 2 + i % 3]) for i in range(9)]
    hist = {"tl": [], "vl": [], "ta": [], "va": []}

    def redraw(epoch):
        ax_loss.clear(); ax_acc.clear()
        ax_loss.plot(hist["tl"], "o-", label="treniņš"); ax_loss.plot(hist["vl"], "o-", label="validācija")
        ax_loss.set_title(f"Loss — epoha {epoch}/{EPOCHS}"); ax_loss.legend(); ax_loss.grid(alpha=.3)
        ax_acc.plot(hist["ta"], "o-"); ax_acc.plot(hist["va"], "o-")
        ax_acc.set_title(f"Validācijas precizitāte: {hist['va'][-1]:.1%}"); ax_acc.set_ylim(0, 1)
        ax_acc.set_xlabel("epoha"); ax_acc.grid(alpha=.3)
        probs = predict(model, x_va[shown])
        for ax, i, p in zip(axes, shown, probs):
            ax.clear(); ax.imshow(x_va[i].permute(1, 2, 0).numpy()); ax.set_xticks([]); ax.set_yticks([])
            guess, truth = int(p.argmax()), int(y_va[i])
            color = "green" if guess == truth else "red"
            for s in ax.spines.values():
                s.set_edgecolor(color); s.set_linewidth(4)
            ax.set_title(f"{CLASS_NAMES[guess][:22]}\n{p[guess]:.0%}", fontsize=8, color=color)
        fig.tight_layout()
        fig.canvas.draw_idle(); plt.pause(0.1)

    for epoch in range(1, EPOCHS + 1):
        tl, ta = train_epoch(model, opt, x_tr, y_tr, gen, do_augment=True)
        vl, va = evaluate_split(model, x_va, y_va)
        for k, v in zip(("tl", "vl", "ta", "va"), (tl, vl, ta, va)):
            hist[k].append(v)
        print(f"epoha {epoch}: loss {tl:.3f}/{vl:.3f}  acc {ta:.3f}/{va:.3f}")
        redraw(epoch)
    plt.ioff()
    plt.show()


if __name__ == "__main__":
    main()
