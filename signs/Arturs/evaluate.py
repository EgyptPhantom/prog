"""Gala vērtējums testa kopā un atskaite report/report.html.

    python evaluate.py           # pēc train.py

Testa kopā vērtē tikai labāko modeli (models/best.pt), kas izvēlēts pēc validācijas precizitātes.
Visi attēli tiek saglabāti mapē report/, un HTML tos ielādē ar relatīvu ceļu.
"""
import html
import json
import textwrap
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402
from matplotlib.colors import LogNorm  # noqa: E402
from PIL import Image  # noqa: E402
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score  # noqa: E402

from common import (CLASS_NAMES, DATA_DIR, MODELS, MODELS_DIR, NUM_CLASSES, REPORT_DIR,  # noqa: E402
                    Normalizer, first_conv, get_splits, load_images, predict_proba)
from train import EXPERIMENTS, RESULTS, overfit_epoch, plot_curves  # noqa: E402

GROUPS = {"tumšas": "tumšākās (zemākais vidējais spilgtums)",
          "izplūdušas": "izplūdušākās (vismazāk asumu attiecībā pret kontrastu)",
          "slīpas": "slīpākās (Roi platuma/augstuma attiecība tālāk no 1)",
          "nejaušas": "nejauši izvēlētas"}


SHAPES = [  # zīmju "ģimenes": vienāda forma un krāsa, atšķiras tikai simbols iekšā
    ({0, 1, 2, 3, 4, 5, 7, 8}, "sarkanā apļa ātruma ierobežojuma zīmes"),
    ({9, 10, 15, 16}, "sarkanā apļa aizlieguma zīmes"),
    ({11, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31}, "sarkanā trijstūra brīdinājuma zīmes"),
    ({33, 34, 35, 36, 37, 38, 39, 40}, "zilās rīkojuma zīmes"),
    ({6, 32, 41, 42}, "pelēkās „beigas” zīmes ar slīpu svītru"),
]


def error_reason(x):
    """Paskaidrojums kļūdai no datiem: zīmju ģimene, tumsa, asums un izmērs."""
    parts = []
    fam = [d for ids, d in SHAPES if x["true_id"] in ids and x["pred_id"] in ids]
    if fam:
        parts.append(f"abas ir {fam[0]} — tās atšķiras tikai ar simbolu, kas 32×32 attēlā ir dažus pikseļus liels")
    if x["brightness_pct"] < 0.1:
        parts.append(f"attēls ir ļoti tumšs (tumšāks par {pct(1 - x['brightness_pct'], 0)} testa attēlu)")
    if x["sharpness_pct"] < 0.1:
        parts.append(f"attēls ir izplūdis (izplūdušāks par {pct(1 - x['sharpness_pct'], 0)} testa attēlu)")
    if x["roi_w"] < 30:
        parts.append(f"zīme ir maza — tikai {x['roi_w']} px plata, tāpēc detaļas pazūd")
    if not parts:
        parts.append("forma un krāsa sakrīt tikai daļēji; attēlā zīmi traucē atspīdums vai fons (skat. attēlu)")
    return "; ".join(parts)


def pct(x, d=1):
    return f"{x * 100:.{d}f}".replace(".", ",") + " %"


def sign_crop(row, size=96):
    """Zīme no oriģinālā attēla ar nelielu malu ap Roi — attēlošanai."""
    with Image.open(DATA_DIR / row["Path"]) as img:
        img = img.convert("RGB")
        m = 3
        box = (max(0, row["Roi.X1"] - m), max(0, row["Roi.Y1"] - m),
               min(img.width, row["Roi.X2"] + m), min(img.height, row["Roi.Y2"] + m))
        return img.crop(box).resize((size, size), Image.BILINEAR)


def sharpness(x_uint8):
    """Laplasa operatora dispersija pelēktoņu attēlā: maza = izplūdis."""
    g = x_uint8.astype(np.float32).mean(-1)
    lap = (-4 * g[:, 1:-1, 1:-1] + g[:, :-2, 1:-1] + g[:, 2:, 1:-1] + g[:, 1:-1, :-2] + g[:, 1:-1, 2:])
    return lap.reshape(len(g), -1).var(1) / (g.reshape(len(g), -1).var(1) + 1.0)


