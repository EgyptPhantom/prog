"""Bāzes modelis: TF-IDF + LogisticRegression IMDB sentimenta klasifikācijai."""
import os
import sys

# load_data.py atrodas mapē imdb/ (viena līmeņa augstāk)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import html
import random
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score

from load_data import get_imdb_data


def preprocess(text):
    """1. solis: noņem HTML, liekās atstarpes, pārvērš mazajos burtos."""
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip().lower()


def main():
    train_texts, train_labels, test_texts, test_labels = get_imdb_data()

    # Daži nejauši ieraksti pirms/pēc attīrīšanas
    print("=== Nejauši treniņa ieraksti ===")
    for i in random.sample(range(len(train_texts)), 3):
        print(f"[label={train_labels[i]}] RAW  : {train_texts[i][:150]!r}")
        print(f"            CLEAN: {preprocess(train_texts[i])[:150]!r}\n")

    train_clean = [preprocess(t) for t in train_texts]
    test_clean = [preprocess(t) for t in test_texts]

    # 2. solis: teksts -> TF-IDF vektori (unigrammas, noklusējuma iestatījumi)
    vectorizer = TfidfVectorizer()
    X_train = vectorizer.fit_transform(train_clean)  # fit tikai uz treniņa kopas
    X_test = vectorizer.transform(test_clean)
    print(f"Vārdnīcas izmērs: {len(vectorizer.vocabulary_)}")

    model = LogisticRegression(max_iter=1000)
    model.fit(X_train, train_labels)

    pred = model.predict(X_test)
    print(f"Baseline Accuracy: {accuracy_score(test_labels, pred):.4f}")
    print(f"Baseline F1      : {f1_score(test_labels, pred):.4f}")


if __name__ == "__main__":
    main()
