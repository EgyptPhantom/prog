"""Gala vērtējums testa kopā un report/report.html izveide.

    python evaluate.py      # pēc train.py

Testa kopu izmanto tikai šeit - modelis jau ir izvēlēts pēc validācijas kopas.
"""
import html
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, LogNorm  # noqa: E402
from PIL import Image  # noqa: E402
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score  # noqa: E402

from common import (BLUE, CLASS_NAMES, DATA_DIR, GREEN, INK, INK_2, MODEL_DIR,  # noqa: E402
                    NUM_CLASSES, RED, REPORT_DIR, SEED, get_gtsrb_data, load_checkpoint,
                    load_images, normalize, predict_proba, seed_everything, setup_style,
                    split_train_val, to_tensor)

BLUES = LinearSegmentedColormap.from_list("blues", ["#e3effd", "#84b9f3", "#2370cd", "#0e3d7e"])

# Zīmju grupas pēc formas - kļūdu skaidrojumam
GROUPS = {
    "ātruma ierobežojumi (sarkans aplis ar cipariem)": {0, 1, 2, 3, 4, 5, 7, 8},
    "ierobežojumu beigas (pelēka, ar svītru)": {6, 32, 41, 42},
    "brīdinājuma trijstūri": {11, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31},
    "zilas rīkojuma zīmes (bultas)": {33, 34, 35, 36, 37, 38, 39, 40},
    "sarkans aplis ar zīmējumu": {9, 10, 15, 16},
}


def group_of(c):
    return next((g for g, s in GROUPS.items() if c in s), None)


def short(c, n=22):
    name = CLASS_NAMES[c]
    return name if len(name) <= n else name[:n - 1] + "…"


def save(fig, name):
    fig.savefig(REPORT_DIR / name)
    plt.close(fig)
    print("  saglabāts: report/" + name)


def show_image(path, size=96):
    with Image.open(DATA_DIR / path) as im:
        return np.asarray(im.convert("RGB").resize((size, size), Image.BILINEAR))


# ---------------------------------------------------------------------------
# Attēlu kvalitātes mēri (tumšs / izplūdis / slīps)
# ---------------------------------------------------------------------------
def quality(test_df, arr):
    gray = arr.astype(np.float32).mean(3)
    brightness = gray.mean((1, 2))
    lap = (-4 * gray[:, 1:-1, 1:-1] + gray[:, :-2, 1:-1] + gray[:, 2:, 1:-1]
           + gray[:, 1:-1, :-2] + gray[:, 1:-1, 2:])
    sharpness = lap.var((1, 2))  # maza vērtība = izplūdis
    w = (test_df["Roi.X2"] - test_df["Roi.X1"]).to_numpy()
    h = (test_df["Roi.Y2"] - test_df["Roi.Y1"]).to_numpy()
    tilt = np.abs(np.log(w / h))  # liela vērtība = zīme redzama slīpi (saspiesta)
    return brightness, sharpness, tilt


def reasons(i, true, pred, test_df, brightness, sharpness, tilt):
    out = []
    if brightness[i] < np.percentile(brightness, 10):
        out.append(f"tumšs attēls (spilgtums {brightness[i]:.0f}/255)")
    if sharpness[i] < np.percentile(sharpness, 10):
        out.append("izplūdis attēls")
    if tilt[i] > np.percentile(tilt, 90):
        out.append("zīme redzama slīpi")
    if test_df.Width.iloc[i] < 35:
        out.append(f"mazs attēls ({test_df.Width.iloc[i]}x{test_df.Height.iloc[i]} px)")
    g = group_of(true)
    if g and g == group_of(pred):
        out.append(f"abas zīmes ir {g}")
    return out


