"""Gala vērtējums testa kopā un atskaite report/report.html.  Palaišana: python evaluate.py (pēc train.py)"""
import html
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

from common import (CLASS_NAMES, DATA_DIR, DEVICE, NUM_CLASSES, REPORT, WEIGHTS, SignNet, get_gtsrb_data,
                    load_images, plot_curves, predict, prepare, split_train_val)
from notes import ERROR_NOTES, FILTER_NOTE


def picture(x):
    return x.permute(1, 2, 0).numpy()


def save(fig, name):
    fig.tight_layout()
    fig.savefig(REPORT / name, dpi=100)
    plt.close(fig)


def class_examples(train_df):
    """Katrai klasei 3 attēli no dažādām sērijas vietām."""
    fig, axes = plt.subplots(8, 6, figsize=(15, 12))
    for ax in axes.flat:
        ax.axis("off")
    for class_id, ax in zip(range(NUM_CLASSES), axes.flat):
        rows = train_df[train_df["ClassId"] == class_id]
        three = rows.iloc[[len(rows) // 6, len(rows) // 2, len(rows) * 5 // 6]]
        images, _ = load_images(three, roi=True)
        ax.imshow(np.concatenate([picture(i) for i in images], axis=1))
        ax.set_title(f"{class_id}: {CLASS_NAMES[class_id]}", fontsize=8)
    save(fig, "class_examples.png")


def class_counts(train_df):
    counts = train_df["ClassId"].value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(13, 4))
    ax.bar(counts.index, counts.values)
    ax.set_xticks(range(NUM_CLASSES))
    ax.tick_params(axis="x", labelsize=7)
    ax.set_xlabel("klase (ClassId)")
    ax.set_ylabel("treniņa attēli")
    save(fig, "class_counts.png")
    return counts


def card(ax, image, probs, truth, title=""):
    top = probs.topk(2)
    ax.imshow(picture(image), interpolation="bilinear")
    ax.set_title(title, fontsize=9)
    ax.set_xlabel("\n".join(f"{CLASS_NAMES[c][:28]}: {v:.0%}" for v, c in zip(top.values, top.indices.tolist())),
                  fontsize=8)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_color("green" if int(probs.argmax()) == truth else "red")
        spine.set_linewidth(4)


def sign_grid(test_df, x, y, probs):
    """16 testa zīmes: tumšas, izplūdušas, mazas, grūtas un slīpas."""
    gray = x.float().mean(1)
    brightness = gray.mean((1, 2))
    sharpness = (gray[:, 1:] - gray[:, :-1]).abs().mean((1, 2)) / gray.std((1, 2)).clamp_min(1)
    rng = np.random.default_rng(42)
    dark = rng.choice(brightness.argsort()[:150].numpy(), 4, replace=False)
    blurry = rng.choice(sharpness.argsort()[:150].numpy(), 4, replace=False)
    small = rng.choice(np.flatnonzero(test_df["Width"].to_numpy() <= 29), 4, replace=False)
    wrong = np.flatnonzero((probs.argmax(1) != y).numpy())
    hard = rng.choice(wrong, min(2, len(wrong)), replace=False)
    slanted = [3318, 2248]  # ar aci izvēlētas: sagāzta "Dodiet ceļu" un no sāniem fotografēta zīme
    picks = ([(i, "tumša") for i in dark] + [(i, "izplūdusi") for i in blurry]
             + [(i, "maza") for i in small] + [(i, "grūta") for i in hard] + [(i, "slīpa") for i in slanted])
    fig, axes = plt.subplots(4, 4, figsize=(12, 14))
    for ax, (i, kind) in zip(axes.flat, picks):
        card(ax, x[i], probs[i], int(y[i]), f"{kind} (#{i})")
    save(fig, "sign_grid.png")
    return sum(int(probs[i].argmax()) == int(y[i]) for i, _ in picks)


def confusion(y, pred):
    matrix = confusion_matrix(y, pred, labels=range(NUM_CLASSES))
    share = matrix / matrix.sum(1, keepdims=True)
    fig, ax = plt.subplots(figsize=(12, 10))
    im = ax.imshow(share ** 0.4, cmap="Blues")  # pakāpe izceļ retās kļūdas
    ax.set_xticks(range(NUM_CLASSES))
    ax.set_yticks(range(NUM_CLASSES))
    ax.tick_params(labelsize=7)
    ax.set_xlabel("modeļa minējums")
    ax.set_ylabel("patiesā klase")
    bar = fig.colorbar(im, ax=ax, ticks=[v ** 0.4 for v in (0, 0.01, 0.1, 0.5, 1)])
    bar.ax.set_yticklabels(["0 %", "1 %", "10 %", "50 %", "100 %"])
    save(fig, "confusion_matrix.png")
    off = matrix.copy()
    np.fill_diagonal(off, 0)
    worst = np.dstack(np.unravel_index(off.ravel().argsort()[::-1][:6], off.shape))[0]
    return [(int(a), int(b), int(off[a, b]), int(matrix[a].sum())) for a, b in worst]


def feature_maps(model, image):
    with torch.no_grad():
        first = torch.relu(model.features[0](prepare(image[None].to(DEVICE))))[0].cpu()
    strongest = first.mean((1, 2)).argsort(descending=True)[:8].tolist()
    fig, axes = plt.subplots(1, 9, figsize=(18, 2.6))
    axes[0].imshow(picture(image))
    axes[0].set_title("ieeja")
    for ax, channel in zip(axes[1:], strongest):
        ax.imshow(first[channel].numpy(), cmap="gray")
        ax.set_title(f"filtrs {channel}")
    for ax in axes:
        ax.axis("off")
    save(fig, "feature_maps.png")


def errors(test_df, x, y, probs):
    confidence, pred = probs.max(1)
    wrong = torch.nonzero(pred != y).flatten()
    worst = wrong[confidence[wrong].argsort(descending=True)][:3].tolist()
    fig, axes = plt.subplots(1, 3, figsize=(11, 4.5))
    out = []
    originals, _ = load_images(test_df.iloc[worst], roi=True)
    for ax, i, image in zip(axes, worst, originals):
        card(ax, image, probs[i], int(y[i]), f"#{i}, patiesībā:\n{CLASS_NAMES[int(y[i])][:30]}")
        row = test_df.iloc[i]
        out.append({"id": i, "true": CLASS_NAMES[int(y[i])], "pred": CLASS_NAMES[int(pred[i])],
                    "sure": float(confidence[i]), "width": int(row["Width"]),
                    "why": ERROR_NOTES.get(row["Path"], "Šo attēlu apskati 7. attēlā.")})
    save(fig, "errors.png")
    return out


def main():
    train_df, test_df = get_gtsrb_data()
    results = json.loads((REPORT / "results.json").read_text("utf-8"))
    saved = torch.load(WEIGHTS, map_location="cpu", weights_only=True)
    cfg = saved["config"]
    model = SignNet(cfg.get("batchnorm", False), cfg.get("dropout", 0.0))
    model.load_state_dict(saved["state"])
    model.to(DEVICE).eval()

    x, y = load_images(test_df, cfg.get("roi", False), "test")
    probs = predict(model, x)
    pred = probs.argmax(1)
    accuracy = accuracy_score(y, pred)
    macro = f1_score(y, pred, average="macro")
    print(f"Tests: accuracy {accuracy:.2%}, macro F1 {macro:.2%}")

    best = next(r for r in results if r["name"] == saved["name"])
    class_examples(train_df)
    counts = class_counts(train_df)
    plot_curves([(r["name"], r["history"]) for r in (results[0], best)], REPORT / "training_curves.png")
    right = sign_grid(test_df, x, y, probs)
    twins = confusion(y, pred)
    example = int(torch.nonzero((pred == y) & (y == 14)).flatten()[
        torch.from_numpy(test_df.loc[((pred == y) & (y == 14)).numpy(), "Width"].to_numpy().copy()).argmax()])
    feature_maps(model, x[example])
    mistakes = errors(test_df, x, y, probs)

    overfit = []
    for r in (results[0], best):
        h = r["history"]
        e = int(np.argmin(h["val_loss"]))
        overfit.append((r["name"], e + 1, h["val_loss"][e], h["val_loss"][-1], h["train_loss"][-1],
                        h["train_acc"][-1], h["val_acc"][-1]))

    table = "".join(
        f"<tr><td>{html.escape(r['name'])}</td><td>{r['best_val_acc']:.2%}</td><td>{r['best_epoch']}</td></tr>"
        for r in results)
    curve_text = " ".join(
        f"„{n}”: mazākais validācijas loss ir {e}. epohā ({low:.3f}), beigās {end:.3f}, "
        f"treniņa loss {tr:.4f}, accuracy treniņā {ta:.1%} un validācijā {va:.1%}."
        for n, e, low, end, tr, ta, va in overfit)
    twin_text = "; ".join(f"„{CLASS_NAMES[a]}” → „{CLASS_NAMES[b]}” ({n} no {total})"
                          for a, b, n, total in twins[:4])
    error_rows = "".join(
        f"<li><b>#{m['id']}</b>: patiesībā „{m['true']}”, modelis teica „{m['pred']}” ({m['sure']:.1%}), "
        f"oriģināla platums {m['width']} px. {html.escape(m['why'])}</li>" for m in mistakes)

    figures = [
        ("class_examples.png", "Piemēri no katras klases",
         "Pa 3 attēliem no 43 klasēm. Daudzas zīmes atšķiras tikai ar ciparu vai mazu simbolu centrā."),
        ("class_counts.png", "Klašu lielums treniņa datos",
         f"Mazākajā klasē ir {counts.min()} attēli, lielākajā {counts.max()}, tāpēc bez accuracy rēķinām "
         "arī macro F1, kur visas klases sver vienādi."),
        ("training_curves.png", "Treniņa līknes: bāzes un labākais modelis",
         "Raustītā līnija atzīmē mazāko validācijas loss; ja pēc tās treniņa loss turpina kristies, bet "
         "validācijas loss ne, sākas pārmācīšanās. " + curve_text),
        ("sign_grid.png", "Zīmju minēšana testa kopā",
         f"No 16 attēliem (tumši, izplūduši, mazi, slīpi un 2 tīši izvēlētas kļūdas) pareizi ir {right}. "
         "Zaļš rāmītis nozīmē pareizu minējumu, sarkans kļūdu."),
        ("confusion_matrix.png", "Kļūdu matrica (43×43)",
         f"Gandrīz viss ir uz diagonāles. Biežāk jauktās dvīņu zīmes: {twin_text}."),
        ("feature_maps.png", "Pirmā Conv2D slāņa feature maps", FILTER_NOTE),
        ("errors.png", "Trīs pārliecinātākās kļūdas",
         "Šajos testa attēlos modelis kļūdījās ar vislielāko pārliecību (skat. sarakstu zem attēla)."),
    ]
    toc = "".join(f'<li><a href="#f{n}">{n}. att. {title}</a></li>' for n, (_, title, _) in enumerate(figures, 1))
    body = ""
    for n, (file, title, text) in enumerate(figures, 1):
        body += (f'<section id="f{n}"><h2>{n}. att. {title}</h2><img src="{file}" alt="{title}">'
                 f"<p>{html.escape(text)}</p>{f'<ul>{error_rows}</ul>' if file == 'errors.png' else ''}</section>")

    page = f"""<!doctype html>
<html lang="lv"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ceļa zīmju atpazīšana</title>
<style>body{{font:16px/1.6 system-ui,sans-serif;max-width:1100px;margin:0 auto;padding:24px;color:#1f2933;background:#fff}}
img{{max-width:100%}}table{{border-collapse:collapse}}td,th{{border:1px solid #d9dee3;padding:6px 14px;text-align:left}}
section{{margin-top:40px}}.big{{font-size:22px}}</style></head><body>
<h1>Ceļa zīmju atpazīšana (GTSRB)</h1>
<p class="big">Testa kopā ({len(y)} attēli): <b>accuracy {accuracy:.2%}</b>, <b>macro F1 {macro:.2%}</b>.</p>
<p>Modelis: {html.escape(saved['name'])}, svari no {saved['epoch']}. epohas. Izvēlēts tikai pēc validācijas.</p>
<h2>Saturs</h2><ul>{toc}</ul>
<h2>Eksperimenti (validācija)</h2>
<table><tr><th>Versija</th><th>Labākā validācijas accuracy</th><th>Epoha</th></tr>{table}</table>
<p>Katra versija pieliek vienu uzlabojumu iepriekšējai. Treniņa gaitu skat. 3. att., kļūdas skat. 5. un 7. att.</p>
{body}</body></html>"""
    (REPORT / "report.html").write_text(page, "utf-8")
    summary = {"accuracy": accuracy, "macro_f1": macro, "model": saved["name"], "epoch": saved["epoch"],
               "twins": [(CLASS_NAMES[a], CLASS_NAMES[b], n, t) for a, b, n, t in twins],
               "errors": [{**m, "path": test_df.iloc[m["id"]]["Path"]} for m in mistakes], "overfit": overfit}
    print(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