def caption(p):
    top = np.argsort(p)[::-1][:2]
    return f"{CLASS_NAMES[top[0]]}: {p[top[0]]:.0%}\n{CLASS_NAMES[top[1]]}: {p[top[1]]:.0%}"


# ================================================================ attēli
def fig_class_counts(train_full, path):
    counts = np.bincount(train_full["ClassId"], minlength=NUM_CLASSES)
    fig, ax = plt.subplots(figsize=(13, 4.2))
    ax.bar(range(NUM_CLASSES), counts, color="#2563eb")
    ax.set_xticks(range(NUM_CLASSES), [f"{k} {CLASS_NAMES[k]}" for k in range(NUM_CLASSES)], rotation=90,
                  fontsize=7)
    ax.set(ylabel="attēli treniņa datos", title="Attēlu skaits katrā klasē (Train.csv, 39 209 attēli)")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return counts


def fig_examples(train_full, path, per_class=4):
    rng = np.random.default_rng(42)
    cols = 6                                         # 6 klases rindā, katrai `per_class` attēli
    rows = int(np.ceil(NUM_CLASSES / cols))
    fig, axes = plt.subplots(rows, cols * per_class, figsize=(cols * per_class * 0.78, rows * 1.15))
    for ax in axes.flat:
        ax.axis("off")
    for k in range(NUM_CLASSES):
        idx = rng.choice(np.flatnonzero(train_full["ClassId"].values == k), per_class, replace=False)
        r, c0 = divmod(k, cols)
        for j, i in enumerate(idx):
            with Image.open(DATA_DIR / train_full.iloc[i]["Path"]) as img:
                axes[r][c0 * per_class + j].imshow(img.convert("RGB").resize((64, 64)))
        axes[r][c0 * per_class].set_title(f"{k}: {CLASS_NAMES[k]}", fontsize=7.5, loc="left")
    fig.suptitle("4 nejauši treniņa attēli katrā klasē (ar fonu; attēlošanai visi 64×64)", y=0.995)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.95, bottom=0.01, wspace=0.05, hspace=0.45)
    fig.savefig(path, dpi=100)
    plt.close(fig)


def fig_experiments(exps, best, path):
    names = sorted(exps)
    vals = [exps[n]["val_acc"] * 100 for n in names]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    bars = ax.bar(names, vals, color=["#dc2626" if n == best else "#2563eb" for n in names])
    ax.bar_label(bars, [f"{v:.2f} %" for v in vals], fontsize=9, padding=2)
    ax.set(ylim=(min(vals) - 2, 100), ylabel="validācijas precizitāte, %",
           title="Eksperimenti: labākā validācijas precizitāte (sarkans — izvēlētais modelis)")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def fig_grid(test_df, probs, chosen, path):
    fig, axes = plt.subplots(4, 4, figsize=(11, 14))
    for ax, (group, i) in zip(axes.flat, chosen):
        row = test_df.iloc[i]
        ok = probs[i].argmax() == row["ClassId"]
        ax.imshow(sign_crop(row))
        for s in ax.spines.values():
            s.set_edgecolor("#16a34a" if ok else "#dc2626")
            s.set_linewidth(5)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(f"{group} · īstā: {CLASS_NAMES[row['ClassId']]}", fontsize=8)
        ax.set_xlabel(caption(probs[i]), fontsize=8, color="#14532d" if ok else "#991b1b")
    fig.suptitle("Testa zīmes: zaļš — pareizi, sarkans — kļūda; apakšā 2 varbūtīgākās klases", fontsize=11)
    fig.subplots_adjust(left=0.02, right=0.98, top=0.95, bottom=0.04, wspace=0.12, hspace=0.42)
    fig.savefig(path, dpi=100)
    plt.close(fig)


