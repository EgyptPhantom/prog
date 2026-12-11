"""Gala vērtējums testa kopā un report/report.html izveide.

    python signs/nikita/evaluate.py            # labākais modelis pēc validācijas
    python signs/nikita/evaluate.py --model E0

Vajag, lai pirms tam būtu palaists train.py (svari mapē weights/).
"""
import argparse
import html
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (CLASS_NAMES, NUM_CLASSES, REPORT_DIR, SEED, WEIGHTS_DIR, build_model, device,  # noqa: E402
                    first_conv, get_splits, images_array, predict, to_tensor)


def load_checkpoint(path):
    # weights_only=True: fails var saturēt tikai tenzorus un vienkāršus tipus, nevis izpildāmu kodu
    ckpt = torch.load(path, map_location="cpu", weights_only=True)
    model = build_model(ckpt["cfg"])
    model.load_state_dict(ckpt["state"])
    return model.eval(), ckpt


def _save(fig, name):
    fig.tight_layout()
    fig.savefig(REPORT_DIR / name, dpi=100)
    plt.close(fig)
    return name


def fig_class_counts(train_df):
    counts = train_df["ClassId"].value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(13, 4))
    ax.bar(counts.index, counts.values, color="#3c6fd1")
    ax.set_xticks(range(NUM_CLASSES), [f"{i}" for i in range(NUM_CLASSES)], fontsize=7)
    ax.set_xlabel("klase (ClassId)")
    ax.set_ylabel("attēli treniņā")
    ax.set_title("Klašu lielums treniņa kopā")
    return _save(fig, "class_counts.png"), int(counts.min()), int(counts.max())


def fig_samples(train_df):
    raw = images_array(train_df, 32, False)
    rng = np.random.default_rng(SEED)
    fig, axes = plt.subplots(6, 22, figsize=(16, 5.2))
    for cls in range(NUM_CLASSES):
        idx = rng.choice(np.flatnonzero(train_df["ClassId"].to_numpy() == cls), 3, replace=False)
        for k, i in enumerate(idx):
            r, c = (cls // 22) * 3 + k, cls % 22
            axes[r, c].imshow(raw[i])
    for ax in axes.ravel():
        ax.axis("off")
    for cls in range(NUM_CLASSES):
        axes[(cls // 22) * 3, cls % 22].set_title(str(cls), fontsize=7)
    fig.suptitle("Katrai klasei 3 nejauši treniņa attēli (virs kolonnas — ClassId)")
    return _save(fig, "samples.png")


def overfit_epoch(hist):
    """Epoha, pēc kuras validācijas loss vairs nesamazinās (minimums)."""
    return int(np.argmin(hist["val_loss"])) + 1


def fig_curves(hist, exp_id):
    ep = np.arange(1, len(hist["val_acc"]) + 1)
    over = overfit_epoch(hist)
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 4.3))
    a.plot(ep, hist["train_loss"], "o-", ms=3, label="treniņš")
    a.plot(ep, hist["val_loss"], "o-", ms=3, label="validācija")
    b.plot(ep, hist["train_acc"], "o-", ms=3, label="treniņš")
    b.plot(ep, hist["val_acc"], "o-", ms=3, label="validācija")
    for ax in (a, b):
        ax.axvline(over, color="red", ls="--", lw=1, label=f"val loss minimums ({over}. ep.)")
        ax.set_xlabel("epoha")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
    a.set_title(f"{exp_id}: loss")
    a.set_yscale("log")
    b.set_title(f"{exp_id}: accuracy")
    b.set_ylim(max(0.0, min(hist["val_acc"]) - 0.02), 1.001)
    return _save(fig, "best_curves.png"), over


def fig_experiments(exps):
    ids = list(exps)
    acc = [exps[k]["best_val_acc"] * 100 for k in ids]
    fig, ax = plt.subplots(figsize=(10, 4))
    bars = ax.bar(ids, acc, color=["#9aa0a6"] + ["#3c6fd1"] * (len(ids) - 1))
    for bar, v in zip(bars, acc):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 0.05, f"{v:.2f}", ha="center", fontsize=9)
    ax.set_ylim(min(acc) - 1.5, 100.3)
    ax.set_ylabel("labākā validācijas precizitāte, %")
    ax.set_title("Eksperimentu salīdzinājums (validācijas kopa)")
    return _save(fig, "experiments.png")


