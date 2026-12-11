"""Evaluate the selected model on the test set and generate report/report.html.

Run after train.py:
    python signs/martins_vaivods/evaluate.py
"""
import html
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn.functional as F
from sklearn.metrics import confusion_matrix, f1_score

from common import (
    CLASS_NAMES,
    DATA_DIR,
    DEVICE,
    HERE,
    IMAGE_SIZE,
    NUM_CLASSES,
    SEED,
    get_gtsrb_data,
    load_images,
    make_model,
    normalize,
    predict,
)

REPORT = HERE / "report"


def save_figure(filename):
    plt.tight_layout()
    plt.savefig(REPORT / filename, dpi=120, bbox_inches="tight")
    plt.close()


def short_name(class_id, length=25):
    return CLASS_NAMES[int(class_id)][:length]


def unique_indices(candidates, excluded, limit):
    chosen = []
    for index in candidates:
        index = int(index)
        if index not in excluded and index not in chosen:
            chosen.append(index)
        if len(chosen) == limit:
            break
    return chosen


def confusion_explanation(actual, predicted):
    speed_classes = {0, 1, 2, 3, 4, 5, 7, 8}
    warning_classes = {11, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31}
    direction_classes = set(range(33, 41))
    if actual in speed_classes and predicted in speed_classes:
        return "Abām zīmēm ir līdzīga apļveida forma; mazā attēlā atšķirīgie cipari var saplūst."
    if actual in warning_classes and predicted in warning_classes:
        return "Abām zīmēm ir brīdinājuma trijstūra forma; mazais centrālais simbols var būt izplūdis."
    if actual in direction_classes and predicted in direction_classes:
        return "Abas zīmes norāda braukšanas virzienu; bultu atšķirība var būt grūti saskatāma."
    return (
        "Pārbaudi attēla asumu, apgaismojumu un zīmes redzamo daļu; "
        "šis ir iespējamais skaidrojums, kas jāpārbauda attēlā."
    )


