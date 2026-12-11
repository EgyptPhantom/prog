"""Gala vērtējums testa kopā un atskaite report/report.html.

    python signs/Gundars/evaluate.py

Vajag artifacts/best.pt un report/experiments.json, ko izveido train.py.
Testa kopa šeit tiek izmantota pirmo reizi — tikai labākajam modelim.
"""
import html

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
from PIL import Image  # noqa: E402
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score  # noqa: E402

from common import (ARTIFACTS, CLASS_NAMES, DATA_DIR, NUM_CLASSES, REPORT, SEED, SignNet,  # noqa: E402
                    load_json, load_splits, predict, save_json, to_tensor)
from train import overfit_epoch, plot_curves  # noqa: E402

SHAPES = {  # zīmju grupas pēc formas un krāsas — kļūdu skaidrošanai
    "ātruma ierobežojums (sarkans aplis ar cipariem)": [0, 1, 2, 3, 4, 5, 7, 8],
    "ierobežojuma beigas (pelēka ar svītrām)": [6, 32, 41, 42],
    "aizlieguma zīme (sarkans aplis)": [9, 10, 15, 16, 17],
    "brīdinājuma trīsstūris": [11] + list(range(18, 32)),
    "priekšrocības zīme": [12, 13, 14],
    "zila rīkojuma zīme": list(range(33, 41)),
}
SHAPE_OF = {c: name for name, ids in SHAPES.items() for c in ids}


def pct(x, digits=2):
    return f"{x * 100:.{digits}f}".replace(".", ",") + " %"


def original(rel_path):
    with Image.open(DATA_DIR / rel_path) as image:
        return np.asarray(image.convert("RGB"))


def sharpness(gray):
    """Laplasa operatora dispersija: maza vērtība = izplūdis attēls."""
    lap = (-4 * gray[1:-1, 1:-1] + gray[:-2, 1:-1] + gray[2:, 1:-1] + gray[1:-1, :-2] + gray[1:-1, 2:])
    return float(lap.var())


def frame_axis(ax, correct):
    ax.set_xticks([]), ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set(color="green" if correct else "red", linewidth=5)


def top_text(p, k=2):
    order = np.argsort(p)[::-1][:k]
    return "\n".join(f"{CLASS_NAMES[i]}: {p[i] * 100:.0f} %" for i in order)


# ---------------------------------------------------------------- grafiki

def fig_class_examples(train_df, path):
    rng = np.random.default_rng(SEED)
    fig, axes = plt.subplots(6, 8, figsize=(16, 13))
    for c, ax in enumerate(axes.flat):
        ax.axis("off")
        if c >= NUM_CLASSES:
            continue
        rows = train_df[train_df["ClassId"] == c]
        picks = rows.iloc[rng.choice(len(rows), 4, replace=False)]
        tiles = [np.asarray(Image.fromarray(original(p)).resize((40, 40))) for p in picks["Path"]]
        ax.imshow(np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:])]))
        ax.set_title(f"{c}: {CLASS_NAMES[c]}", fontsize=8)
    fig.suptitle("4 nejauši treniņa attēli no katras klases", fontsize=14)
    fig.tight_layout()
    fig.savefig(path, dpi=90)
    plt.close(fig)