def pick_hard_examples(test_df, raw):
    """16 testa zīmes: 5 tumšākās, 5 mazākās (izplūdušas), 6 nejaušas."""
    brightness = raw.reshape(len(raw), -1).mean(1)
    size = (test_df["Roi.X2"] - test_df["Roi.X1"]).to_numpy()
    rng = np.random.default_rng(SEED)
    dark = list(np.argsort(brightness)[:5])
    small = [i for i in np.argsort(size) if i not in dark][:5]
    rest = [i for i in rng.permutation(len(raw)) if i not in dark and i not in small][:6]
    return [("tumša", i) for i in dark] + [("maza/izplūdusi", i) for i in small] + [("nejauša", i) for i in rest]


def fig_guess_grid(test_df, raw_full, probs, picks):
    fig, axes = plt.subplots(4, 4, figsize=(12, 13))
    y = test_df["ClassId"].to_numpy()
    for ax, (kind, i) in zip(axes.ravel(), picks):
        ax.imshow(raw_full[i])
        top = torch.topk(probs[i], 2)
        ok = int(top.indices[0]) == y[i]
        text = "\n".join(f"{CLASS_NAMES[int(c)][:22]}: {float(p):.0%}" for p, c in zip(top.values, top.indices))
        ax.set_title(f"[{kind}] īstā: {CLASS_NAMES[y[i]][:20]}\n{text}", fontsize=8, color="green" if ok else "red")
        for side in ax.spines.values():
            side.set_edgecolor("green" if ok else "red")
            side.set_linewidth(5)
        ax.set_xticks([])
        ax.set_yticks([])
    fig.suptitle("Zīmju minēšana: tumšas, mazas un nejaušas testa zīmes (zaļš — pareizi, sarkans — kļūda)")
    return _save(fig, "guess_grid.png")


def fig_confusion(y, pred):
    cm = confusion_matrix(y, pred, labels=range(NUM_CLASSES))
    fig, ax = plt.subplots(figsize=(13, 11.5))
    shown = np.where(cm > 0, np.log10(cm + 1), np.nan)
    im = ax.imshow(shown, cmap="viridis")
    ax.set_xticks(range(NUM_CLASSES), range(NUM_CLASSES), fontsize=7)
    ax.set_yticks(range(NUM_CLASSES), [f"{i} {CLASS_NAMES[i][:18]}" for i in range(NUM_CLASSES)], fontsize=7)
    for r in range(NUM_CLASSES):
        for c in range(NUM_CLASSES):
            if r != c and cm[r, c] > 0:
                ax.text(c, r, cm[r, c], ha="center", va="center", fontsize=6, color="white")
    ax.set_xlabel("modeļa prognoze")
    ax.set_ylabel("īstā klase")
    ax.set_title("Kļūdu matrica 43×43 (krāsa — log10(skaits+1), cipari — kļūdu skaits)")
    fig.colorbar(im, ax=ax, shrink=0.7)
    off = cm.copy()
    np.fill_diagonal(off, 0)
    pairs = []
    for flat in np.argsort(off, axis=None)[::-1][:6]:
        r, c = np.unravel_index(flat, off.shape)
        if off[r, c]:
            pairs.append((int(r), int(c), int(off[r, c])))
    return _save(fig, "confusion_matrix.png"), pairs


def fig_feature_maps(model, x_one, raw_one, label):
    conv = first_conv(model).cpu()
    model_cpu_input = x_one.unsqueeze(0)
    with torch.no_grad():
        maps = F.relu(conv(model_cpu_input))[0]
    strength = maps.mean((1, 2))
    order = torch.argsort(strength, descending=True)[:8]
    fig, axes = plt.subplots(2, 5, figsize=(13, 5.6))
    axes[0, 0].imshow(raw_one)
    axes[0, 0].set_title(f"ieeja: {label[:20]}", fontsize=9)
    w = conv.weight.detach()
    for k, ch in enumerate(order):
        ax = axes.ravel()[k + 1]
        ax.imshow(maps[ch], cmap="gray")
        ax.set_title(f"filtrs {int(ch)}", fontsize=9)
    ax = axes.ravel()[9]
    kernels = w[order].permute(0, 2, 3, 1)
    kernels = (kernels - kernels.min()) / (kernels.max() - kernels.min())
    ax.imshow(torch.cat(list(kernels[:8]), 1).numpy())
    ax.set_title("šo 8 filtru 3×3 kodoli (RGB)", fontsize=9)
    for a in axes.ravel():
        a.set_xticks([])
        a.set_yticks([])
    fig.suptitle("Filtru redze: pirmā Conv2D slāņa aktivācijas (feature maps), 8 spēcīgākās")
    return _save(fig, "feature_maps.png")


