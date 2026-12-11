"""Grafiskā atskaite IMDB klasifikatoram: PNG attēli + report.html + xray.html.

Visu tekstu, kas nonāk HTML (atsauksmes, vārdi), apstrādā ar html.escape: atsauksmēs ir paši savi HTML tagi,
un bez tā pārlūks tos izpildītu (XSS).
"""
import html
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.metrics import (ConfusionMatrixDisplay, auc, confusion_matrix, precision_recall_curve,  # noqa: E402
                             roc_curve)

GREEN, RED, BLUE, GREY = "#2e9d57", "#d64545", "#3c6fd1", "#9aa0a6"


def _save(fig, folder, name):
    fig.tight_layout()
    fig.savefig(Path(folder) / name, dpi=110)
    plt.close(fig)
    return name


def fig_experiments(results, final, folder):
    fig, ax = plt.subplots(figsize=(11, 5))
    ids = [r["id"] for r in results]
    acc = [r["val_accuracy"] * 100 for r in results]
    f1 = [r["val_f1"] * 100 for r in results]
    x = np.arange(len(ids))
    ax.bar(x - 0.2, acc, 0.4, label="Accuracy (validācija)", color=BLUE)
    ax.bar(x + 0.2, f1, 0.4, label="F1 (validācija)", color=GREY)
    for i, v in enumerate(acc):
        ax.text(i - 0.2, v + 0.15, f"{v:.1f}", ha="center", fontsize=8)
    ax.axhline(88, color=RED, ls="--", lw=1, label="mērķis 88 %")
    ax.set_xticks(x, [f"{r['id']}\n{r['name'][:18]}" for r in results], fontsize=7)
    ax.set_ylim(min(acc + f1) - 2, max(acc + f1) + 1.5)
    ax.set_ylabel("%")
    ax.set_title("Eksperimentu salīdzinājums (validācijas kopa)")
    ax.legend(loc="lower right", fontsize=8)
    return _save(fig, folder, "experiments.png")


def fig_top_words(model, folder, k=15):
    names, coef = model.weights()
    order = np.argsort(coef)
    neg, pos = order[:k], order[::-1][:k]
    fig, ax = plt.subplots(figsize=(10, 7))
    labels = [names[i] for i in neg[::-1]] + [names[i] for i in pos[::-1]]
    values = [coef[i] for i in neg[::-1]] + [coef[i] for i in pos[::-1]]
    colors = [RED] * k + [GREEN] * k
    ax.barh(range(2 * k), values, color=colors)
    ax.set_yticks(range(2 * k), labels, fontsize=9)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("svars modelī (pozitīvs → pozitīva atsauksme)")
    ax.set_title(f"{k} spēcīgākie pozitīvie (zaļi) un negatīvie (sarkani) vārdi / frāzes")
    return _save(fig, folder, "top_words.png")


def fig_confusion(y_true, y_pred, folder):
    fig, ax = plt.subplots(figsize=(5.5, 4.8))
    cm = confusion_matrix(y_true, y_pred)
    ConfusionMatrixDisplay(cm, display_labels=["negatīva (0)", "pozitīva (1)"]).plot(
        ax=ax, cmap="Blues", values_format="d", colorbar=False)
    ax.set_title("Kļūdu matrica (testa kopa)")
    ax.set_xlabel("modeļa prognoze")
    ax.set_ylabel("īstā klase")
    return _save(fig, folder, "confusion_matrix.png")


def fig_confidence(probs, y_true, folder):
    probs, y_true = np.asarray(probs), np.asarray(y_true)
    pred = (probs >= 0.5).astype(int)
    conf = np.where(pred == 1, probs, 1 - probs)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bins = np.linspace(0.5, 1.0, 26)
    ax.hist(conf[pred == y_true], bins=bins, color=GREEN, alpha=0.75, label="pareizi")
    ax.hist(conf[pred != y_true], bins=bins, color=RED, alpha=0.85, label="kļūdas")
    ax.set_yscale("log")
    ax.set_xlabel("modeļa pārliecība par izvēlēto klasi")
    ax.set_ylabel("atsauksmju skaits (log)")
    ax.set_title("Pārliecības sadalījums: pareizās un kļūdainās prognozes")
    ax.legend()
    share = float(np.mean(conf[pred != y_true] < 0.75)) if np.any(pred != y_true) else 0.0
    return _save(fig, folder, "confidence.png"), share


