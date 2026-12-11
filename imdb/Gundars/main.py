"""IMDB sentimenta klasifikators Gundars iesniegumam."""

import html
import json
import os
import random
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    PrecisionRecallDisplay,
    RocCurveDisplay,
    accuracy_score,
    f1_score,
    roc_auc_score,
)
from sklearn.naive_bayes import MultinomialNB

HERE = os.path.dirname(os.path.abspath(__file__))
IMDB_DIR = os.path.dirname(HERE)
OUT_DIR = os.path.join(HERE, "report")
os.makedirs(OUT_DIR, exist_ok=True)
sys.path.insert(0, IMDB_DIR)

from load_data import get_imdb_data


def preprocess(text):
    text = html.unescape(str(text))
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip().lower()


train_texts, y_train, test_texts, y_test = get_imdb_data()
train = [preprocess(text) for text in train_texts]
test = [preprocess(text) for text in test_texts]


def run_experiment(name, classifier, vectorizer):
    x_train = vectorizer.fit_transform(train)
    x_test = vectorizer.transform(test)
    classifier.fit(x_train, y_train)
    prediction = classifier.predict(x_test)
    result = {
        "name": name,
        "accuracy": float(accuracy_score(y_test, prediction)),
        "f1": float(f1_score(y_test, prediction)),
        "vocabulary_size": int(x_train.shape[1]),
    }
    print(
        f"{name}: Accuracy={result['accuracy']:.4f}, "
        f"F1={result['f1']:.4f}, vārdu krājums={result['vocabulary_size']}"
    )
    return result


negations = {"not", "no", "nor", "never", "none", "nothing", "neither", "cannot"}
stopwords_keep_negations = sorted(ENGLISH_STOP_WORDS - negations)

experiments = [
    (
        "Baseline",
        LogisticRegression(max_iter=1000),
        TfidfVectorizer(),
    ),
    (
        "Bigrams",
        LogisticRegression(max_iter=1000),
        TfidfVectorizer(ngram_range=(1, 2)),
    ),
    (
        "max_features=20000",
        LogisticRegression(max_iter=1000),
        TfidfVectorizer(ngram_range=(1, 2), max_features=20000),
    ),
    (
        "Stop-vārdi ar noliegumiem",
        LogisticRegression(max_iter=1000),
        TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=2,
            sublinear_tf=True,
            stop_words=stopwords_keep_negations,
        ),
    ),
    (
        "Naive Bayes",
        MultinomialNB(),
        TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True),
    ),
]


random_indexes = random.Random(0).sample(range(len(train)), 3)
random_records = []
print("Nejauši treniņa ieraksti:")
for index in random_indexes:
    record = {
        "label": "POZITĪVA" if y_train[index] else "NEGATĪVA",
        "text": train_texts[index][:300].replace("\n", " ").replace("\r", " "),
    }
    random_records.append(record)
    print(f"[{record['label']}] {record['text']}")

results = []
for name, classifier, vectorizer in experiments:
    results.append(run_experiment(name, classifier, vectorizer))

with open(os.path.join(HERE, "results.json"), "w", encoding="utf-8") as file:
    json.dump(results, file, indent=2, ensure_ascii=False)

# Galīgais modelis: 1–2 vārdu savienojumi, retie termini, sublinear TF-IDF un LogReg C=10.
vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
x_train = vectorizer.fit_transform(train)
x_test = vectorizer.transform(test)
model = LogisticRegression(C=10, max_iter=2000)
model.fit(x_train, y_train)

probabilities = model.predict_proba(x_test)[:, 1]
prediction = (probabilities >= 0.5).astype(int)
y_test_array = np.asarray(y_test)

print(
    f"Galīgais modelis: Accuracy={accuracy_score(y_test_array, prediction):.4f}, "
    f"F1={f1_score(y_test_array, prediction):.4f}"
)

# 1. Top pozitīvo un negatīvo vārdu/frāžu svaru grafiks.
feature_names = np.asarray(vectorizer.get_feature_names_out())
coefficients = model.coef_[0]
feature_weights = dict(zip(feature_names, coefficients))
negative = np.argsort(coefficients)[:15]
positive = np.argsort(coefficients)[-15:]
chart_indexes = np.concatenate([negative, positive])

fig, ax = plt.subplots(figsize=(10, 8))
colors = ["#c0392b"] * 15 + ["#27ae60"] * 15
ax.barh(range(30), coefficients[chart_indexes], color=colors)
ax.set_yticks(range(30))
ax.set_yticklabels(feature_names[chart_indexes])
ax.axvline(0, color="black", linewidth=0.8)
ax.set_title("15 pozitīvās un 15 negatīvās pazīmes")
ax.set_xlabel("LogisticRegression koeficients")
fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "1_top_words.png"), dpi=150)
plt.close(fig)

