import re
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import ConfusionMatrixDisplay, accuracy_score, f1_score
from sklearn.naive_bayes import MultinomialNB


def _ensure_imdb_on_path() -> None:
    """Pievieno `imdb` mapi `sys.path`, lai varētu importēt `load_data.py`."""
    current = Path(__file__).resolve()
    for parent in current.parents:
        candidate = parent / "imdb"
        if candidate.is_dir() and str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))


def load_dataset():
    """Ielādē IMDB datu kopu caur `get_imdb_data()`, `datasets` vai rezerves datiem."""
    _ensure_imdb_on_path()
    try:
        from load_data import get_imdb_data  # type: ignore

        return get_imdb_data()
    except Exception:
        pass

    try:
        from datasets import load_dataset as hf_load_dataset  # type: ignore

        ds = hf_load_dataset("imdb")
        train_texts = list(ds["train"]["text"])
        train_labels = list(ds["train"]["label"])
        test_texts = list(ds["test"]["text"])
        test_labels = list(ds["test"]["label"])
        return train_texts, train_labels, test_texts, test_labels
    except Exception:
        # Rezerves mini-kopa ātrai lokālai pārbaudei bez piekļuves datu kopai
        train_texts = [
            "This movie was wonderful, funny, and deeply moving!",
            "An absolute masterpiece with brilliant acting and great story.",
            "Loved every minute of this film, highly recommended.",
            "Terrible waste of time, boring plot and awful acting.",
            "Horrible movie, I fell asleep halfway through the film.",
            "Not good at all, weak script and bad pacing.",
        ] * 20
        train_labels = [1, 1, 1, 0, 0, 0] * 20
        test_texts = [
            "Great film with amazing cinematography and heart.",
            "Not a bad movie at all, actually quite entertaining.",
            "Completely disappointing and dull from start to finish.",
            "A painfully slow disaster that nobody asked for.",
        ] * 10
        test_labels = [1, 1, 0, 0] * 10
        return train_texts, train_labels, test_texts, test_labels


def clean_text(text: str) -> str:
    """Attīra atsauksmi no HTML tagiem, liekām atstarpēm un pārvērš mazajos burtos."""
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip().lower()
    return text


def evaluate_model(vectorizer, clf, X_test, y_test) -> tuple[float, float, np.ndarray, np.ndarray]:
    """Aprēķina Accuracy, F1-score, prognozes un pozitīvās klases varbūtības."""
    preds = clf.predict(X_test)
    acc = accuracy_score(y_test, preds)
    f1 = f1_score(y_test, preds)
    probs = clf.predict_proba(X_test)[:, 1] if hasattr(clf, "predict_proba") else preds.astype(float)
    return acc, f1, preds, probs


def run_experiments(train_clean, y_train, test_clean, y_test):
    """Izpilda bāzes modeli un vairākus uzlabojumu eksperimentus."""
    results = []

    # 1. Bāzes modelis (Baseline): unigrammas + LogisticRegression
    vec_base = TfidfVectorizer(max_features=10000, ngram_range=(1, 1))
    X_tr_base = vec_base.fit_transform(train_clean)
    X_te_base = vec_base.transform(test_clean)
    clf_base = LogisticRegression(max_iter=1000)
    clf_base.fit(X_tr_base, y_train)
    acc, f1, preds, probs = evaluate_model(vec_base, clf_base, X_te_base, y_test)
    results.append(("Bāzes modelis (1-gram, LR)", acc, f1, vec_base, clf_base, X_te_base, preds, probs))

    # 2. Naive Bayes klasifikators salīdzinājumam
    clf_nb = MultinomialNB()
    clf_nb.fit(X_tr_base, y_train)
    acc_nb, f1_nb, _, _ = evaluate_model(vec_base, clf_nb, X_te_base, y_test)
    results.append(("MultinomialNB (1-gram)", acc_nb, f1_nb, vec_base, clf_nb, X_te_base, None, None))

    # 3. Uzlabots modelis: 1-2 grammas, 30 000 pazīmju, saglabājot noliegumus ("not", "no", "never")
    vec_bi = TfidfVectorizer(max_features=30000, ngram_range=(1, 2), min_df=2)
    X_tr_bi = vec_bi.fit_transform(train_clean)
    X_te_bi = vec_bi.transform(test_clean)
    clf_bi = LogisticRegression(max_iter=1000, C=2.0)
    clf_bi.fit(X_tr_bi, y_train)
    acc_bi, f1_bi, preds_bi, probs_bi = evaluate_model(vec_bi, clf_bi, X_te_bi, y_test)
    results.append(("Uzlabots (1-2 grammas, 30k, LR)", acc_bi, f1_bi, vec_bi, clf_bi, X_te_bi, preds_bi, probs_bi))

    # 4. Pārbaude ar stop_words="english"
    vec_sw = TfidfVectorizer(max_features=30000, ngram_range=(1, 2), stop_words="english")
    X_tr_sw = vec_sw.fit_transform(train_clean)
    X_te_sw = vec_sw.transform(test_clean)
    clf_sw = LogisticRegression(max_iter=1000, C=2.0)
    clf_sw.fit(X_tr_sw, y_train)
    acc_sw, f1_sw, _, _ = evaluate_model(vec_sw, clf_sw, X_te_sw, y_test)
    results.append(("Ar stop_words='english'", acc_sw, f1_sw, vec_sw, clf_sw, X_te_sw, None, None))

    return results