def fig_class_counts(frames, path):
    tr = np.bincount(frames["train"]["ClassId"], minlength=NUM_CLASSES)
    va = np.bincount(frames["val"]["ClassId"], minlength=NUM_CLASSES)
    te = np.bincount(frames["test"]["ClassId"], minlength=NUM_CLASSES)
    fig, ax = plt.subplots(figsize=(15, 5.5))
    x = np.arange(NUM_CLASSES)
    ax.bar(x, tr, label=f"Treniņš ({tr.sum()})")
    ax.bar(x, va, bottom=tr, label=f"Validācija ({va.sum()})")
    ax.plot(x, te, "k_", markersize=12, markeredgewidth=2, label=f"Tests ({te.sum()})")
    ax.set_xticks(x, [f"{c}: {CLASS_NAMES[c]}" for c in x], rotation=75, ha="right", fontsize=8)
    ax.set_ylabel("Attēlu skaits")
    ax.set_title("Attēlu skaits katrā klasē")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def fig_experiments(results, path):
    fig, ax = plt.subplots(figsize=(10, 4))
    accs = [r["best_val_acc"] * 100 for r in results]
    best = int(np.argmax(accs))
    bars = ax.barh([r["title"] for r in results], accs,
                   color=["tab:green" if i == best else "tab:gray" for i in range(len(results))])
    ax.bar_label(bars, [f"{a:.2f} %" for a in accs], padding=4)
    ax.set_xlim(min(accs) - 3, 100)
    ax.invert_yaxis()
    ax.set_xlabel("Labākā validācijas precizitāte, %")
    ax.set_title("Eksperimenti (katrs pievieno vienu uzlabojumu iepriekšējam)")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def pick_hard(test_df, x_raw, n=16):
    """Grūti attēli: tumšākie, izplūdušākie, mazākie un daži nejauši — katrs no citas klases."""
    gray = x_raw.astype(np.float32).mean(axis=1) / 255
    bright = gray.mean(axis=(1, 2))
    sharp = np.array([sharpness(g) for g in gray])
    size = test_df["Width"].to_numpy()
    rng = np.random.default_rng(SEED)
    chosen, kinds, used = [], [], set()
    classes = test_df["ClassId"].to_numpy()
    for kind, order in (("tumša", np.argsort(bright)), ("izplūdusi", np.argsort(sharp)),
                        ("maza", np.argsort(size)), ("nejauša", rng.permutation(len(size)))):
        added = 0
        for i in order:
            if added == 4:
                break
            if i not in chosen and classes[i] not in used:
                chosen.append(int(i)), kinds.append(kind)
                used.add(classes[i])
                added += 1
    return np.array(chosen[:n]), kinds[:n], bright, sharp


def fig_prediction_grid(test_df, probs, y, chosen, kinds, path):
    fig, axes = plt.subplots(4, 4, figsize=(13, 14))
    for ax, i, kind in zip(axes.flat, chosen, kinds):
        ax.imshow(original(test_df["Path"].iloc[i]))
        p = probs[i]
        correct = int(p.argmax()) == y[i]
        frame_axis(ax, correct)
        title = f"[{kind}, {test_df['Width'].iloc[i]}×{test_df['Height'].iloc[i]} px]\nīstā: {CLASS_NAMES[y[i]]}"
        ax.set_title(title, fontsize=9)
        ax.set_xlabel(top_text(p), fontsize=8.5, color="green" if correct else "red")
    fig.suptitle("Testa zīmes: tumšas, izplūdušas, mazas un nejaušas\n(zaļš — pareizi, sarkans — kļūda; apakšā 2 "
                 "varbūtīgākās klases)", fontsize=13)
    fig.tight_layout()
    fig.savefig(path, dpi=90)
    plt.close(fig)


def fig_confusion(cm, path):
    norm = cm / cm.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(14, 12.5))
    shown = np.where(norm > 0, norm, np.nan)
    im = ax.imshow(shown, cmap="viridis", norm=matplotlib.colors.LogNorm(vmin=1e-3, vmax=1))
    labels = [f"{c}: {CLASS_NAMES[c]}" for c in range(NUM_CLASSES)]
    ax.set_xticks(range(NUM_CLASSES), range(NUM_CLASSES), fontsize=7)
    ax.set_yticks(range(NUM_CLASSES), labels, fontsize=7)
    ax.set_xlabel("Modeļa minējums (klases numurs)")
    ax.set_ylabel("Īstā klase")
    for i, j in zip(*np.nonzero(cm)):
        if i != j and cm[i, j] >= 5:
            ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=6, color="white")
    fig.colorbar(im, ax=ax, shrink=0.7, label="Daļa no īstās klases attēliem (log skala)")
    ax.set_title("43×43 kļūdu matrica testa kopā (skaitļi — kļūdas ≥ 5)")
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def describe_filter(fmap, rgb):
    """Uz ko filtrs reaģē: korelācija ar sarkano krāsu, zilo, gaišumu, tumšumu un kontūrām."""
    gray = rgb.mean(axis=2)
    gy, gx = np.gradient(gray)
    cues = {
        "sarkanā krāsa": rgb[..., 0] - (rgb[..., 1] + rgb[..., 2]) / 2,
        "zilā krāsa": rgb[..., 2] - (rgb[..., 0] + rgb[..., 1]) / 2,
        "gaišas vietas": gray,
        "tumšas vietas (piem., cipari)": -gray,
        "horizontālas malas": np.abs(gy),
        "vertikālas malas": np.abs(gx),
    }
    if fmap.std() < 1e-6:
        return "gandrīz neaktivizējas šai zīmei", 0.0
    scores = {name: np.corrcoef(fmap.ravel(), cue.ravel())[0, 1] for name, cue in cues.items()}
    name = max(scores, key=lambda k: np.nan_to_num(scores[k]))
    return name, scores[name]