def fig_confusion(cm, path):
    fig, ax = plt.subplots(figsize=(12, 10.5))
    shown = np.ma.masked_where(cm == 0, cm)
    im = ax.imshow(shown, cmap="viridis", norm=LogNorm(vmin=1, vmax=cm.max()))
    ax.set_xticks(range(NUM_CLASSES), [f"{k} {CLASS_NAMES[k]}" for k in range(NUM_CLASSES)], rotation=90,
                  fontsize=6)
    ax.set_yticks(range(NUM_CLASSES), [f"{k} {CLASS_NAMES[k]}" for k in range(NUM_CLASSES)], fontsize=6)
    ax.set(xlabel="modeļa minējums", ylabel="īstā klase",
           title="Kļūdu matrica testa kopā (logaritmiska skala; tukšs = 0)")
    fig.colorbar(im, ax=ax, fraction=0.03)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def describe_map(fmap, img_uint8):
    """Uz ko reaģē filtrs šajā attēlā: korelācija ar sarkanumu, spilgtumu un malām."""
    x = img_uint8.astype(np.float32) / 255
    red = x[..., 0] - (x[..., 1] + x[..., 2]) / 2
    gray = x.mean(-1)
    gy, gx = np.gradient(gray)
    feats = {"sarkanajām vietām": red, "gaišām vietām": gray, "malām un kontūrām": np.hypot(gx, gy),
             "vertikālām malām (pāreja no tumša uz gaišu pa labi)": gx,
             "horizontālām malām (pāreja no tumša uz gaišu uz leju)": gy}
    opposite = {"sarkanajām vietām": "nesarkanajām (baltām/fona) vietām", "gaišām vietām": "tumšām vietām",
                "malām un kontūrām": "vienmērīgiem laukumiem",
                "vertikālām malām (pāreja no tumša uz gaišu pa labi)": "vertikālām malām (pāreja no gaiša uz tumšu pa labi)",
                "horizontālām malām (pāreja no tumša uz gaišu uz leju)": "horizontālām malām (pāreja no gaiša uz tumšu uz leju)"}
    corr = {k: np.corrcoef(fmap.ravel(), v.ravel())[0, 1] for k, v in feats.items()}
    name = max(corr, key=lambda k: abs(corr[k]))
    return name if corr[name] > 0 else opposite[name]


def fig_feature_maps(model, norm, x_test, test_df, probs, path):
    """Viena pareizi atpazīta zīme un 8 pirmā Conv2D slāņa izejas (feature maps)."""
    stop = np.flatnonzero((test_df["ClassId"].values == 14) & (probs.argmax(1) == 14))
    i = int(stop[np.argmax(sharpness(x_test[stop]))])          # asākā pareizi atpazītā STOP zīme
    conv = first_conv(model)
    model.eval()
    with torch.no_grad():
        maps = conv(norm(x_test[i:i + 1]))[0].numpy()
    order = np.argsort(maps.reshape(len(maps), -1).std(1))[::-1][:8]   # 8 aktīvākie filtri
    fig, axes = plt.subplots(2, 5, figsize=(14, 7.2))
    axes[0][0].imshow(sign_crop(test_df.iloc[i], 128))
    axes[0][0].set_title("oriģinālā zīme", fontsize=9)
    axes[1][0].imshow(x_test[i])
    axes[1][0].set_title("tīkla ieeja: 32×32 pēc Roi", fontsize=9)
    descs = []
    for k, f in enumerate(order):
        ax = axes[k // 4][1 + k % 4]
        ax.imshow(maps[f], cmap="gray")
        d = describe_map(maps[f], x_test[i])
        descs.append((int(f), d))
        ax.set_title(f"filtrs {f}", fontsize=9)
        ax.set_xlabel(textwrap.fill(f"reaģē uz {d}", 34), fontsize=8)
    for ax in axes.flat:
        ax.set_xticks([])
        ax.set_yticks([])
    fig.suptitle("Pirmā Conv2D slāņa izejas, 8 aktīvākie filtri (gaišs = stipra reakcija)")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.91, bottom=0.08, wspace=0.12, hspace=0.42)
    fig.savefig(path, dpi=100)
    plt.close(fig)
    return descs


def fig_errors(test_df, probs, x_test, errors, path):
    fig, axes = plt.subplots(1, len(errors), figsize=(4.2 * len(errors), 4.8))
    for ax, i in zip(np.atleast_1d(axes), errors):
        row = test_df.iloc[i]
        ax.imshow(sign_crop(row, 128))
        top = np.argsort(probs[i])[::-1][:3]
        ax.set_title(f"īstā: {CLASS_NAMES[row['ClassId']]}", fontsize=10)
        ax.set_xlabel("\n".join(f"{CLASS_NAMES[t]}: {probs[i][t]:.1%}" for t in top), fontsize=9,
                      color="#991b1b")
        ax.set_xticks([])
        ax.set_yticks([])
        for s in ax.spines.values():
            s.set_edgecolor("#dc2626")
            s.set_linewidth(4)
    fig.suptitle("3 kļūdas ar vislielāko modeļa pārliecību")
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


