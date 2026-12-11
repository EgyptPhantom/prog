"""IMDB filmu atsauksmju sentimenta klasifikators.

Palaišana (no jebkuras mapes):
    python imdb.py                 # trenē, eksperimentē, saglabā atskaiti, beigās interaktīvā pārbaude
    python imdb.py --bez-dialoga   # tas pats, bet bez interaktīvās daļas
    python imdb.py --tikai-dialogs # ielādē saglabāto modeli un uzreiz sāk interaktīvo pārbaudi

Rezultāti tiek saglabāti mapē atskaite/ (grafiki, rentgens.html, kludas.txt, rezultati.csv).
"""

import argparse
import html
import os
import random
import re
import sys
import time

import joblib
import matplotlib

matplotlib.use("Agg")  # grafikus saglabājam failos, logus neatveram
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, auc, confusion_matrix, f1_score,
                             precision_recall_curve, roc_curve)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # lai var importēt imdb/load_data.py
from load_data import get_imdb_data  # noqa: E402

OUT_DIR = os.path.join(HERE, "atskaite")
MODEL_PATH = os.path.join(HERE, "data", "modelis.joblib")  # mape data/ ir .gitignore
SEED = 42

# Krāsas (vienota palete visiem grafikiem)
GREEN = "#008a17"   # pozitīvs
RED = "#ec4647"     # negatīvs
BLUE = "#257de0"    # 1. sērija (Accuracy, pareizās prognozes)
ORANGE = "#f47230"  # 2. sērija (F1, kļūdas)
INK = "#191919"
INK_2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans", "sans-serif"],
    "font.size": 10,
    "text.color": INK,
    "axes.labelcolor": INK_2,
    "axes.edgecolor": AXIS,
    "axes.titlecolor": INK,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "axes.axisbelow": True,
    "xtick.color": INK_2,
    "ytick.color": INK_2,
    "legend.frameon": False,
    "figure.dpi": 110,
    "savefig.dpi": 150,
    "savefig.bbox": "tight",
})


# ---------------------------------------------------------------------------
# 1. solis: teksta attīrīšana
# ---------------------------------------------------------------------------
def clean(text):
    """HTML entītijas un tagi prom, mazie burti, saīsinājumi "n't" -> " not", liekās atstarpes prom."""
    text = html.unescape(str(text))
    text = re.sub(r"<[^>]+>", " ", text)          # <br /><br /> u.c.
    text = text.lower()
    text = text.replace("’", "'")             # "taisnais" apostrofs
    text = re.sub(r"n't\b", " not", text)          # don't -> do not, isn't -> is not
    text = re.sub(r"\s+", " ", text).strip()
    return text


def show_samples(texts, labels, n=4):
    print("\n=== 1. solis: nejauši treniņa ieraksti (pirms un pēc attīrīšanas) ===")
    rng = random.Random(SEED)
    for i in rng.sample(range(len(texts)), n):
        klase = "POZITĪVA" if labels[i] == 1 else "NEGATĪVA"
        print(f"\n[{i}] {klase}")
        print("  pirms:", texts[i][:220].replace("\n", " "), "...")
        print("  pēc:  ", clean(texts[i])[:220], "...")


# ---------------------------------------------------------------------------
# Palīgfunkcijas modeļiem
# ---------------------------------------------------------------------------
def make_lr(C=1.0):
    return LogisticRegression(C=C, solver="liblinear", max_iter=2000)


def evaluate(vec_params, model, X_train, y_train, X_test, y_test):
    """Uztrenē vektorizētāju + modeli un atgriež (accuracy, f1, vektorizētājs, modelis, laiks)."""
    t0 = time.time()
    vec = TfidfVectorizer(**vec_params)
    A_train = vec.fit_transform(X_train)
    A_test = vec.transform(X_test)
    model.fit(A_train, y_train)
    pred = model.predict(A_test)
    return (accuracy_score(y_test, pred), f1_score(y_test, pred), vec, model,
            time.time() - t0)