def fig_feature_maps(model, x_val_raw, y_val, mean, std, path):
    # Skaidra, gaiša 30 km/h zīme no validācijas kopas
    candidates = np.flatnonzero(y_val == 1)
    brightness = x_val_raw[candidates].mean(axis=(1, 2, 3))
    index = candidates[np.argsort(brightness)[len(candidates) * 3 // 4]]
    x = to_tensor(x_val_raw[index:index + 1], mean, std)
    model.eval()
    with torch.no_grad():
        maps = model.first_feature_maps(x)[0].numpy()
    picks = np.argsort(maps.std(axis=(1, 2)))[::-1][:8]  # 8 filtri ar lielāko atbildes kontrastu
    rgb = x_val_raw[index].transpose(1, 2, 0).astype(np.float32) / 255

    fig, axes = plt.subplots(2, 5, figsize=(15, 7.6), gridspec_kw={"hspace": 0.45})
    axes[0, 0].imshow(x_val_raw[index].transpose(1, 2, 0), interpolation="nearest")
    axes[0, 0].set_title(f"Ieeja: {CLASS_NAMES[y_val[index]]}\n32×32", fontsize=10)
    weights = model.first_conv().weight.detach().numpy()
    w = weights[picks].transpose(0, 2, 3, 1)
    w = (w - w.min()) / (w.max() - w.min())
    axes[1, 0].imshow(np.hstack([np.pad(k, ((1, 1), (1, 1), (0, 0)), constant_values=1) for k in w[:4]]
                                ).repeat(8, 0).repeat(8, 1))
    axes[1, 0].set_title("Filtru 3×3 svari\n(pirmie 4, kā RGB)", fontsize=9)
    for ax in axes[:, 0]:
        ax.axis("off")
    descriptions = []
    for ax, f in zip([a for row in axes[:, 1:] for a in row], picks):
        ax.imshow(maps[f], cmap="gray")
        ax.axis("off")
        what, score = describe_filter(maps[f], rgb)
        descriptions.append((int(f), what, float(score)))
        ax.set_title(f"Filtrs {f}\n{what} (r={score:.2f})", fontsize=9)
    fig.suptitle("Pirmā Conv2D slāņa feature maps (gaišs — stipra reakcija)", fontsize=13)
    fig.savefig(path, dpi=100)
    plt.close(fig)
    return descriptions


def explain_error(true, pred, w, h, bright, sharp, med_bright, med_sharp):
    reasons = []
    if max(w, h) < 35:
        reasons.append(f"attēls ir ļoti mazs ({w}×{h} px), detaļas saplūst")
    if bright < 0.6 * med_bright:
        reasons.append("attēls ir tumšs")
    if bright > 1.6 * med_bright:
        reasons.append("attēls ir pārgaismots — krāsas (piem., dzeltenais centrs) izbalējušas līdz baltam")
    if sharp < 0.4 * med_sharp:
        reasons.append("attēls ir izplūdis")
    if SHAPE_OF[true] == SHAPE_OF[pred]:
        reasons.append(f"abas zīmes ir {SHAPE_OF[true]} — atšķiras tikai iekšējais simbols")
    if not reasons:
        reasons.append("zīme ir daļēji aizsegta vai neparastā leņķī/apgaismojumā")
    return "; ".join(reasons).capitalize() + "."


def fig_worst_errors(test_df, train_df, probs, y, bright, sharp, path):
    pred = probs.argmax(1)
    wrong = np.flatnonzero(pred != y)
    worst = wrong[np.argsort(probs[wrong, pred[wrong]])[::-1][:3]]
    rng = np.random.default_rng(SEED)
    fig, axes = plt.subplots(3, 3, figsize=(13, 12), gridspec_kw={"width_ratios": [1, 1, 1.4]})
    rows = []
    for row, i in zip(axes, worst):
        t, p = int(y[i]), int(pred[i])
        w, h = int(test_df["Width"].iloc[i]), int(test_df["Height"].iloc[i])
        row[0].imshow(original(test_df["Path"].iloc[i]))
        frame_axis(row[0], False)
        row[0].set_title(f"{test_df['Path'].iloc[i]} ({w}×{h} px)\nīstā: {CLASS_NAMES[t]}", fontsize=9)
        examples = train_df[train_df["ClassId"] == p]
        row[1].imshow(original(examples["Path"].iloc[rng.integers(len(examples))]))
        row[1].axis("off")
        row[1].set_title(f"Treniņa piemērs klasei\n„{CLASS_NAMES[p]}”", fontsize=9)
        top = np.argsort(probs[i])[::-1][:5]
        row[2].barh([CLASS_NAMES[c] for c in top][::-1], probs[i][top][::-1] * 100,
                    color=["tab:green" if c == t else "tab:red" if c == p else "tab:gray" for c in top][::-1])
        row[2].set_xlim(0, 100)
        row[2].set_xlabel("Pārliecība, %")
        row[2].set_title("5 varbūtīgākās klases", fontsize=9)
        reason = explain_error(t, p, w, h, bright[i], sharp[i], np.median(bright), np.median(sharp))
        rows.append({"path": test_df["Path"].iloc[i], "true": CLASS_NAMES[t], "pred": CLASS_NAMES[p],
                     "confidence": float(probs[i, p]), "size": f"{w}×{h}", "reason": reason})
    fig.suptitle("3 testa kļūdas ar vislielāko modeļa pārliecību", fontsize=13)
    fig.tight_layout()
    fig.savefig(path, dpi=90)
    plt.close(fig)
    return rows


def fig_per_class_f1(f1s, counts, path):
    fig, ax = plt.subplots(figsize=(15, 5))
    order = np.argsort(f1s)
    colors = plt.cm.RdYlGn(np.clip((f1s[order] - 0.8) / 0.2, 0, 1))
    ax.bar(range(NUM_CLASSES), f1s[order], color=colors)
    ax.set_xticks(range(NUM_CLASSES), [f"{CLASS_NAMES[c]} ({counts[c]})" for c in order], rotation=75,
                  ha="right", fontsize=8)
    ax.set_ylim(max(0, f1s.min() - 0.05), 1.0)
    ax.set_ylabel("F1 testa kopā")
    ax.set_title("F1 katrai klasei (iekavās — treniņa attēlu skaits), sakārtots no sliktākās")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


# ---------------------------------------------------------------- HTML

def write_html(sections, metrics, path):
    toc = "\n".join(f'<li><a href="#fig{n}">{n}. att. {html.escape(title)}</a></li>'
                    for n, (title, _, _, _) in enumerate(sections, 1))
    body = []
    for n, (title, image, conclusion, extra) in enumerate(sections, 1):
        body.append(f"""
<section id="fig{n}">
  <h2>{n}. attēls. {html.escape(title)}</h2>
  <img src="{image}" alt="{html.escape(title)}">
  <p class="concl"><b>Secinājums.</b> {conclusion}</p>
  {extra}
</section>""")
    path.write_text(f"""<!DOCTYPE html>
<html lang="lv">
<head>
<meta charset="utf-8">
<title>GTSRB ceļa zīmju atpazīšana — Gundars</title>
<style>
  body {{ font-family: system-ui, sans-serif; max-width: 1100px; margin: 2em auto; padding: 0 1em; color: #222;
          line-height: 1.5; }}
  img {{ max-width: 100%; border: 1px solid #ddd; }}
  section {{ margin: 2.5em 0; }}
  table {{ border-collapse: collapse; margin: 1em 0; }}
  td, th {{ border: 1px solid #ccc; padding: 4px 10px; text-align: left; }}
  td.num {{ text-align: right; }}
  .summary {{ background: #f3f7f3; padding: 1em 1.5em; border-left: 4px solid #4a4; }}
  .concl {{ background: #f7f7f7; padding: .6em 1em; }}
</style>
</head>
<body>
<h1>Ceļa zīmju atpazīšana ar CNN (GTSRB, 43 klases)</h1>
<div class="summary">{metrics}</div>
<h2>Saturs</h2>
<ol style="list-style:none;padding-left:0">{toc}</ol>
{''.join(body)}
<hr><p><small>Atskaiti izveidoja <code>evaluate.py</code>. Visur <code>seed=42</code>.</small></p>
</body>
</html>
""", encoding="utf-8")


def table(headers, rows, num_cols=()):
    head = "".join(f"<th>{h}</th>" for h in headers)
    lines = "".join("<tr>" + "".join(f'<td class="num">{c}</td>' if j in num_cols else f"<td>{c}</td>"
                                     for j, c in enumerate(r)) + "</tr>" for r in rows)
    return f"<table><tr>{head}</tr>{lines}</table>"


def main():
    REPORT.mkdir(exist_ok=True)
    results = load_json(REPORT / "experiments.json")
    ckpt = torch.load(ARTIFACTS / "best.pt", weights_only=False)
    model = SignNet(**ckpt["config"])
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    mean, std = ckpt["mean"], ckpt["std"]
    best = next(r for r in results if r["name"] == ckpt["experiment"])
    print(f"Labākais modelis: {best['title']}, {ckpt['epoch']}. epoha", flush=True)

    data, frames = load_splits(ckpt["roi"], with_test=True)
    x_test_raw, y_test = data["test"]
    x_val_raw, y_val = data["val"]
    probs = predict(model, to_tensor(x_test_raw, mean, std)).numpy()
    pred = probs.argmax(1)
    acc = accuracy_score(y_test, pred)
    macro_f1 = f1_score(y_test, pred, average="macro")
    f1s = f1_score(y_test, pred, average=None, labels=range(NUM_CLASSES))
    cm = confusion_matrix(y_test, pred, labels=range(NUM_CLASSES))
    print(f"Tests: accuracy {acc * 100:.2f} %, macro F1 {macro_f1:.4f}", flush=True)

    print("Zīmē grafikus ...", flush=True)
    train_counts = np.bincount(frames["train"]["ClassId"], minlength=NUM_CLASSES)
    fig_class_examples(frames["train"], REPORT / "class_examples.png")
    fig_class_counts(frames, REPORT / "class_counts.png")
    plot_curves(results, REPORT / "training_curves.png")
    fig_experiments(results, REPORT / "experiments.png")
    chosen, kinds, bright, sharp = pick_hard(frames["test"], x_test_raw)
    fig_prediction_grid(frames["test"], probs, y_test, chosen, kinds, REPORT / "prediction_grid.png")
    fig_confusion(cm, REPORT / "confusion_matrix.png")
    filters = fig_feature_maps(model, x_val_raw, y_val, mean, std, REPORT / "feature_maps.png")
    errors = fig_worst_errors(frames["test"], frames["train"], probs, y_test, bright, sharp,
                              REPORT / "worst_errors.png")
    fig_per_class_f1(f1s, train_counts, REPORT / "per_class_f1.png")

    # -------- skaitļi tekstam
    off = cm.copy()
    np.fill_diagonal(off, 0)
    pair_counts = off + off.T
    pairs = []
    for flat in np.argsort(np.triu(pair_counts, 1), axis=None)[::-1][:8]:
        i, j = np.unravel_index(flat, cm.shape)
        if pair_counts[i, j]:
            if off[j, i] > off[i, j]:
                i, j = j, i
            pairs.append((i, j, off[i, j], off[j, i]))
    grid_correct = int((pred[chosen] == y_test[chosen]).sum())
    over = overfit_epoch(best["history"])
    base_over = overfit_epoch(results[0]["history"])
    vl = best["history"]["val_loss"]
    rise = (vl[-1] - min(vl)) / min(vl)
    small = train_counts < 400
    baseline = results[0]
    counts_min, counts_max = train_counts.min(), train_counts.max()

    metrics = {"experiment": best["name"], "epoch": ckpt["epoch"], "val_accuracy": best["best_val_acc"],
               "test_accuracy": acc, "test_macro_f1": macro_f1, "test_errors": int((pred != y_test).sum()),
               "test_images": len(y_test), "overfit_epoch": over,
               "most_confused": [{"true": CLASS_NAMES[i], "pred": CLASS_NAMES[j], "count": int(a + b)}
                                 for i, j, a, b in pairs],
               "worst_errors": errors, "filters": filters}
    save_json(REPORT / "metrics.json", metrics)

    exp_rows = [(html.escape(r["title"]), f"{r['parameters']:,}".replace(",", " "), r["best_epoch"],
                 pct(r["best_val_acc"]), f"{sum(r['history']['seconds']) / 60:.1f} min") for r in results]
    summary = (
        f"<p><b>Labākais modelis:</b> {html.escape(best['title'])} (izvēlēts pēc validācijas, "
        f"{ckpt['epoch']}. epoha). Validācijā {pct(best['best_val_acc'])}.</p>"
        f"<p><b>Testa kopā (12 630 attēli): accuracy {pct(acc)}, macro F1 {macro_f1:.4f}</b> — "
        f"mērķis ≥ 95 % {'sasniegts' if acc >= 0.95 else 'nav sasniegts'}. "
        f"Kļūdas: {int((pred != y_test).sum())} attēlos.</p>"
        + table(["Eksperiments", "Parametri", "Lab. epoha", "Val. accuracy", "Laiks"], exp_rows, (1, 2, 3, 4))
        + "<p>Testa kopa izmantota tikai šim gala vērtējumam. Eksperimentu salīdzinājums — 4. att., "
          "līknes — 3. att.</p>")

    exp_steps = "; ".join(
        f"{html.escape(b['title'])}: {'+' if b['best_val_acc'] >= a['best_val_acc'] else '−'}"
        f"{abs(b['best_val_acc'] - a['best_val_acc']) * 100:.2f} p. p."
        for a, b in zip(results, results[1:]))

    confused_rows = [(f"{CLASS_NAMES[i]} → {CLASS_NAMES[j]}", a + b, a, b) for i, j, a, b in pairs]
    filter_text = "; ".join(f"filtrs {f} — {html.escape(what)}" for f, what, _ in filters[:5])
    error_rows = [(e["path"], e["size"], html.escape(e["true"]), html.escape(e["pred"]), pct(e["confidence"], 1),
                   html.escape(e["reason"])) for e in errors]
    worst_f1 = np.argsort(f1s)[:3]

    sections = [
        ("Katras klases piemēri", "class_examples.png",
         "Zīmes ir dažādā izmērā, apgaismojumā un asumā; daudzas ir tumšas vai izplūdušas. Vairākas klases "
         "(ātruma ierobežojumi, brīdinājuma trīsstūri) atšķiras tikai ar iekšējo simbolu — tās būs grūtākās "
         "(skat. 6. att.).", ""),
        ("Klašu lielums", "class_counts.png",
         f"Klases nav līdzsvarotas: treniņā {counts_min}–{counts_max} attēli klasē. "
         f"{int(small.sum())} klasēs ir mazāk par 400 attēliem, tāpēc kopējā accuracy var slēpt sliktu darbu ar "
         "retajām klasēm — tāpēc skatāmies arī macro F1 (skat. 9. att.).", ""),
        ("Treniņa līknes", "training_curves.png",
         f"Augšā — visi eksperimenti (aplis — mazākais validācijas loss), apakšā — labākais. "
         f"<b>Bāzes modelis</b> (bez Dropout un augmentācijas) skaidri pārmācās: validācijas loss ir mazākais "
         f"{base_over}. epohā un pēc tam aug, kamēr treniņa loss turpina krist līdz "
         f"{results[0]['history']['train_loss'][-1]:.4f}; treniņā tas sasniedz "
         f"{pct(results[0]['history']['train_acc'][-1])}, validācijā tikai {pct(baseline['best_val_acc'])}. "
         + (f"<b>Labākajam modelim</b> validācijas loss mazākais ir {over}. epohā (sarkanā līnija), bet pēc tam "
            f"pieaug tikai par {rise * 100:.0f} % — pārmācīšanās praktiski nav. To novērš BatchNorm, Dropout, "
            "augmentācija un cosine learning rate, kas beigās gandrīz aptur mācīšanos."
            if over else "<b>Labākajam modelim</b> validācijas loss krīt līdz pēdējai epohai, tātad pārmācīšanās "
                         "nav — to novērš BatchNorm, Dropout, augmentācija un cosine learning rate."), ""),
        ("Eksperimentu salīdzinājums", "experiments.png",
         f"Katrs uzlabojums pievienots iepriekšējam: {exp_steps} Izvēle balstīta tikai uz validācijas kopu.", ""),
        ("Zīmju minēšanas režģis", "prediction_grid.png",
         f"No 16 grūtajiem testa attēliem (4 tumšākie, 4 izplūdušākie, 4 mazākie un 4 nejauši) pareizi atpazīti "
         f"{grid_correct}. Pat ļoti tumšas zīmes modelis bieži atpazīst, jo normalizācija un spilgtuma "
         "augmentācija māca neskatīties uz absolūto gaišumu.", ""),
        ("Kļūdu matrica", "confusion_matrix.png",
         "Gandrīz visa masa ir uz diagonāles. Biežāk jauktās „dvīņu zīmes” ir tabulā zemāk — tās parasti ir "
         "vienas formas zīmes, kas atšķiras tikai ar ciparu vai simbolu.",
         table(["Īstā → minējums", "Kopā", "īstā → minējums", "pretēji"], confused_rows, (1, 2, 3))),
        ("Vislielākās pārliecības kļūdas", "worst_errors.png",
         "Trīs kļūdas, kurās modelis bija vispārliecinātākais. Iemesli zemāk aprēķināti no attēla izmēra, gaišuma "
         "un asuma, salīdzinot ar testa kopas mediānu.",
         table(["Fails", "Izmērs", "Īstā", "Minējums", "Pārliecība", "Iespējamais iemesls"], error_rows)),
        ("Pirmā slāņa feature maps", "feature_maps.png",
         f"Pirmais Conv2D slānis darbojas kā vienkārši detektori. Šai zīmei: {filter_text}. Daži filtri izceļ "
         "sarkano apli, citi — cipara kontūras; nākamie slāņi no tiem saliek formas un simbolus.", ""),
        ("F1 katrai klasei", "per_class_f1.png",
         f"Sliktākās klases: {', '.join(f'{CLASS_NAMES[c]} (F1 {f1s[c]:.3f})' for c in worst_f1)}. Accuracy "
         f"{pct(acc)} ir vidējais pa attēliem, kur lielās klases dominē; macro F1 {macro_f1:.4f} ir vidējais pa "
         "klasēm, tāpēc labāk parāda darbu ar retajām klasēm.", ""),
    ]
    summary += f"<p>{len(sections)} attēli atskaitē.</p>"
    write_html(sections, summary, REPORT / "report.html")
    print(f"Atskaite: {REPORT / 'report.html'}")


if __name__ == "__main__":
    main()
