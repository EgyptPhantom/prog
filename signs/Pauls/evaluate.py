import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from PIL import Image
from sklearn.metrics import ConfusionMatrixDisplay, accuracy_score, classification_report, confusion_matrix, f1_score
from torch.utils.data import DataLoader

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from signs.load_data import CLASS_NAMES, DATA_DIR, get_gtsrb_data, split_train_val
from signs.Pauls.signs_common import GtsrbDataset, SEED, TrafficSignCNN, seed_everything

REPORT = HERE / "report"
WEIGHTS = HERE / "weights"


def save_experiment_plot(results):
    names = list(results)
    accuracies = [results[name]["accuracy"] for name in names]
    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.bar(names, accuracies, color=["#4472C4", "#70AD47", "#ED7D31", "#A5A5A5"])
    ax.set_ylim(0.8, 1.0)
    ax.set_ylabel("Validācijas accuracy")
    ax.set_title("Eksperimentu validācijas precizitāte")
    ax.tick_params(axis="x", rotation=20)
    for bar, value in zip(bars, accuracies):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.005, f"{value:.1%}",
                ha="center", va="bottom", fontsize=9)
    fig.tight_layout()
    fig.savefig(REPORT / "experiments.png", dpi=150)
    plt.close(fig)


def save_training_curves(results, best_name):
    history = results[best_name]["history"]
    epochs = np.arange(1, len(history["train_loss"]) + 1)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    axes[0].plot(epochs, history["train_loss"], label="Treniņa loss")
    axes[0].plot(epochs, history["val_loss"], label="Validācijas loss")
    axes[0].set_title("Loss")
    axes[0].set_xlabel("Epoha")
    axes[0].legend()
    axes[1].plot(epochs, history["train_accuracy"], label="Treniņa accuracy")
    axes[1].plot(epochs, history["val_accuracy"], label="Validācijas accuracy")
    axes[1].set_xlabel("Epoha")
    axes[1].set_ylim(0, 1)
    axes[1].set_title("Accuracy")
    axes[1].legend()
    fig.suptitle(f"Labākā modeļa treniņa līknes: {best_name}")
    fig.tight_layout()
    fig.savefig(REPORT / "training_curves.png", dpi=150)
    plt.close(fig)


def save_class_exploration(train_df):
    count_df = train_df["ClassId"].value_counts().sort_index()
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    axes[0].bar(count_df.index, count_df.values, color="#4472C4")
    axes[0].set_xlabel("Klases ID")
    axes[0].set_ylabel("Attēlu skaits")
    axes[0].set_title("Attēlu sadalījums pa klasēm")

    montage = []
    for class_id in range(43):
        row = train_df[train_df["ClassId"] == class_id].iloc[0]
        image = Image.open(DATA_DIR / row["Path"]).convert("RGB")
        x1, y1, x2, y2 = row["Roi.X1"], row["Roi.Y1"], row["Roi.X2"], row["Roi.Y2"]
        image = image.crop((int(x1), int(y1), int(x2) + 1, int(y2) + 1)).resize((32, 32))
        montage.append(np.asarray(image))
    montage = np.array(montage)
    grid = np.zeros((7 * 32, 7 * 32, 3), dtype=np.uint8)
    for i, image in enumerate(montage):
        r, c = divmod(i, 7)
        grid[r * 32:(r + 1) * 32, c * 32:(c + 1) * 32] = image
    axes[1].imshow(grid)
    axes[1].set_title("Pa vienai zīmei no katras 43 klases")
    axes[1].axis("off")
    fig.tight_layout()
    fig.savefig(REPORT / "class_exploration.png", dpi=150)
    plt.close(fig)


def denormalize(tensor):
    mean = np.array([0.3337, 0.3064, 0.3171])
    std = np.array([0.2672, 0.2564, 0.2629])
    image = tensor.cpu().numpy().transpose(1, 2, 0)
    return np.clip(image * std + mean, 0, 1)