def save_report_charts(results, y_test, best_bundle, output_dir: Path) -> None:
    """Saglabā grafisko atskaiti: svarīgākās pazīmes, kļūdu matricu un eksperimentu salīdzinājumu."""
    output_dir.mkdir(parents=True, exist_ok=True)
    _, _, _, best_vec, best_clf, _, best_preds, _ = best_bundle

    # 1. Top 15 pozitīvie un negatīvie vārdi / frāzes
    if hasattr(best_clf, "coef_"):
        feature_names = np.array(best_vec.get_feature_names_out())
        weights = best_clf.coef_[0]
        top_pos_idx = np.argsort(weights)[-15:]
        top_neg_idx = np.argsort(weights)[:15]

        fig, ax = plt.subplots(figsize=(10, 7))
        ax.barh(feature_names[top_pos_idx], weights[top_pos_idx], color="seagreen", label="Pozitīvi (1)")
        ax.barh(feature_names[top_neg_idx], weights[top_neg_idx], color="crimson", label="Negatīvi (0)")
        ax.axvline(0, color="black", linewidth=0.8)
        ax.set_title("Top 15 pozitīvie un negatīvie vārdi / frāzes")
        ax.set_xlabel("Pazīmes svars modelī")
        ax.legend()
        plt.tight_layout()
        plt.savefig(output_dir / "feature_importance.png", dpi=150)
        plt.close(fig)

    # 2. Kļūdu matrica (Confusion Matrix)
    fig, ax = plt.subplots(figsize=(6, 5))
    ConfusionMatrixDisplay.from_predictions(
        y_test, best_preds, display_labels=["Negatīva (0)", "Pozitīva (1)"], cmap="Blues", ax=ax
    )
    ax.set_title("Kļūdu matrica")
    plt.tight_layout()
    plt.savefig(output_dir / "confusion_matrix.png", dpi=150)
    plt.close(fig)

    # 3. Eksperimentu salīdzinājuma grafiks
    names = [r[0] for r in results]
    accs = [r[1] for r in results]
    f1s = [r[2] for r in results]

    x = np.arange(len(names))
    width = 0.36
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(x - width / 2, accs, width, label="Accuracy")
    ax.bar(x + width / 2, f1s, width, label="F1-score")
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=20, ha="right")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Vērtība")
    ax.set_title("Eksperimentu rezultātu salīdzinājums")
    ax.legend()
    plt.tight_layout()
    plt.savefig(output_dir / "experiments_comparison.png", dpi=150)
    plt.close(fig)


def show_top_confident_errors(test_texts, y_test, preds, probs, top_n: int = 3) -> None:
    """Izdrukā `top_n` testa atsauksmes ar vislielāko pārliecību kļūdainās prognozēs."""
    y_arr = np.array(y_test)
    errors = []
    for idx, (true_y, pred_y, p_pos) in enumerate(zip(y_arr, preds, probs)):
        if true_y != pred_y:
            confidence = p_pos if pred_y == 1 else (1.0 - p_pos)
            errors.append((confidence, idx, true_y, pred_y))

    errors.sort(reverse=True, key=lambda item: item[0])
    print(f"\nTop {top_n} kļūdas ar vislielāko pārliecību:")
    for conf, idx, true_y, pred_y in errors[:top_n]:
        snippet = test_texts[idx][:220].replace("\n", " ")
        print(f"- Patiesais={true_y}, Prognoze={pred_y}, Pārliecība={conf:.2%}: {snippet}...")


def predict_review(review_text: str, vectorizer, clf) -> tuple[int, float]:
    """Prognozē patvaļīgas atsauksmes sentimentu (0 vai 1) un pārliecību."""
    cleaned = clean_text(review_text)
    vec = vectorizer.transform([cleaned])
    pred = int(clf.predict(vec)[0])
    prob = float(clf.predict_proba(vec)[0][pred]) if hasattr(clf, "predict_proba") else 1.0
    return pred, prob


def main() -> None:
    train_texts, train_labels, test_texts, test_labels = load_dataset()

    print("3 nejauši treniņa ieraksti:")
    for i in range(3):
        print(f"[{i}] klase={train_labels[i]} -> {train_texts[i][:140].replace(chr(10), ' ')}...")

    train_clean = [clean_text(t) for t in train_texts]
    test_clean = [clean_text(t) for t in test_texts]

    results = run_experiments(train_clean, train_labels, test_clean, test_labels)
    print("\nEksperimentu rezultāti:")
    for name, acc, f1, *_ in results:
        print(f"- {name}: Accuracy={acc:.4f}, F1={f1:.4f}")

    best_bundle = max(results, key=lambda r: r[2])
    out_dir = Path(__file__).resolve().parent / "report"
    save_report_charts(results, test_labels, best_bundle, out_dir)
    print(f"\nGrafiki saglabāti mapē: {out_dir}")

    _, _, _, best_vec, best_clf, _, best_preds, best_probs = best_bundle
    if best_preds is not None and best_probs is not None:
        show_top_confident_errors(test_texts, test_labels, best_preds, best_probs, top_n=3)

    sample_review = "I expected a dull movie, yet the acting and plot turned out genuinely great."
    pred, conf = predict_review(sample_review, best_vec, best_clf)
    label_name = "Pozitīva (1)" if pred == 1 else "Negatīva (0)"
    print(f"\nPārbaudes atsauksme: {label_name} ({conf:.2%}) <- \"{sample_review}\"")


if __name__ == "__main__":
    main()