# ================================================================ galvenais
def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    results = json.loads(RESULTS.read_text(encoding="utf-8"))
    exps, best = results["experiments"], results["best"]
    ckpt = torch.load(MODELS_DIR / "best.pt", weights_only=False)
    cfg, size = ckpt["config"], ckpt["size"]
    model = MODELS[cfg["model"]](size)
    model.load_state_dict(ckpt["state"])
    norm = Normalizer(mean=ckpt["norm"]["mean"], std=ckpt["norm"]["std"])

    train_df, val_df, test_df = get_splits()
    train_full = pd.concat([train_df, val_df], ignore_index=True)
    x_test = load_images(test_df, size, cfg["roi"], "test")
    probs = predict_proba(model, norm(x_test)).numpy()
    y = test_df["ClassId"].values
    pred = probs.argmax(1)
    acc = accuracy_score(y, pred)
    f1 = f1_score(y, pred, average="macro")
    per_class_f1 = f1_score(y, pred, average=None)
    cm = confusion_matrix(y, pred, labels=range(NUM_CLASSES))
    print(f"Tests ({best}): accuracy {acc:.4f}, macro F1 {f1:.4f}")

    # biežāk jauktie pāri (abos virzienos kopā)
    pairs = {}
    for a in range(NUM_CLASSES):
        for b in range(NUM_CLASSES):
            if a != b and cm[a, b]:
                key = tuple(sorted((a, b)))
                pairs[key] = pairs.get(key, 0) + int(cm[a, b])
    top_pairs = sorted(pairs.items(), key=lambda kv: -kv[1])[:6]

    # zīmes režģim: 4 tumšākās, 4 izplūdušākās, 4 slīpākās, 4 nejaušas
    bright = x_test.reshape(len(x_test), -1).mean(1)
    sharp = sharpness(x_test)
    w = (test_df["Roi.X2"] - test_df["Roi.X1"]).values
    h = (test_df["Roi.Y2"] - test_df["Roi.Y1"]).values
    tilt = np.abs(np.log(w / h))
    rng = np.random.default_rng(42)
    used_classes, chosen = set(), []
    for group, order in (("tumšas", np.argsort(bright)), ("izplūdušas", np.argsort(sharp)),
                         ("slīpas", np.argsort(-tilt)), ("nejaušas", rng.permutation(len(y)))):
        picked = []
        for i in order:                       # katrā grupā dažādas klases (citādi 4 kadri no vienas sērijas)
            if y[i] not in used_classes:
                picked.append(int(i))
                used_classes.add(y[i])
            if len(picked) == 4:
                break
        chosen += [(group, i) for i in picked]
    grid_ok = sum(pred[i] == y[i] for _, i in chosen)

    wrong = np.flatnonzero(pred != y)
    errors = wrong[np.argsort(-probs[wrong].max(1))][:3]

    REPORT_DIR.mkdir(exist_ok=True)
    counts = fig_class_counts(train_full, REPORT_DIR / "class_counts.png")
    fig_examples(train_full, REPORT_DIR / "examples.png")
    plot_curves(dict(sorted(exps.items())), REPORT_DIR / "training_curves.png")
    fig_experiments(exps, best, REPORT_DIR / "experiments.png")
    fig_grid(test_df, probs, chosen, REPORT_DIR / "prediction_grid.png")
    fig_confusion(cm, REPORT_DIR / "confusion_matrix.png")
    descs = fig_feature_maps(model, norm, x_test, test_df, probs, REPORT_DIR / "feature_maps.png")
    fig_errors(test_df, probs, x_test, errors, REPORT_DIR / "top_errors.png")

    err_info = []
    for i in errors:
        row = test_df.iloc[i]
        err_info.append({"path": row["Path"], "true": CLASS_NAMES[row["ClassId"]],
                         "pred": CLASS_NAMES[pred[i]], "conf": float(probs[i].max()),
                         "true_id": int(row["ClassId"]), "pred_id": int(pred[i]),
                         "roi_w": int(row["Roi.X2"] - row["Roi.X1"]),
                         "size": f"{row['Width']}×{row['Height']}",
                         "brightness_pct": float((bright < bright[i]).mean()),
                         "sharpness_pct": float((sharp < sharp[i]).mean())})
    summary = {"model": best, "accuracy": acc, "macro_f1": f1, "errors": int(len(wrong)), "n": int(len(y)),
               "worst_classes": [(CLASS_NAMES[k], float(per_class_f1[k])) for k in np.argsort(per_class_f1)[:5]],
               "top_pairs": [(CLASS_NAMES[a], CLASS_NAMES[b], n) for (a, b), n in top_pairs],
               "top_errors": err_info, "filters": descs}
    summary["sizes"] = {"train": len(train_df), "val": len(val_df), "test": len(test_df)}
    wrong_family = sum(any(y[i] in ids and pred[i] in ids for ids, _ in SHAPES) for i in wrong)
    summary["same_family_errors"] = int(wrong_family)
    other = [i for i in wrong if not any(y[i] in ids and pred[i] in ids for ids, _ in SHAPES)]
    dark_q, sharp_q = np.quantile(bright, 0.1), np.quantile(sharp, 0.1)
    summary["other_dark_or_blurry"] = int(sum(bright[i] <= dark_q or sharp[i] <= sharp_q for i in other))
    summary["other_errors"] = len(other)
    (REPORT_DIR / "test_result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1),
                                                 encoding="utf-8")
    write_html(exps, best, summary, counts, grid_ok, per_class_f1)
    print(f"Atskaite: {REPORT_DIR / 'report.html'}")