# 2. Kļūdu matrica.
fig, ax = plt.subplots(figsize=(5, 4.5))
ConfusionMatrixDisplay.from_predictions(
    y_test_array,
    prediction,
    display_labels=["Negatīva", "Pozitīva"],
    cmap="Blues",
    ax=ax,
)
ax.set_title("Kļūdu matrica")
fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "2_confusion_matrix.png"), dpi=150)
plt.close(fig)

# 3. Eksperimentu Accuracy/F1 salīdzinājums.
fig, ax = plt.subplots(figsize=(10, 5))
x = np.arange(len(results))
width = 0.38
ax.bar(x - width / 2, [row["accuracy"] for row in results], width, label="Accuracy")
ax.bar(x + width / 2, [row["f1"] for row in results], width, label="F1")
ax.set_xticks(x)
ax.set_xticklabels([row["name"] for row in results], rotation=25, ha="right")
ax.set_ylim(0.85, 0.92)
ax.set_title("Eksperimentu salīdzinājums")
ax.legend()
fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "3_experiments.png"), dpi=150)
plt.close(fig)

# 4. ROC un Precision-Recall līknes.
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 5))
RocCurveDisplay.from_predictions(y_test_array, probabilities, ax=ax1)
ax1.plot([0, 1], [0, 1], "k--", linewidth=0.8)
ax1.set_title("ROC līkne")
PrecisionRecallDisplay.from_predictions(y_test_array, probabilities, ax=ax2)
ax2.set_title("Precision-Recall līkne")
fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "4_roc_pr.png"), dpi=150)
plt.close(fig)
print(f"ROC AUC={roc_auc_score(y_test_array, probabilities):.4f}")

# 5. Pārliecības sadalījums.
correct = prediction == y_test_array
fig, ax = plt.subplots(figsize=(9, 5))
bins = np.linspace(0, 1, 26)
ax.hist(probabilities[correct], bins=bins, alpha=0.75, color="#27ae60", label="Pareizi")
ax.hist(probabilities[~correct], bins=bins, alpha=0.85, color="#c0392b", label="Kļūdaini")
ax.axvspan(0.45, 0.55, color="gray", alpha=0.15)
ax.set_xlabel("Varbūtība, ka atsauksme ir pozitīva")
ax.set_ylabel("Atsauksmju skaits")
ax.set_title("Modeļa pārliecības sadalījums")
ax.legend()
fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "5_confidence_histogram.png"), dpi=150)
plt.close(fig)

# 6. Trīs kļūdas ar vislielāko pārliecību.
wrong_indexes = np.flatnonzero(prediction != y_test_array)
wrong_confidence = np.where(
    prediction[wrong_indexes] == 1,
    probabilities[wrong_indexes],
    1 - probabilities[wrong_indexes],
)
top_wrong = wrong_indexes[np.argsort(wrong_confidence)[-3:][::-1]]

error_lines = []
error_explanations = []
for rank, index in enumerate(top_wrong, 1):
    true_label = "pozitīva" if y_test_array[index] else "negatīva"
    predicted_label = "pozitīva" if prediction[index] else "negatīva"
    confidence = (
        probabilities[index]
        if prediction[index] == 1
        else 1 - probabilities[index]
    )
    cleaned_words = re.findall(r"[a-z]+(?:'[a-z]+)?", test_texts[index].lower())
    candidates = set(cleaned_words)
    candidates.update(
        f"{cleaned_words[position]} {cleaned_words[position + 1]}"
        for position in range(len(cleaned_words) - 1)
    )
    present_features = [
        (feature_weights[feature], feature)
        for feature in candidates
        if feature in feature_weights
    ]
    present_features.sort(reverse=True)
    strongest = ", ".join(
        feature for _, feature in present_features[:4]
    ) or "nav identificētu spēcīgu pazīmju"
    if y_test_array[index] == 0 and predicted_label == "pozitīva":
        explanation = (
            "Teksts satur daudz pozitīvi vērtētu leksisku pazīmju "
            f"({strongest}), bet datu kopas etiķete ir negatīva. "
            "Iespējams, ka tas ir datus neatbilstošs (neprecīzs) ieraksts."
        )
    elif y_test_array[index] == 1 and predicted_label == "negatīva":
        explanation = (
            "Teksts, iespējams, satur arī negatīvi vērtētu kontekstu vai "
            f"sarkasmu. Modelis pārmērīgi fokusējās uz pazīmēm {strongest}."
        )
    else:
        explanation = (
            "Modelis pieņēma pārliecinātu lēmumu, balstoties uz teksta "
            f"pazīmēm {strongest}, taču tās nepietiekami atspoguļo visas "
            "atsauksmes nozīmi."
        )
    error_explanations.append(explanation)
    error_lines.extend(
        [
            f"=== Kļūda {rank}: īstā klase {true_label}, "
            f"prognoze {predicted_label}, pārliecība {confidence:.1%} ===",
            test_texts[index][:1800],
            f"Kļūdas iemesla skaidrojums: {explanation}",
            "",
        ]
    )
