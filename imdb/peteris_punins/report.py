"""Grafiskā atskaite + 4. solis (interaktīvā pārbaude, kļūdu analīze).

Palaišana:  python report.py              -> grafiki, kļūdu analīze
            python report.py --interactive -> pēc tam var ievadīt savas atsauksmes
"""
import os
import sys

# load_data.py atrodas mapē imdb/ (viena līmeņa augstāk)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import json
import os
import re
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import ConfusionMatrixDisplay, accuracy_score, f1_score

from baseline import preprocess
from load_data import get_imdb_data

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "report")
os.makedirs(OUT_DIR, exist_ok=True)

# ---------- Galīgais modelis (labākā konfigurācija no experiments.py) ----------
train_texts, y_train, test_texts, y_test = get_imdb_data()
train = [preprocess(t) for t in train_texts]
test = [preprocess(t) for t in test_texts]

vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
X_train = vec.fit_transform(train)
X_test = vec.transform(test)
model = LogisticRegression(C=10, max_iter=2000).fit(X_train, y_train)  # ir predict_proba
proba = model.predict_proba(X_test)[:, 1]
pred = (proba >= 0.5).astype(int)
y_test = np.array(y_test)
print(f"Galīgais modelis: acc={accuracy_score(y_test, pred):.4f}  f1={f1_score(y_test, pred):.4f}")

# ---------- 1. Top vārdu svari ----------
names = np.array(vec.get_feature_names_out())
coef = model.coef_[0]
order = np.argsort(coef)
neg_idx, pos_idx = order[:15], order[::-1][:15]
fig, ax = plt.subplots(figsize=(9, 8))
idx = list(neg_idx[::-1]) + list(pos_idx[::-1])
ax.barh(range(30), coef[idx], color=["#c0392b"] * 15 + ["#27ae60"] * 15)
ax.set_yticks(range(30))
ax.set_yticklabels(names[idx])
ax.axvline(0, color="black", lw=0.8)
ax.set_title("15 spēcīgākie pozitīvie (zaļi) un negatīvie (sarkani) vārdi/frāzes")
ax.set_xlabel("LogisticRegression koeficients")
fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "1_top_words.png"), dpi=130)
plt.close(fig)

# ---------- 2. Kļūdu matrica ----------
fig, ax = plt.subplots(figsize=(5, 4.5))
ConfusionMatrixDisplay.from_predictions(
    y_test, pred, display_labels=["Negatīva", "Pozitīva"], cmap="Blues", ax=ax
)
ax.set_title("Kļūdu matrica (testa kopa)")
fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "2_confusion_matrix.png"), dpi=130)
plt.close(fig)

# ---------- 3. Eksperimentu salīdzinājums ----------
with open(os.path.join(HERE, "results.json"), encoding="utf-8") as f:
    res = {r["name"]: r for r in json.load(f)}
steps = [
    ("Baseline", "Baseline (1-gram, LogReg)"),
    ("+Bigrams", "Bigrams (1,2)"),
    ("+max_features\n20000", "(1,2) max_features=20000"),
    ("+min_df=2,\nsublinear", "LogisticRegression C=1"),
    ("Tuned\nLogReg C=10", "LogisticRegression C=10"),
    ("Tuned\nLinearSVC", "LinearSVC C=0.5"),
    ("Stop-vārdi\n(sliktāk)", "(1,2) stop_words='english'"),
    ("Naive Bayes\n(sliktāk)", "MultinomialNB"),
]
x = np.arange(len(steps))
acc = [res[k]["accuracy"] for _, k in steps]
f1 = [res[k]["f1"] for _, k in steps]
fig, ax = plt.subplots(figsize=(11, 5))
ax.bar(x - 0.2, acc, 0.4, label="Accuracy", color="#2980b9")
ax.bar(x + 0.2, f1, 0.4, label="F1", color="#8e44ad")
for i, v in enumerate(acc):
    ax.text(i - 0.2, v + 0.001, f"{v:.3f}", ha="center", fontsize=8)