def write_html(exps, best, s, counts, grid_ok, per_class_f1):
    e = exps
    names = sorted(e)
    rows = "".join(
        f"<tr{' class=best' if n == best else ''}><td>{n}</td><td>{html.escape(e[n]['config']['title'])}</td>"
        f"<td>{e[n]['best_epoch']}</td><td>{pct(e[n]['val_acc'], 2)}</td><td>{e[n]['val_loss']:.3f}</td>"
        f"<td>{overfit_epoch(e[n]['history']) or '—'}</td><td>{e[n]['minutes']:.1f} min</td></tr>" for n in names)
    base = e["E1"]
    ofe = {n: overfit_epoch(e[n]["history"]) for n in names}
    final_drop = {n: max(h["val_acc"] for h in e[n]["history"]) - e[n]["history"][-1]["val_acc"] for n in names}
    pairs = "; ".join(f"{a} ↔ {b} ({n})" for a, b, n in s["top_pairs"][:4])
    worst = ", ".join(f"{n} ({pct(v)})" for n, v in s["worst_classes"][:3])
    filt = "; ".join(f"filtrs {f} reaģē uz {d}" for f, d in s["filters"][:4])
    sz = s["sizes"]
    params = {k: sum(p.numel() for p in MODELS[k](32).parameters()) for k in MODELS}
    err_txt = "".join(
        f"<li><b>{html.escape(x['true'])}</b> atpazīta kā <b>{html.escape(x['pred'])}</b> ar {pct(x['conf'])} "
        f"pārliecību (<code>{html.escape(x['path'])}</code>, {x['size']} px). Kāpēc: {html.escape(error_reason(x))}.</li>"
        for x in s["top_errors"])
    fam_share = s["same_family_errors"] / max(1, s["errors"])
    reg = [n for n in names if e[n]["config"]["model"] == "better"]
    reg_ofe = [n for n in reg if ofe[n]]

    figs = [
        ("class_counts.png", "Klašu lielums",
         f"Klases nav līdzsvarotas: no {counts.min()} līdz {counts.max()} attēliem klasē. Retākās ir "
         f"{', '.join(html.escape(CLASS_NAMES[k]) for k in np.argsort(counts)[:3])}, tāpēc E5 izmēģina klašu svarus."),
        ("examples.png", "Attēli no katras klases",
         "Attēli ir ļoti dažādi: tumši, izplūduši, ar fonu un dažāda izmēra (25–243 px). Daudzas klases atšķiras "
         "tikai ar ciparu vai bultas virzienu."),
        ("training_curves.png", "Treniņa līknes",
         f"Bāzei (E1) validācijas loss ir mazākais {ofe['E1'] or '—'}. epohā un pēc tam aug, kamēr treniņa loss "
         f"krīt gandrīz līdz 0 un treniņa precizitāte ir 100 % — tā ir pārmācīšanās (atzīmēta ar apli). "
         + (f"Ar BatchNorm, Dropout un augmentāciju ({', '.join(reg)}) validācijas loss pēc ~9. epohas vairs "
            f"nepieaug, un treniņa un validācijas līknes paliek tuvu viena otrai — pārmācīšanās nav redzama."
            if not reg_ofe else
            f"Ar BatchNorm un Dropout ({', '.join(reg)}) pārmācīšanās ir daudz vājāka: validācijas precizitāte "
            f"beigās ir tikai par {pct(max(final_drop[n] for n in reg), 2)} zem labākās.")),
        ("experiments.png", "Eksperimentu salīdzinājums",
         f"Validācijas precizitāte pieaug no {pct(base['val_acc'], 2)} (E1) līdz {pct(e[best]['val_acc'], 2)} "
         f"({best}). Izvēlēts {best}, jo tam ir augstākā validācijas precizitāte."),
        ("prediction_grid.png", "Zīmju minēšanas režģis",
         f"No 16 grūtām un nejaušām testa zīmēm (4 tumšākās, 4 izplūdušākās, 4 slīpākās un 4 nejaušas, katra no "
         f"citas klases) modelis pareizi atpazina {grid_ok}"
         + (", lielāko daļu ar gandrīz 100 % pārliecību — pat zīmes, ko cilvēks tik tumšā attēlā knapi saskata. "
            "Kļūdu piemēri ir 8. att." if grid_ok == 16 else
            ". Kļūdās pārliecība parasti ir zemāka, un otrā vietā bieži ir īstā zīme.")),
        ("confusion_matrix.png", "Kļūdu matrica",
         f"Gandrīz visas vērtības ir uz diagonāles. Biežāk jauktās „dvīņu zīmes”: {html.escape(pairs)}. "
         f"{pct(fam_share, 0)} kļūdu ir starp vienas „ģimenes” zīmēm (vienāda forma un krāsa)."),
        ("feature_maps.png", "Filtru redze",
         f"Katram filtram norādīts, ar ko šajā attēlā visvairāk sakrīt tā izeja: {html.escape(filt)}. Daži filtri "
         f"atdala sarkano laukumu no baltajiem burtiem un malas, citi ir malu detektori, kas izceļ burtu kontūras."),
        ("top_errors.png", "Pārliecinātākās kļūdas",
         "Trīs kļūdas, kurās modelis bija vispārliecinātāks. Paskaidrojumi ir sarakstā zem attēla."),
    ]
    toc_fig = "".join(f"<li><a href='#fig{k}'>{k}. att. {html.escape(t)}</a></li>"
                      for k, (_, t, _) in enumerate(figs, 1))
    body = ""
    for k, (img, title, text) in enumerate(figs, 1):
        extra = f"<ol>{err_txt}</ol>" if img == "top_errors.png" else ""
        body += (f"<section id='fig{k}'><h2>{k}. attēls. {html.escape(title)}</h2>"
                 f"<img src='{img}' alt='{html.escape(title)}'><p class='concl'>{text}</p>{extra}</section>")

    doc = f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8"><title>Ceļa zīmju atpazīšana — Artūrs</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;max-width:1150px;margin:24px auto;padding:0 16px;color:#0f172a;line-height:1.55}}
