"""Grafiskā vide: ātrs treniņš, kuru var vērot logā.  Palaišana: python live.py"""
import time

import matplotlib

if matplotlib.get_backend().lower() != "agg":
    matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
import torch

from common import (CLASS_NAMES, DEVICE, SignNet, get_gtsrb_data, load_images, predict, seed_everything,
                    split_train_val, train_epoch, validate)

EPOCHS = 10


def main():
    start = time.time()
    seed_everything()
    fig = plt.figure(figsize=(13, 8))
    grid = fig.add_gridspec(3, 5, width_ratios=[2.2, 0.2, 1, 1, 1])
    ax_loss, ax_acc = fig.add_subplot(grid[:2, 0]), fig.add_subplot(grid[2, 0])
    sign_axes = [fig.add_subplot(grid[r, c]) for r in range(3) for c in (2, 3, 4)]
    for ax in sign_axes:
        ax.axis("off")
    status = fig.suptitle("Ielādē attēlus...")
    fig.subplots_adjust(left=0.06, right=0.98, top=0.9, bottom=0.07, hspace=0.7, wspace=0.3)
    plt.show(block=False)
    plt.pause(0.2)

    train_df, _ = get_gtsrb_data()  # testa kopu šeit nelieto
    train_df, val_df = split_train_val(train_df)
    x, y = load_images(train_df.iloc[::8], roi=True)
    vx, vy = load_images(val_df.iloc[::8], roi=True)
    shown = torch.linspace(0, len(vx) - 1, 9).long()  # 9 zīmes no dažādām klasēm

    model = SignNet(batchnorm=True).to(DEVICE)
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    rng = torch.Generator().manual_seed(42)
    losses, val_x, val_acc = [], [], []

    def draw(position, epoch):
        probs = predict(model, vx[shown])
        model.train()
        ax_loss.clear()
        ax_loss.plot([i for i, _ in losses], [v for _, v in losses], color="tab:blue")
        ax_loss.set_title("Treniņa loss (mazāk = labāk)")
        ax_loss.set_xlabel("epoha")
        ax_acc.clear()
        ax_acc.plot(val_x, val_acc, "o-", color="tab:green")
        ax_acc.set_title("Validācijas precizitāte, %")
        ax_acc.set_xlim(0, EPOCHS)
        ax_acc.set_ylim(0, 100)
        for ax, i, p in zip(sign_axes, shown.tolist(), probs):
            guess, truth = int(p.argmax()), int(vy[i])
            ax.clear()
            ax.imshow(vx[i].permute(1, 2, 0).numpy())
            ax.set_title(f"{short(guess)}\n{p[guess]:.0%}", fontsize=8)
            ax.set_xticks([])
            ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_color("green" if guess == truth else "red")
                spine.set_linewidth(4)
        accuracy = f"{val_acc[-1]:.1f} %" if val_acc else "..."
        status.set_text(f"Epoha {epoch}/{EPOCHS} ({position:.1f})   validācijas precizitāte: {accuracy}")
        plt.pause(0.05)

    for epoch in range(1, EPOCHS + 1):
        def on_batch(step, loss, epoch=epoch):
            position = epoch - 1 + step * 64 / len(x)
            losses.append((position, loss))
            if step % 5 == 0 and plt.fignum_exists(fig.number):
                draw(position, epoch)

        train_epoch(model, optimizer, x, y, rng, batch=64, on_batch=on_batch)
        if not plt.fignum_exists(fig.number):
            return  # logs aizvērts
        val_x.append(epoch)
        val_acc.append(validate(model, vx, vy)[1] * 100)
        draw(epoch, epoch)
        print(f"epoha {epoch}: validācijas precizitāte {val_acc[-1]:.1f} %")

    status.set_text(f"Gatavs! Validācijas precizitāte {val_acc[-1]:.1f} % (var aizvērt logu)")
    print(f"Laiks: {time.time() - start:.0f} s")
    plt.show()


def short(class_id):
    name = CLASS_NAMES[class_id]
    return name if len(name) <= 22 else name[:20] + "..."


if __name__ == "__main__":
    main()