ax.set_xticks(x)
ax.set_xticklabels([s for s, _ in steps], fontsize=8)
ax.set_ylim(0.85, 0.92)
ax.set_title("Eksperimentu salīdzinājums (testa kopa)")
ax.legend()
fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "3_experiments.png"), dpi=130)
plt.close(fig)
# ---------- Papildu: ROC un Precision-Recall līknes ----------
from sklearn.metrics import (PrecisionRecallDisplay, RocCurveDisplay,
                             average_precision_score, roc_auc_score)

auc = roc_auc_score(y_test, proba)
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.8))
RocCurveDisplay.from_predictions(y_test, proba, ax=ax1,
                                 name="LogReg")
ax1.plot([0, 1], [0, 1], "k--", lw=0.8, label="Nejauša minēšana")
ax1.legend(loc="lower right")
ax1.set_title("ROC līkne")
PrecisionRecallDisplay.from_predictions(y_test, proba, ax=ax2,
                                        name="LogReg")
ax2.set_title("Precision-Recall līkne")
fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "4_roc_pr.png"), dpi=130)
plt.close(fig)
print(f"ROC AUC = {auc:.4f}")

# ---------- Papildu: pārliecības histogramma ----------
correct = pred == y_test
bins = np.linspace(0, 1, 26)
fig, ax = plt.subplots(figsize=(9, 4.8))
ax.hist(proba[correct], bins=bins, alpha=0.75, color="#27ae60", label=f"Pareizas ({correct.sum()})")
ax.hist(proba[~correct], bins=bins, alpha=0.85, color="#c0392b", label=f"Kļūdainas ({(~correct).sum()})")
ax.axvspan(0.45, 0.55, color="gray", alpha=0.15, label="Šaubīgā zona 45–55%")
ax.set_yscale("log")
ax.set_xlabel("Prognozētā varbūtība, ka atsauksme ir pozitīva")
ax.set_ylabel("Atsauksmju skaits (log skala)")
ax.set_title("Modeļa pārliecības sadalījums")
ax.legend()
fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "5_confidence_hist.png"), dpi=130)
plt.close(fig)
# ---------- Papildu: vārdu mākoņi (pēc stop-vārdu attīrīšanas) ----------
from wordcloud import STOPWORDS, WordCloud

from collections import Counter

cloud_stop = set(STOPWORDS) | {"movie", "film", "films", "movies", "one", "even", "s", "t", "br"}
tok = re.compile(r"[a-z][a-z']+")
counts = {lab: Counter(w for t, y in zip(train, y_train) if y == lab
                       for w in tok.findall(t) if w not in cloud_stop) for lab in (0, 1)}
tot = {lab: sum(c.values()) for lab, c in counts.items()}


def class_freqs(lab):
    """Vārda biežums klasē, ja tas ir vismaz 1.5x raksturīgāks šai klasei nekā otrai
    (citādi neitrāli vārdi - 'time', 'see', 'character' - dominē abos mākoņos)."""
    other = 1 - lab
    out = {}
    for w, c in counts[lab].items():
        if c < 150:  # izfiltrē retus īpašvārdus (aktieru vārdus u.c.)
            continue
        ratio = (c / tot[lab]) / ((counts[other][w] + 1) / tot[other])
        if ratio >= 1.5:
            out[w] = c * ratio
    return out


fig, axes = plt.subplots(1, 2, figsize=(14, 6))
for ax, lab, title, cmap in [(axes[0], 1, "Pozitīvās atsauksmes", "Greens"),
                             (axes[1], 0, "Negatīvās atsauksmes", "Reds")]:
    wc = WordCloud(width=800, height=600, background_color="white", colormap=cmap,
                   max_words=100, random_state=0).generate_from_frequencies(class_freqs(lab))
    ax.imshow(wc, interpolation="bilinear")
    ax.set_title(title)
    ax.axis("off")
fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "6_wordclouds.png"), dpi=130)
plt.close(fig)