def tune(make_model, values, vec_params, X_train, y_train):
    """Izvēlas labāko hiperparametru uz validācijas kopas (20% no treniņa datiem).

    Testa kopu parametru izvēlē neizmantojam, citādi rezultāts būtu pārāk optimistisks.
    """
    X_tr, X_val, y_tr, y_val = train_test_split(
        X_train, y_train, test_size=0.2, random_state=SEED, stratify=y_train)
    vec = TfidfVectorizer(**vec_params)
    A_tr = vec.fit_transform(X_tr)
    A_val = vec.transform(X_val)
    scores = {}
    for v in values:
        model = make_model(v)
        model.fit(A_tr, y_tr)
        scores[v] = accuracy_score(y_val, model.predict(A_val))
    best = max(scores, key=scores.get)
    print("    validācija:", ", ".join(f"{k}: {s:.4f}" for k, s in scores.items()),
          f"-> labākais {best}")
    return best


# ---------------------------------------------------------------------------
# 2. un 3. solis: bāzes modelis un eksperimenti
# ---------------------------------------------------------------------------
def run_experiments(X_train, y_train, X_test, y_test):
    rows = []

    def record(group, name, vec_params, model):
        acc, f1, vec, mdl, sec = evaluate(vec_params, model, X_train, y_train, X_test, y_test)
        n_feat = len(vec.vocabulary_)
        print(f"  {name:<38} acc={acc:.4f}  f1={f1:.4f}  pazīmes={n_feat:>9,}  ({sec:.0f}s)")
        rows.append(dict(grupa=group, eksperiments=name, accuracy=acc, f1=f1,
                         pazimes=n_feat, vec_params=str(vec_params),
                         modelis=type(mdl).__name__))
        return vec, mdl

    print("\n=== 2. solis: bāzes modelis ===")
    base = dict()  # TfidfVectorizer noklusējums: tikai atsevišķi vārdi
    record("Progresija", "1. Bāze: TF-IDF vārdi + LogReg", base, make_lr())

    print("\n=== 3. solis: eksperimenti ===")
    print(" a) Stop-vārdi")
    record("Progresija", "2. + stop_words='english'", dict(stop_words="english"), make_lr())

    print(" b) Vārdu savienojumi (n-grammas)")
    bi = dict(ngram_range=(1, 2))
    record("Progresija", "3. + bigrammas (1, 2)", bi, make_lr())

    print(" c) Retie un pārāk bieži vārdi")
    bi_df = dict(ngram_range=(1, 2), min_df=2, max_df=0.9)
    record("Progresija", "4. + min_df=2, max_df=0.9", bi_df, make_lr())

    print(" d) Logaritmisks vārdu biežums (sublinear_tf)")
    best_vec = dict(ngram_range=(1, 2), min_df=2, max_df=0.9, sublinear_tf=True)
    record("Progresija", "5. + sublinear_tf=True", best_vec, make_lr())

    print(" e) Regularizācijas stipruma C izvēle (uz validācijas kopas)")
    best_C = tune(make_lr, [1, 3, 10, 30, 100], best_vec, X_train, y_train)
    final_vec, final_model = record("Progresija", f"6. + noregulēts C={best_C}",
                                    best_vec, make_lr(best_C))

    print(" f) Vārdnīcas izmērs (max_features)")
    for mf in [5000, 20000, 50000, 200000]:
        record("Vārdnīcas izmērs", f"max_features={mf:,}",
               dict(best_vec, max_features=mf), make_lr(best_C))
    rows.append(dict(rows[5], grupa="Vārdnīcas izmērs", eksperiments="bez ierobežojuma"))
    print(" g) min_df vērtība")
    for md in [1, 2, 5, 10]:
        if md == 2:  # tas ir gala modelis, otreiz netrenējam
            rows.append(dict(rows[5], grupa="min_df", eksperiments="min_df=2"))
            continue
        record("min_df", f"min_df={md}", dict(best_vec, min_df=md), make_lr(best_C))

    print(" h) Algoritmu salīdzinājums (tās pašas pazīmes)")
    alpha = tune(lambda a: MultinomialNB(alpha=a), [0.01, 0.03, 0.1, 0.3, 1.0],
                 best_vec, X_train, y_train)
    record("Algoritms", f"Multinomial Naive Bayes (alpha={alpha})", best_vec,
           MultinomialNB(alpha=alpha))
    svm_C = tune(lambda c: LinearSVC(C=c), [0.1, 0.3, 1, 3], best_vec, X_train, y_train)
    record("Algoritms", f"Linear SVM (C={svm_C})", best_vec, LinearSVC(C=svm_C))
    rows.append(dict(rows[5], grupa="Algoritms",
                     eksperiments=f"Logistic Regression (C={best_C})"))

    return pd.DataFrame(rows), final_vec, final_model


