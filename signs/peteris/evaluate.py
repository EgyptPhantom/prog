"""Gala vērtējums testa kopā un report/report.html.

    python signs/peteris/evaluate.py     (pēc train.py)
"""
import html
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from sklearn.metrics import confusion_matrix, f1_score

from common import (CLASS_NAMES, DATA_DIR, HERE, NUM_CLASSES, SEED, get_gtsrb_data, load_images, make_model,
                    normalize, predict)

REPORT = HERE / "report"


def savefig(name):
    plt.tight_layout()
    plt.savefig(REPORT / name, dpi=110)
    plt.close()


def short(c, n=26):
    return CLASS_NAMES[c][:n]


def main():
    REPORT.mkdir(exist_ok=True)
    info = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    curves = json.loads((HERE / "curves.json").read_text(encoding="utf-8"))
    best, rows = info["best"], info["results"]
    cfg = best["cfg"]

    train_df, test_df = get_gtsrb_data()
    model = make_model(dropout=cfg.get("dropout", 0.0), batchnorm=cfg.get("batchnorm", False), size=best["size"])
    model.load_state_dict(torch.load(HERE / "best.pt"))
    x_te = load_images(test_df, best["size"], cfg.get("roi", False))
    y_te = torch.tensor(test_df["ClassId"].values)
    probs = predict(model, x_te)
    pred = probs.argmax(1)
    acc = (pred == y_te).float().mean().item()
    macro_f1 = f1_score(y_te, pred, average="macro")
    print(f"TEST accuracy {acc:.4f}, macro F1 {macro_f1:.4f}")
    (HERE / "test_result.json").write_text(json.dumps(dict(accuracy=acc, macro_f1=macro_f1, model=best["name"])))

    # 1. Klašu lielumi
    counts = train_df["ClassId"].value_counts().sort_index()
    plt.figure(figsize=(11, 3.5)); plt.bar(counts.index, counts.values)
    plt.xlabel("ClassId"); plt.ylabel("attēlu skaits"); plt.grid(alpha=.3, axis="y"); savefig("class_sizes.png")

    # 2. Attēlu paraugi
    rng = np.random.RandomState(SEED)
    fig, axes = plt.subplots(4, 11, figsize=(14, 5.5))
    for ax in axes.flat:
        ax.axis("off")
    for c in range(NUM_CLASSES):
        sub = train_df[train_df["ClassId"] == c]
        img = plt.imread(DATA_DIR / sub.iloc[rng.randint(len(sub))]["Path"])
        ax = axes.flat[c]; ax.imshow(img); ax.set_title(str(c), fontsize=8)
    savefig("samples.png")

    # 3. Treniņa līknes (labākais eksperiments)
    h = curves[best["name"]]
    ep = np.arange(1, len(h["val_loss"]) + 1)
    over = int(np.argmin(h["val_loss"])) + 1   # kur val loss ir vismazākais
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.8))
    a1.plot(ep, h["train_loss"], label="treniņš"); a1.plot(ep, h["val_loss"], label="validācija")
    a1.axvline(over, ls="--", c="gray"); a1.set_title(f"Loss (min val loss: {over}. epoha)"); a1.legend()
    a2.plot(ep, h["train_acc"], label="treniņš"); a2.plot(ep, h["val_acc"], label="validācija")
    a2.axvline(over, ls="--", c="gray"); a2.set_title("Accuracy")
    for a in (a1, a2):
        a.set_xlabel("epoha"); a.grid(alpha=.3)
    savefig("curves.png")
    gap = h["train_acc"][over - 1] - h["val_acc"][over - 1]
    curve_text = (f"Validācijas loss minimums ir {over}. epohā (punktētā līnija). Tajā epohā treniņa accuracy ir "
                  f"{h['train_acc'][over - 1]:.1%}, validācijas {h['val_acc'][over - 1]:.1%}. "
                  + ("Plaisa ir maza, būtiskas pārmācīšanās nav (to mazina BatchNorm, Dropout un augmentācija)."
                     if gap < 0.02 else "Plaisa ir liela: no šīs epohas sākas pārmācīšanās."))

    # 4. Minēšanas režģis: 16 testa zīmes, tostarp tumšākās
    brightness = x_te.float().mean((1, 2, 3))
    dark = brightness.argsort()[:4].tolist()
    others = [i for i in rng.choice(len(x_te), 30, replace=False) if i not in dark][:12]
    idx = dark + others
    fig, axes = plt.subplots(4, 4, figsize=(11, 11.5))
    for ax, i in zip(axes.flat, idx):
        p = probs[i]; top = p.argsort(descending=True)[:2]
        ok = int(top[0]) == int(y_te[i]); col = "green" if ok else "red"
        ax.imshow(x_te[i].permute(1, 2, 0).numpy()); ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_edgecolor(col); s.set_linewidth(4)
        ax.set_title(f"{short(int(top[0]), 20)}: {p[top[0]]:.0%}\n{short(int(top[1]), 20)}: {p[top[1]]:.0%}",
                     fontsize=8, color=col)
    savefig("guess_grid.png")

    # 5. Kļūdu matrica
    cm = confusion_matrix(y_te, pred, labels=range(NUM_CLASSES))
    plt.figure(figsize=(9, 8)); plt.imshow(np.log1p(cm), cmap="Blues"); plt.colorbar(label="log(1+skaits)")
    plt.xlabel("Minētā klase"); plt.ylabel("Īstā klase"); savefig("confusion_matrix.png")
    off = cm.copy(); np.fill_diagonal(off, 0)
    pairs = [(int(a), int(b), int(off[a, b])) for a, b in zip(*np.unravel_index(np.argsort(-off, axis=None)[:5],
                                                                              off.shape))]

    # 6. Filtru redze (pirmais Conv2D)
    i0 = int(y_te.tolist().index(14))   # STOP zīme
    with torch.no_grad():
        fmap = model.features[0](normalize(x_te[i0:i0 + 1]).to(next(model.parameters()).device))[0]
    fig, axes = plt.subplots(1, 9, figsize=(14, 2.2))
    axes[0].imshow(x_te[i0].permute(1, 2, 0).numpy()); axes[0].set_title("zīme", fontsize=8)
    for k in range(8):
        axes[k + 1].imshow(fmap[k].cpu().numpy(), cmap="gray"); axes[k + 1].set_title(f"filtrs {k}", fontsize=8)
    for a in axes:
        a.axis("off")
    savefig("feature_maps.png")

    # 7. Pārliecīgākās kļūdas
    wrong = (pred != y_te).nonzero().flatten()
    conf = probs[wrong, pred[wrong]]
    worst = wrong[conf.argsort(descending=True)[:3]].tolist()
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.8))
    err_lines = []
    for ax, i in zip(axes, worst):
        ax.imshow(x_te[i].permute(1, 2, 0).numpy()); ax.axis("off")
        ax.set_title(f"īsts: {short(int(y_te[i]), 18)}\nminēts: {short(int(pred[i]), 18)} {probs[i, pred[i]]:.0%}",
                     fontsize=8)
        err_lines.append(f"{test_df.iloc[i]['Path']}: īsta '{CLASS_NAMES[int(y_te[i])]}', "
                         f"minēta '{CLASS_NAMES[int(pred[i])]}' ({probs[i, pred[i]]:.1%})")
    savefig("worst_errors.png")

    # HTML
    table = "".join(f"<tr><td>{html.escape(r['name'])}</td><td>{r['val_acc']:.2%}</td><td>{r['best_epoch']}</td></tr>"
                    for r in rows)
    pair_txt = "; ".join(f"{CLASS_NAMES[a]} → {CLASS_NAMES[b]} ({n}×)" for a, b, n in pairs[:3])
    figs = [
        ("class_sizes.png", "Klašu lielumi treniņa kopā",
         f"Klases ir ļoti nelīdzsvarotas: no {counts.min()} līdz {counts.max()} attēliem, tāpēc vienas accuracy nepietiek."),
        ("samples.png", "Viens attēls no katras klases", "Attēli atšķiras pēc izmēra, spilgtuma un asuma."),
        ("curves.png", "Treniņa līknes", curve_text),
        ("guess_grid.png", "Zīmju minēšanas režģis", "Pirmās 4 zīmes ir testa kopas tumšākās. Zaļš — pareizi, sarkans — kļūda."),
        ("confusion_matrix.png", "Kļūdu matrica", f"Biežāk jauktie pāri: {html.escape(pair_txt)}."),
        ("feature_maps.png", "Pirmā Conv2D slāņa feature maps",
         "Filtri uz STOP zīmes dod dažādus attēlus: daži izceļ zīmes ārējo kontūru, citi burtu malas; atšķiras arī "
         "tas, vai zīme kļūst gaišāka vai tumšāka par fonu."),
        ("worst_errors.png", "3 pārliecīgākās kļūdas", html.escape(" | ".join(err_lines))),
    ]
    toc = "".join(f'<li><a href="#f{i}">{i}. att. {t}</a></li>' for i, (_, t, _) in enumerate(figs, 1))
    body = "".join(f'<h2 id="f{i}">{i}. att. {t}</h2><img src="{f}" style="max-width:100%"><p>{c}</p>'
                   for i, (f, t, c) in enumerate(figs, 1))
    (REPORT / "report.html").write_text(f"""<!DOCTYPE html><html lang="lv"><head><meta charset="utf-8">
<title>GTSRB atskaite</title><style>body{{font-family:sans-serif;max-width:1000px;margin:auto;padding:1em}}
td,th{{border:1px solid #999;padding:4px 10px}}table{{border-collapse:collapse}}</style></head><body>
<h1>GTSRB ceļa zīmju atpazīšana</h1>
<p><b>Labākais modelis:</b> {html.escape(best['name'])}. <b>Testa accuracy: {acc:.2%}</b>, macro F1: {macro_f1:.4f}.</p>
<h2>Saturs</h2><ol>{toc}</ol>
<h2>Eksperimentu tabula (validācija)</h2><table><tr><th>Eksperiments</th><th>Val accuracy</th><th>Labākā epoha</th></tr>{table}</table>
{body}</body></html>""", encoding="utf-8")
    print("Atskaite:", REPORT / "report.html")


if __name__ == "__main__":
    main()