# ---------- Papildu: atsauksmes garuma ietekme ----------
lengths = np.array([len(t.split()) for t in test])
edges = [0, 50, 100, 150, 200, 300, 500, 10**6]
labels_len = ["<50", "50–100", "100–150", "150–200", "200–300", "300–500", "500+"]
bin_id = np.digitize(lengths, edges[1:-1])
n_bin = np.array([(bin_id == b).sum() for b in range(len(labels_len))])
neg_share = np.array([(y_test[bin_id == b] == 0).mean() for b in range(len(labels_len))])
acc_bin = np.array([(pred[bin_id == b] == y_test[bin_id == b]).mean() for b in range(len(labels_len))])

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))
xs = np.arange(len(labels_len))
ax1.bar(xs, neg_share * 100, color="#c0392b")
ax1.axhline(50, color="black", ls="--", lw=0.8)
ax1.set_ylabel("Negatīvo atsauksmju īpatsvars (%)")
ax1.set_title("Vai garākas atsauksmes ir biežāk negatīvas?")
ax2.bar(xs, acc_bin * 100, color="#2980b9")
ax2.axhline(accuracy_score(y_test, pred) * 100, color="black", ls="--", lw=0.8, label="Kopējā precizitāte")
ax2.set_ylim(80, 100)
ax2.set_ylabel("Modeļa precizitāte (%)")
ax2.set_title("Modeļa precizitāte pēc garuma")
ax2.legend(loc="lower right")
for ax, vals in ((ax1, neg_share * 100), (ax2, acc_bin * 100)):
    ax.set_xticks(xs)
    ax.set_xticklabels([f"{l}\n(n={n})" for l, n in zip(labels_len, n_bin)], fontsize=8)
    ax.set_xlabel("Atsauksmes garums (vārdi)")
    for x_, v in zip(xs, vals):
        ax.text(x_, v + 0.4, f"{v:.1f}", ha="center", fontsize=8)
fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "7_length.png"), dpi=130)
plt.close(fig)
print("Garuma analīze (vārdi): " + ", ".join(f"{l}: neg {n:.0%}, acc {a:.1%}" for l, n, a in zip(labels_len, neg_share, acc_bin)))

doubt = (proba >= 0.45) & (proba <= 0.55)
sure_wrong = (~correct) & ((proba < 0.1) | (proba > 0.9))
print(f"Kļūdas šaubīgajā zonā 45-55%: {(~correct & doubt).sum()} no {(~correct).sum()}; "
      f"kļūdas ar >90% pārliecību: {sure_wrong.sum()}")
print(f"Grafiki saglabāti: {OUT_DIR}")


# ---------- 4. solis: interaktīvā pārbaude ----------
def predict_review(text):
    p = model.predict_proba(vec.transform([preprocess(text)]))[0, 1]
    label = "POZITĪVA" if p >= 0.5 else "NEGATĪVA"
    conf = p if p >= 0.5 else 1 - p
    return label, conf


for demo in ["This movie was absolutely wonderful, I loved every minute.",
             "Boring, predictable and a complete waste of time.",
             "Oh great, another two hours of my life I will never get back."]:
    lab, conf = predict_review(demo)
    print(f"{lab} ({conf:.1%}): {demo}")

# ---------- 4. solis: 3 pārliecinošākās kļūdas ----------
wrong = np.where(pred != y_test)[0]
conf_wrong = np.where(pred[wrong] == 1, proba[wrong], 1 - proba[wrong])
top = wrong[np.argsort(-conf_wrong)[:3]]
lines = []
for rank, i in enumerate(top, 1):
    true = "pozitīva" if y_test[i] == 1 else "negatīva"
    c = proba[i] if pred[i] == 1 else 1 - proba[i]
    lines.append(f"=== Kļūda {rank}: īstā klase {true}, modelis {c:.1%} pārliecināts par pretējo (testa indekss {i}) ===")
    lines.append(preprocess(test_texts[i])[:1500])
    lines.append("")
