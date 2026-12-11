"""
IMDB filmu atsauksmju sentimenta klasifikators.
Autors: Enrijs Sapunovs

Palaišana (no šīs mapes):
    python sentiment.py               # trenē, saglabā atskaiti, tad var rakstīt savas atsauksmes
    python sentiment.py --bez-dialoga # tikai trenēšana un atskaite

Atskaite tiek saglabāta mapē `atskaite/`:
    rezultati.md             – eksperimentu tabula, kļūdu analīze
    eksperimenti.png         – precizitāte katrai versijai
    svarigakie_vardi.png     – 15 pozitīvākie un 15 negatīvākie vārdi
    kludu_matrica.png        – 2 × 2 kļūdu matrica
    parliecibas_histogramma.png, roc_pr.png, garums.png – papildu grafiki
    rentgens.html            – atsauksmes ar iekrāsotiem vārdiem
"""

import argparse
import html
import os
import re
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))          # mape imdb, kur ir load_data.py
OUT = os.path.join(HERE, "atskaite")


# ---------------------------------------------------------------- 1. attīrīšana
TAG = re.compile(r"<[^>]+>")
NON_TEXT = re.compile(r"[^a-z0-9'!?]+")
SPACES = re.compile(r"\s+")


def clean(text):
    """HTML → teksts, mazie burti, saīsinājumi, liekās zīmes un atstarpes prom."""
    text = html.unescape(str(text))
    text = TAG.sub(" ", text)
    text = text.lower()
    text = text.replace("n't", " not")                   # "didn't" -> "did not"
    text = re.sub(r"([!?])", r" \1 ", text)             # "!" un "?" kā atsevišķi vārdi
    text = NON_TEXT.sub(" ", text)
    return SPACES.sub(" ", text).strip()


# ---------------------------------------------------------------- dati
def load():
    from load_data import get_imdb_data
    train_x, train_y, test_x, test_y = get_imdb_data()
    return list(train_x), np.array(train_y), list(test_x), np.array(test_y)


def show_examples(texts, labels, n=3):
    print("\nNejauši treniņa piemēri:")
    rng = np.random.default_rng(1)
    for i in rng.choice(len(texts), n, replace=False):
        raw = texts[i][:220].replace("\n", " ")
        print(f"  [{'POZ' if labels[i] else 'NEG'}] {raw}...")
        print(f"        attīrīts: {clean(texts[i])[:160]}...")


# ---------------------------------------------------------------- 2.–3. modeļi
def evaluate(name, vectorizer, model, tr_x, tr_y, te_x, te_y, note=""):
    from sklearn.metrics import accuracy_score, f1_score
    t = time.perf_counter()
    X_tr = vectorizer.fit_transform(tr_x)
    X_te = vectorizer.transform(te_x)
    model.fit(X_tr, tr_y)
    pred = model.predict(X_te)
    res = {"name": name, "acc": accuracy_score(te_y, pred), "f1": f1_score(te_y, pred),
           "features": X_tr.shape[1], "secs": time.perf_counter() - t, "note": note}
    print(f"  {name:42s} acc {res['acc']:.4f}  F1 {res['f1']:.4f}  "
          f"pazīmes {res['features']:>7}  {res['secs']:.0f}s")
    return res


class NBLogReg:
    """Naive Bayes pazīmju svari + loģistiskā regresija ("NB-LR").

    Katram vārdam aprēķina, cik reižu biežāk tas ir pozitīvās nekā negatīvās
    atsauksmēs (log-attiecība r). Pazīmes pareizina ar r, un tad trenē LogReg.
    Tā apvieno NB (labi strādā ar retiem vārdiem) un LogReg (ņem vērā kopsakarības).
    """

    def __init__(self, C=4.0):
        from sklearn.linear_model import LogisticRegression
        self.C = C
        self.lr = LogisticRegression(C=C, max_iter=3000, solver="liblinear")
        self.classes_ = np.array([0, 1])

    def _ratio(self, X, y):
        p = np.asarray(X[y == 1].sum(axis=0)).ravel() + 1.0
        q = np.asarray(X[y == 0].sum(axis=0)).ravel() + 1.0
        return np.log((p / p.sum()) / (q / q.sum()))

    def fit(self, X, y):
        from scipy.sparse import diags
        self.r = self._ratio(X, y)
        self.D = diags(self.r)
        self.lr.fit(X @ self.D, y)
        return self

    def predict(self, X):
        return self.lr.predict(X @ self.D)

    def predict_proba(self, X):
        return self.lr.predict_proba(X @ self.D)

    @property
    def coef_(self):
        # svars vārdam oriģinālajās pazīmēs (lai var zīmēt svarīgākos vārdus)
        return self.lr.coef_ * self.r