with open(os.path.join(OUT_DIR, "errors.txt"), "w", encoding="utf-8") as file:
    file.write("\n".join(error_lines))

print("\nVispārliecinātākās kļūdas:")
print("\n".join(error_lines))

# Vienkāršs teksta rentgens.
html_escape = html.escape
xray_cards = []
for index in top_wrong:
    source = preprocess(test_texts[index])[:1200]
    pieces = []
    last_position = 0
    for match in re.finditer(r"\b[a-zA-Z']+\b", source):
        pieces.append(html_escape(source[last_position:match.start()]))
        word = match.group().lower()
        weight = feature_weights.get(word, 0.0)
        alpha = min(abs(weight) / 5.0, 1.0) * 0.8
        color = "39,174,96" if weight > 0 else "192,57,43"
        style = (
            f' style="background:rgba({color},{alpha:.2f})"'
            if alpha > 0.03
            else ""
        )
        pieces.append(
            f'<span{style} title="{weight:+.2f}">{html_escape(match.group())}</span>'
        )
        last_position = match.end()
    pieces.append(html_escape(source[last_position:]))
    true_label = "pozitīva" if y_test_array[index] else "negatīva"
    predicted_label = "pozitīva" if prediction[index] else "negatīva"
    confidence = (
        probabilities[index] if prediction[index] == 1 else 1 - probabilities[index]
    )
    xray_cards.append(
        '<article class="xray-review">'
        f'<div class="xray-meta">Īstā klase: <b>{true_label}</b> · '
        f'Prognoze: <b>{predicted_label}</b> · Pārliecība: <b>{confidence:.1%}</b></div>'
        '<p>'
        + "".join(pieces)
        + "</p></article>"
    )

xray_content = "".join(xray_cards)
xray = f"""<!doctype html>
<html lang="lv">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Teksta rentgens</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ width: 100%; max-width: 1000px; margin: 0 auto; padding: 16px;
            font: 16px/1.7 Georgia, serif; overflow-wrap: anywhere; }}
    .xray-review {{ width: 100%; min-width: 0; border: 1px solid #bbb;
                    border-radius: 8px; padding: 16px; margin: 16px 0;
                    background: #fff; }}
    .xray-review p {{ margin: 12px 0 0; white-space: pre-wrap;
                      overflow-wrap: anywhere; word-break: normal; }}
    .xray-meta {{ font: 14px/1.5 Arial, sans-serif; color: #444; }}
    span {{ border-radius: 3px; padding: 0 1px; }}
    @media (max-width: 600px) {{
      body {{ padding: 10px; font-size: 15px; }}
      .xray-review {{ padding: 12px; }}
    }}
  </style>
</head>
<body>
  <h1>Teksta rentgens — pārliecinātākās kļūdas</h1>
  <p>Zaļš tonis virza uz pozitīvu klasi, sarkans — uz negatīvu.
  Novieto kursoru uz vārda, lai redzētu tā svaru.</p>
  {xray_content}
</body>
</html>"""

with open(os.path.join(OUT_DIR, "xray.html"), "w", encoding="utf-8") as file:
    file.write(xray)

result_rows = "".join(
    f"<tr><td>{row['name']}</td><td>{row['accuracy']:.4f}</td>"
    f"<td>{row['f1']:.4f}</td><td>{row['vocabulary_size']}</td></tr>"
    for row in results
)
random_rows = "".join(
    f"<div class='sample'><b>{index}. {record['label']}</b>"
    f"<p>{html_escape(record['text'])}</p></div>"
    for index, record in enumerate(random_records, 1)
)
error_text = html_escape("\n".join(error_lines)).replace("\n", "<br>")