def fig_errors(test_df, raw_full, probs, k=3):
    y = torch.tensor(test_df["ClassId"].to_numpy())
    conf, pred = probs.max(1)
    wrong = torch.nonzero(pred != y).ravel()
    order = wrong[torch.argsort(conf[wrong], descending=True)][:k]
    fig, axes = plt.subplots(1, k, figsize=(4 * k, 4.6))
    out = []
    for ax, i in zip(np.atleast_1d(axes), order.tolist()):
        ax.imshow(raw_full[i])
        top = torch.topk(probs[i], 3)
        lines = "\n".join(f"{CLASS_NAMES[int(c)][:22]}: {float(p):.1%}" for p, c in zip(top.values, top.indices))
        ax.set_title(f"īstā: {CLASS_NAMES[int(y[i])]}\n{lines}", fontsize=9, color="red")
        ax.axis("off")
        out.append({"index": i, "path": test_df["Path"].iloc[i], "true": CLASS_NAMES[int(y[i])],
                    "pred": CLASS_NAMES[int(pred[i])], "conf": float(conf[i]),
                    "size": int(test_df["Width"].iloc[i])})
    fig.suptitle("3 pārliecinātākās kļūdas testa kopā")
    return _save(fig, "errors.png"), out


def fig_per_class_f1(y, pred):
    f1 = f1_score(y, pred, average=None, labels=range(NUM_CLASSES))
    fig, ax = plt.subplots(figsize=(13, 4))
    colors = ["#d64545" if v < 0.95 else "#2e9d57" for v in f1]
    ax.bar(range(NUM_CLASSES), f1 * 100, color=colors)
    ax.set_xticks(range(NUM_CLASSES), range(NUM_CLASSES), fontsize=7)
    ax.set_ylim(min(80, f1.min() * 100 - 2), 100.5)
    ax.axhline(95, color="black", ls="--", lw=1)
    ax.set_ylabel("F1, %")
    ax.set_xlabel("klase")
    ax.set_title("F1 katrai klasei testa kopā (sarkanas — zem 95 %)")
    return _save(fig, "per_class_f1.png"), f1