def run_experiments(tr_x, tr_y, te_x, te_y):
    from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.naive_bayes import MultinomialNB
    from sklearn.svm import LinearSVC

    print(f"\nEksperimenti (testa kopa, {len(te_x)} atsauksmes):")
    R = []
    R.append(evaluate("1. Bāze: vārdu skaits + Naive Bayes", CountVectorizer(),
                      MultinomialNB(), tr_x, tr_y, te_x, te_y, "bāzes modelis"))
    R.append(evaluate("2. TF-IDF + LogReg", TfidfVectorizer(),
                      LogisticRegression(max_iter=2000), tr_x, tr_y, te_x, te_y,
                      "bieži vārdi (the, a) saņem mazāku svaru"))
    R.append(evaluate("3. TF-IDF + LogReg, bez stop-vārdiem", TfidfVectorizer(stop_words="english"),
                      LogisticRegression(max_iter=2000), tr_x, tr_y, te_x, te_y,
                      "sarakstā ir not, no, never – tie ir svarīgi"))
    for mf in (5000, 20000, 50000):
        R.append(evaluate(f"4. + bigrammas, max_features={mf}",
                          TfidfVectorizer(ngram_range=(1, 2), max_features=mf),
                          LogisticRegression(max_iter=2000), tr_x, tr_y, te_x, te_y,
                          "vārdnīcas izmērs"))
    R.append(evaluate("5. + bigrammas, min_df=2, sublinear_tf",
                      TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_df=0.9, sublinear_tf=True),
                      LogisticRegression(max_iter=2000, C=10), tr_x, tr_y, te_x, te_y,
                      "visas bigrammas, kas atkārtojas vismaz 2 reizes"))
    R.append(evaluate("6. bigrammas + Naive Bayes",
                      CountVectorizer(ngram_range=(1, 2), min_df=2), MultinomialNB(),
                      tr_x, tr_y, te_x, te_y, "otrs algoritms salīdzinājumam"))
    R.append(evaluate("7. bigrammas + LinearSVC",
                      TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_df=0.9, sublinear_tf=True),
                      LinearSVC(C=0.5), tr_x, tr_y, te_x, te_y, "trešais algoritms"))
    return R


def tune_final(tr_x, tr_y):
    """Gala modeļa C izvēle uz validācijas daļas (testa kopu neaiztiekam)."""
    from sklearn.feature_extraction.text import CountVectorizer
    from sklearn.metrics import accuracy_score
    from sklearn.model_selection import train_test_split
    a_x, v_x, a_y, v_y = train_test_split(tr_x, tr_y, test_size=0.2, random_state=0, stratify=tr_y)
    vec = CountVectorizer(ngram_range=(1, 3), min_df=2, max_df=0.9, binary=True)
    A = vec.fit_transform(a_x)
    V = vec.transform(v_x)
    best = None
    print("\nGala modeļa C izvēle (validācija – 20% no treniņa datiem):")
    for C in (0.5, 1.0, 2.0, 4.0, 8.0):
        acc = accuracy_score(v_y, NBLogReg(C).fit(A, a_y).predict(V))
        print(f"  C={C:<4} validācijas acc {acc:.4f}")
        if best is None or acc > best[1]:
            best = (C, acc)
    return best[0]