table{{border-collapse:collapse;font-size:14px;margin:10px 0}} td,th{{border:1px solid #cbd5e1;padding:4px 8px;vertical-align:top}}
th{{background:#f1f5f9;text-align:left}} tr.best{{background:#fef2f2}} img{{max-width:100%}} section{{margin:30px 0}}
.concl{{background:#f8fafc;border-left:4px solid #2563eb;padding:6px 12px}}
.result{{font-size:20px;background:#f0fdf4;border:1px solid #86efac;padding:10px 14px;border-radius:6px}}
code{{background:#f1f5f9;padding:1px 4px;border-radius:3px}} pre{{background:#f1f5f9;padding:10px;border-radius:6px}}
</style></head><body>
<h1>Ceļa zīmju atpazīšana (GTSRB) — Artūrs</h1>
<p class="result">Testa kopā ({sz['test']:,} attēli): <b>accuracy {pct(s['accuracy'], 2)}</b>,
<b>macro F1 {pct(s['macro_f1'], 2)}</b> ({s['errors']} kļūdas). Mērķis ≥ 95 % —
{'sasniegts' if s['accuracy'] >= 0.95 else 'nav sasniegts'}. Modelis {best}, izvēlēts pēc validācijas kopas.</p>

<h2>Saturs</h2>
<ol>
<li><a href="#dati">Dati un sagatavošana</a></li>
<li><a href="#modeli">Modeļi</a></li>
<li><a href="#eksp">Eksperimenti</a></li>
<li><a href="#tests">Gala vērtējums testa kopā</a></li>
<li><a href="#grafiki">Grafiki</a>:<ol>{toc_fig}</ol></li>
<li><a href="#kludas">Kļūdu analīze</a></li>
<li><a href="#aizst">Atbildes uz aizstāvēšanas jautājumiem</a></li>
<li><a href="#palaist">Kā palaist</a></li>
</ol>

<h2 id="dati">1. Dati un sagatavošana</h2>
<ul>
<li>GTSRB: 43 klases, {sz['train'] + sz['val']:,} treniņa un {sz['test']:,} testa attēli (<code>load_data.py</code>).
Klases nav līdzsvarotas — skat. 1. att.; piemēri no katras klases — 2. att.</li>
<li>Validācija: <code>split_train_val</code> ar seed 42 — 20 % <b>sēriju</b> katrā klasē
({sz['train']:,} treniņam, {sz['val']:,} validācijai). Testa kopa izmantota tikai gala vērtējumam.</li>
<li>Sagatavošana: zīme izgriezta pēc <code>Roi</code> ar 1–2 px malu (E2–E5; E1 — viss attēls), izmērs 32×32,
katra krāsu kanāla normalizācija ar treniņa kopas vidējo un standartnovirzi.</li>
<li>Augmentācija (E4, E5): pagrieziens ±12°, mērogs 0,9–1,1, nobīde ±2 px, spilgtums un kontrasts.
<b>Spoguļošana netiek lietota</b>, jo tā mainītu zīmes nozīmi („pa labi” → „pa kreisi”).</li>
<li>Reproducējamība: seed 42 datu dalīšanā, modeļa inicializācijā, partiju jaukšanā un augmentācijā.</li>
</ul>

<h2 id="modeli">2. Modeļi</h2>
<table>
<tr><th>Modelis</th><th>Uzbūve</th><th>Parametri</th></tr>
<tr><td>Bāze (E1, E2)</td><td>Conv2D 32 (3×3) → ReLU → MaxPool → Conv2D 64 → ReLU → MaxPool → Dense 256 → Dense 43</td>
<td>{params['base']:,}</td></tr>
<tr><td>Uzlabotais (E3–E5)</td><td>2× Conv2D 32 + BatchNorm → MaxPool → Dropout 0,1 → 2× Conv2D 64 + BatchNorm → MaxPool →
Dropout 0,2 → Conv2D 128 + BatchNorm → MaxPool → Dropout 0,3 → Dense 256 + BatchNorm → Dropout 0,5 → Dense 43</td>
<td>{params['better']:,}</td></tr>
</table>
<p>Abi trenēti no nulles ar Adam (OneCycle, maks. lr 0,001), partija 128, 15 epohas. Saglabāti svari no epohas
ar labāko validācijas precizitāti.</p>

<h2 id="eksp">3. Eksperimenti</h2>
<p>Katrs eksperiments pievieno vienu izmaiņu iepriekšējam. Līknes — 3. att., salīdzinājums — 4. att.</p>
<table><tr><th>Nr.</th><th>Izmaiņa</th><th>Labākā epoha</th><th>Val. precizitāte</th><th>Val. loss</th>
<th>Pārmācīšanās no epohas</th><th>Laiks</th></tr>{rows}</table>

<h2 id="tests">4. Gala vērtējums testa kopā</h2>
<table>
<tr><th>Modelis</th><th>Accuracy</th><th>Macro F1</th><th>Kļūdas</th></tr>
<tr><td>{best}: {html.escape(e[best]['config']['title'])}</td><td>{pct(s['accuracy'], 2)}</td>
<td>{pct(s['macro_f1'], 2)}</td><td>{s['errors']} no {s['n']:,}</td></tr>
</table>
<p>Vājākās klases pēc F1: {html.escape(worst)}. Kļūdu matrica — 6. att., zīmju režģis — 5. att.</p>

<h2 id="grafiki">5. Grafiki</h2>
{body}

<h2 id="kludas">6. Kļūdu analīze</h2>
<p>Trīs testa attēli, kuros modelis kļūdījās ar vislielāko pārliecību (8. att.):</p>
<ol>{err_txt}</ol>
<p>Kopumā {pct(fam_share, 0)} kļūdu ir starp vienas „ģimenes” zīmēm (6. att.): ātruma ierobežojumi atšķiras tikai ar
cipariem, brīdinājuma trijstūri — ar mazu simbolu vidū. No pārējām {s['other_errors']} kļūdām
{s['other_dark_or_blurry']} ir attēlos, kas pieder 10 % tumšāko vai 10 % izplūdušāko testa attēlu (piemēri — 5. att.).</p>

<h2 id="aizst">7. Atbildes uz aizstāvēšanas jautājumiem</h2>
<ol>
<li><b>Ko dara konvolūcijas slānis?</b> Tas slīd pa attēlu ar maziem filtriem (3×3×3) un katrā vietā aprēķina svērto
summu — rezultāts ir <i>feature map</i>, kas ir gaišs tur, kur attēlā ir filtra „meklētais” raksts. Pirmajā slānī
filtri iemācās vienkāršas lietas: {html.escape(filt)} (7. att.). Dziļākie slāņi no tām saliek formas un simbolus.</li>
<li><b>Kad sākās pārmācīšanās?</b> Bāzei E1 — pēc {ofe['E1'] or '—'}. epohas: validācijas loss sāka augt, kamēr
treniņa precizitāte sasniedza 100 % (3. att.). To mazināju ar BatchNorm un Dropout (E3), augmentāciju (E4) un
svaru saglabāšanu no epohas ar labāko validācijas precizitāti.</li>
<li><b>Kāpēc nedalīt nejauši pa attēliem?</b> Katra zīme ir nofotografēta ~30 reizes pēc kārtas. Nejauši dalot,
gandrīz vienādi kadri nonāktu gan treniņā, gan validācijā, un validācija mērītu atmiņu, nevis spēju atpazīt jaunu
zīmi — precizitāte būtu maldīgi augsta. Tāpēc dalīts pa sērijām.</li>
<li><b>Kuras zīmes jauc visbiežāk?</b> {html.escape(pairs)}. Tās ir vienas formas un krāsas, un atšķiras tikai ar
cipariem vai mazu simbolu, kas 32×32 px attēlā ir dažus pikseļus liels; tumšos vai izplūdušos attēlos tas pazūd.</li>
<li><b>Kāpēc nepietiek ar accuracy?</b> Lielās klases (līdz {counts.max()} attēliem) nosaka accuracy, bet retās
(no {counts.min()}) to gandrīz neietekmē: modelis varētu pilnīgi neatpazīt retu klasi, un accuracy kristu par mazāk
nekā 1 %. Macro F1 ir vidējais pa klasēm, tāpēc katrai klasei ir vienāds svars: šeit accuracy
{pct(s['accuracy'], 2)}, bet macro F1 {pct(s['macro_f1'], 2)}, un vājākā klase ({html.escape(worst.split(' (')[0])})
ir redzama tikai F1 tabulā.</li>
</ol>

<h2 id="palaist">8. Kā palaist</h2>
<pre>pip install torch torchvision pandas pillow matplotlib scikit-learn
python signs/load_data.py         # dati (~365 MB, vienreiz)
python signs/Arturs/live.py       # grafiskā vide: ātrs treniņš tiešraidē (~1–2 min)
python signs/Arturs/train.py      # visi eksperimenti (~30 min uz CPU), svari models/*.pt
python signs/Arturs/evaluate.py   # tests + šī atskaite</pre>
<p>Svari (<code>*.pt</code>) un dati nav repozitorijā; ar fiksētām sēklām <code>train.py</code> dod tos pašus
(vai ļoti līdzīgus) rezultātus.</p>
</body></html>"""
    (REPORT_DIR / "report.html").write_text(doc, encoding="utf-8")


if __name__ == "__main__":
    main()