# ---------------------------------------------------------------------------
# 4. solis: interaktīvā pārbaude un kļūdu analīze
# ---------------------------------------------------------------------------
def predict_review(text, vec, model):
    """Atgriež (klase, pozitīvas atsauksmes varbūtība)."""
    p_pos = model.predict_proba(vec.transform([clean(text)]))[0, 1]
    return int(p_pos >= 0.5), p_pos


def describe(text, vec, model):
    label, p = predict_review(text, vec, model)
    if label == 1:
        return f"POZITĪVA  (pārliecība {p:.1%})"
    return f"NEGATĪVA  (pārliecība {1 - p:.1%})"


def top_contributions(clean_text, vec, model, k=6):
    """Kuras pazīmes šim tekstam visvairāk pabīdīja lēmumu (tfidf vērtība * svars)."""
    x = vec.transform([clean_text]).tocoo()
    names = vec.get_feature_names_out()
    coef = model.coef_[0]
    contrib = sorted(((names[j], v * coef[j]) for j, v in zip(x.col, x.data)),
                     key=lambda t: t[1])
    neg = [f"{w} ({c:+.2f})" for w, c in contrib[:k] if c < 0]
    pos = [f"{w} ({c:+.2f})" for w, c in reversed(contrib[-k:]) if c > 0]
    return pos, neg


def error_analysis(X_test_raw, X_test, y_test, proba, vec, model, n=3):
    y = np.array(y_test)
    pred = (proba >= 0.5).astype(int)
    wrong = np.where(pred != y)[0]
    conf = np.abs(proba[wrong] - 0.5)  # attālums no 50% = pārliecība
    worst = wrong[np.argsort(-conf)][:n]

    lines = [f"Kopā kļūdas: {len(wrong)} no {len(y)} ({len(wrong) / len(y):.2%})", ""]
    for rank, i in enumerate(worst, 1):
        pos, neg = top_contributions(X_test[i], vec, model)
        true = "POZITĪVA" if y[i] == 1 else "NEGATĪVA"
        guess = "POZITĪVA" if pred[i] == 1 else "NEGATĪVA"
        lines += [
            f"=== Kļūda #{rank} (testa ieraksts {i}) ===",
            f"Īstā klase: {true}; modelis teica: {guess}; P(pozitīva) = {proba[i]:.4f}",
            f"Garums: {len(X_test[i].split())} vārdi",
            "Uz POZITĪVU vilka: " + ", ".join(pos),
            "Uz NEGATĪVU vilka: " + ", ".join(neg),
            "Teksts:",
            clean(X_test_raw[i]),
            "",
        ]
    report = "\n".join(lines)
    with open(os.path.join(OUT_DIR, "kludas.txt"), "w", encoding="utf-8") as f:
        f.write(report)
    print("\n=== 4. solis: 3 pārliecinātākās kļūdas (pilns teksts: atskaite/kludas.txt) ===")
    for block in report.split("\n\n"):
        print("\n".join(line[:300] for line in block.splitlines()))
        print()
    return worst