def final_model(tr_x, tr_y, te_x, te_y, C):
    from sklearn.feature_extraction.text import CountVectorizer
    from sklearn.metrics import accuracy_score, f1_score
    vec = CountVectorizer(ngram_range=(1, 3), min_df=2, max_df=0.9, binary=True)
    X_tr = vec.fit_transform(tr_x)
    X_te = vec.transform(te_x)
    model = NBLogReg(C).fit(X_tr, tr_y)
    proba = model.predict_proba(X_te)[:, 1]
    pred = (proba >= 0.5).astype(int)
    res = {"name": f"8. Gala: NB-LogReg, 1–3 grammas (C={C})", "acc": accuracy_score(te_y, pred),
           "f1": f1_score(te_y, pred), "features": X_tr.shape[1], "secs": 0,
           "note": "C izvēlēts uz validācijas daļas"}
    print(f"  {res['name']:42s} acc {res['acc']:.4f}  F1 {res['f1']:.4f}  pazīmes {res['features']:>7}")
    return vec, model, proba, pred, res


# ---------------------------------------------------------------- 4. kļūdu analīze
def word_contributions(text, vec, model):
    """Katra atsauksmes vārda/frāzes ieguldījums lēmumā."""
    X = vec.transform([text])
    coef = np.asarray(model.coef_).ravel()
    names = vec.get_feature_names_out()
    idx = X.nonzero()[1]
    return sorted(((names[i], coef[i]) for i in idx), key=lambda t: t[1])


def guess_reason(text, label, contribs):
    reasons = []
    if re.search(r"\b(not|never|no)\b", text):
        reasons.append("noliegums (not/never) maina vārdu nozīmi")
    if label == 1 and any(w in text for w in ("horror", "gore", "kill", "dead", "scary", "creepy")):
        reasons.append("šausmu filmas apraksts – vārdi izklausās negatīvi, bet tas ir sižets")
    if label == 0 and re.search(r"\b(great|best|brilliant|love)\b", text):
        reasons.append("iespējams sarkasms vai salīdzinājums ar citām (labām) filmām")
    if len(text.split()) > 400:
        reasons.append("gara atsauksme ar pozitīvām un negatīvām daļām")
    if not reasons:
        reasons.append("pārstāsta sižetu; vērtējums ir tikai dažos vārdos")
    top = contribs[-3:] if label == 0 else contribs[:3]
    words = ", ".join(f"'{w}'" for w, _ in top)
    reasons.append(f"modeli maldināja: {words}")
    return "; ".join(reasons)


def worst_errors(te_x_clean, te_y, proba, vec, model, n=3):
    conf = np.where(te_y == 1, 1 - proba, proba)       # pārliecība par nepareizo atbildi
    wrong = np.where((proba >= 0.5).astype(int) != te_y)[0]
    worst = wrong[np.argsort(-conf[wrong])][:n]
    out = []
    for i in worst:
        contribs = word_contributions(te_x_clean[i], vec, model)
        out.append({"i": int(i), "label": int(te_y[i]), "proba": float(proba[i]),
                    "text": te_x_clean[i], "reason": guess_reason(te_x_clean[i], int(te_y[i]), contribs)})
    return out


