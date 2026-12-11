"""Grafiskā atskaite + 4. solis (interaktīvā pārbaude, kļūdu analīze).

Palaišana:  python report.py              -> grafiki, kļūdu analīze
            python report.py --interactive -> pēc tam var ievadīt savas atsauksmes
"""
import json
import os
import re
import sys
import base64

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import ConfusionMatrixDisplay, accuracy_score, f1_score

# load_data.py atrodas mapē imdb/ (viena līmeņa augstāk)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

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

# ---------- Vienotais HTML pārskats ----------
def image_data_uri(filename):
    with open(os.path.join(OUT_DIR, filename), "rb") as f:
        encoded = base64.b64encode(f.read()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def contribution_terms(review_index, direction, limit=5):
    row = X_test.getrow(review_index)
    contributions = row.data * coef[row.indices]
    selected = np.flatnonzero(contributions > 0) if direction == "positive" else np.flatnonzero(contributions < 0)
    selected = sorted(selected, key=lambda j: abs(contributions[j]), reverse=True)[:limit]
    return [
        f"{names[row.indices[j]]} ({contributions[j]:+.3f})"
        for j in selected
    ]


with open(os.path.join(HERE, "results.json"), encoding="utf-8") as f:
    experiment_results = json.load(f)
baseline_result = next(r for r in experiment_results if r["name"] == "Baseline (1-gram, LogReg)")
best_result = max(experiment_results, key=lambda r: r["accuracy"])
wrong_cards = []
for rank, i in enumerate(top, 1):
    actual = "pozitīva" if y_test[i] == 1 else "negatīva"
    predicted = "pozitīva" if pred[i] == 1 else "negatīva"
    confidence = proba[i] if pred[i] == 1 else 1 - proba[i]
    drivers = contribution_terms(i, "positive" if pred[i] == 1 else "negative")
    driver_text = ", ".join(html_lib.escape(term) for term in drivers) or "nav izteiktu vārdu pazīmju"
    review = html_lib.escape(preprocess(test_texts[i]))
    wrong_cards.append(
        f'<article class="error"><h3>Kļūda {rank}: modelis paredzēja {predicted} '
        f'({confidence:.1%} pārliecība), īstā klase ir {actual}</h3>'
        f'<p><b>Pazīmes, kas visvairāk virzīja prognozi:</b> {driver_text}.</p>'
        f'<p><b>Skaidrojums:</b> TF-IDF modelis saskaita tekstā atrasto vārdu un frāžu '
        f'svarus. Šīs pazīmes virzīja prognozi uz nepareizo klasi. Modelis var nepamanīt '
        f'noliegumu, sarkasmu vai teikuma kontekstu; iespējama arī datu etiķetes kļūda. '
        f'Tās ir ticamas iespējas, nevis pierādīts kļūdas cēlonis.</p>'
        f'<details><summary>Parādīt atsauksmi</summary><p class="review">{review}</p></details></article>'
    )

experiment_rows = "".join(
    f"<tr><td>{html_lib.escape(item['name'])}</td>"
    f"<td>{item['accuracy']:.2%}</td><td>{item['f1']:.2%}</td>"
    f"<td>{item['vocab']:,}</td></tr>"
    for item in sorted(experiment_results, key=lambda item: item["accuracy"], reverse=True)
)
figure_details = [
    ("1_top_words.png", "Svarīgāko pazīmju svari",
     "Zaļās pazīmes palielina pozitīvas prognozes svaru, sarkanās — negatīvas. Svars rāda modeļa apgūto saistību, nevis cēloņsakarību."),
    ("2_confusion_matrix.png", "Kļūdu matrica",
     "Rindas ir īstās klases, kolonnas — modeļa prognozes. Diagonālē ir pareizās prognozes, ārpus tās — sajauktās klases."),
    ("3_experiments.png", "Eksperimentu salīdzinājums",
     "Salīdzini Accuracy un F1. Šajā testa kopā labākais eksperimenta Accuracy ir "
     f"{best_result['accuracy']:.2%} ({html_lib.escape(best_result['name'])})."),
    ("4_roc_pr.png", "ROC un Precision–Recall līknes",
     "Līknes parāda modeļa spēju atšķirt klases pie dažādiem lēmuma sliekšņiem."),
    ("5_confidence_hist.png", "Prognožu pārliecība",
     "Salīdzina pareizo un kļūdaino prognožu varbūtības. Kļūdainas prognozes ar augstu pārliecību ir īpaši vērts izpētīt."),
    ("6_wordclouds.png", "Raksturīgie vārdi",
     "Vārdu mākoņi rāda biežus, klasei raksturīgus vārdus; tie nav tieši tas pats, kas modeļa koeficientu rangs."),
]
figure_sections = "".join(
    f'<figure><img src="{image_data_uri(filename)}" alt="{html_lib.escape(title)}">'
    f"<figcaption><b>{html_lib.escape(title)}.</b> {description}</figcaption></figure>"
    for filename, title, description in figure_details
)
with open(os.path.join(OUT_DIR, "xray.html"), "rb") as f:
    xray_data = base64.b64encode(f.read()).decode("ascii")

full_report = f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>IMDB sentimenta klasifikatora atskaite</title>
<style>
body{{font:16px/1.6 Arial,sans-serif;max-width:1100px;margin:2em auto;padding:0 1.2em;color:#20242a}}
h1,h2{{color:#17324d}} .summary,.note,.error{{padding:1em;border-radius:8px;margin:1em 0}}
.summary{{background:#eef6ff}} .note{{background:#fff8df}} .error{{border:1px solid #ddd}}
.metrics{{display:flex;gap:1em;flex-wrap:wrap}} .metric{{background:#f2f4f7;padding:.8em 1em;border-radius:8px}}
figure{{margin:2em 0;padding:1em;border:1px solid #ddd;border-radius:8px}}
figure img{{display:block;max-width:100%;height:auto;margin:auto}} figcaption{{margin-top:.8em;color:#444}}
table{{border-collapse:collapse;width:100%;font-size:.92em}} th,td{{border:1px solid #ccc;padding:.5em;text-align:left}}
th{{background:#eef2f6}} .review{{white-space:pre-wrap}} iframe{{width:100%;height:900px;border:1px solid #ccc}}
@media print{{body{{max-width:none}} figure,.error{{break-inside:avoid}}}}
</style></head><body>
<h1>IMDB filmu atsauksmju sentimenta klasifikators</h1>
<p>Projekts klasificē angļu valodas filmu atsauksmes: <b>0</b> — negatīva, <b>1</b> — pozitīva.</p>

<h2>Rezultātu kopsavilkums</h2>
<div class="summary"><div class="metrics">
<div class="metric"><b>Bāzes Accuracy</b><br>{baseline_result['accuracy']:.2%}</div>
<div class="metric"><b>Bāzes F1</b><br>{baseline_result['f1']:.2%}</div>
<div class="metric"><b>Labākā eksperimenta Accuracy</b><br>{best_result['accuracy']:.2%}</div>
<div class="metric"><b>Labākā eksperimenta F1</b><br>{best_result['f1']:.2%}</div>
<div class="metric"><b>Gala modeļa Accuracy</b><br>{accuracy_score(y_test, pred):.2%}</div>
<div class="metric"><b>Gala modeļa F1</b><br>{f1_score(y_test, pred):.2%}</div>
</div></div>
<p><b>Ko tas nozīmē?</b> Accuracy ir pareizo atbilžu daļa. F1 apvieno precizitāti un pilnīgumu vienā rādītājā.
Bāzes modelis izmanto vienvārdus. Eksperimentos tika salīdzināti n-grami, vārdnīcas izmēri,
stop-vārdi un klasifikatori.</p>
<div class="note"><b>Modeļu atšķirība:</b> labākais eksperimentā ir
{html_lib.escape(best_result['name'])} ar {best_result['accuracy']:.2%} Accuracy.
Grafiku un varbūtību piemēru gala modelis ir LogisticRegression C=10
({accuracy_score(y_test, pred):.2%} Accuracy), jo tas nodrošina <code>predict_proba</code>.
Rezultāti ir tuvi, bet tie nav viens un tas pats modelis.</div>

<h2>Eksperimentu rezultāti</h2>
<p>Vārdnīca ir pazīmju skaits, ko TF-IDF izmantoja no teksta.</p>
<table><thead><tr><th>Eksperiments</th><th>Accuracy</th><th>F1</th><th>Vārdnīca</th></tr></thead>
<tbody>{experiment_rows}</tbody></table>

<h2>Grafiki un to skaidrojums</h2>
{figure_sections}

<h2>Trīs pārliecinošākās kļūdainās prognozes</h2>
<p>Modeļa pārliecība ir prognozētās klases varbūtība. Zemāk minētās pazīmes ir vārdi/frāzes,
kuru TF-IDF vērtības un modeļa koeficienti visvairāk virzīja prognozi. Tās palīdz saprast lēmumu,
bet pašas par sevi nepierāda, kāpēc modelis kļūdījās.</p>
{"".join(wrong_cards)}

<h2>Teksta rentgens</h2>
<p>Krāsas parāda atsevišķu vārdu saistību ar modeļa klasēm. Bigrammu ietekme šajā attēlojumā nav iekrāsota.</p>
<iframe title="Teksta rentgens" src="data:text/html;base64,{xray_data}"></iframe>

<h2>Secinājums</h2>
<p>TF-IDF pārvērš vārdus un frāzes skaitliskās pazīmēs. LogisticRegression iemācās katrai pazīmei svaru
un no svaru kopējās summas prognozē sentimentu. Bigrammas ļauj uztvert īsas frāzes, piemēram,
“not good”, bet modelim joprojām var būt grūti saprast sarkasmu, nolieguma tvērumu un plašāku kontekstu.</p>
</body></html>"""
report_path = os.path.join(OUT_DIR, "report.html")
with open(report_path, "w", encoding="utf-8") as f:
    f.write(full_report)
print(f"Pilnā HTML atskaite: {report_path}")

if "--interactive" in sys.argv:
    print("Ievadi atsauksmi angļu valodā (tukša rinda = beigas):")
    while True:
        s = input("> ").strip()
        if not s:
            break
        lab, conf = predict_review(s)
        print(f"  {lab}, pārliecība {conf:.1%}")