def fig_roc_pr(probs, y_true, folder):
    fpr, tpr, _ = roc_curve(y_true, probs)
    prec, rec, _ = precision_recall_curve(y_true, probs)
    roc_auc, pr_auc = auc(fpr, tpr), auc(rec, prec)
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4.5))
    a.plot(fpr, tpr, color=BLUE, label=f"AUC = {roc_auc:.3f}")
    a.plot([0, 1], [0, 1], color=GREY, ls="--")
    a.set_xlabel("viltus pozitīvo daļa (FPR)")
    a.set_ylabel("patieso pozitīvo daļa (TPR)")
    a.set_title("ROC līkne")
    a.legend()
    b.plot(rec, prec, color=GREEN, label=f"AUC = {pr_auc:.3f}")
    b.set_xlabel("Recall")
    b.set_ylabel("Precision")
    b.set_title("Precision-Recall līkne")
    b.legend()
    return _save(fig, folder, "roc_pr.png"), roc_auc


def fig_length(texts, probs, y_true, folder):
    lengths = np.array([len(str(t).split()) for t in texts])
    y_true = np.asarray(y_true)
    correct = ((np.asarray(probs) >= 0.5).astype(int) == y_true)
    edges = [0, 100, 150, 200, 300, 500, 800, 10_000]
    labels, accs, neg_share, counts = [], [], [], []
    for lo, hi in zip(edges, edges[1:]):
        mask = (lengths >= lo) & (lengths < hi)
        if not mask.any():
            continue
        labels.append(f"{lo}–{hi if hi < 10_000 else '∞'}")
        accs.append(correct[mask].mean() * 100)
        neg_share.append((y_true[mask] == 0).mean() * 100)
        counts.append(int(mask.sum()))
    fig, ax = plt.subplots(figsize=(10, 4.5))
    x = np.arange(len(labels))
    ax.bar(x - 0.2, accs, 0.4, color=BLUE, label="modeļa precizitāte, %")
    ax.bar(x + 0.2, neg_share, 0.4, color=RED, alpha=0.7, label="negatīvo atsauksmju daļa, %")
    for i, n in enumerate(counts):
        ax.text(i, 2, f"n={n}", ha="center", fontsize=7, color="white")
    ax.set_xticks(x, labels)
    ax.set_xlabel("atsauksmes garums vārdos")
    ax.set_ylim(0, 100)
    ax.set_title("Atsauksmes garuma ietekme")
    ax.legend(loc="lower right")
    return _save(fig, folder, "length.png"), dict(zip(labels, accs))