def interactive(vec, model):
    print("\n=== Interaktīvā pārbaude ===")
    print("Ieraksti atsauksmi angliski (tukša rinda vai 'q' - beigt).")
    while True:
        try:
            text = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text or text.lower() in ("q", "quit", "exit"):
            break
        print("  ", describe(text, vec, model))


# ---------------------------------------------------------------------------
# Grafiskā atskaite
# ---------------------------------------------------------------------------
def save(fig, name):
    path = os.path.join(OUT_DIR, name)
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    print("  saglabāts:", os.path.relpath(path, HERE))


def plot_top_words(vec, model, k=15):
    names = vec.get_feature_names_out()
    coef = model.coef_[0]
    order = np.argsort(coef)
    idx = np.concatenate([order[:k], order[-k:]])  # k negatīvākie + k pozitīvākie
    words, weights = names[idx], coef[idx]
    colors = [RED if w < 0 else GREEN for w in weights]

    fig, ax = plt.subplots(figsize=(8, 9))
    y = np.arange(len(idx))
    ax.barh(y, weights, color=colors, height=0.72, edgecolor="white", linewidth=1)
    ax.set_yticks(y, words)
    ax.axvline(0, color=AXIS, linewidth=1)
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    lim = np.abs(weights).max() * 1.1
    ax.set_xlim(-lim, lim)
    ax.set_xlabel("◀ velk uz NEGATĪVU        Logistic Regression svars        velk uz POZITĪVU ▶")
    ax.set_title(f"{k} vārdi / frāzes ar lielāko svaru katrā virzienā", loc="left")
    save(fig, "1_top_vardi.png")


def plot_confusion(y_true, y_pred):
    cm = confusion_matrix(y_true, y_pred)
    cmap = LinearSegmentedColormap.from_list("blue", ["#f3f8fe", "#84b9f3", "#1757ac"])
    names = np.array([["TN (pareizi negatīva)", "FP (kļūdaini pozitīva)"],
                      ["FN (kļūdaini negatīva)", "TP (pareizi pozitīva)"]])
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.imshow(cm, cmap=cmap, vmin=0, vmax=cm.max())
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    for i in range(2):
        for j in range(2):
            dark = cm[i, j] > cm.max() * 0.55
            c = "white" if dark else INK
            ax.text(j, i - 0.08, f"{cm[i, j]:,}", ha="center", va="center",
                    fontsize=20, fontweight="bold", color=c)
            ax.text(j, i + 0.18, f"{names[i, j]}\n{cm[i, j] / cm[i].sum():.1%} no rindas",
                    ha="center", va="center", fontsize=9, color=c)
    ax.set_xticks([0, 1], ["Negatīva", "Pozitīva"])
    ax.set_yticks([0, 1], ["Negatīva", "Pozitīva"])
    ax.tick_params(length=0)
    ax.set_xlabel("Modeļa prognoze")
    ax.set_ylabel("Īstā klase")
    ax.set_title("Kļūdu matrica (testa kopa, 25 000 atsauksmes)", loc="left")
    save(fig, "2_kludu_matrica.png")


