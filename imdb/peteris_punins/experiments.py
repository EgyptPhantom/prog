"""3. solis: uzlabojumu eksperimenti virs bāzes modeļa."""
import os
import sys

# load_data.py atrodas mapē imdb/ (viena līmeņa augstāk)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import json
import os

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC

from baseline import preprocess
from load_data import get_imdb_data

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json")
results = []

train_texts, y_train, test_texts, y_test = get_imdb_data()
train = [preprocess(t) for t in train_texts]
test = [preprocess(t) for t in test_texts]

# Stop-vārdi bez noliegumiem (not, no, never ... ir kritiski sentimentam)
NEGATIONS = {"not", "no", "nor", "never", "none", "nothing", "neither", "cannot",
             "without", "n't"}
STOP_KEEP_NEG = sorted(ENGLISH_STOP_WORDS - NEGATIONS)


def run(name, clf=None, **vec_kwargs):
    clf = clf or LogisticRegression(max_iter=1000)
    vec = TfidfVectorizer(**vec_kwargs)
    Xtr = vec.fit_transform(train)
    Xte = vec.transform(test)
    pred = clf.fit(Xtr, y_train).predict(Xte)
    acc, f1 = accuracy_score(y_test, pred), f1_score(y_test, pred)
    results.append({"name": name, "accuracy": acc, "f1": f1, "vocab": Xtr.shape[1]})
    print(f"{name:<42} acc={acc:.4f}  f1={f1:.4f}  vocab={Xtr.shape[1]}", flush=True)


print("--- Bāzes līmenis ---")
run("Baseline (1-gram, LogReg)")

print("--- N-grams ---")
run("Bigrams (1,2)", ngram_range=(1, 2))
run("Trigrams (1,3)", ngram_range=(1, 3))

print("--- Vārdnīcas izmērs / min_df (ar (1,2)) ---")
for mf in (5000, 20000, 50000, 200000):
    run(f"(1,2) max_features={mf}", ngram_range=(1, 2), max_features=mf)
for md in (2, 5):
    run(f"(1,2) min_df={md}", ngram_range=(1, 2), min_df=md)

print("--- Stop-vārdi (ar (1,2)) ---")
run("(1,2) stop_words='english'", ngram_range=(1, 2), stop_words="english")
run("(1,2) stop-vārdi, saglabāti noliegumi", ngram_range=(1, 2), stop_words=STOP_KEEP_NEG)

print("--- Papildu: sublinear_tf ---")
run("(1,2) sublinear_tf", ngram_range=(1, 2), sublinear_tf=True)

print("--- Algoritmi (ar (1,2), min_df=2, sublinear_tf) ---")
common = dict(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
run("MultinomialNB", MultinomialNB(), **common)
run("LogisticRegression C=1", LogisticRegression(max_iter=1000), **common)
run("LogisticRegression C=10", LogisticRegression(C=10, max_iter=2000), **common)
run("LinearSVC C=0.5", LinearSVC(C=0.5), **common)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)
best = max(results, key=lambda r: r["accuracy"])
print(f"\nLabākais: {best['name']}  acc={best['accuracy']:.4f}")