def xray_html(model, texts, y_true, probs, indices):
    """Katrs vārds iekrāsots pēc tā svara modelī: zaļš = pozitīvs, sarkans = negatīvs."""
    blocks = []
    all_w = [abs(w) for i in indices for _, w in model.word_contributions(texts[i])]
    scale = max(all_w) if all_w else 1.0
    for i in indices:
        spans = []
        for word, w in model.word_contributions(texts[i]):
            alpha = min(1.0, abs(w) / scale) * 0.85
            color = (46, 157, 87) if w > 0 else (214, 69, 69)
            style = f"background: rgba({color[0]},{color[1]},{color[2]},{alpha:.2f})" if w else ""
            spans.append(f'<span style="{style}" title="{w:+.2f}">{html.escape(word)}</span>')
        verdict = "pozitīva" if probs[i] >= 0.5 else "negatīva"
        truth = "pozitīva" if y_true[i] else "negatīva"
        mark = "✔" if (probs[i] >= 0.5) == bool(y_true[i]) else "✘"
        blocks.append(f"<div class='rev'><h3>#{int(i)} {mark} prognoze: {verdict} "
                      f"(P(poz) = {probs[i]:.2f}), īstā: {truth}</h3><p>{' '.join(spans)}</p></div>")
    return ("<!DOCTYPE html><html lang='lv'><head><meta charset='utf-8'><title>Teksta rentgens</title>"
            "<style>body{font-family:system-ui,sans-serif;max-width:900px;margin:2em auto;line-height:1.7}"
            ".rev{border:1px solid #ddd;border-radius:8px;padding:0 1em;margin:1em 0}"
            "span{padding:1px 2px;border-radius:3px}</style></head><body>"
            "<h1>Teksta “rentgens”</h1><p>Katrs vārds iekrāsots pēc tā svara modelī: zaļš — virza uz pozitīvu, "
            "sarkans — uz negatīvu. Jo spilgtāka krāsa, jo lielāks svars. Uzbrauc ar peli, lai redzētu svaru. "
            "Bigrammu svari šeit nav parādīti, tāpēc krāsas ir aptuvens skaidrojums.</p>"
            + "".join(blocks) + "<p><a href='report.html'>← atpakaļ uz atskaiti</a></p></body></html>")