def plot_experiments(df):
    groups = ["Progresija", "Vārdnīcas izmērs", "min_df", "Algoritms"]
    titles = ["Uzlabojumu secība (katrs solis pieliek vienu izmaiņu)",
              "Vārdnīcas izmērs (labākās pazīmes, max_features)",
              "Reto vārdu robeža (min_df)",
              "Algoritmu salīdzinājums (tās pašas pazīmes)"]
    sizes = [len(df[df.grupa == g]) for g in groups]
    fig, axes = plt.subplots(len(groups), 1, figsize=(9, 2.2 + 0.55 * sum(sizes)),
                             gridspec_kw=dict(height_ratios=sizes, hspace=0.55))
    lo = 0.80
    for ax, g, title in zip(axes, groups, titles):
        d = df[df.grupa == g].reset_index(drop=True)
        y = np.arange(len(d))
        h = 0.38
        ax.barh(y - h / 2, d.accuracy - lo, left=lo, height=h, color=BLUE, label="Accuracy")
        ax.barh(y + h / 2, d.f1 - lo, left=lo, height=h, color=ORANGE, label="F1")
        for yi, a, f in zip(y, d.accuracy, d.f1):
            ax.text(a + 0.001, yi - h / 2, f"{a:.2%}", va="center", fontsize=8, color=INK)
            ax.text(f + 0.001, yi + h / 2, f"{f:.2%}", va="center", fontsize=8, color=INK_2)
        ax.set_yticks(y, d.eksperiments)
        ax.invert_yaxis()
        ax.tick_params(axis="y", length=0)
        ax.grid(axis="y", visible=False)
        ax.set_xlim(lo, 0.935)
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ax.axvline(0.90, color=INK_2, linewidth=1, linestyle="--")
        ax.set_title(title, loc="left", fontsize=11)
    axes[0].text(0.9005, -0.9, "mērķis 90%", fontsize=8, color=INK_2, va="bottom")
    axes[0].legend(loc="lower right", ncol=2, bbox_to_anchor=(1.0, 1.12))
    axes[-1].set_xlabel("Rezultāts uz testa kopas (x ass sākas pie 80%, lai redzētu atšķirības)")
    save(fig, "3_eksperimenti.png")


def plot_confidence(y_true, proba):
    y = np.array(y_true)
    pred = (proba >= 0.5).astype(int)
    bins = np.linspace(0, 1, 41)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.hist([proba[pred == y], proba[pred != y]], bins=bins, stacked=True,
            color=[BLUE, ORANGE], edgecolor="white", linewidth=1,
            label=[f"Pareizas prognozes ({(pred == y).sum():,})",
                   f"Kļūdas ({(pred != y).sum():,})"])
    ax.axvline(0.5, color=INK_2, linewidth=1, linestyle="--")
    ax.set_xlabel("Modeļa varbūtība, ka atsauksme ir pozitīva")
    ax.set_ylabel("Atsauksmju skaits")
    ax.set_title("Modeļa pārliecības sadalījums", loc="left")
    ax.legend(loc="upper center")
    save(fig, "4_parliecibas_histogramma.png")

    # Kļūdu īpatsvars katrā pārliecības līmenī
    conf = np.maximum(proba, 1 - proba)
    edges = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0001]
    print("  kļūdu īpatsvars pēc pārliecības:")
    for a, b in zip(edges[:-1], edges[1:]):
        m = (conf >= a) & (conf < b)
        print(f"    {a:.0%}-{min(b, 1):.0%}: {m.sum():>6} atsauksmes, kļūdas {np.mean(pred[m] != y[m]):.1%}")


def plot_roc_pr(y_true, proba):
    fpr, tpr, _ = roc_curve(y_true, proba)
    prec, rec, _ = precision_recall_curve(y_true, proba)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.5))
    a1.plot(fpr, tpr, color=BLUE, linewidth=2)
    a1.plot([0, 1], [0, 1], color=AXIS, linewidth=1, linestyle="--")
    a1.set_title(f"ROC līkne (AUC = {auc(fpr, tpr):.3f})", loc="left")
    a1.set_xlabel("False Positive Rate")
    a1.set_ylabel("True Positive Rate")
    a2.plot(rec, prec, color=BLUE, linewidth=2)
    a2.set_title(f"Precision-Recall līkne (AUC = {auc(rec, prec):.3f})", loc="left")
    a2.set_xlabel("Recall")
    a2.set_ylabel("Precision")
    a2.set_ylim(0.5, 1.01)
    for a in (a1, a2):
        a.set_xlim(0, 1)
    save(fig, "5_roc_pr.png")


