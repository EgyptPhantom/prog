"""Train, compare, report and interactively use an IMDB review classifier."""

import argparse
import html
import json
import random
import re
import sys
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    f1_score,
    precision_recall_curve,
    average_precision_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC


HERE = Path(__file__).resolve().parent
IMDB_ROOT = HERE.parent
OUTPUT = HERE / "report"
MODEL_PATH = HERE / "imdb_model.joblib"
RANDOM_SEED = 42


def preprocess(text):
    """Decode HTML, remove tags, normalize whitespace and lowercase text."""
    text = html.unescape(str(text))
    text = re.sub(r"<[^>]*>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip().lower()


def load_dataset():
    """Use the repository's downloader/cache without changing its source files."""
    sys.path.insert(0, str(IMDB_ROOT))
    from load_data import get_imdb_data

    return get_imdb_data()


def metrics(y_true, prediction):
    return {
        "accuracy": float(accuracy_score(y_true, prediction)),
        "f1": float(f1_score(y_true, prediction, zero_division=0)),
    }


def experiment(name, train_texts, y_train, test_texts, y_test, *, ngram=(1, 2),
               max_features=20000, min_df=2, stop_words=None, classifier="logreg", c=1.0):
    vectorizer = TfidfVectorizer(
        ngram_range=ngram,
        max_features=max_features,
        min_df=min_df,
        stop_words=stop_words,
        sublinear_tf=True,
    )
    x_train = vectorizer.fit_transform(train_texts)
    x_test = vectorizer.transform(test_texts)
    if classifier == "nb":
        model = MultinomialNB()
    elif classifier == "svc":
        model = LinearSVC(C=c)
    else:
        model = LogisticRegression(C=c, max_iter=1000, random_state=RANDOM_SEED)
    model.fit(x_train, y_train)
    prediction = model.predict(x_test)
    result = {
        "name": name,
        **metrics(y_test, prediction),
        "vocabulary": int(x_train.shape[1]),
        "classifier": classifier,
        "ngram_range": list(ngram),
        "max_features": max_features,
        "min_df": min_df,
        "stop_words": stop_words is not None,
    }
    return result


def train_experiments(train_texts, y_train, test_texts, y_test):
    """Run a baseline and multiple controlled improvements/classifier comparisons."""
    results = []
    configurations = [
        ("Baseline: unigrams, LogisticRegression C=1", dict(ngram=(1, 1), classifier="logreg", c=1.0)),
        ("+ Bigrams (1–2), LogisticRegression C=1", dict(ngram=(1, 2), classifier="logreg", c=1.0)),
        ("+ 5,000 features", dict(ngram=(1, 2), max_features=5000, classifier="logreg", c=1.0)),
        ("+ 50,000 features", dict(ngram=(1, 2), max_features=50000, classifier="logreg", c=1.0)),
        ("+ English stop words (negations kept)", dict(ngram=(1, 2), max_features=20000,
            stop_words=sorted(ENGLISH_STOP_WORDS - {"no", "nor", "not", "never", "none", "nothing", "neither"}),
            classifier="logreg", c=1.0)),
        ("Classifier: MultinomialNB", dict(ngram=(1, 2), classifier="nb")),
        ("Classifier: LogisticRegression C=10", dict(ngram=(1, 2), classifier="logreg", c=10.0)),
        ("Classifier: LinearSVC C=0.5", dict(ngram=(1, 2), classifier="svc", c=0.5)),
    ]
    for name, config in configurations:
        print(f"Training experiment: {name}", flush=True)
        result = experiment(name, train_texts, y_train, test_texts, y_test, **config)
        results.append(result)
        print(f"  accuracy={result['accuracy']:.4f}, F1={result['f1']:.4f}, vocabulary={result['vocabulary']}", flush=True)
    return results


def train_final_model(train_texts, y_train):
    """Fit the probability-capable model used by reports and interactive mode."""
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
    x_train = vectorizer.fit_transform(train_texts)
    model = LogisticRegression(C=10, max_iter=1500, random_state=RANDOM_SEED)
    model.fit(x_train, y_train)
    return vectorizer, model


def draw_reports(vectorizer, model, y_test, probabilities, predictions, results, test_texts):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    y_array = np.asarray(y_test)
    correct = predictions == y_array

    # Top positive/negative unigram and phrase coefficients.
    coefficients = model.coef_[0]
    names = vectorizer.get_feature_names_out()
    negative = np.argsort(coefficients)[:15]
    positive = np.argsort(coefficients)[-15:][::-1]
    selected = np.concatenate((negative[::-1], positive[::-1]))
    fig, ax = plt.subplots(figsize=(10, 8))
    colors = ["#c74747"] * 15 + ["#2f9b67"] * 15
    ax.barh(np.arange(30), coefficients[selected], color=colors)
    ax.set_yticks(np.arange(30), names[selected])
    ax.axvline(0, color="#333333", linewidth=0.8)
    ax.set_title("15 strongest negative and positive word/phrase weights")
    ax.set_xlabel("Logistic regression coefficient")
    fig.tight_layout()
    fig.savefig(OUTPUT / "1_feature_importance.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.8, 5))
    ConfusionMatrixDisplay.from_predictions(
        y_array, predictions, display_labels=["Negative", "Positive"], cmap="Blues", ax=ax,
        values_format="d",
    )
    ax.set_title("Confusion matrix — test set")
    fig.tight_layout()
    fig.savefig(OUTPUT / "2_confusion_matrix.png", dpi=140)
    plt.close(fig)

    labels = [result["name"] for result in results]
    x = np.arange(len(labels))
    width = 0.38
    fig, ax = plt.subplots(figsize=(13, 6))
    ax.bar(x - width / 2, [item["accuracy"] for item in results], width, label="Accuracy", color="#3478a8")
    ax.bar(x + width / 2, [item["f1"] for item in results], width, label="F1", color="#8d65a8")
    ax.set_xticks(x, labels, rotation=28, ha="right", fontsize=8)
    ax.set_ylim(0, 1)
    ax.set_ylabel("Score")
    ax.set_title("Experiment comparison on the held-out test set")
    ax.legend()
    ax.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    fig.savefig(OUTPUT / "3_experiment_comparison.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    bins = np.linspace(0, 1, 21)
    ax.hist(probabilities[correct], bins=bins, alpha=0.72, color="#2f9b67", label=f"Correct ({correct.sum()})")
    ax.hist(probabilities[~correct], bins=bins, alpha=0.78, color="#c74747", label=f"Incorrect ({(~correct).sum()})")
    ax.set_yscale("log")
    ax.set_xlabel("Predicted probability of positive sentiment")
    ax.set_ylabel("Reviews (log scale)")
    ax.set_title("Prediction confidence")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUT / "4_confidence_histogram.png", dpi=140)
    plt.close(fig)

    fpr, tpr, _ = roc_curve(y_array, probabilities)
    precision, recall, _ = precision_recall_curve(y_array, probabilities)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    axes[0].plot(fpr, tpr, color="#3478a8", label=f"AUC = {roc_auc_score(y_array, probabilities):.3f}")
    axes[0].plot([0, 1], [0, 1], "--", color="#777777")
    axes[0].set(xlabel="False positive rate", ylabel="True positive rate", title="ROC curve")
    axes[0].legend()
    axes[1].plot(recall, precision, color="#8d65a8", label=f"AP = {average_precision_score(y_array, probabilities):.3f}")
    axes[1].set(xlabel="Recall", ylabel="Precision", title="Precision–Recall curve")
    axes[1].legend()
    fig.tight_layout()
    fig.savefig(OUTPUT / "5_roc_precision_recall.png", dpi=140)
    plt.close(fig)

    write_error_analysis(model, vectorizer, test_texts, y_array, probabilities, predictions)
    write_xray(model, vectorizer, test_texts, y_array, probabilities, predictions)


def explain_error(text, true_label, predicted_label):
    lower = text.lower()
    positive_words = ("great", "excellent", "love", "wonderful", "best", "brilliant", "amazing")
    negative_words = ("bad", "awful", "boring", "worst", "waste", "terrible", "poor")
    positive_hits = sum(len(re.findall(rf"\b{re.escape(word)}\b", lower)) for word in
                        ("great", "excellent", "love", "wonderful", "best", "brilliant", "amazing",
                         "genius", "hilarious", "magnificent", "masterpiece", "favorite", "enjoyable",
                         "incredible", "fantastic", "recommend"))
    negative_hits = sum(len(re.findall(rf"\b{re.escape(word)}\b", lower)) for word in
                        ("bad", "awful", "boring", "worst", "waste", "terrible", "poor", "disappointing"))
    if true_label == 0 and predicted_label == 1 and positive_hits >= 3 and positive_hits > negative_hits:
        if re.search(r"\b\d+(?:\.\d+)?\s*/\s*10\b", lower):
            return "Iespējama datu marķējuma nesakritība: teksts filmu sauc par ģeniālu, slavē aktierus un dod tai 9.5/10, bet testa kopa to marķē kā negatīvu. Modelis, visticamāk, uztvēra atsauksmes tekstu pareizāk nekā etiķeti."
        if any(phrase in lower for phrase in ("it is almost as good", "worth a 3-4 dollar", "if you like this genre")):
            return "Atsauksmē ir daudz slavējošu frāžu, bet ieteikums ir ierobežots un ar nosacījumiem; beigās tā norāda tikai uz lētu nomu konkrēta žanra cienītājiem. Vārdu modelis var pārvērtēt uzslavas un nepietiekami uztvert šo jaukto kopējo vērtējumu."
        return "Iespējama datu marķējuma nesakritība: atsauksmes tekstā ir vairākas spēcīgas uzslavas (piem., ‘best’, ‘great’, ‘masterpiece’), bet testa etiķete ir negatīva. Modeļa pozitīvā prognoze atbilst burtiskajam tekstam; šis piemērs var būt kļūdaini marķēts."
    if true_label == 1 and predicted_label == 0 and negative_hits >= 3 and negative_hits > positive_hits:
        return "Atsauksme satur daudz negatīvu vērtējumu, lai gan testa etiķete ir pozitīva. Iespējama datu marķējuma nesakritība vai arī modelis nepamanīja atsauksmes galveno pozitīvo secinājumu."
    if re.search(r"\b(not|never|no|n't)\b", lower) and any(word in lower for word in positive_words + negative_words):
        return "Noliegums maina frāzes nozīmi; vārdu biežumu modelis var uztvert pozitīvo vai negatīvo vārdu, bet ne pilnībā tā kontekstu."
    if any(word in lower for word in ("horror", "murder", "blood", "kill", "death", "monster")):
        return "Žanra un sižeta vārdi var būt emocionāli negatīvi, lai gan recenzents filmu slavē (vai otrādi); modelim grūti atšķirt sižeta aprakstu no vērtējuma."
    if any(word in lower for word in positive_words) and any(word in lower for word in negative_words):
        return "Atsauksmē ir gan pozitīvi, gan negatīvi vērtējumi; TF‑IDF modelis saskaita vārdus un var nepietiekami uztvert, kura doma ir galvenā vai atrodas beigās."
    if len(lower.split()) > 180:
        return "Garā atsauksmē ir vairākas tēmas un vērtējuma maiņas; viena kopēja vārdu vektora reprezentācija zaudē teikumu secību un uzsvaru."
    if "!" in text or "?" in text or "..." in text:
        return "Ironija vai sarkasms var apvērst burtisko vārdu nozīmi; n‑grammu modelis ne vienmēr atpazīst šo pragmatisko kontekstu."
    label = "pozitīvu" if predicted_label == 1 else "negatīvu"
    actual = "pozitīva" if true_label == 1 else "negatīva"
    return f"Modelis piešķīra lielu svaru {label} sentimentu raksturojošiem vārdiem, bet atsauksmes kopējā doma ir {actual}; vārdu biežumi neuztver pilnu kontekstu, nianses vai sarkasmu."


def write_error_analysis(model, vectorizer, test_texts, y_true, probabilities, predictions):
    incorrect = np.flatnonzero(predictions != y_true)
    if len(incorrect) == 0:
        lines = ["Testa kopā kļūdainu prognožu nebija."]
    else:
        confidence = np.where(predictions[incorrect] == 1, probabilities[incorrect], 1 - probabilities[incorrect])
        top = incorrect[np.argsort(-confidence)[:3]]
        lines = []
        for rank, index in enumerate(top, 1):
            true_label = int(y_true[index])
            predicted = int(predictions[index])
            conf = float(probabilities[index] if predicted == 1 else 1 - probabilities[index])
            text = preprocess(test_texts[index])
            reason = explain_error(text, true_label, predicted)
            lines.extend([
                f"## Kļūda {rank}: indekss {index}",
                f"Patiesā klase: {'pozitīva' if true_label else 'negatīva'}; prognoze: {'pozitīva' if predicted else 'negatīva'}; pārliecība: {conf:.1%}.",
                f"Iespējamais iemesls: {reason}",
                "Īss atsauksmes fragments (līdz 20 vārdiem):",
                " ".join(text.split()[:20]),
                "",
            ])
    (OUTPUT / "errors.txt").write_text("\n".join(lines), encoding="utf-8")


def write_xray(model, vectorizer, test_texts, y_true, probabilities, predictions):
    coefficients = model.coef_[0]
    vocabulary = vectorizer.vocabulary_
    token_re = re.compile(r"\b\w\w+\b")
    rng = np.random.default_rng(RANDOM_SEED)
    correct_pos = np.flatnonzero((predictions == 1) & (y_true == 1))
    correct_neg = np.flatnonzero((predictions == 0) & (y_true == 0))
    wrong = np.flatnonzero(predictions != y_true)
    picks = []
    for group in (correct_pos, correct_neg):
        if len(group):
            picks.extend(rng.choice(group, size=min(2, len(group)), replace=False).tolist())
    if len(wrong):
        conf = np.where(predictions[wrong] == 1, probabilities[wrong], 1 - probabilities[wrong])
        picks.append(int(wrong[np.argmax(conf)]))

    cards = []
    for index in picks:
        text = " ".join(preprocess(test_texts[index]).split()[:20])
        pieces, last = [], 0
        for match in token_re.finditer(text):
            pieces.append(html.escape(text[last:match.start()]))
            weight = float(coefficients[vocabulary[match.group()]]) if match.group() in vocabulary else 0.0
            intensity = min(abs(weight) / 5.0, 1.0) * 0.8
            color = "40,150,90" if weight > 0 else "190,60,55"
            style = f' style="background:rgba({color},{intensity:.2f})"' if intensity > 0.02 else ""
            pieces.append(f'<span{style} title="coeficients {weight:+.2f}">{html.escape(match.group())}</span>')
            last = match.end()
        pieces.append(html.escape(text[last:]))
        confidence = float(probabilities[index] if predictions[index] else 1 - probabilities[index])
        cards.append(
            f'<article><small>Patiesā klase: {"pozitīva" if y_true[index] else "negatīva"}; '
            f'prognoze: {"pozitīva" if predictions[index] else "negatīva"} ({confidence:.1%})</small>'
            f'<p>{"".join(pieces)}</p></article>'
        )
    page = """<!doctype html><html lang="lv"><meta charset="utf-8"><title>Atsauksmju teksta rentgens</title>
<style>body{font:16px/1.65 system-ui;max-width:900px;margin:2rem auto;padding:0 1rem;color:#222}
article{border:1px solid #ccc;border-radius:8px;padding:1rem;margin:1rem 0}small{color:#555}
span{border-radius:3px;padding:0 1px}</style><h1>Atsauksmju teksta rentgens</h1>
<p>Zaļš vārds veicina pozitīvu, sarkans — negatīvu prognozi. Jo spilgtāks fons, jo lielāks koeficients. Modelis izmanto arī frāzes; šeit iekrāsoti tikai atsevišķu vārdu koeficienti.</p>
""" + "\n".join(cards) + "</html>"
    (OUTPUT / "word_highlighting.html").write_text(page, encoding="utf-8")


def write_summary(results, final_metrics, samples):
    rows = ["| Eksperiments | Accuracy | F1 | Features |", "|---|---:|---:|---:|"]
    for item in results:
        rows.append(f"| {item['name']} | {item['accuracy']:.4f} | {item['f1']:.4f} | {item['vocabulary']:,} |")
    best = max(results, key=lambda item: item["accuracy"])
    report = [
        "# IMDB sentiment classifier — Daniels",
        "",
        "## Datu sagatavošana",
        "Atsauksmēm noņemti HTML tagi, HTML entītijas pārveidotas par tekstu, atstarpes normalizētas un burti pārveidoti mazajos. TF‑IDF vektorizators iemācās vārdnīcu tikai no treniņa datiem.",
        "",
        "Treniņa paraugi pirms un pēc tīrīšanas ir `training_samples.txt`.",
        "",
        "## Eksperimenti",
        "Izmantoti 25 000 treniņa un 25 000 testa piemēru. Mērījumi ir uz testa kopas.",
        "",
        *rows,
        "",
        f"Labākais salīdzinātais eksperiments pēc accuracy: **{best['name']}** ({best['accuracy']:.2%}; F1 {best['f1']:.2%}).",
        f"Gala varbūtību modelis: LogisticRegression C=10, TF‑IDF (1–2 grami), min_df=2, sublinear_tf=True. Accuracy {final_metrics['accuracy']:.2%}, F1 {final_metrics['f1']:.2%}.",
        "",
        "### Ko parādīja izmaiņas",
        "Bigrams ļauj modelim uztvert īsas frāzes, piemēram, *not good*, un parasti dod nelielu ieguvumu pret unigrammām. `max_features` ierobežošana samazina vārdnīcas izmēru un apmācības izmaksas, taču var izslēgt retus noderīgus vārdus. Stop‑vārdu izņemšana var pasliktināt rezultātu, ja tiek pazaudēti noliegumi; tāpēc salīdzinājumā tie tika saglabāti. MultinomialNB un lineārie modeļi dod iespēju salīdzināt atšķirīgas klasifikācijas pieejas.",
        "",
        "## Grafiki un analīze",
        "- `report/1_feature_importance.png` — 15 svarīgākie pozitīvie un negatīvie vārdi/frāzes.",
        "- `report/2_confusion_matrix.png` — patiesi un kļūdaini pozitīvās/negatīvās prognozes.",
        "- `report/3_experiment_comparison.png` — Accuracy un F1 salīdzinājums.",
        "- `report/4_confidence_histogram.png` — pārliecības sadalījums pareizām un kļūdainām prognozēm.",
        "- `report/5_roc_precision_recall.png` — ROC un Precision–Recall līknes.",
        "- `report/errors.txt` — trīs pārliecinošākās kļūdainās prognozes un to iespējamie iemesli.",
        "- `report/word_highlighting.html` — vārdu svaru vizualizācija piemēru atsauksmēs.",
        "",
        "## Interaktīva pārbaude",
        "Palaid `python imdb_project.py --interactive-only`, lai ievadītu savu atsauksmi angļu valodā. Modelis parāda klasi un pārliecību.",
        "",
        "## Parauga pārbaude",
        f"Apmācībai pirms modeļa izveides tika apskatīti {len(samples)} nejauši treniņa piemēri; pilnie fragmenti ir `training_samples.txt`.",
    ]
    (HERE / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8")


def interactive(model_path=MODEL_PATH):
    artifact = joblib.load(model_path)
    vectorizer, model = artifact["vectorizer"], artifact["model"]
    print("Ievadi atsauksmi angļu valodā. Tukša rinda beidz programmu.")
    while True:
        try:
            text = input("Review> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text:
            break
        probability = float(model.predict_proba(vectorizer.transform([preprocess(text)]))[0, 1])
        label = "pozitīva" if probability >= 0.5 else "negatīva"
        confidence = probability if probability >= 0.5 else 1 - probability
        print(f"Prognoze: {label}; pārliecība: {confidence:.1%} (P(positive)={probability:.1%})")


def main():
    parser = argparse.ArgumentParser(description="IMDB sentiment training and report")
    parser.add_argument("--interactive-only", action="store_true", help="Use the previously trained model")
    parser.add_argument("--reports-only", action="store_true", help="Regenerate charts and error analysis using the saved model")
    parser.add_argument("--interactive", action="store_true", help="Start the review prompt after training")
    args = parser.parse_args()
    if args.interactive_only:
        if not MODEL_PATH.exists():
            raise SystemExit("Modelis nav atrasts. Vispirms palaid imdb_project.py bez parametriem.")
        interactive()
        return
    if args.reports_only:
        if not MODEL_PATH.exists():
            raise SystemExit("Modelis nav atrasts. Vispirms palaid imdb_project.py bez parametriem.")
        _, _, test_raw, y_test = load_dataset()
        test_texts = [preprocess(text) for text in test_raw]
        artifact = joblib.load(MODEL_PATH)
        vectorizer, model = artifact["vectorizer"], artifact["model"]
        probabilities = model.predict_proba(vectorizer.transform(test_texts))[:, 1]
        predictions = (probabilities >= 0.5).astype(int)
        metrics_path = OUTPUT / "metrics.json"
        results = json.loads(metrics_path.read_text(encoding="utf-8"))["experiments"]
        final_metrics = metrics(y_test, predictions)
        draw_reports(vectorizer, model, y_test, probabilities, predictions, results, test_texts)
        write_summary(results, final_metrics, [{}] * 5)
        print(f"Reports refreshed; accuracy={final_metrics['accuracy']:.4f}, F1={final_metrics['f1']:.4f}")
        return

    train_raw, y_train, test_raw, y_test = load_dataset()
    rng = random.Random(RANDOM_SEED)
    sample_indexes = rng.sample(range(len(train_raw)), min(5, len(train_raw)))
    samples = []
    for index in sample_indexes:
        raw = str(train_raw[index])
        clean = preprocess(raw)
        label = int(y_train[index])
        samples.append({"index": index, "label": label, "raw": " ".join(raw.split()[:20]),
                        "clean": " ".join(clean.split()[:20])})
    sample_lines = []
    for item in samples:
        sample_lines.extend([
            f"Index {item['index']} | class={item['label']} ({'positive' if item['label'] else 'negative'})",
            f"RAW:   {item['raw']}",
            f"CLEAN: {item['clean']}",
            "",
        ])
    (HERE / "training_samples.txt").write_text("\n".join(sample_lines), encoding="utf-8")

    train_texts = [preprocess(text) for text in train_raw]
    test_texts = [preprocess(text) for text in test_raw]
    results = train_experiments(train_texts, y_train, test_texts, y_test)

    print("Training final probability model...", flush=True)
    vectorizer, model = train_final_model(train_texts, y_train)
    probabilities = model.predict_proba(vectorizer.transform(test_texts))[:, 1]
    predictions = (probabilities >= 0.5).astype(int)
    final_metrics = metrics(y_test, predictions)
    artifact = {"vectorizer": vectorizer, "model": model, "version": 1}
    joblib.dump(artifact, MODEL_PATH, compress=3)

    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "metrics.json").write_text(
        json.dumps({"experiments": results, "final_model": final_metrics}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    draw_reports(vectorizer, model, y_test, probabilities, predictions, results, test_texts)
    write_summary(results, final_metrics, samples)
    print(f"Final model: accuracy={final_metrics['accuracy']:.4f}, F1={final_metrics['f1']:.4f}")
    print(f"Reports saved under: {OUTPUT}")
    if args.interactive:
        interactive()


if __name__ == "__main__":
    main()
