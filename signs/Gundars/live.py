"""Grafiskā vide: ātrs treniņš tiešraidē (1–2 minūtes).

    python signs/Gundars/live.py

Trenē uz katra 8. treniņa attēla (train_df.iloc[::8]) un rāda, kā modelis mācās:
loss un validācijas precizitātes līknes, epohas numuru un 9 validācijas zīmes ar modeļa
minējumu un pārliecību (zaļš rāmītis — pareizi, sarkans — kļūda).
Testa kopu šeit nelieto, un šie skaitļi nav eksperimentu tabulā.
"""
import time

import matplotlib.pyplot as plt
import numpy as np
import torch

from common import (ARTIFACTS, CLASS_NAMES, IMAGE_SIZE, SEED, SignNet, channel_stats, evaluate_loss_acc,
                    get_gtsrb_data, predict, seed_everything, split_train_val, to_array, to_tensor,
                    train_epoch)

EPOCHS = 8
EVERY = 8        # katrs 8. treniņa attēls
VAL_EVERY = 3    # katrs 3. validācijas attēls, lai epohas beigu pārbaude būtu ātra
SHOW = 9


def subset(name, frame, step):
    """Ņem gatavo kešu no train.py, ja tāds ir, citādi nolasa tikai vajadzīgos attēlus."""
    cache = ARTIFACTS / f"{name}_roi_{IMAGE_SIZE}.npz"
    if cache.exists():
        data = np.load(cache)
        return data["x"][::step], data["y"][::step]
    print(f"Nolasa {name} attēlus ({len(frame) // step}) ...", flush=True)
    return to_array(frame.iloc[::step], use_roi=True)


def main():
    seed_everything(SEED)
    train_df, _ = get_gtsrb_data()          # testa daļu neizmanto
    train_df, val_df = split_train_val(train_df)
    x_tr_raw, y_tr = subset("train", train_df, EVERY)
    x_va_raw, y_va = subset("val", val_df, VAL_EVERY)
    mean, std = channel_stats(x_tr_raw)
    x_tr, x_va = to_tensor(x_tr_raw, mean, std), to_tensor(x_va_raw, mean, std)
    y_tr, y_va = torch.from_numpy(y_tr), torch.from_numpy(y_va)

    # 9 validācijas zīmes no dažādām klasēm
    rng = np.random.default_rng(SEED)
    classes = rng.choice(np.unique(y_va.numpy()), SHOW, replace=False)
    shown = np.array([rng.choice(np.flatnonzero(y_va.numpy() == c)) for c in classes])

    model = SignNet(small=False, batch_norm=True, dropout=0.3)
    optimizer = torch.optim.Adam(model.parameters(), lr=2e-3)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=EPOCHS)
    generator = torch.Generator().manual_seed(SEED)

    # ---------------- logs
    plt.ion()
    fig = plt.figure(figsize=(14, 8))
    fig.canvas.manager.set_window_title("GTSRB — modelis mācās")
    grid = fig.add_gridspec(3, 5, width_ratios=[1.6, 1.6, 1, 1, 1], hspace=0.55, wspace=0.35)
    ax_loss = fig.add_subplot(grid[:, 0])
    ax_acc = fig.add_subplot(grid[:, 1])
    sign_axes = [fig.add_subplot(grid[i // 3, 2 + i % 3]) for i in range(SHOW)]
    batches_per_epoch = int(np.ceil(len(y_tr) / 128))
    batch_x, batch_loss, epoch_x, val_loss, val_acc = [], [], [0], [], []
    state = {"epoch": 0, "start": time.time()}

    def draw_curves():
        ax_loss.clear()
        ax_loss.plot(batch_x, batch_loss, color="tab:blue", alpha=0.6, label="Treniņš (partija)")
        if val_loss:
            ax_loss.plot(epoch_x, val_loss, "o-", color="tab:orange", label="Validācija")
        ax_loss.set(title="Loss", xlabel="Epoha", ylabel="Cross-entropy")
        ax_loss.set_yscale("log")
        ax_loss.legend(loc="upper right", fontsize=9)
        ax_loss.grid(alpha=0.3)
        ax_acc.clear()
        if val_acc:
            ax_acc.plot(epoch_x, np.array(val_acc) * 100, "o-", color="tab:green")
            ax_acc.annotate(f"{val_acc[-1] * 100:.1f}%", (epoch_x[-1], val_acc[-1] * 100),
                            textcoords="offset points", xytext=(-10, 8), fontsize=10, fontweight="bold")
        ax_acc.set(title="Validācijas precizitāte", xlabel="Epoha", ylabel="%", xlim=(-0.2, EPOCHS + 0.3),
                   ylim=(0, 100))
        ax_acc.grid(alpha=0.3)

    def draw_signs():
        probs = predict(model, x_va[shown])
        for ax, i, p in zip(sign_axes, shown, probs):
            ax.clear()
            ax.imshow(x_va_raw[i].transpose(1, 2, 0), interpolation="nearest")
            ax.set_xticks([]), ax.set_yticks([])
            guess, truth = int(p.argmax()), int(y_va[i])
            color = "green" if guess == truth else "red"
            for spine in ax.spines.values():
                spine.set(color=color, linewidth=5)
            ax.set_title(f"{CLASS_NAMES[guess]}\n{p[guess] * 100:.0f}%", fontsize=8, color=color)
            if guess != truth:
                ax.set_xlabel(f"īstā: {CLASS_NAMES[truth]}", fontsize=7)

    def refresh(status):
        fig.suptitle(f"Epoha {state['epoch']}/{EPOCHS}   |   {status}   |   "
                     f"{len(y_tr)} treniņa, {len(y_va)} validācijas attēli   |   {time.time() - state['start']:.0f} s",
                     fontsize=12)
        fig.canvas.draw_idle()
        plt.pause(0.001)

    def on_batch(step, loss, _acc):
        batch_x.append(state["epoch"] + (step + 1) / batches_per_epoch)
        batch_loss.append(loss)
        if step % 5 == 0:
            draw_curves()
            refresh("trenējas ...")
        if not plt.fignum_exists(fig.number):
            raise KeyboardInterrupt

    loss, acc = evaluate_loss_acc(model, x_va, y_va)
    val_loss.append(loss), val_acc.append(acc)
    draw_curves(), draw_signs(), refresh("pirms treniņa")
    try:
        for epoch in range(1, EPOCHS + 1):
            state["epoch"] = epoch - 1
            # running loss sākas no jauna katrā epohā
            train_epoch(model, optimizer, x_tr, y_tr, generator, use_augment=False, on_batch=on_batch)
            scheduler.step()
            state["epoch"] = epoch
            loss, acc = evaluate_loss_acc(model, x_va, y_va)
            epoch_x.append(epoch), val_loss.append(loss), val_acc.append(acc)
            print(f"Epoha {epoch}/{EPOCHS}: validācijas loss {loss:.3f}, precizitāte {acc * 100:.1f}%", flush=True)
            draw_curves(), draw_signs()
            refresh(f"validācijas precizitāte {acc * 100:.1f}%")
    except KeyboardInterrupt:
        return

    refresh(f"gatavs — validācijas precizitāte {val_acc[-1] * 100:.1f}%")
    if plt.get_backend().lower() == "agg":     # bez ekrāna (piem., pārbaudei) saglabā attēlu
        ARTIFACTS.mkdir(exist_ok=True)
        fig.savefig(ARTIFACTS / "live_preview.png", dpi=90)
    else:
        plt.ioff()
        plt.show()


if __name__ == "__main__":
    main()