def plot_length(X_test, y_test, proba):
    d = pd.DataFrame({"len": [len(t.split()) for t in X_test], "y": y_test,
                      "ok": (proba >= 0.5).astype(int) == np.array(y_test)})
    d["bin"] = pd.qcut(d.len, 5)
    g = d.groupby("bin", observed=True).agg(acc=("ok", "mean"), neg=("y", lambda s: 1 - s.mean()),
                                            n=("y", "size"))
    labels = [f"{int(i.left) + 1}–{int(i.right)}" for i in g.index]
    x = np.arange(len(g))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.3))
    a1.bar(x, g.acc, color=BLUE, width=0.6)
    for xi, v in zip(x, g.acc):
        a1.text(xi, v + 0.003, f"{v:.1%}", ha="center", fontsize=9)
    a1.set_ylim(0.8, 0.96)
    a1.set_title("Modeļa precizitāte pēc atsauksmes garuma", loc="left")
    a1.set_ylabel("Accuracy (ass sākas pie 80%)")
    a2.bar(x, g.neg, color=RED, width=0.6)
    for xi, v in zip(x, g.neg):
        a2.text(xi, v + 0.008, f"{v:.1%}", ha="center", fontsize=9)
    a2.axhline(0.5, color=INK_2, linewidth=1, linestyle="--")
    a2.set_ylim(0, 0.7)
    a2.set_title("Negatīvo atsauksmju īpatsvars pēc garuma", loc="left")
    a2.set_ylabel("Negatīvās atsauksmes")
    for a in (a1, a2):
        a.set_xticks(x, labels)
        a.set_xlabel("Garums vārdos (5 vienāda izmēra grupas)")
        a.grid(axis="x", visible=False)
        a.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    save(fig, "6_garums.png")
    print("  pēc garuma:", ", ".join(f"{l}: acc {a:.1%}, neg {n:.1%}"
                                     for l, a, n in zip(labels, g.acc, g.neg)))


def write_xray(indices, X_test_raw, y_test, proba, vec, model):
    """HTML fails, kurā katrs vārds iekrāsots pēc tā svara modelī."""
    vocab = vec.vocabulary_
    coef = model.coef_[0]
    scale = np.percentile(np.abs(coef), 99.5)
    blocks = []
    for i in indices:
        text = clean(X_test_raw[i])
        parts = []
        for tok in re.findall(r"\w+|\W+", text):
            j = vocab.get(tok)
            if j is None or not tok.strip():
                parts.append(html.escape(tok))
                continue
            w = coef[j]
            a = min(abs(w) / scale, 1.0) * 0.85
            rgb = "0,138,23" if w > 0 else "236,70,71"
            parts.append(f'<span style="background:rgba({rgb},{a:.2f})" '
                         f'title="{html.escape(tok)}: {w:+.2f}">{html.escape(tok)}</span>')
        true = "pozitīva" if y_test[i] == 1 else "negatīva"
        guess = "pozitīva" if proba[i] >= 0.5 else "negatīva"
        mark = "✔ pareizi" if true == guess else "✘ kļūda"
        blocks.append(
            f'<section><h2>Testa ieraksts {i}: {mark}</h2>'
            f'<p class="meta">Īstā klase: <b>{true}</b> · modelis: <b>{guess}</b> · '
            f'P(pozitīva) = {proba[i]:.1%}</p><p class="txt">{"".join(parts)}</p></section>')
    page = f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8"><title>Teksta rentgens</title>
<style>
body {{ font-family: system-ui, "Segoe UI", sans-serif; color: #191919; background: #f9f9f9;
       max-width: 900px; margin: 2rem auto; padding: 0 1rem; line-height: 1.7; }}
section {{ background: #fff; border: 1px solid rgba(11,11,11,.1); border-radius: 8px;
          padding: 1rem 1.25rem; margin-bottom: 1.25rem; }}