index_html = f"""<!doctype html>
<html lang="lv">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>IMDB sentimenta klasifikatora atskaite</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ width: 100%; max-width: 1180px; margin: 0 auto; padding: 24px;
            font-family: Arial, sans-serif; color: #222; background: #f6f7f9; }}
    h1, h2 {{ color: #183153; }}
    .summary {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }}
    .card {{ min-width: 0; background: white; border-radius: 10px; padding: 18px;
             box-shadow: 0 2px 8px rgba(0,0,0,.08); margin-bottom: 18px; }}
    .metric {{ font-size: 28px; font-weight: bold; color: #1f5f3f; }}
    .grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }}
    figure {{ margin: 0; }}
    figure img {{ display: block; max-width: 100%; height: auto; border: 1px solid #ddd; }}
    .table-wrap {{ max-width: 100%; overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ padding: 9px; border-bottom: 1px solid #ddd; text-align: left; }}
    th {{ background: #edf2f7; }}
    .errors {{ line-height: 1.6; overflow-wrap: anywhere; }}
    .sample {{ border-left: 4px solid #4c78a8; background: #f8fafc;
               padding: 8px 12px; margin: 8px 0; }}
    .xray-review {{ min-width: 0; border: 1px solid #bbb; border-radius: 8px;
                    padding: 16px; margin: 16px 0; background: #fff; }}
    .xray-review p {{ margin: 12px 0 0; white-space: pre-wrap;
                      overflow-wrap: anywhere; word-break: normal; }}
    .xray-meta {{ font-size: 14px; color: #444; }}
    .xray-review span {{ border-radius: 3px; padding: 0 1px; }}
    @media (max-width: 700px) {{
      body {{ padding: 12px; }}
      .summary, .grid {{ grid-template-columns: minmax(0, 1fr); }}
      .card {{ padding: 12px; }}
      .metric {{ font-size: 23px; }}
      th, td {{ padding: 7px; }}
      .xray-review {{ padding: 12px; }}
    }}
  </style>
</head>
<body>
  <h1>IMDB filmu atsauksmju sentimenta klasifikators</h1>
  <p>Autors: Gundars</p>
  <div class="summary">
    <div class="card"><div>Galīgais Accuracy</div><div class="metric">{accuracy_score(y_test_array, prediction):.2%}</div></div>
    <div class="card"><div>Galīgais F1</div><div class="metric">{f1_score(y_test_array, prediction):.2%}</div></div>
    <div class="card"><div>ROC AUC</div><div class="metric">{roc_auc_score(y_test_array, probabilities):.4f}</div></div>
  </div>
  <div class="card">
    <h2>Eksperimentu rezultāti</h2>
    <div class="table-wrap">
    <table>
      <thead><tr><th>Eksperiments</th><th>Accuracy</th><th>F1</th><th>Vārdu krājums</th></tr></thead>
      <tbody>{result_rows}</tbody>
    </table>
    </div>
  </div>
  <div class="card">
    <h2>Trīs nejauši treniņa ieraksti</h2>
    {random_rows}
  </div>
  <div class="grid">
    <div class="card"><figure><img src="1_top_words.png" alt="Top vārdu svaru diagramma"><figcaption>Spēcīgākās pozitīvās un negatīvās pazīmes</figcaption></figure></div>
    <div class="card"><figure><img src="2_confusion_matrix.png" alt="Kļūdu matrica"><figcaption>Kļūdu matrica</figcaption></figure></div>
    <div class="card"><figure><img src="3_experiments.png" alt="Eksperimentu salīdzinājums"><figcaption>Eksperimentu Accuracy un F1 salīdzinājums</figcaption></figure></div>
    <div class="card"><figure><img src="4_roc_pr.png" alt="ROC un Precision-Recall līknes"><figcaption>ROC un Precision-Recall līknes</figcaption></figure></div>
    <div class="card" style="grid-column: 1 / -1"><figure><img src="5_confidence_histogram.png" alt="Pārliecības sadalījums"><figcaption>Modeļa pārliecības sadalījums</figcaption></figure></div>
  </div>
  <div class="card">
    <h2>Trīs pārliecinātākās kļūdas</h2>
    <div class="errors">{error_text}</div>
  </div>
  <div class="card">
    <h2>Teksta rentgens — pārliecinātākās kļūdas</h2>
    <p>Zaļš tonis norāda uz pozitīvu, sarkans — uz negatīvu modeļa svaru.
    Novieto kursoru uz vārda, lai redzētu tā svaru.</p>
    {xray_content}
  </div>
</body>
</html>
"""
with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as file:
    file.write(index_html)
print("HTML atskaite: report/index.html")


def predict_review(text):
    positive_probability = model.predict_proba(
        vectorizer.transform([preprocess(text)])
    )[0, 1]
    label = "POZITĪVA" if positive_probability >= 0.5 else "NEGATĪVA"
    confidence = (
        positive_probability
        if positive_probability >= 0.5
        else 1 - positive_probability
    )
    return label, confidence


print("\nInteraktīvā demonstrācija:")
for review in [
    "This movie was absolutely wonderful, I loved every minute.",
    "Boring, predictable and a complete waste of time.",
    "Oh great, another two hours of my life I will never get back.",
]:
    label, confidence = predict_review(review)
    print(f"{label} ({confidence:.1%}) — {review}")

if "--interactive" in sys.argv:
    print("\nIevadi atsauksmi angļu valodā (tukša rinda = beigas):")
    while True:
        review = input("> ").strip()
        if not review:
            break
        label, confidence = predict_review(review)
        print(f"{label}, pārliecība {confidence:.1%}")