def main():
    results_path = HERE / "results.json"
    weights_path = HERE / "best.pt"
    curves_path = HERE / "curves.json"
    for path in (results_path, weights_path, curves_path):
        if not path.exists():
            raise FileNotFoundError(f"Trūkst {path.name}; vispirms palaid train.py.")

    REPORT.mkdir(parents=True, exist_ok=True)
    training = json.loads(results_path.read_text(encoding="utf-8"))
    histories = json.loads(curves_path.read_text(encoding="utf-8"))
    best = training["best"]
    config = best["config"]

    train_df, test_df = get_gtsrb_data()
    model = make_model(
        batchnorm=config.get("batchnorm", False),
        dropout=config.get("dropout", 0.0),
    )
    state = torch.load(weights_path, map_location=DEVICE)
    model.load_state_dict(state)
    x_test = load_images(
        test_df,
        best.get("size", IMAGE_SIZE),
        crop_roi=config.get("roi", False),
    )
    y_test = torch.tensor(test_df["ClassId"].to_numpy(), dtype=torch.long)
    probabilities = predict(model, x_test)
    predictions = probabilities.argmax(dim=1)
    accuracy = (predictions == y_test).float().mean().item()
    macro_f1 = f1_score(y_test.numpy(), predictions.numpy(), average="macro")
    print(f"Testa accuracy: {accuracy:.4%}; macro F1: {macro_f1:.4f}")
    (HERE / "test_result.json").write_text(
        json.dumps(
            {
                "accuracy": accuracy,
                "macro_f1": macro_f1,
                "model": best["name"],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # 1. Training class distribution.
    counts = train_df["ClassId"].value_counts().reindex(range(NUM_CLASSES), fill_value=0)
    plt.figure(figsize=(11, 4))
    plt.bar(counts.index, counts.values, color="#4472c4")
    plt.xlabel("Klases ID")
    plt.ylabel("Treniņa attēlu skaits")
    plt.title("Treniņa klašu lielumi")
    plt.grid(alpha=0.25, axis="y")
    save_figure("class_sizes.png")

    # 2. One training sample from each class.
    rng = np.random.RandomState(SEED)
    figure, axes = plt.subplots(4, 11, figsize=(15, 6))
    for axis in axes.flat:
        axis.axis("off")
    for class_id in range(NUM_CLASSES):
        class_rows = train_df[train_df["ClassId"] == class_id]
        chosen = class_rows.iloc[rng.randint(len(class_rows))]
        image = plt.imread(DATA_DIR / chosen["Path"])
        axis = axes.flat[class_id]
        axis.imshow(image)
        axis.set_title(f"{class_id}: {short_name(class_id, 16)}", fontsize=7)
    save_figure("class_examples.png")

    # 3. Curves and a validation-loss minimum that can signal overfitting.
    history = histories[best["name"]]
    epochs = np.arange(1, len(history["val_loss"]) + 1)
    min_loss_epoch = int(np.argmin(history["val_loss"])) + 1
    figure, (loss_axis, accuracy_axis) = plt.subplots(1, 2, figsize=(11, 4))
    loss_axis.plot(epochs, history["train_loss"], "o-", label="treniņš")
    loss_axis.plot(epochs, history["val_loss"], "o-", label="validācija")
    loss_axis.axvline(min_loss_epoch, linestyle="--", color="gray")
    loss_axis.set_title(f"Loss; val minimums: {min_loss_epoch}. epoha")
    loss_axis.set_xlabel("Epoha")
    loss_axis.legend()
    loss_axis.grid(alpha=0.3)
    accuracy_axis.plot(epochs, history["train_acc"], "o-", label="treniņš")
    accuracy_axis.plot(epochs, history["val_acc"], "o-", label="validācija")
    accuracy_axis.set_title("Accuracy")
    accuracy_axis.set_xlabel("Epoha")
    accuracy_axis.set_ylim(0, 1)
    accuracy_axis.legend()
    accuracy_axis.grid(alpha=0.3)
    save_figure("training_curves.png")
    train_at_min = history["train_acc"][min_loss_epoch - 1]
    val_at_min = history["val_acc"][min_loss_epoch - 1]
    if min_loss_epoch < len(epochs):
        curve_summary = (
            f"Validācijas loss minimums ir {min_loss_epoch}. epohā. "
            f"Pēc tās pārbaudi, vai validācijas loss aug, kamēr treniņa loss krītas; "
            f"šī līkne var norādīt uz pārmācīšanos. Minimuma epohā accuracy bija "
            f"{train_at_min:.1%} treniņā un {val_at_min:.1%} validācijā."
        )
    else:
        curve_summary = (
            f"Validācijas loss minimums ir pēdējā, {min_loss_epoch}. epohā; "
            f"šajā treniņā pārmācīšanās sākums nav skaidri redzams. "
            f"Accuracy: {train_at_min:.1%} treniņā un {val_at_min:.1%} validācijā."
        )

    # 4. Test predictions, prioritizing dark and low-detail examples.
    pixels = x_test.float() / 255.0
    brightness = pixels.mean(dim=(1, 2, 3)).numpy()
    gray = pixels.mean(dim=1)
    laplacian = (
        -4 * gray
        + torch.roll(gray, 1, dims=1)
        + torch.roll(gray, -1, dims=1)
        + torch.roll(gray, 1, dims=2)
        + torch.roll(gray, -1, dims=2)
    )
    sharpness = laplacian.var(dim=(1, 2)).numpy()
    selected = unique_indices(np.argsort(brightness), set(), 4)
    selected += unique_indices(np.argsort(sharpness), set(selected), 4)
    selected += unique_indices(rng.permutation(len(test_df)), set(selected), 16 - len(selected))

    figure, axes = plt.subplots(4, 4, figsize=(11, 11))
    for slot, (axis, index) in enumerate(zip(axes.flat, selected)):
        sample = x_test[index].float().unsqueeze(0) / 255.0
        is_rotated_example = slot in (8, 12)
        if is_rotated_example:
            angle = np.deg2rad(9 if slot == 8 else -9)
            cosine, sine = np.cos(angle), np.sin(angle)
            theta = torch.tensor(
                [[[cosine, -sine, 0.0], [sine, cosine, 0.0]]],
                dtype=sample.dtype,
            )
            grid = F.affine_grid(theta, sample.shape, align_corners=False)
            sample = F.grid_sample(
                sample, grid, padding_mode="border", align_corners=False
            )
            with torch.no_grad():
                probability = torch.softmax(
                    model(normalize(sample).to(DEVICE)), dim=1
                )[0].cpu()
        else:
            probability = probabilities[index]
        top_two = probability.topk(2)
        actual = int(y_test[index])
        predicted = int(top_two.indices[0])
        color = "green" if predicted == actual else "red"
        axis.imshow(sample[0].permute(1, 2, 0).numpy())
        axis.set_xticks([])
        axis.set_yticks([])
        for spine in axis.spines.values():
            spine.set_edgecolor(color)
            spine.set_linewidth(3)
        axis.set_title(
            f"{short_name(predicted, 19)}: {top_two.values[0]:.0%}\n"
            f"{short_name(int(top_two.indices[1]), 19)}: {top_two.values[1]:.0%}"
            f"{' · slīps paraugs' if is_rotated_example else ''}",
            color=color,
            fontsize=8,
        )
    save_figure("prediction_grid.png")

    # 5. Confusion matrix and its most frequent off-diagonal pairs.
    matrix = confusion_matrix(y_test.numpy(), predictions.numpy(), labels=range(NUM_CLASSES))
    plt.figure(figsize=(9, 8))
    plt.imshow(np.log1p(matrix), cmap="Blues")
    plt.colorbar(label="log(1 + attēlu skaits)")
    plt.xticks(range(NUM_CLASSES), range(NUM_CLASSES), fontsize=6)
    plt.yticks(range(NUM_CLASSES), range(NUM_CLASSES), fontsize=6)
    plt.xlabel("Modeļa minētā klase")
    plt.ylabel("Īstā klase")
    plt.title("Testa kļūdu matrica")
    save_figure("confusion_matrix.png")
    off_diagonal = matrix.copy()
    np.fill_diagonal(off_diagonal, 0)
    pair_indices = np.argsort(off_diagonal, axis=None)[::-1][:5]
    pairs = []
    for flat_index in pair_indices:
        actual, predicted = np.unravel_index(flat_index, off_diagonal.shape)
        if off_diagonal[actual, predicted] > 0:
            pairs.append(
                f"{CLASS_NAMES[actual]} → {CLASS_NAMES[predicted]} "
                f"({off_diagonal[actual, predicted]} att.)"
            )

    # 6. First convolution's feature maps.
    stop_indices = (y_test == 14).nonzero(as_tuple=True)[0]
    feature_index = int(stop_indices[0]) if len(stop_indices) else 0
    with torch.no_grad():
        image = normalize((x_test[feature_index : feature_index + 1].float() / 255.0))
        feature_maps = model.features[0](image.to(DEVICE))[0].cpu()
    figure, axes = plt.subplots(1, 9, figsize=(14, 2.5))
    axes[0].imshow(x_test[feature_index].permute(1, 2, 0).numpy())
    axes[0].set_title("Ievades attēls", fontsize=8)
    for channel in range(8):
        axes[channel + 1].imshow(feature_maps[channel].numpy(), cmap="gray")
        axes[channel + 1].set_title(f"Filtrs {channel + 1}", fontsize=8)
    for axis in axes:
        axis.axis("off")
    save_figure("feature_maps.png")

    # 7. Three most confident incorrect predictions.
    wrong = (predictions != y_test).nonzero(as_tuple=True)[0]
    wrong_confidence = probabilities[wrong, predictions[wrong]]
    worst = wrong[torch.argsort(wrong_confidence, descending=True)[:3]].tolist()
    figure, axes = plt.subplots(1, max(1, len(worst)), figsize=(4 * max(1, len(worst)), 4))
    axes = np.atleast_1d(axes)
    error_details = []
    for axis, index in zip(axes, worst):
        actual = int(y_test[index])
        predicted = int(predictions[index])
        confidence = float(probabilities[index, predicted])
        axis.imshow(x_test[index].permute(1, 2, 0).numpy())
        axis.axis("off")
        axis.set_title(
            f"Īstā: {short_name(actual, 18)}\n"
            f"Minējums: {short_name(predicted, 18)} ({confidence:.1%})",
            fontsize=9,
        )
        error_details.append(
            {
                "path": str(test_df.iloc[index]["Path"]),
                "actual": CLASS_NAMES[actual],
                "predicted": CLASS_NAMES[predicted],
                "confidence": confidence,
                "explanation": confusion_explanation(actual, predicted),
            }
        )
    if not worst:
        axes[0].text(0.5, 0.5, "Testa kopā kļūdu nav.", ha="center", va="center")
        axes[0].axis("off")
    save_figure("worst_errors.png")

    # Report HTML; all graphics are stored beside it and use relative paths.
    experiment_rows = "".join(
        "<tr>"
        f"<td>{html.escape(row['name'])}</td>"
        f"<td>{row['val_acc']:.2%}</td>"
        f"<td>{row['best_epoch']}</td>"
        "</tr>"
        for row in training["results"]
    )
    pair_text = (
        "; ".join(html.escape(pair) for pair in pairs)
        if pairs
        else "Kļūdu pāru nav."
    )
    error_text = "".join(
        "<li>"
        f"<code>{html.escape(error['path'])}</code>: "
        f"īstā — {html.escape(error['actual'])}, "
        f"minējums — {html.escape(error['predicted'])} "
        f"({error['confidence']:.1%}). "
        f"{html.escape(error['explanation'])}"
        "</li>"
        for error in error_details
    )
    if not error_text:
        error_text = "<li>Testa kopā kļūdu nav, ko analizēt.</li>"

    figures = [
        (
            "class_sizes.png",
            "Treniņa klašu lielumi",
            f"Treniņa kopā vienā klasē ir no {counts.min()} līdz {counts.max()} attēliem. "
            "Skat. 1. att.; klašu nevienmērība pamato macro F1 lietošanu.",
        ),
        (
            "class_examples.png",
            "Piemērs no katras klases",
            "Skat. 2. att.; dažādas zīmes atšķiras pēc formas, krāsas un detaļu izmēra.",
        ),
        (
            "training_curves.png",
            "Treniņa un validācijas līknes",
            f"Skat. 3. att. {curve_summary}",
        ),
        (
            "prediction_grid.png",
            "Testa zīmju minēšanas režģis",
            "Skat. 4. att.; režģī iekļauti tumši un mazāk asi attēli, kā arī nejauši paraugi. "
            "Divi nejauši paraugi ir pagriezti vizualizācijai; šīs transformācijas nav iekļautas "
            "testa metrikās. Zaļš rāmis nozīmē pareizu minējumu, sarkans — kļūdu.",
        ),
        (
            "confusion_matrix.png",
            "Testa kļūdu matrica",
            f"Skat. 5. att. Biežākie sajaukto klašu pāri: {pair_text}",
        ),
        (
            "feature_maps.png",
            "Pirmā konvolūcijas slāņa filtri",
            "Skat. 6. att.; feature maps parāda, kur pirmā slāņa filtri reaģē uz attēla rakstiem. "
            "Aktivāciju izskats pats par sevi nenosaka filtra semantiku.",
        ),
        (
            "worst_errors.png",
            "Pārliecinošākās kļūdas",
            "Skat. 7. att. Iespējamie skaidrojumi ir hipotēzes, kas jāpārbauda, apskatot katru attēlu.",
        ),
    ]
    toc = "".join(
        f'<li><a href="#figure-{number}">{number}. att. '
        f"{html.escape(title)}</a></li>"
        for number, (_, title, _) in enumerate(figures, start=1)
    )
    figure_html = "".join(
        f'<section id="figure-{number}"><h2>{number}. att. '
        f"{html.escape(title)}</h2>"
        f'<img src="{filename}" alt="{html.escape(title)}">'
        f"<p>{summary}</p></section>"
        for number, (filename, title, summary) in enumerate(figures, start=1)
    )
    (REPORT / "report.html").write_text(
        f"""<!doctype html>
<html lang="lv">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GTSRB — Martins Vaivods</title>
<style>
body {{ font-family: sans-serif; max-width: 1050px; margin: auto; padding: 1.2rem; }}
table {{ border-collapse: collapse; }} th, td {{ border: 1px solid #999; padding: .4rem .7rem; }}
img {{ max-width: 100%; height: auto; }} section {{ margin: 2rem 0; }}
</style>
</head>
<body>
<h1>GTSRB ceļa zīmju atpazīšana — Martins Vaivods</h1>
<p>Labākais modelis: <b>{html.escape(best['name'])}</b>. Testa accuracy:
<b>{accuracy:.2%}</b>; macro F1: <b>{macro_f1:.4f}</b>.</p>
<h2>Satura rādītājs</h2><ol>{toc}</ol>
<h2>Eksperimenti (izvēle pēc validācijas kopas)</h2>
<table><thead><tr><th>Eksperiments</th><th>Labākā val. accuracy</th>
<th>Labākā epoha</th></tr></thead><tbody>{experiment_rows}</tbody></table>
<p>Testa kopa izmantota tikai šīs atskaites gala vērtējumam.</p>
{figure_html}
<h2>Kļūdu analīze</h2><ol>{error_text}</ol>
</body>
</html>
""",
        encoding="utf-8",
    )
    print(f"Atskaite: {REPORT / 'report.html'}")


if __name__ == "__main__":
    main()
