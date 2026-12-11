"""IMDB atsauksmju sentimenta klasifikators: 1 = pozitīva, 0 = negatīva.

Palaišana:           python imdb_model.py
Pašam ierakstīt:     python imdb_model.py --interactive
"""
import html
import os
import random
import re
import sys

import matplotlib

matplotlib.use("Agg")  # grafikus saglabā failos, logus neatver
import matplotlib.pyplot as plt
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import ConfusionMatrixDisplay, accuracy_score, f1_score
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # mape imdb, kur ir load_data.py
from load_data import get_imdb_data


def clean(text):
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)  # <br /> un citi HTML tagi
    return " ".join(text.lower().split())


def build(model, **tfidf):
    """Teksts -> TF-IDF skaitļi -> klasifikators."""
    return make_pipeline(TfidfVectorizer(preprocessor=clean, **tfidf), model)


def logreg(C=1.0):
    return LogisticRegression(C=C, max_iter=1000)


EXPERIMENTS = [
    ("Baseline", lambda: build(logreg())),
    ("+Bigrams", lambda: build(logreg(), ngram_range=(1, 2))),
    ("5000 words", lambda: build(logreg(), ngram_range=(1, 2), max_features=5000)),
    ("Stopwords\nremoved", lambda: build(logreg(), ngram_range=(1, 2), stop_words="english")),
    ("Naive Bayes", lambda: build(MultinomialNB(), ngram_range=(1, 2), min_df=2)),
    ("Tuned", lambda: build(logreg(C=10), ngram_range=(1, 2), min_df=2, sublinear_tf=True)),
]


def predict(model, review):
    p = model.predict_proba([review])[0][1]
    label = "POSITIVE" if p >= 0.5 else "NEGATIVE"
    return f"{label} ({max(p, 1 - p):.1%} sure)"


def plot_words(model):
    words = model[0].get_feature_names_out()
    weights = model[-1].coef_[0]
    order = weights.argsort()
    idx = list(order[:15]) + list(order[-15:])  # negatīvākie, tad pozitīvākie
    plt.figure(figsize=(8, 9))
    plt.barh([words[i] for i in idx], [weights[i] for i in idx],
             color=["red"] * 15 + ["green"] * 15)
    plt.title("Strongest words: red = negative, green = positive")
    plt.xlabel("Word weight")
    save("top_words.png")


def plot_experiments(results):
    names = [r[0] for r in results]
    x = range(len(names))
    plt.figure(figsize=(10, 5))
    for shift, column, title in ((-0.2, 1, "Accuracy"), (0.2, 2, "F1")):
        bars = plt.bar([i + shift for i in x], [r[column] * 100 for r in results], 0.4, label=title)
        plt.bar_label(bars, fmt="%.1f", fontsize=8)
    plt.xticks(x, names)
    plt.ylim(80, 92)  # ass nesākas no 0, lai atšķirības būtu redzamas
    plt.ylabel("% (axis starts at 80)")
    plt.title("Experiments on 25 000 test reviews")
    plt.legend(loc="upper left")
    save("experiments.png")


def save(name):
    plt.tight_layout()
    plt.savefig(os.path.join(HERE, name), dpi=120)
    plt.close()


def main():
    train_x, train_y, test_x, test_y = get_imdb_data()

    if "--interactive" in sys.argv:
        print("Trenē modeli...")
        model = EXPERIMENTS[-1][1]().fit(train_x, train_y)  # tikai gala modelis
        while review := input("\nWrite a review in English (Enter = quit): ").strip():
            print(predict(model, review))
        return

    print("\n=== 3 random training reviews ===")
    for i in random.sample(range(len(train_x)), 3):
        print(f"[{train_y[i]}] {clean(train_x[i])[:200]}...")

    print("\n=== Experiments ===")
    results = []
    for name, make in EXPERIMENTS:
        model = make().fit(train_x, train_y)
        pred = model.predict(test_x)
        acc, f1 = accuracy_score(test_y, pred), f1_score(test_y, pred)
        results.append((name, acc, f1))
        print(f"{name.replace(chr(10), ' '):20} accuracy {acc:.2%}   F1 {f1:.2%}")

    # Pēdējais eksperiments (Tuned) ir gala modelis
    plot_experiments(results)
    plot_words(model)
    ConfusionMatrixDisplay.from_predictions(
        test_y, pred, display_labels=["negative", "positive"], values_format="d", cmap="Blues")
    save("confusion_matrix.png")

    print("\n=== 3 most confident mistakes ===")
    proba = model.predict_proba(test_x)
    wrong = [i for i in range(len(test_x)) if pred[i] != test_y[i]]
    for i in sorted(wrong, key=lambda i: proba[i][pred[i]], reverse=True)[:3]:
        print(f"\nTest review #{i}: true {test_y[i]}, model said {pred[i]} "
              f"({proba[i][pred[i]]:.1%} sure)")
        print(clean(test_x[i]))

    print("\n=== My own examples ===")
    for review in ("This movie was wonderful, I loved it.",
                   "This movie was not good.",
                   "Boring plot and terrible acting."):
        print(f"{review!r} -> {predict(model, review)}")


if __name__ == "__main__":
    main()
