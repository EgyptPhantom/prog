"""Quick live training demo; uses a training subset and validation data only.

Run without arguments:
    python signs/martins_vaivods/live.py
"""
import matplotlib.pyplot as plt
import numpy as np
import torch

from common import (
    CLASS_NAMES,
    DEVICE,
    IMAGE_SIZE,
    SEED,
    evaluate_split,
    get_gtsrb_data,
    load_images,
    make_model,
    predict,
    set_seed,
    split_train_val,
    train_epoch,
)

EPOCHS = 4


def main():
    set_seed()
    train_df, _ = get_gtsrb_data()
    train_df, val_df = split_train_val(train_df, seed=SEED)
    train_df = train_df.iloc[::8].reset_index(drop=True)
    val_df = val_df.iloc[::4].reset_index(drop=True)
    print(
        f"Treniņam: {len(train_df)}, validācijai: {len(val_df)}, "
        f"ierīce: {DEVICE}"
    )

    x_train = load_images(train_df, IMAGE_SIZE)
    y_train = torch.tensor(train_df["ClassId"].to_numpy(), dtype=torch.long)
    x_val = load_images(val_df, IMAGE_SIZE)
    y_val = torch.tensor(val_df["ClassId"].to_numpy(), dtype=torch.long)
    if len(val_df) < 9:
        raise ValueError("Tiešraides skatam vajadzīgi vismaz 9 validācijas attēli.")

    model = make_model(batchnorm=True, dropout=0.3)
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    generator = torch.Generator().manual_seed(SEED)
    shown = np.random.RandomState(SEED).choice(len(val_df), 9, replace=False)
    history = {"train_loss": [], "val_loss": [], "train_acc": [], "val_acc": []}

    plt.ion()
    figure = plt.figure(figsize=(13, 7))
    grid = figure.add_gridspec(3, 5)
    loss_axis = figure.add_subplot(grid[0:2, 0:2])
    accuracy_axis = figure.add_subplot(grid[2, 0:2])
    sign_axes = [figure.add_subplot(grid[i // 3, 2 + i % 3]) for i in range(9)]
    figure.suptitle("GTSRB modeļa mācīšanās tiešraidē")
    plt.show(block=False)

    for epoch in range(1, EPOCHS + 1):
        train_loss, train_acc = train_epoch(
            model, optimizer, x_train, y_train, generator, augment_data=True
        )
        val_loss, val_acc = evaluate_split(model, x_val, y_val)
        for key, value in zip(
            history,
            (train_loss, val_loss, train_acc, val_acc),
        ):
            history[key].append(value)
        print(
            f"Epoha {epoch}/{EPOCHS}: loss {train_loss:.3f}/{val_loss:.3f}, "
            f"accuracy {train_acc:.3f}/{val_acc:.3f}",
            flush=True,
        )

        loss_axis.clear()
        loss_axis.plot(history["train_loss"], "o-", label="treniņš")
        loss_axis.plot(history["val_loss"], "o-", label="validācija")
        loss_axis.set_title(f"Loss — epoha {epoch}/{EPOCHS}")
        loss_axis.set_xlabel("Epoha")
        loss_axis.legend()
        loss_axis.grid(alpha=0.3)

        accuracy_axis.clear()
        accuracy_axis.plot(history["train_acc"], "o-", label="treniņš")
        accuracy_axis.plot(history["val_acc"], "o-", label="validācija")
        accuracy_axis.set_title(f"Validācijas accuracy: {val_acc:.1%}")
        accuracy_axis.set_ylim(0, 1)
        accuracy_axis.set_xlabel("Epoha")
        accuracy_axis.grid(alpha=0.3)

        probabilities = predict(model, x_val[shown])
        for axis, index, probability in zip(sign_axes, shown, probabilities):
            axis.clear()
            axis.imshow(x_val[index].permute(1, 2, 0).numpy())
            axis.set_xticks([])
            axis.set_yticks([])
            predicted = int(probability.argmax())
            actual = int(y_val[index])
            confidence = float(probability[predicted])
            color = "green" if predicted == actual else "red"
            for spine in axis.spines.values():
                spine.set_edgecolor(color)
                spine.set_linewidth(4)
            axis.set_title(
                f"{CLASS_NAMES[predicted]}: {confidence:.0%}\n"
                f"īstā: {CLASS_NAMES[actual]}",
                fontsize=8,
                color=color,
            )

        figure.tight_layout()
        figure.canvas.draw_idle()
        plt.pause(0.1)

    plt.ioff()
    plt.show()


if __name__ == "__main__":
    main()
