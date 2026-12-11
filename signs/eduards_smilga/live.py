"""Neliels apmācības paraugs tiešraidē; aizver logu, lai beigtu programmu."""
from time import perf_counter


def main():
    start = perf_counter()
    import matplotlib.pyplot as plt
    plt.ion()
    fig = plt.figure(figsize=(10.5, 7.5), layout="constrained")
    fig.canvas.manager.set_window_title("GTSRB · Eduards Smilga")
    title = fig.suptitle("Sagatavoju treniņa un validācijas attēlus…")
    plt.show(block=False)
    plt.pause(0.05)
    print(f"Logs atvērts pēc {perf_counter()-start:.2f} s ({plt.get_backend()}).", flush=True)

    import torch
    from model import CLASS_NAMES, SEED, Images, get_gtsrb_data, make_model, setup, split_train_val
    from train import run_epoch
    device = setup()
    train_df, _ = get_gtsrb_data()
    train_df, val_df = split_train_val(train_df)
    train = Images(train_df.iloc[::8], True, device)
    val = Images(val_df.iloc[::8], True, device)
    # Vienas un tās pašas deviņas dažādu klašu zīmes visās epohās.
    val_rows = val_df.iloc[::8].reset_index(drop=True)
    ids = val_rows.sample(frac=1, random_state=SEED).drop_duplicates("ClassId").index[:9]
    pick = torch.tensor(ids.to_numpy(), device=device)
    net = make_model({"architecture": "improved"}, device)
    optimizer = torch.optim.AdamW(net.parameters(), lr=0.0015)
    train_batches, val_batches = train.batches(128, shuffle=True), val.batches(256)
    grid = fig.add_gridspec(3, 5)
    loss_ax, acc_ax = fig.add_subplot(grid[:2, :2]), fig.add_subplot(grid[2, :2])
    panels = [fig.add_subplot(grid[r, c]) for r in range(3) for c in range(2, 5)]
    for ax, image in zip(panels, val.rgb[pick].cpu().numpy()):
        ax.imshow(image)
        ax.set(xticks=[], yticks=[])
    train_loss, val_loss, accuracy = [], [], []
    for epoch in range(1, 7):
        if not plt.fignum_exists(fig.number):
            return
        t = run_epoch(net, train, train_batches, optimizer)
        v = run_epoch(net, val, val_batches)
        train_loss.append(t["loss"])
        val_loss.append(v["loss"])
        accuracy.append(v["accuracy"])
        for ax in (loss_ax, acc_ax):
            ax.clear()
        epochs = range(1, epoch+1)
        loss_ax.plot(epochs, train_loss, ".-", label="Treniņš")
        loss_ax.plot(epochs, val_loss, ".-", label="Validācija")
        loss_ax.set(title="Zudums", xlabel="Epoha")
        loss_ax.legend()
        acc_ax.plot(epochs, accuracy, ".-", color="#196c53")
        acc_ax.set(title="Validācijas precizitāte", xlabel="Epoha", ylim=(0, 1.03))
        with torch.no_grad():
            x, y = val.batch(pick)
            conf, predicted = net(x).softmax(1).max(1)
        for ax, guess, prob, actual in zip(panels, predicted.tolist(), conf.tolist(), y.tolist()):
            ax.set_xlabel(f"{CLASS_NAMES[guess]}\n{prob:.0%}", fontsize=8, wrap=True)
            for spine in ax.spines.values():
                spine.set_color("#158452" if guess == actual else "#c9323c")
                spine.set_linewidth(3)
        title.set_text(f"Epoha {epoch}/6 · validācijas precizitāte {accuracy[-1]:.1%}")
        fig.canvas.draw_idle()
        plt.pause(0.03)
        print(f"Epoha {epoch}/6, precizitāte {v['accuracy']:.3f}", flush=True)
    elapsed = perf_counter()-start
    title.set_text(f"Epoha 6/6 · pabeigts {elapsed:.1f} s · validācija {accuracy[-1]:.1%}")
    fig.canvas.draw_idle()
    print(f"Paraugs pabeigts {elapsed:.1f} s · {device} · {len(train_df.iloc[::8])} attēli.", flush=True)
    plt.ioff()
    plt.show()


if __name__ == "__main__":
    main()