with open(os.path.join(OUT_DIR, "errors.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("\n".join(lines))

# ---------- Papildu: HTML teksta "rentgens" ----------
import html as html_lib
import re

vocab = vec.vocabulary_
max_w = 6.0  # fiksēta krāsu skala: |svars| >= 6 = pilna krāsa (top vārdu koeficienti ir ~6-15)


def xray_html(text):
    """Katrs vārds tiek iekrāsots pēc sava (unigrammas) koeficienta: zaļš = pozitīvs, sarkans = negatīvs."""
    out, last = [], 0
    for m in re.finditer(r"\b\w\w+\b", text):  # tas pats tokenizētājs, ko TfidfVectorizer
        out.append(html_lib.escape(text[last:m.start()]))
        w = coef[vocab[m.group()]] if m.group() in vocab else 0.0
        a = min(abs(w) / max_w, 1.0) * 0.85
        rgb = "39,174,96" if w > 0 else "192,57,43"
        style = f' style="background:rgba({rgb},{a:.2f})"' if a > 0.03 else ""
        out.append(f'<span{style} title="{w:+.2f}">{html_lib.escape(m.group())}</span>')
        last = m.end()
    out.append(html_lib.escape(text[last:]))
    return "".join(out)


rng = np.random.RandomState(0)
correct_pos = rng.choice(np.where((pred == 1) & (y_test == 1))[0], 2, replace=False)
correct_neg = rng.choice(np.where((pred == 0) & (y_test == 0))[0], 2, replace=False)
picks = [*correct_pos, *correct_neg, top[0]]
cards = []
for i in picks:
    txt = preprocess(test_texts[i])
    short = txt[:1200] + ("…" if len(txt) > 1200 else "")
    c = proba[i] if pred[i] == 1 else 1 - proba[i]
    ok = pred[i] == y_test[i]
    cards.append(
        f'<div class="card"><div class="meta">Īstā klase: <b>{"pozitīva" if y_test[i] else "negatīva"}</b> · '
        f'prognoze: <b>{"pozitīva" if pred[i] else "negatīva"}</b> ({c:.1%}) · '
        f'<span class="{"ok" if ok else "bad"}">{"pareizi" if ok else "KĻŪDA"}</span></div>'
        f"<p>{xray_html(short)}</p></div>"
    )
page = f"""<!DOCTYPE html><html lang="lv"><head><meta charset="utf-8"><title>Teksta rentgens</title>
<style>body{{font:15px/1.7 Georgia,serif;max-width:820px;margin:2em auto;padding:0 1em}}
.card{{border:1px solid #ccc;border-radius:8px;padding:1em;margin:1em 0}}
.meta{{font:13px sans-serif;color:#555}} .ok{{color:#27ae60}} .bad{{color:#c0392b}}
span[title]{{border-radius:3px;padding:0 1px}}</style></head><body>
<h1>Teksta rentgens</h1>
<p>Zaļš = vārds virza uz pozitīvu, sarkans = uz negatīvu; jo spilgtāks, jo lielāks svars
(uzvedinot peli, redzams koeficients). Ņemti vērā tikai atsevišķu vārdu svari; bigrammas
(piem., „not good") krāsojumā nav redzamas, lai gan modelis tās izmanto.</p>
{"".join(cards)}</body></html>"""
with open(os.path.join(OUT_DIR, "xray.html"), "w", encoding="utf-8") as f:
    f.write(page)
print("HTML rentgens: report/xray.html")

# ---------- Viena HTML lapa ar visiem grafikiem ----------
import base64

SECTIONS = [
    ("1_top_words.png", "1. Spēcīgākie vārdi un frāzes",
     "15 vārdi/frāzes, kas visspēcīgāk norāda uz pozitīvu (zaļi) un negatīvu (sarkani) atsauksmi."),
    ("2_confusion_matrix.png", "2. Kļūdu matrica", "Cik atsauksmju atpazītas pareizi un cik sajauktas."),
    ("3_experiments.png", "3. Eksperimentu salīdzinājums",
     "Precizitātes izmaiņas starp versijām: baseline → bigrammas → vārdnīca → algoritms."),
    ("4_roc_pr.png", "4. ROC un Precision-Recall līknes", "Modeļa kvalitāte pie dažādiem klasifikācijas sliekšņiem."),
    ("5_confidence_hist.png", "5. Pārliecības sadalījums",
     "Vai modelis kļūdās tikai šaubīgajos 45–55% gadījumos, vai arī ir pārliecināts par kļūdām."),
    ("6_wordclouds.png", "6. Vārdu mākoņi", "Katrai klasei raksturīgākie vārdi (neitrālie vārdi izfiltrēti)."),
    ("7_length.png", "7. Atsauksmes garuma ietekme",
     "Vai garākas atsauksmes ir biežāk negatīvas un vai modelis vienādi labi strādā ar īsām un garām."),
]


def img_tag(name):
    with open(os.path.join(OUT_DIR, name), "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    return f'<img src="data:image/png;base64,{b64}" alt="{name}">'


sections_html = "".join(
    f"<section><h2>{t}</h2><p class='d'>{d}</p>{img_tag(n)}</section>" for n, t, d in SECTIONS
)
err_txt = html_lib.escape(open(os.path.join(OUT_DIR, "errors.txt"), encoding="utf-8").read())
index = f"""<!DOCTYPE html><html lang="lv"><head><meta charset="utf-8">
<title>IMDB sentimenta klasifikators — atskaite</title>
<style>
body{{font:16px/1.6 system-ui,sans-serif;max-width:1000px;margin:2em auto;padding:0 1em;color:#222}}
h1{{margin-bottom:.2em}} section{{margin:2.5em 0}} h2{{border-bottom:2px solid #eee;padding-bottom:.2em}}
img{{max-width:100%;height:auto;border:1px solid #ddd;border-radius:6px}} .d{{color:#555;margin:.3em 0 .8em}}
.kpi{{display:flex;gap:1em;flex-wrap:wrap;margin:1em 0}} .kpi div{{background:#f4f6f8;border-radius:8px;padding:.7em 1.2em}}
.kpi b{{display:block;font-size:1.6em}}
.card{{border:1px solid #ccc;border-radius:8px;padding:1em;margin:1em 0;font:15px/1.7 Georgia,serif}}
.meta{{font:13px sans-serif;color:#555}} .ok{{color:#27ae60}} .bad{{color:#c0392b}}
span[title]{{border-radius:3px;padding:0 1px}}
pre{{white-space:pre-wrap;background:#f8f8f8;padding:1em;border-radius:6px;font-size:13px}}
</style></head><body>
<h1>IMDB sentimenta klasifikators</h1>
<p>TF-IDF (1–2 grammas, min_df=2, sublinear_tf) + LogisticRegression (C=10). Testa kopa: 25 000 atsauksmju.</p>
<div class="kpi"><div><b>{accuracy_score(y_test, pred):.4f}</b>Accuracy</div>
<div><b>{f1_score(y_test, pred):.4f}</b>F1</div><div><b>{auc:.3f}</b>ROC AUC</div></div>
{sections_html}
<section><h2>8. Teksta rentgens</h2>
<p class="d">Zaļš = vārds virza uz pozitīvu, sarkans = uz negatīvu; uzvedinot peli redzams svars.
Rādīti tikai atsevišķu vārdu svari (bigrammas nav redzamas). Pēdējā kartīte ir modeļa kļūda.</p>
{"".join(cards)}</section>
<section><h2>9. Trīs pārliecinošākās kļūdas</h2><pre>{err_txt}</pre></section>
</body></html>"""
with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as f:
    f.write(index)
print("Kopējā atskaite: report/index.html")

if "--interactive" in sys.argv:
    print("Ievadi atsauksmi angļu valodā (tukša rinda = beigas):")
    while True:
        s = input("> ").strip()
        if not s:
            break
        lab, conf = predict_review(s)
        print(f"  {lab}, pārliecība {conf:.1%}")