# ---------------------------------------------------------------------------
# Grafiki
# ---------------------------------------------------------------------------
def plot_grid(test_df, proba, y, brightness, sharpness, tilt):
    rng = np.random.default_rng(SEED)
    n = len(y)
    chosen, tags = [], []

    def take(pool, tag, k=4):
        pool = [i for i in pool if i not in chosen]
        for i in rng.choice(pool, k, replace=False):
            chosen.append(int(i))
            tags.append(tag)

    take(np.argsort(brightness)[: n // 30], "tumša")
    take(np.argsort(sharpness)[: n // 30], "izplūdusi")
    take(np.argsort(-tilt)[: n // 30], "slīpa")
    take(np.arange(n), "nejauša", 2)
    take(np.where(proba.argmax(1) != y)[0], "kļūda", 2)

    fig, axes = plt.subplots(4, 4, figsize=(12, 13.5))
    for ax, i, tag in zip(axes.flat, chosen, tags):
        top = np.argsort(-proba[i])[:2]
        ok = top[0] == y[i]
        ax.imshow(show_image(test_df.Path.iloc[i], 128))
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
        for s in ax.spines.values():
            s.set_visible(True)
            s.set_color(GREEN if ok else RED)
            s.set_linewidth(5)
        ax.set_title(f"{tag}" + ("" if ok else f" · īstā: {short(y[i], 18)}"),
                     fontsize=9, fontweight="normal", color=INK_2, pad=4)
        ax.set_xlabel(f"{'✔' if ok else '✘'} {short(top[0])}: {proba[i, top[0]]:.0%}\n"
                      f"{short(top[1])}: {proba[i, top[1]]:.0%}", fontsize=9, color=INK)
    fig.suptitle("Zīmju minēšanas režģis (testa kopa): zaļš rāmītis = pareizi, sarkans = kļūda",
                 x=0.01, ha="left", fontsize=13, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.975), h_pad=2.5)
    save(fig, "prediction_grid.png")
    return int(sum(np.argmax(proba[i]) == y[i] for i in chosen[:12]))  # grūtās: tumšas/izplūdušas/slīpas


def plot_confusion(y, pred):
    cm = confusion_matrix(y, pred, labels=range(NUM_CLASSES))
    fig, ax = plt.subplots(figsize=(14, 13))
    shown = np.ma.masked_where(cm == 0, cm)
    im = ax.imshow(shown, cmap=BLUES, norm=LogNorm(vmin=1, vmax=cm.max()))
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks(range(NUM_CLASSES), range(NUM_CLASSES), fontsize=7)
    ax.set_yticks(range(NUM_CLASSES), [f"{short(c, 24)}  {c}" for c in range(NUM_CLASSES)],
                  fontsize=7)
    ax.tick_params(length=0)
    for i in range(NUM_CLASSES):
        for j in range(NUM_CLASSES):
            if i != j and cm[i, j] >= 3:
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=6,
                        color="white" if cm[i, j] > 30 else INK)
    ax.set_xlabel("Modeļa prognoze (klases numurs)")
    ax.set_ylabel("Īstā klase")
    cb = fig.colorbar(im, ax=ax, shrink=0.6, pad=0.01)
    cb.set_label("Attēlu skaits (log skala)")
    ax.set_title("Kļūdu matrica 43x43 (testa kopa); ārpus diagonāles skaitļi ≥ 3")
    save(fig, "confusion_matrix.png")
    off = cm.copy()
    np.fill_diagonal(off, 0)
    pairs = sorted(((off[a, b] + off[b, a], a, b) for a in range(NUM_CLASSES)
                    for b in range(a + 1, NUM_CLASSES)), reverse=True)
    return cm, [(int(n), a, b, int(off[a, b]), int(off[b, a])) for n, a, b in pairs[:5] if n > 0]


def plot_per_class_f1(y, pred, train_counts):
    f1 = f1_score(y, pred, average=None, labels=range(NUM_CLASSES))
    order = np.argsort(f1)
    fig, ax = plt.subplots(figsize=(9, 10))
    yy = np.arange(NUM_CLASSES)
    worst = set(order[:5])
    ax.barh(yy, f1[order], color=[RED if c in worst else BLUE for c in order], height=0.7)
    ax.set_yticks(yy, [f"{c}: {short(c, 28)}" for c in order], fontsize=8)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    lo = max(0.0, np.floor(f1.min() * 10) / 10 - 0.05)
    ax.set_xlim(lo, 1.0)
    for yi, c in zip(yy, order):
        ax.text(lo + 0.003, yi, f"{train_counts[c]} treniņā", va="center", fontsize=7,
                color="white")
        ax.text(f1[c] + 0.002, yi, f"{f1[c]:.3f}", va="center", fontsize=7, color=INK_2)
    ax.set_xlabel(f"F1 testa kopā (x ass sākas pie {lo:.2f}); sarkans = 5 vājākās klases")
    ax.set_title("F1 katrai klasei (sakārtots no vājākās)")
    save(fig, "per_class_f1.png")
    return f1


def plot_feature_maps(model, ck, x_test, y, proba, test_df, brightness):
    # skaidra STOP zīme, ko modelis atpazīst droši
    cand = [i for i in np.where((y == 14) & (proba[:, 14] > 0.99))[0]
            if brightness[i] > np.percentile(brightness, 50)]
    i = int(cand[0])
    x = normalize(x_test[i:i + 1], ck["mean"], ck["std"])
    with torch.no_grad():
        maps = model.first_layer_maps(x)[0].cpu().numpy()
    k = 8
    pick = np.argsort(-maps.reshape(len(maps), -1).std(1))[:k]  # aktīvākie filtri
    fig = plt.figure(figsize=(14, 4.4))
    gs = fig.add_gridspec(2, 6, width_ratios=[2, 1, 1, 1, 1, 0.02], wspace=0.08, hspace=0.25)
    ax = fig.add_subplot(gs[:, 0])
    ax.imshow(x_test[i].permute(1, 2, 0).cpu().numpy())
    ax.set_title(f"Ieeja: {CLASS_NAMES[14]} ({x_test.shape[-1]}x{x_test.shape[-1]})",
                 fontsize=10)
    ax.axis("off")
    for n, f in enumerate(pick):
        a = fig.add_subplot(gs[n // 4, 1 + n % 4])
        a.imshow(maps[f], cmap="gray")
        a.set_title(f"filtrs {f}", fontsize=9, fontweight="normal", color=INK_2)
        a.axis("off")
    fig.suptitle("Filtru redze: pirmā Conv2D slāņa feature maps (pēc ReLU); gaišs = filtrs reaģē",
                 x=0.01, ha="left", fontsize=13, fontweight="bold")
    save(fig, "feature_maps.png")
    w = model.features[0].weight.detach().cpu().numpy()[pick]
    return i, [int(f) for f in pick], w


def plot_worst(test_df, proba, y, pred, x_test, k=3):
    conf = proba[np.arange(len(y)), pred]
    wrong = np.where(pred != y)[0]
    worst = wrong[np.argsort(-conf[wrong])][:k]
    fig, axes = plt.subplots(k, 3, figsize=(11, 3.6 * k),
                             gridspec_kw=dict(width_ratios=[1, 1, 1.6]))
    for row, i in zip(axes, worst):
        row[0].imshow(show_image(test_df.Path.iloc[i], 128))
        row[0].set_title("oriģināls attēls", fontsize=9, fontweight="normal", color=INK_2)
        row[1].imshow(x_test[i].permute(1, 2, 0).cpu().numpy())
        row[1].set_title("ko redz modelis", fontsize=9, fontweight="normal", color=INK_2)
        for a in row[:2]:
            a.axis("off")
        top = np.argsort(-proba[i])[:3]
        txt = (f"Īstā: {y[i]} {CLASS_NAMES[y[i]]}\n"
               f"Modelis: {pred[i]} {CLASS_NAMES[pred[i]]}\n\n"
               + "\n".join(f"  {CLASS_NAMES[c]}: {proba[i, c]:.1%}" for c in top))
        row[2].axis("off")
        row[2].text(0, 0.5, txt, va="center", fontsize=10, color=INK)
    fig.suptitle("3 testa attēli, kuros modelis kļūdījās ar vislielāko pārliecību",
                 x=0.01, ha="left", fontsize=13, fontweight="bold")
    fig.tight_layout()
    save(fig, "worst_errors.png")
    return [int(i) for i in worst]


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------
def pct(x):
    return f"{x * 100:.2f}&nbsp;%"


def write_html(ctx):
    figs = ctx["figs"]
    toc = "\n".join(f'<li><a href="#fig{n}">{n}. att. {html.escape(t)}</a></li>'
                    for n, (t, _, _) in enumerate(figs, 1))
    body = "\n".join(
        f'<section id="fig{n}"><h2>{n}. att. {html.escape(t)}</h2>'
        f'<img src="{src}" alt="{html.escape(t)}"><p class="concl">{concl}</p></section>'
        for n, (t, src, concl) in enumerate(figs, 1))
    rows = "\n".join(
        f"<tr{' class=best' if r['name'] == ctx['best'] else ''}><td>{html.escape(r['name'])}</td>"
        f"<td>{pct(r['best_val_acc'])}</td><td>{r['best_epoch']}</td>"
        f"<td>{r['params']:,}</td><td>{r['seconds']:.0f}&nbsp;s</td></tr>"
        for r in ctx["results"])
    page = f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ceļa zīmju atpazīšana (GTSRB) — atskaite</title>
<style>
body {{ font-family: system-ui, "Segoe UI", sans-serif; color: #191919; background: #f9f9f9;
       max-width: 1100px; margin: 2rem auto; padding: 0 1rem; line-height: 1.55; }}
h1 {{ font-size: 1.6rem; margin-bottom: .25rem; }}
h2 {{ font-size: 1.15rem; margin: 0 0 .5rem; }}
section, .card {{ background: #fff; border: 1px solid rgba(11,11,11,.1); border-radius: 8px;
                 padding: 1rem 1.25rem; margin-bottom: 1.25rem; }}
img {{ max-width: 100%; height: auto; display: block; margin: .5rem auto; }}
.concl {{ color: #333; border-left: 3px solid #257de0; padding-left: .75rem; }}
.sub {{ color: #666; margin-top: 0; }}
.kpi {{ display: flex; gap: 2rem; flex-wrap: wrap; }}
.kpi div {{ min-width: 160px; }} .kpi b {{ display: block; font-size: 2rem; }}
.kpi span {{ color: #666; font-size: .9rem; }}
table {{ border-collapse: collapse; width: 100%; font-size: .92rem; }}
th, td {{ text-align: left; padding: .35rem .6rem; border-bottom: 1px solid #e7e7e7; }}
td:not(:first-child), th:not(:first-child) {{ text-align: right; font-variant-numeric: tabular-nums; }}
tr.best td {{ font-weight: 600; background: #eef6ee; }}
ol {{ columns: 2; }}
</style></head><body>
<h1>Ceļa zīmju atpazīšana (GTSRB)</h1>
<p class="sub">Valters Kudiņš · CNN no nulles (PyTorch) · atskaiti izveidoja <code>evaluate.py</code></p>

<div class="card"><h2>Gala rezultāts testa kopā ({ctx['n_test']:,} attēli)</h2>
<div class="kpi">
<div><b>{pct(ctx['acc'])}</b><span>Accuracy (mērķis ≥ 95&nbsp;%)</span></div>
<div><b>{pct(ctx['macro_f1'])}</b><span>macro F1</span></div>
<div><b>{ctx['n_wrong']:,}</b><span>kļūdas no {ctx['n_test']:,}</span></div>
</div>
<p>Modelis: <b>{html.escape(ctx['best'])}</b>, izvēlēts pēc validācijas precizitātes (skat. 5. att.).
Testa kopa izmantota tikai šim gala mērījumam.</p></div>

<div class="card"><h2>Saturs</h2><ol>{toc}</ol></div>

<div class="card"><h2>Eksperimentu tabula (validācijas kopa, {ctx['n_val']:,} attēli)</h2>
<table><tr><th>Eksperiments</th><th>Val. accuracy</th><th>Labākā epoha</th><th>Parametri</th><th>Laiks</th></tr>
{rows}</table>
<p>Katrs solis 1–6 pieliek vienu izmaiņu iepriekšējam; 7. pārbauda lielāku attēla izmēru. Treknrakstā
izvēlētais modelis.</p></div>

{body}
</body></html>"""
    (REPORT_DIR / "report.html").write_text(page, encoding="utf-8")
    print("  saglabāts: report/report.html")


def main():
    seed_everything(SEED)
    setup_style()
    exp = json.loads((REPORT_DIR / "experiments.json").read_text(encoding="utf-8"))
    model, ck = load_checkpoint(MODEL_DIR / "best.pt")
    cfg = ck["cfg"]
    print(f"Modelis: {ck['name']}  ({cfg['size']}x{cfg['size']}, roi={cfg['roi']})")

    train_df, test_df = get_gtsrb_data()
    arr = load_images(test_df, cfg["size"], cfg["roi"], "test")
    x_test = to_tensor(arr)
    y = test_df.ClassId.to_numpy()

    proba = predict_proba(model, x_test, ck["mean"], ck["std"])
    pred = proba.argmax(1)
    acc = accuracy_score(y, pred)
    macro_f1 = f1_score(y, pred, average="macro")
    print(f"\nTESTA KOPA: accuracy {acc:.4f}, macro F1 {macro_f1:.4f}, "
          f"kļūdas {int((pred != y).sum())} no {len(y)}")

    print("\nGrafiki:")
    brightness, sharpness, tilt = quality(test_df, arr)
    train_counts = train_df.ClassId.value_counts().sort_index().to_numpy()
    grid_hard_ok = plot_grid(test_df, proba, y, brightness, sharpness, tilt)
    cm, pairs = plot_confusion(y, pred)
    f1 = plot_per_class_f1(y, pred, train_counts)
    fm_idx, fm_filters, _ = plot_feature_maps(model, ck, x_test, y, proba, test_df, brightness)
    worst = plot_worst(test_df, proba, y, pred, x_test)

    # Kļūdu analīze tekstā
    worst_info = []
    print("\n3 pārliecinātākās kļūdas:")
    for i in worst:
        r = reasons(i, int(y[i]), int(pred[i]), test_df, brightness, sharpness, tilt)
        worst_info.append(dict(index=i, path=test_df.Path.iloc[i], true=int(y[i]),
                               pred=int(pred[i]), conf=float(proba[i, pred[i]]), reasons=r))
        print(f"  {test_df.Path.iloc[i]}: īstā {CLASS_NAMES[y[i]]}, modelis {CLASS_NAMES[pred[i]]} "
              f"({proba[i, pred[i]]:.1%}); pazīmes: {', '.join(r) or '-'}")

    # Kļūdu īpatsvars "grūtajos" attēlos
    def err_rate(mask):
        return float((pred[mask] != y[mask]).mean())
    dark = brightness < np.percentile(brightness, 10)
    blurry = sharpness < np.percentile(sharpness, 10)
    small = test_df.Width.to_numpy() < 35
    hard = dict(visi=err_rate(np.ones_like(dark)), tumsie=err_rate(dark),
                izpludusie=err_rate(blurry), mazie=err_rate(small))
    print("  kļūdu īpatsvars:", ", ".join(f"{k} {v:.2%}" for k, v in hard.items()))

    results = exp["results"]
    best = next(r for r in results if r["name"] == exp["best"])
    base = results[0]
    counts = train_df.ClassId.value_counts()
    worst5 = np.argsort(f1)[:5]
    corr = np.corrcoef(train_counts, f1)[0, 1]

    pair_txt = "; ".join(f"<b>{CLASS_NAMES[a]}</b> ↔ <b>{CLASS_NAMES[b]}</b> ({n}× : {ab}+{ba})"
                         for n, a, b, ab, ba in pairs[:3])
    worst_txt = "; ".join(
        f"{CLASS_NAMES[w['true']]} → {CLASS_NAMES[w['pred']]} ({w['conf']:.0%}"
        + (f"; {', '.join(w['reasons'])}" if w["reasons"] else "") + ")" for w in worst_info)
    base_over = (f"Bāzes modelim validācijas loss mazākais ir {base['overfit_epoch']}. epohā, pēc tam tas "
                 f"aug, kamēr treniņa loss turpina krist: tur sākas pārmācīšanās (pārtrauktā līnija)."
                 if base["overfit_rising"] else
                 f"Bāzes modelim validācijas loss mazākais ir {base['overfit_epoch']}. epohā.")
    best_gap = best["history"]["train_acc"][-1] - best["history"]["val_acc"][-1]
    # Ieguvums katram solim salīdzinājumā ar iepriekšējo (7. salīdzina ar 5., uz kura tas balstās)
    prev = {r["name"]: results[k - 1]["best_val_acc"] for k, r in enumerate(results) if k}
    if len(results) >= 7:
        prev[results[6]["name"]] = results[4]["best_val_acc"]
    gains = sorted(((r["best_val_acc"] - prev[r["name"]], r["name"].split(". ", 1)[-1])
                    for r in results[1:]), reverse=True)

    figs = [
        ("Klašu lielums", "class_counts.png",
         f"Klases nav līdzsvarotas: no {counts.min()} līdz {counts.max()} attēliem klasē. Tāpēc papildus "
         f"accuracy skatās arī macro F1, kur katrai klasei ir vienāds svars (skat. 8. att.)."),
        ("Attēli no katras klases", "class_examples.png",
         "Attēli ir ļoti dažādi: tumši, izplūduši, pārgaismoti, dažāda izmēra. Daudzas klases atšķiras tikai ar "
         "sīku detaļu (cipari ātruma zīmēs, simbols trijstūrī)."),
        ("Treniņa līknes: bāzes modelis", "training_curves_baseline.png",
         base_over + f" Treniņa precizitāte sasniedz {base['history']['train_acc'][-1]:.1%}, validācijas tikai "
         f"{base['best_val_acc']:.1%} - modelis iegaumē treniņa attēlus."),
        ("Treniņa līknes: izvēlētais modelis", "training_curves.png",
         f"Ar Roi, BatchNorm, Dropout un augmentāciju plaisa starp treniņu un validāciju beigās ir "
         f"{best_gap * 100:+.1f} procentpunkti, un validācijas loss vairs neaug: pārmācīšanās ir mazināta. "
         f"Labākā validācijas precizitāte: {best['best_val_acc']:.2%} ({best['best_epoch']}. epohā)."),
        ("Eksperimentu salīdzinājums", "experiments.png",
         f"No {base['best_val_acc']:.2%} (bāze) līdz {best['best_val_acc']:.2%} ({best['name']}). "
         "Lielākie ieguvumi: " + ", ".join(f"{n} ({d * 100:+.2f} pp)" for d, n in gains[:3])
         + ". Precīzi skaitļi ir tabulā augšā."),
        ("Zīmju minēšanas režģis", "prediction_grid.png",
         f"16 testa zīmes: pa 4 tumšas, izplūdušas un slīpas (nejauši no 3&nbsp;% grūtāko), 2 nejaušas un "
         f"2 nejauši izvēlētas kļūdas. No 12 grūtajām modelis pareizi atpazina "
         f"{grid_hard_ok}. Kopumā kļūdu īpatsvars tumšajos attēlos ir "
         f"{hard['tumsie']:.1%}, izplūdušajos {hard['izpludusie']:.1%}, mazajos (&lt;35 px) "
         f"{hard['mazie']:.1%}, bet visos {hard['visi']:.1%}."),
        ("Kļūdu matrica 43×43", "confusion_matrix.png",
         f"Gandrīz viss ir uz diagonāles. Biežāk jauktās \"dvīņu zīmes\": {pair_txt}. "
         f"Tās ir vienādas formas un krāsas zīmes, kas atšķiras tikai ar mazu detaļu."),
        ("F1 katrai klasei", "per_class_f1.png",
         f"Vājākās klases: " + ", ".join(f"{CLASS_NAMES[c]} ({f1[c]:.3f})" for c in worst5[:3])
         + f". Korelācija starp klases lielumu treniņā un F1: {corr:+.2f}. Accuracy ({acc:.2%}) "
         f"to neparāda, jo lielās klases \"nosedz\" mazās; macro F1 ({macro_f1:.2%}) katrai klasei dod vienādu svaru."),
        ("Filtru redze (pirmais Conv2D slānis)", "feature_maps.png",
         "Katrs filtrs ir 3×3 krāsu raksts, kas \"slīd\" pa attēlu un iedegas, kur atrod savu rakstu. "
         "Šeit filtri 26 un 17 izceļ astoņstūra augšējās un slīpās malas (malu detektori), filtrs 11 - burtu "
         "vertikālās līnijas, filtri 16, 19, 24 un 2 - gaišos burtus uz sarkanā fona (krāsu kontrasts), filtrs 28 - "
         "kreisās malas. Nākamie slāņi no šīm vienkāršajām pazīmēm saliek formas un simbolus."),
        ("3 pārliecinātākās kļūdas", "worst_errors.png",
         "Kļūdas: " + worst_txt + ". Sīkāks skaidrojums ir README.md."),
    ]

    write_html(dict(figs=figs, results=results, best=exp["best"], acc=acc, macro_f1=macro_f1,
                    n_test=len(y), n_wrong=int((pred != y).sum()),
                    n_val=len(split_train_val(train_df)[1])))
    (REPORT_DIR / "results.json").write_text(json.dumps(dict(
        model=exp["best"], test_accuracy=acc, test_macro_f1=macro_f1,
        errors=int((pred != y).sum()), n_test=len(y),
        confused_pairs=[dict(a=CLASS_NAMES[a], b=CLASS_NAMES[b], total=n, a_as_b=ab, b_as_a=ba)
                        for n, a, b, ab, ba in pairs],
        worst_classes=[dict(cls=CLASS_NAMES[c], f1=float(f1[c]), train=int(train_counts[c]))
                       for c in worst5],
        worst_errors=[dict(w, true_name=CLASS_NAMES[w["true"]], pred_name=CLASS_NAMES[w["pred"]])
                      for w in worst_info],
        error_rates=hard, feature_map_image=test_df.Path.iloc[fm_idx], feature_filters=fm_filters,
    ), ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nAtver: report/report.html")


if __name__ == "__main__":
    main()