# ---------------------------------------------------------------- grafiki
def plots(results, vec, model, te_y, proba, pred, te_x_clean):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.metrics import (ConfusionMatrixDisplay, PrecisionRecallDisplay, RocCurveDisplay)
    os.makedirs(OUT, exist_ok=True)

    # A3. Eksperimentu salīdzinājums
    fig, ax = plt.subplots(figsize=(10, 5.5))
    names = [r["name"] for r in results]
    accs = [r["acc"] * 100 for r in results]
    colors = ["#9aa5b1"] * (len(results) - 1) + ["#2f9e44"]
    bars = ax.barh(names[::-1], accs[::-1], color=colors[::-1])
    for b, v in zip(bars, accs[::-1]):
        ax.text(v + 0.1, b.get_y() + b.get_height() / 2, f"{v:.2f}%", va="center", fontsize=9)
    ax.set_xlim(min(accs) - 3, 100)
    ax.set_xlabel("Accuracy uz testa kopas, %")
    ax.set_title("Eksperimenti: no bāzes modeļa līdz gala modelim")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "eksperimenti.png"), dpi=130)
    plt.close(fig)

    # A1. Svarīgākie vārdi
    coef = np.asarray(model.coef_).ravel()
    names = vec.get_feature_names_out()
    order = np.argsort(coef)
    neg, pos = order[:15], order[-15:]
    fig, ax = plt.subplots(figsize=(9, 8))
    idx = np.concatenate([neg, pos])
    ax.barh([names[i] for i in idx], coef[idx],
            color=["#e03131"] * 15 + ["#2f9e44"] * 15)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_title("15 negatīvākie (sarkani) un 15 pozitīvākie (zaļi) vārdi un frāzes")
    ax.set_xlabel("Svars modelī")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "svarigakie_vardi.png"), dpi=130)
    plt.close(fig)

    # A2. Kļūdu matrica
    fig, ax = plt.subplots(figsize=(5.5, 5))
    ConfusionMatrixDisplay.from_predictions(te_y, pred, display_labels=["Negatīva", "Pozitīva"],
                                            cmap="Blues", values_format="d", ax=ax, colorbar=False)
    ax.set_xlabel("Modeļa prognoze")
    ax.set_ylabel("Patiesība")
    ax.set_title("Kļūdu matrica (testa kopa)")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "kludu_matrica.png"), dpi=130)
    plt.close(fig)

    # B. Pārliecības histogramma
    correct = pred == te_y
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.hist(proba[correct], bins=40, alpha=0.7, color="#2f9e44", label="pareizas prognozes")
    ax.hist(proba[~correct], bins=40, alpha=0.8, color="#e03131", label="kļūdas")
    ax.set_xlabel("Prognozētā varbūtība, ka atsauksme ir pozitīva")
    ax.set_ylabel("Atsauksmju skaits")
    ax.set_yscale("log")
    ax.legend()
    ax.set_title("Kur modelis kļūdās: kļūdas sakoncentrējas ap 0,5")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "parliecibas_histogramma.png"), dpi=130)
    plt.close(fig)

    # B. ROC un Precision-Recall
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    RocCurveDisplay.from_predictions(te_y, proba, ax=axes[0], name="NB-LogReg")
    PrecisionRecallDisplay.from_predictions(te_y, proba, ax=axes[1], name="NB-LogReg")
    axes[0].set_title("ROC līkne")
    axes[1].set_title("Precision-Recall līkne")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "roc_pr.png"), dpi=130)
    plt.close(fig)

    # B. Garuma ietekme
    lengths = np.array([len(t.split()) for t in te_x_clean])
    edges = [0, 100, 150, 200, 300, 500, 10_000]
    labels, accs, pos_share = [], [], []
    for lo, hi in zip(edges, edges[1:]):
        m = (lengths >= lo) & (lengths < hi)
        if m.sum() == 0:
            continue
        labels.append(f"{lo}–{hi}" if hi < 10_000 else f"{lo}+")
        accs.append(correct[m].mean() * 100)
        pos_share.append(te_y[m].mean() * 100)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = np.arange(len(labels))
    ax.bar(x - 0.2, accs, 0.4, label="modeļa accuracy, %", color="#1971c2")
    ax.bar(x + 0.2, pos_share, 0.4, label="pozitīvo atsauksmju daļa, %", color="#fab005")
    ax.set_xticks(x, labels)
    ax.set_xlabel("Atsauksmes garums (vārdi)")
    ax.set_ylim(0, 100)
    ax.legend()
    ax.set_title("Vai garums ietekmē sentimentu un precizitāti?")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "garums.png"), dpi=130)
    plt.close(fig)


def xray_html(examples, vec, model):
    """Atsauksmes, kur katrs vārds iekrāsots pēc tā svara modelī."""
    coef = dict(zip(vec.get_feature_names_out(), np.asarray(model.coef_).ravel()))
    scale = max(abs(v) for v in coef.values()) / 2.5
    parts = ["<!DOCTYPE html><html lang='lv'><meta charset='utf-8'><title>Teksta rentgens</title>",
             "<body style='font-family:sans-serif;max-width:900px;margin:30px auto;line-height:1.8'>",
             "<h1>Teksta rentgens</h1><p>Zaļš – vārds velk uz pozitīvu, sarkans – uz negatīvu. "
             "Jo spilgtāka krāsa, jo lielāks svars.</p>"]
    for title, text, proba in examples:
        words = []
        for w in text.split()[:250]:
            v = coef.get(w, 0.0)
            a = min(1.0, abs(v) / scale)
            color = f"rgba(47,158,68,{a:.2f})" if v > 0 else f"rgba(224,49,49,{a:.2f})"
            words.append(f"<span style='background:{color};padding:1px 2px;border-radius:3px'>"
                         f"{html.escape(w)}</span>")
        parts.append(f"<h3>{html.escape(title)} – pozitīva ar {proba * 100:.0f}% varbūtību</h3>"
                     f"<p>{' '.join(words)}</p><hr>")
    parts.append("</body></html>")
    with open(os.path.join(OUT, "rentgens.html"), "w", encoding="utf-8") as f:
        f.write("\n".join(parts))