def write_html(figs, summary, exps, best_id):
    toc = "".join(f"<li><a href='#fig{i}'>{i}. att. {html.escape(t)}</a></li>" for i, (t, _, _) in enumerate(figs, 1))
    body = "".join(f"<section id='fig{i}'><h2>{i}. att. {html.escape(t)}</h2>"
                   f"<img src='{html.escape(n)}' alt='{html.escape(t)}'><p>{c}</p></section>"
                   for i, (t, n, c) in enumerate(figs, 1))
    rows = "".join(f"<tr{' class=best' if k == best_id else ''}><td>{k}</td><td>{html.escape(v['name'])}</td>"
                   f"<td>{v['best_val_acc']:.2%}</td><td>{v['best_epoch']}</td><td>{v['minutes']:.1f}</td></tr>"
                   for k, v in exps.items())
    page = f"""<!DOCTYPE html><html lang="lv"><head><meta charset="utf-8">
<title>Ceļa zīmju atpazīšana — Nikita Kotovs</title>
<style>body{{font-family:system-ui,sans-serif;max-width:1050px;margin:2em auto;padding:0 1em;line-height:1.5}}
img{{max-width:100%;border:1px solid #eee}}table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:3px 8px}}
tr.best{{background:#e6f4ea;font-weight:bold}}</style></head><body>
<h1>Ceļa zīmju atpazīšana (GTSRB) — Nikita Kotovs</h1>
<p>Labākais modelis pēc validācijas: <b>{best_id} — {html.escape(exps[best_id]['name'])}</b>.
Testa kopā (12 630 attēli): <b>accuracy {summary['test_accuracy']:.2%}</b>, <b>macro F1 {summary['test_macro_f1']:.2%}</b>.
Mērķis bija vismaz 95 %.</p>
<h2>Saturs</h2><ol>{toc}</ol>
<h2>Eksperimenti (validācija, dalīta pa sērijām)</h2>
<table><tr><th>ID</th><th>Izmaiņa</th><th>Val acc</th><th>Labākā epoha</th><th>Min.</th></tr>{rows}</table>
<p>Eksperimentu salīdzinājums grafiski — skat. 4. att.; labākā modeļa līknes — 3. att.</p>
{body}</body></html>"""
    (REPORT_DIR / "report.html").write_text(page, encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", help="eksperimenta ID; pēc noklusējuma labākais pēc validācijas")
    args = parser.parse_args(argv)
    exps = json.loads((REPORT_DIR / "experiments.json").read_text(encoding="utf-8"))
    best_id = args.model or max(exps, key=lambda k: exps[k]["best_val_acc"])
    model, ckpt = load_checkpoint(WEIGHTS_DIR / f"{best_id}.pt")
    cfg = ckpt["cfg"]
    print(f"Modelis {best_id}: {exps[best_id]['name']}")

    train_df, _, test_df = get_splits()
    raw = images_array(test_df, cfg["size"], cfg["roi"])
    raw_full = images_array(test_df, 64, False)          # parādīšanai — viss kadrs
    x = to_tensor(raw, ckpt["mean"], ckpt["std"])
    dev = device()
    probs = predict(model.to(dev), x, dev=dev)
    model.cpu()
    y = test_df["ClassId"].to_numpy()
    pred = probs.argmax(1).numpy()
    acc, macro = accuracy_score(y, pred), f1_score(y, pred, average="macro")
    print(f"TESTS: accuracy {acc:.4f}, macro F1 {macro:.4f}")

    figs = []
    name, lo, hi = fig_class_counts(train_df)
    figs.append(("Klašu lielums", name, f"Klases nav līdzsvarotas: no {lo} līdz {hi} attēliem klasē. Tāpēc "
                 "papildus accuracy skatāmies macro F1 un F1 katrai klasei (9. att.)."))
    figs.append(("Datu paraugi", fig_samples(train_df), "Attēli atšķiras pēc gaišuma, izmēra un asuma; "
                 "daudzas zīmes ir ļoti tumšas, tāpēc noder normalizācija un gaišuma augmentācija."))
    name, over = fig_curves(exps[best_id]["history"], best_id)
    figs.append(("Labākā modeļa treniņa līknes", name,
                 f"Validācijas loss sasniedz minimumu {over}. epohā (sarkanā līnija); pēc tam treniņa loss "
                 f"vēl krītas, bet validācijas — vairs ne, t. i., sākas pārmācīšanās. To mazina Dropout, "
                 f"augmentācija un tas, ka saglabājam labāko epohu pēc validācijas. Visu eksperimentu līknes: "
                 f"<a href='training_curves.png'>training_curves.png</a>."))
    figs.append(("Eksperimentu salīdzinājums", fig_experiments(exps),
                 "Lielākais lēciens ir no BatchNorm/Dropout un dziļāka tīkla (E1) un no augmentācijas (E3)."))
    picks = pick_hard_examples(test_df, raw)
    figs.append(("Zīmju minēšanas režģis", fig_guess_grid(test_df, raw_full, probs, picks),
                 "Pat ļoti tumšas un mazas zīmes lielākoties atpazītas pareizi; zem katras — divi modeļa "
                 "minējumi ar varbūtībām."))
    name, pairs = fig_confusion(y, pred)
    twins = "; ".join(f"{CLASS_NAMES[r]} → {CLASS_NAMES[c]} ({n}×)" for r, c, n in pairs[:4])
    figs.append(("Kļūdu matrica", name, f"Biežāk jauktās “dvīņu zīmes”: {html.escape(twins)}. Tās ir līdzīgas "
                 "formas un krāsas zīmes, kas atšķiras tikai ar mazu simbolu vai cipariem."))
    i_fm = int(np.flatnonzero(y == 14)[0])               # STOP zīme
    figs.append(("Filtru redze", fig_feature_maps(model, x[i_fm], raw_full[i_fm], CLASS_NAMES[14]),
                 "Daļa filtru reaģē uz sarkano krāsu (visa zīmes laukums gaišs), daļa — uz malām noteiktā "
                 "virzienā (horizontālas/vertikālas kontūras, burtu malas), daļa — uz gaišu fonu. Tie ir vienkārši "
                 "krāsu un malu detektori, no kuriem nākamie slāņi saliek formas."))
    name, errors = fig_errors(test_df, raw_full, probs)
    figs.append(("Pārliecinātākās kļūdas", name, "Skaidrojums katrai — README.md. Bieži tie ir ļoti tumši, "
                 "izplūduši vai daļēji aizsegti attēli, kā arī ātruma ierobežojumu zīmes ar līdzīgiem cipariem."))
    name, f1 = fig_per_class_f1(y, pred)
    weak = [f"{CLASS_NAMES[i]} ({v:.0%})" for i, v in sorted(enumerate(f1), key=lambda t: t[1])[:3]]
    figs.append(("F1 katrai klasei", name, f"Vājākās klases: {html.escape(', '.join(weak))}. Ar accuracy vien "
                 "to neredzētu, jo mazās klases kopējā skaitlī gandrīz neietekmē rezultātu."))

    summary = {"model": best_id, "test_accuracy": acc, "test_macro_f1": macro, "confused_pairs":
               [(CLASS_NAMES[r], CLASS_NAMES[c], n) for r, c, n in pairs], "errors": errors,
               "weakest_classes": weak, "overfit_epoch": over}
    (REPORT_DIR / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    write_html(figs, summary, exps, best_id)
    print(f"Atskaite: {REPORT_DIR / 'report.html'}")
    return summary


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    main()