h1 {{ font-size: 1.4rem; }} h2 {{ font-size: 1.05rem; margin: 0 0 .25rem; }}
.meta, .legend {{ color: #666; font-size: .9rem; margin-top: 0; }}
.txt span {{ border-radius: 3px; padding: 0 1px; }}
</style></head><body>
<h1>Teksta “rentgens”: kāpēc modelis pieņēma lēmumu</h1>
<p class="legend">Katrs vārds iekrāsots pēc sava svara gala modelī:
<span style="background:rgba(0,138,23,.6);padding:0 4px;border-radius:3px">zaļš</span> velk uz pozitīvu,
<span style="background:rgba(236,70,71,.6);padding:0 4px;border-radius:3px">sarkans</span> uz negatīvu;
jo spilgtāka krāsa, jo lielāks svars. Uzbrauc ar peli uz vārda, lai redzētu svaru.
Krāsoti tikai atsevišķi vārdi; bigrammu (piem., “not good”) ietekme ir modelī, bet šeit nav redzama.</p>
{"".join(blocks)}
</body></html>"""
    path = os.path.join(OUT_DIR, "rentgens.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    print("  saglabāts:", os.path.relpath(path, HERE))


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="IMDB sentimenta klasifikators")
    ap.add_argument("--bez-dialoga", action="store_true", help="neuzsākt interaktīvo pārbaudi")
    ap.add_argument("--tikai-dialogs", action="store_true",
                    help="ielādēt saglabāto modeli un uzreiz sākt interaktīvo pārbaudi")
    args = ap.parse_args()

    if args.tikai_dialogs:
        if not os.path.exists(MODEL_PATH):
            sys.exit("Modelis vēl nav saglabāts - vispirms palaid programmu bez --tikai-dialogs.")
        vec, model = joblib.load(MODEL_PATH)
        interactive(vec, model)
        return

    os.makedirs(OUT_DIR, exist_ok=True)
    train_raw, y_train, test_raw, y_test = get_imdb_data()
    show_samples(train_raw, y_train)

    print("\nAttīra tekstus...")
    X_train = [clean(t) for t in train_raw]
    X_test = [clean(t) for t in test_raw]

    df, vec, model = run_experiments(X_train, y_train, X_test, y_test)
    df.drop(columns=["vec_params"]).to_csv(os.path.join(OUT_DIR, "rezultati.csv"),
                                           index=False, float_format="%.4f")
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    joblib.dump((vec, model), MODEL_PATH)

    proba = model.predict_proba(vec.transform(X_test))[:, 1]
    pred = (proba >= 0.5).astype(int)
    print(f"\nGala modelis: accuracy={accuracy_score(y_test, pred):.4f}, "
          f"F1={f1_score(y_test, pred):.4f}")

    worst = error_analysis(test_raw, X_test, y_test, proba, vec, model)

    print("\nPiemēri ar izdomātām atsauksmēm:")
    for s in ["This movie was absolutely wonderful, I loved every minute of it!",
              "Terrible acting and a boring plot. A complete waste of time.",
              "The movie was not good.",
              "I expected it to be bad, but it was actually great.",
              "Oh great, another two hours of my life I'll never get back."]:
        print(f"  {s!r:<72} -> {describe(s, vec, model)}")

    print("\n=== Grafiskā atskaite ===")
    plot_top_words(vec, model)
    plot_confusion(y_test, pred)
    plot_experiments(df)
    plot_confidence(y_test, proba)
    plot_roc_pr(y_test, proba)
    plot_length(X_test, y_test, proba)

    # Rentgenam: 2 īsas pareizas atsauksmes (1 pozitīva, 1 negatīva) + 2 pārliecinātākās kļūdas
    rng = np.random.default_rng(SEED)
    lengths = np.array([len(t.split()) for t in X_test])
    yt = np.array(y_test)
    ok_short = (pred == yt) & (lengths < 120)
    good = [int(rng.choice(np.where(ok_short & (yt == c))[0])) for c in (1, 0)]
    write_xray(good + [int(i) for i in worst[:2]], test_raw, y_test, proba, vec, model)

    if not args.bez_dialoga and sys.stdin.isatty():
        interactive(vec, model)


if __name__ == "__main__":
    main()