def write_report(results, errors, C):
    lines = ["# Rezultāti", "", "| Versija | Accuracy | F1 | Pazīmes | Piezīme |", "|---|---:|---:|---:|---|"]
    for r in results:
        lines.append(f"| {r['name']} | {r['acc'] * 100:.2f}% | {r['f1'] * 100:.2f}% | "
                     f"{r['features']} | {r['note']} |")
    lines += ["", f"Gala modelim C = {C} (izvēlēts uz validācijas daļas).", "",
              "## 3 pārliecinātākās kļūdas", ""]
    for k, e in enumerate(errors, 1):
        truth = "pozitīva" if e["label"] else "negatīva"
        lines += [f"### {k}. Patiesībā {truth}, modelis: pozitīva ar {e['proba'] * 100:.1f}%", "",
                  f"> {e['text'][:700]}{'...' if len(e['text']) > 700 else ''}", "",
                  f"**Iemesls:** {e['reason']}", ""]
    with open(os.path.join(OUT, "rezultati.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


# ---------------------------------------------------------------- 4. dialogs
def dialog(vec, model):
    print("\nRaksti savu atsauksmi angļu valodā (tukša rinda – beigt).")
    while True:
        try:
            text = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text:
            break
        c = clean(text)
        p = model.predict_proba(vec.transform([c]))[0, 1]
        verdict = "POZITĪVA" if p >= 0.5 else "NEGATĪVA"
        contribs = word_contributions(c, vec, model)
        print(f"  {verdict} (pozitīva ar {p * 100:.1f}% varbūtību)")
        if contribs:
            print("  stiprākie vārdi:", ", ".join(f"{w} ({v:+.2f})" for w, v in
                                                  sorted(contribs, key=lambda t: -abs(t[1]))[:5]))


# ---------------------------------------------------------------- galvenais
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bez-dialoga", action="store_true", help="neprasīt savas atsauksmes")
    args = parser.parse_args()

    tr_x, tr_y, te_x, te_y = load()
    print(f"Treniņam {len(tr_x)}, testam {len(te_x)} atsauksmes.")
    show_examples(tr_x, tr_y)

    t = time.perf_counter()
    tr_c = [clean(x) for x in tr_x]
    te_c = [clean(x) for x in te_x]
    print(f"\nTeksts attīrīts ({time.perf_counter() - t:.0f}s).")

    results = run_experiments(tr_c, tr_y, te_c, te_y)
    C = tune_final(tr_c, tr_y)
    vec, model, proba, pred, res = final_model(tr_c, tr_y, te_c, te_y, C)
    results.append(res)

    errors = worst_errors(te_c, te_y, proba, vec, model)
    print("\n3 pārliecinātākās kļūdas:")
    for e in errors:
        print(f"  [{'POZ' if e['label'] else 'NEG'} → modelis {e['proba'] * 100:.0f}% POZ] "
              f"{e['text'][:120]}...\n     {e['reason']}")

    plots(results, vec, model, te_y, proba, pred, te_c)
    examples = []
    for i in np.argsort(proba)[[0, len(proba) // 2, -1]]:
        examples.append((f"Testa atsauksme #{i}", te_c[i], proba[i]))
    for e in errors[:2]:
        examples.append((f"Kļūda: #{e['i']}", e["text"], e["proba"]))
    xray_html(examples, vec, model)
    write_report(results, errors, C)
    print(f"\nAtskaite saglabāta mapē: {OUT}")

    if not args.bez_dialoga:
        dialog(vec, model)


if __name__ == "__main__":
    main()