def build(model, results, final, test_x, test_y, probs, errors, folder, quick=False):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    y_pred = (np.asarray(probs) >= 0.5).astype(int)
    best_id = max(results, key=lambda r: (r["val_accuracy"], r["val_f1"]))["id"]
    base, best = final["E0"], final[best_id]

    figs = []
    figs.append(("Eksperimentu salīdzinājums", fig_experiments(results, final, folder),
                 f"Bāzes modelis E0 validācijā sasniedz {results[0]['val_accuracy']:.1%}, labākais "
                 f"({best_id}) — {max(r['val_accuracy'] for r in results):.1%}. Bigrammas un pilnā vārdnīca dod "
                 f"lielāko pieaugumu, bet stop_words='english' rezultātu pasliktina, jo izmet noliegumus."))
    figs.append(("Spēcīgākie vārdi un frāzes", fig_top_words(model, folder),
                 "Modelis pats atrod tipiskus vērtējuma vārdus (excellent, worst, waste…). Starp tiem ir arī "
                 "bigrammas ar noliegumu, ko unigrammu modelis nevar iemācīties."))
    figs.append(("Kļūdu matrica", fig_confusion(test_y, y_pred, folder),
                 f"Testa kopā accuracy = {best['accuracy']:.2%}, F1 = {best['f1']:.2%}. Kļūdas ir aptuveni "
                 f"simetriskas, tātad modelis nav nobīdīts uz vienu klasi."))
    name, share = fig_confidence(probs, test_y, folder)
    figs.append(("Pārliecības sadalījums", name,
                 f"{share:.0%} no kļūdām modelis pieļauj ar pārliecību zem 75 %, t. i., lielākā daļa kļūdu ir "
                 f"“šaubīgajos” gadījumos; tomēr ir arī dažas ļoti pārliecinātas kļūdas (sk. kļūdu analīzi)."))
    name, roc_auc = fig_roc_pr(probs, test_y, folder)
    figs.append(("ROC un Precision-Recall līknes", name,
                 f"ROC AUC = {roc_auc:.3f}: nejauši izvēlētai pozitīvai atsauksmei modelis gandrīz vienmēr dod "
                 f"lielāku varbūtību nekā negatīvai. Slieksni 0,5 var mainīt, ja kāda kļūda ir dārgāka."))
    name, by_len = fig_length(test_x, probs, test_y, folder)
    worst = min(by_len, key=by_len.get)
    figs.append(("Atsauksmes garuma ietekme", name,
                 f"Precizitāte pa garuma grupām ir no {min(by_len.values()):.1f} % līdz "
                 f"{max(by_len.values()):.1f} %; vājākā grupa ir {worst} vārdi. Negatīvo daļa pa grupām atšķiras "
                 f"maz, tātad garums pats par sevi sentimentu neparedz."))

    xray_idx = [e["index"] for e in errors[:2]]
    rng = np.random.default_rng(42)
    xray_idx += [int(i) for i in rng.choice(len(test_x), 3, replace=False)]
    (folder / "xray.html").write_text(xray_html(model, test_x, test_y, probs, xray_idx), encoding="utf-8")

    exp_rows = "".join(
        f"<tr><td>{r['id']}</td><td>{html.escape(r['name'])}</td><td>{html.escape(r['change'])}</td>"
        f"<td>{r['features']:,}</td><td>{r['val_accuracy']:.2%}</td><td>{r['val_f1']:.2%}</td></tr>"
        for r in results)
    test_rows = "".join(f"<tr><td>{k}</td><td>{html.escape(v['name'])}</td><td>{v['accuracy']:.2%}</td>"
                        f"<td>{v['f1']:.2%}</td></tr>" for k, v in final.items())
    err_rows = "".join(
        f"<li><b>#{e['index']}</b> — īstā klase: {'pozitīva' if e['label'] else 'negatīva'}, "
        f"P(pozitīva) = {e['prob_positive']:.3f}<blockquote>{html.escape(str(e['text'])[:700])}…</blockquote></li>"
        for e in errors)
    toc = "".join(f"<li><a href='#fig{i}'>{i}. att. {html.escape(t)}</a></li>" for i, (t, _, _) in enumerate(figs, 1))
    body = "".join(f"<section id='fig{i}'><h2>{i}. att. {html.escape(t)}</h2><img src='{n}' alt='{html.escape(t)}'>"
                   f"<p>{html.escape(c)}</p></section>" for i, (t, n, c) in enumerate(figs, 1))
    note = "<p class='warn'>Ātrā režīma (--quick) atskaite: tikai 5000 atsauksmes.</p>" if quick else ""
    page = f"""<!DOCTYPE html><html lang="lv"><head><meta charset="utf-8">
<title>IMDB sentimenta klasifikators — Nikita Kotovs</title>
<style>body{{font-family:system-ui,sans-serif;max-width:1000px;margin:2em auto;padding:0 1em;line-height:1.5}}
img{{max-width:100%;border:1px solid #eee}}table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:3px 8px}}
blockquote{{color:#444;font-size:.9em;border-left:3px solid #ccc;margin:.5em 0;padding-left:1em}}
.warn{{color:#b00}}</style></head><body>
<h1>IMDB filmu atsauksmju sentimenta klasifikators</h1>{note}
<p>Labākais modelis: <b>{html.escape(final[best_id]['name'])}</b>. Testa kopā accuracy
<b>{best['accuracy']:.2%}</b> (bāze {base['accuracy']:.2%}), F1 <b>{best['f1']:.2%}</b>.
Parametri izvēlēti pēc validācijas kopas (20 % no treniņa, sk. 1. att.), testa kopa lietota tikai gala skaitļiem.</p>
<h2>Saturs</h2><ol>{toc}<li><a href='#errors'>Kļūdu analīze</a></li><li><a href='xray.html'>Teksta “rentgens”</a></li></ol>
<h2>Eksperimenti (validācija)</h2><table><tr><th>ID</th><th>Modelis</th><th>Izmaiņa</th><th>Pazīmes</th>
<th>Accuracy</th><th>F1</th></tr>{exp_rows}</table>
<h2>Testa kopa</h2><table><tr><th>ID</th><th>Modelis</th><th>Accuracy</th><th>F1</th></tr>{test_rows}</table>
{body}
<section id="errors"><h2>Kļūdu analīze: 3 pārliecinātākās kļūdas</h2><ol>{err_rows}</ol>
<p>Skaidrojums katrai kļūdai ir README.md. Vārdu iekrāsojumu divām no tām sk. <a href="xray.html">rentgenā</a>.</p></section>
</body></html>"""
    (folder / "report.html").write_text(page, encoding="utf-8")
    return folder / "report.html"