def main():
    seed_everything(SEED)
    REPORT.mkdir(parents=True, exist_ok=True)

    config_path = HERE / "best_config.json"
    experiments_path = REPORT / "experiments.json"
    missing = [path.name for path in (config_path, experiments_path) if not path.is_file()]
    if missing:
        missing_files = ", ".join(missing)
        raise FileNotFoundError(
            f"Trūkst treniņa failu: {missing_files}. "
            "Vispirms pabeidziet pilno treniņu ar "
            "`python signs/Pauls/train.py --epochs 12 --batch-size 128`."
        )

    config = json.loads(config_path.read_text(encoding="utf-8"))
    best_name = config["name"]
    results = json.loads(experiments_path.read_text(encoding="utf-8"))
    weights_path = WEIGHTS / f"{best_name}.pt"
    if not weights_path.is_file():
        raise FileNotFoundError(
            f"Trūkst labākā modeļa svaru faila: {weights_path.name}. "
            "Vispirms pabeidziet pilno treniņu ar "
            "`python signs/Pauls/train.py --epochs 12 --batch-size 128`."
        )

    train_df, test_df = get_gtsrb_data()
    train_df, val_df = split_train_val(train_df, seed=SEED)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = TrafficSignCNN(dropout=float(config.get("dropout", 0.25)),
                           batch_norm=bool(config.get("batch_norm", True))).to(device)
    model.load_state_dict(torch.load(weights_path, map_location=device))
    model.eval()

    test_dataset = GtsrbDataset(test_df, roi=True, augment=False)
    test_loader = DataLoader(test_dataset, batch_size=256, shuffle=False, num_workers=0)
    all_predictions = []
    all_labels = []
    all_probabilities = []
    with torch.no_grad():
        for images, targets in test_loader:
            logits = model(images.to(device))
            probabilities = logits.softmax(dim=1).cpu()
            all_probabilities.append(probabilities)
            all_predictions.append(probabilities.argmax(dim=1))
            all_labels.append(targets)
    probabilities = torch.cat(all_probabilities)
    predictions = torch.cat(all_predictions).numpy()
    labels = torch.cat(all_labels).numpy()
    accuracy = accuracy_score(labels, predictions)
    macro_f1 = f1_score(labels, predictions, average="macro")

    save_class_exploration(train_df)
    save_experiment_plot(results)
    save_training_curves(results, best_name)

    cm = confusion_matrix(labels, predictions)
    fig, ax = plt.subplots(figsize=(16, 14))
    disp = ConfusionMatrixDisplay(confusion_matrix=cm)
    disp.plot(ax=ax, include_values=False, cmap="Blues", colorbar=False)
    ax.set_xticklabels(CLASS_NAMES, rotation=90, fontsize=5)
    ax.set_yticklabels(CLASS_NAMES, fontsize=5)
    ax.set_title("43×43 kļūdu matrica")
    fig.tight_layout()
    fig.savefig(REPORT / "confusion_matrix.png", dpi=180)
    plt.close(fig)

    off_diagonal = cm.copy()
    np.fill_diagonal(off_diagonal, 0)
    twin_pairs = []
    for _ in range(5):
        true_id, pred_id = np.unravel_index(np.argmax(off_diagonal), off_diagonal.shape)
        twin_pairs.append((CLASS_NAMES[true_id], CLASS_NAMES[pred_id], int(off_diagonal[true_id, pred_id])))
        off_diagonal[true_id, pred_id] = 0

    rng = np.random.default_rng(SEED)
    indices = rng.choice(len(test_df), size=16, replace=False)
    fig, axes = plt.subplots(4, 4, figsize=(12, 12))
    for ax, index in zip(axes.flat, indices):
        image, target = test_dataset[index]
        prob = probabilities[index]
        prediction = int(prob.argmax())
        ax.imshow(denormalize(image))
        ax.set_title(f"{CLASS_NAMES[prediction]}: {prob[prediction]:.1%}", fontsize=8)
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_edgecolor("green" if prediction == target else "red")
            spine.set_linewidth(3)
    fig.suptitle("Testa zīmju minēšanas režģis")
    fig.tight_layout()
    fig.savefig(REPORT / "prediction_grid.png", dpi=150)
    plt.close(fig)

    wrong = np.where(predictions != labels)[0]
    ranked = sorted(wrong, key=lambda i: float(probabilities[i, predictions[i]]), reverse=True)[:3]
    fig, axes = plt.subplots(1, 3, figsize=(12, 4))
    for ax, index in zip(axes, ranked):
        image, target = test_dataset[index]
        prediction = int(predictions[index])
        prob = float(probabilities[index, prediction])
        ax.imshow(denormalize(image))
        ax.set_title(
            f"Patiess: {CLASS_NAMES[target]}\nMinēts: {CLASS_NAMES[prediction]}\nPārliecība: {prob:.1%}",
            fontsize=9,
        )
        ax.axis("off")
        for spine in ax.spines.values():
            spine.set_edgecolor("red")
            spine.set_linewidth(3)
    fig.tight_layout()
    fig.savefig(REPORT / "top_errors.png", dpi=150)
    plt.close(fig)

    example_image, _ = test_dataset[ranked[0]]
    fig, axes = plt.subplots(2, 4, figsize=(12, 6))
    activation = {}
    def hook(_, __, output):
        activation["maps"] = output.detach().cpu()
    handle = model.features[0][0].register_forward_hook(hook)
    with torch.no_grad():
        model(example_image.unsqueeze(0).to(device))
    handle.remove()
    feature_maps = activation["maps"][0]
    axes.flat[0].imshow(denormalize(example_image))
    axes.flat[0].set_title("Oriģināla zīme")
    axes.flat[0].axis("off")
    for i in range(7):
        ax = axes.flat[i + 1]
        ax.imshow(feature_maps[i], cmap="gray")
        ax.set_title(f"Filtrs {i + 1}")
        ax.axis("off")
    fig.suptitle("Pirmā konvolūcijas slāņa filtru redze")
    fig.tight_layout()
    fig.savefig(REPORT / "feature_maps.png", dpi=150)
    plt.close(fig)

    experiment_rows = []
    for name, result in results.items():
        experiment_rows.append(
            f"<tr><td>{name}</td><td>{result['accuracy']:.4f}</td></tr>"
        )
    pair_rows = "".join(
        f"<tr><td>{true_name}</td><td>{pred_name}</td><td>{count}</td></tr>"
        for true_name, pred_name, count in twin_pairs
    )
    html = f"""<!doctype html>
<html lang="lv">
<head><meta charset="utf-8"><title>GTSRB ceļa zīmju atpazīšana</title>
<style>
body {{ max-width: 1100px; margin: auto; font-family: Arial, sans-serif; line-height: 1.45; color: #222; }}
h1, h2 {{ color: #203864; }} nav a {{ display: block; margin: 4px 0; }} img {{ max-width: 100%; border: 1px solid #ddd; }}
table {{ border-collapse: collapse; }} th, td {{ border: 1px solid #bbb; padding: 6px 10px; }}
.metric {{ font-size: 1.2em; background: #eef3f8; padding: 12px; border-left: 5px solid #4472C4; }}
</style></head><body>
<h1>Ceļa zīmju atpazīšanas atskaite</h1>
<nav><b>Satura rādītājs</b>
<a href="#1">1. Datu izpēte</a><a href="#2">2. Eksperimentu salīdzinājums</a>
<a href="#3">3. Labākā modeļa treniņa līknes</a><a href="#4">4. Testa rezultāti</a>
<a href="#5">5. Kļūdu matrica</a><a href="#6">6. Zīmju minēšanas režģis</a>
<a href="#7">7. Lielākās kļūdas</a><a href="#8">8. Filtru redze</a>
</nav>
<p class="metric"><b>Gala testa accuracy:</b> {accuracy:.4%}<br>
<b>Gala testa macro F1:</b> {macro_f1:.4f}<br><b>Izvēlētais modelis:</b> {best_name}</p>
<h2 id="1">1. Datu izpēte</h2>
<img src="class_exploration.png" alt="Datu izpēte">
<p>Zemāk esošajā attēlā pa kreisi redzama klašu izmēru atšķirība, bet pa labi — pa vienai zīmei no katras 43 klases.</p>
<h2 id="2">2. Eksperimentu salīdzinājums</h2>
<img src="experiments.png" alt="Eksperimentu precizitāte">
<table><tr><th>Eksperiments</th><th>Validācijas accuracy</th></tr>{''.join(experiment_rows)}</table>
<p>Tabulā iekļauti {len(results)} pabeigtie eksperimenti; labākais modelis izvēlēts tikai pēc validācijas rezultāta.</p>
<h2 id="3">3. Labākā modeļa treniņa līknes</h2>
<img src="training_curves.png" alt="Treniņa līknes">
<p>Līknes atjauninātas katras epohas beigās. Pārmācīšanās sākumu nosaka vārdojošs starpības pieaugums starp treniņa un validācijas rezultātiem.</p>
<h2 id="4">4. Testa rezultāti</h2>
<p>Modelis sasniedza <b>{accuracy:.4%}</b> accuracy un <b>{macro_f1:.4f}</b> macro F1 testa kopā. Macro F1 svarīga nevienmērīgo klašu dēļ.</p>
<h2 id="5">5. Kļūdu matrica</h2>
<img src="confusion_matrix.png" alt="Kļūdu matrica">
<p>Biežākā sajaukšana:</p><table><tr><th>Patiess</th><th>Minēts</th><th>Skaits</th></tr>{pair_rows}</table>
<h2 id="6">6. Zīmju minēšanas režģis</h2>
<img src="prediction_grid.png" alt="Testa minējumi">
<p>Zaļš rāmītis nozīmē pareizu minējumu, bet sarkans — kļūdu. Režģī iekļauti tipiski testa attēli ar dažādu izšķirtspēju un apgaismojumu.</p>
<h2 id="7">7. Lielākās pārliecības kļūdas</h2>
<img src="top_errors.png" alt="Top kļūdas">
<p>Trīs kļūdas augstāko modeļa pārliecību attēlo zemāk; bieži iemesls ir zema izšķirtspēja, slīpums, klāts fons vai vizuāli līdzīgas zīmes.</p>
<h2 id="8">8. Filtru redze</h2>
<img src="feature_maps.png" alt="Filtru redze">
<p>Pirmais Conv2D slānis meklē lokālus stūrus, malas, krāsu pārejas un kontrasta struktūras. Daži filtri var izcelt zīmes malu vai fonu atkarībā no aktivācijas.</p>
</body></html>"""
    (REPORT / "report.html").write_text(html, encoding="utf-8")
    (HERE / "README.md").write_text(f"""# Ceļa zīmju atpazīšana — Pauls

## Eksperimentu tabula

| Eksperiments | Validācijas accuracy |
|---|---:|
{chr(10).join(f"| {name} | {result['accuracy']:.4%} |" for name, result in results.items())}

**Labākais modelis:** `{best_name}`

## Gala testa rezultāts

- **Accuracy:** {accuracy:.4%}
- **Macro F1:** {macro_f1:.4f}

## Palaišana

```bash
python signs/Pauls/live.py
python signs/Pauls/train.py
python signs/Pauls/evaluate.py
```

## Pilnā atskaite

[Atvērt report/report.html](report/report.html)

## Kļūdu analīze

Pats modelis bija vispārliecinātākais par 3 kļūdām, kas redzamas `report/top_errors.png`. Tās bieži saistītas ar slīpumu, fona pārklājumu, zemu izšķirtspēju vai līdzīgām zīmju formām. Nepieciešams detalizētāks vizuālais salīdzinājums ar pareizu pareizo klasi atrodams pilnā atskaitē.

## Reproducējamība

Viss nejaušo procesu kods lieto `seed=42`; treniņš un validācija dalīti pa GTSRB sērijām ar `split_train_val`. Testa kopa tiek izmantota tikai `evaluate.py`.
""", encoding="utf-8")
    print(f"Testa accuracy={accuracy:.4%}")
    print(f"Testa macro F1={macro_f1:.4f}")
    print("Tuvākās kļūdu pāru zīmes:")
    for true_name, pred_name, count in twin_pairs:
        print(f"  {true_name} -> {pred_name}: {count}")


if __name__ == "__main__":
    main()
