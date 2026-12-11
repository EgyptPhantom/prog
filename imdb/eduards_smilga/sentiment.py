"""IMDB klasifikators: apmācība, validācija un neatkarīga testa atskaite."""

import html
import json
import os
import random
import re
import sys
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import load_data
from load_data import get_imdb_data

REPORT = HERE / "report"
MODEL = HERE / "model.joblib"
SEED = 42
CLASSES = ("Negatīva", "Pozitīva")
NEGATIONS = {"no", "not", "never", "nor", "neither", "none", "nothing", "nowhere",
             "nobody", "cannot", "without", "hardly", "barely", "scarcely"}
TOKEN = r"(?u)\b\w\w+\b"


def fetch_data():
    # Ja ir kopīgā kešatmiņa, lasām to. Pirmās lejupielādes failus glabājam savā mapē.
    if not Path(load_data.DATA_PATH).exists():
        load_data.DATA_DIR = str(HERE / "data")
        load_data.DATA_PATH = str(HERE / "data" / "imdb.parquet")
        os.environ.setdefault("HF_HOME", str(HERE / "data" / "huggingface"))
    return get_imdb_data()


def clean_text(text):
    text = re.sub(r"<[^>]+>", " ", html.unescape(text)).lower().replace("’", "'")
    # Vienādojam noliegumus pirms tokenizācijas: "wasn't" kļūst par "was not".
    text = text.replace("won't", "will not").replace("can't", "can not")
    text = re.sub(r"n\x27t\b", " not", text)
    return " ".join(text.split())


def config(name, **changes):
    return dict({"name": name, "ngram": 2, "features": 50000, "df": 1, "stop": "bez",
                 "classifier": "LR", "sublinear": False, "C": 1.0, "nb_weight": False}, **changes)


def experiments():
    trials = [config("Baseline", ngram=1, features=None), config("+Bigrammas", features=None)]
    trials += [config(f"{k//1000}k · df{df}", features=k, df=df)
               for k in (5000, 20000, 50000) for df in (1, 5)]
    trials += [config("Stop · English", stop="english"),
               config("Stop · ar noliegumiem", stop="saglabāt"),
               config("MultinomialNB", classifier="NB"), config("LinearSVC", classifier="SVC")]
    for c in (0.5, 2, 8):
        for weighted in (False, True):
            prefix = "NB-TF-IDF" if weighted else "TF-IDF"
            trials.append(config(f"{prefix} · C={c:g}", features=None, df=2,
                                 sublinear=True, C=c, nb_weight=weighted))
    return trials


def vectorizer(cfg):
    stop = {"bez": None, "english": "english",
            "saglabāt": sorted(ENGLISH_STOP_WORDS - NEGATIONS)}[cfg["stop"]]
    return TfidfVectorizer(ngram_range=(1, cfg["ngram"]), max_features=cfg["features"],
                           min_df=cfg["df"], stop_words=stop, sublinear_tf=cfg["sublinear"],
                           lowercase=False, token_pattern=TOKEN)


def fit_classifier(cfg, x, y, calibrate=False):
    ratio = None
    if cfg["nb_weight"]:
        # Papildu NB svars: cik bieži pazīme sastopama pozitīvos un negatīvos dokumentos.
        def frequency(label):
            subset = x[y == label]
            return (1 + np.bincount(subset.indices, minlength=x.shape[1])) / (1 + subset.shape[0])
        ratio = np.log(frequency(1) / frequency(0))
        x = x.multiply(ratio).tocsr()
    if cfg["classifier"] == "NB":
        estimator = MultinomialNB()
    elif cfg["classifier"] == "SVC":
        estimator = LinearSVC(C=cfg["C"], random_state=SEED)
        if calibrate:
            estimator = CalibratedClassifierCV(estimator, cv=3, ensemble=False)
    else:
        estimator = LogisticRegression(C=cfg["C"], solver="liblinear", max_iter=500,
                                       random_state=SEED)
    estimator.fit(x, y)
    return estimator, ratio


def apply_weights(x, ratio):
    return x if ratio is None else x.multiply(ratio).tocsr()


def metrics(y, predicted):
    return {"accuracy": float(accuracy_score(y, predicted)), "f1": float(f1_score(y, predicted))}


def validate(texts, labels):
    a, b = train_test_split(np.arange(len(labels)), test_size=0.2, stratify=labels,
                            random_state=SEED)
    rows = []
    # Vienādas vārdnīcas iemācāmies vienreiz; laika ailē katram ieskaitām arī TF-IDF.
    groups = {}
    for cfg in experiments():
        key = tuple(cfg[k] for k in ("ngram", "features", "df", "stop", "sublinear"))
        groups.setdefault(key, []).append(cfg)
    for configs in groups.values():
        start = perf_counter()
        vec = vectorizer(configs[0])
        x = vec.fit_transform(texts[i] for i in a)
        v = vec.transform(texts[i] for i in b)
        vector_seconds = perf_counter() - start
        for cfg in configs:
            start = perf_counter()
            est, ratio = fit_classifier(cfg, x, labels[a])
            scores = metrics(labels[b], est.predict(apply_weights(v, ratio)))
            seconds = round(vector_seconds + perf_counter() - start, 3)
            rows.append(dict(config=cfg, seconds=seconds, **scores))

    order = {c["name"]: i for i, c in enumerate(experiments())}
    rows.sort(key=lambda row: order[row["config"]["name"]])
    print("Validācija · eksperiments      Accuracy   F1 (+)  Laiks (s)")
    for r in rows:
        print(f"{r['config']['name']:<29} {r['accuracy']:.4f}  {r['f1']:.4f}  {r['seconds']:7.2f}")
    return rows


def fit_model(cfg, texts, labels):
    vec = vectorizer(cfg)
    x = vec.fit_transform(texts)
    est, ratio = fit_classifier(cfg, x, labels, calibrate=True)
    return {"vectorizer": vec, "estimator": est, "ratio": ratio, "config": cfg}


def matrix(model, cleaned):
    return apply_weights(model["vectorizer"].transform(cleaned), model["ratio"])


def atomic_save(model):
    # Saglabāto failu aizstājam tikai pēc sekmīgas ierakstīšanas.
    from tempfile import NamedTemporaryFile
    with NamedTemporaryFile(dir=HERE, suffix=".joblib", delete=False) as tmp:
        path = Path(tmp.name)
    try:
        joblib.dump(model, path, compress=3)
        path.replace(MODEL)
    finally:
        path.unlink(missing_ok=True)


def best(rows):
    return max(rows, key=lambda row: (row["accuracy"], row["f1"]))


def recover_model():
    train, labels, _, _ = fetch_data()
    texts = list(map(clean_text, train))
    labels = np.asarray(labels)
    results = REPORT / "results.json"
    if results.exists():
        cfg = json.loads(results.read_text(encoding="utf-8"))["selected"]
    else:
        cfg = best(validate(texts, labels))["config"]
    model = fit_model(cfg, texts, labels)
    atomic_save(model)
    return model


def coefficients(model):
    est = model["estimator"]
    if isinstance(est, CalibratedClassifierCV):
        est = est.calibrated_classifiers_[0].estimator
    if isinstance(est, MultinomialNB):
        weights = est.feature_log_prob_[1] - est.feature_log_prob_[0]
    else:
        weights = est.coef_[0]
    return weights if model["ratio"] is None else weights * model["ratio"]


def evaluate(model, texts, labels):
    prob = model["estimator"].predict_proba(matrix(model, texts))
    pred = model["estimator"].classes_[prob.argmax(axis=1)]
    return prob, pred, metrics(labels, pred)


def figures(tuned, rows, y, pred, prob, test_texts):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns
    from sklearn.metrics import (precision_recall_curve, roc_curve,
                                 average_precision_score, roc_auc_score)

    sns.set_theme(style="whitegrid", context="notebook")
    green, red, blue = "#157451", "#b43a37", "#31598a"

    def save(fig, name):
        fig.tight_layout()
        fig.savefig(REPORT / name, dpi=135, bbox_inches="tight")
        plt.close(fig)

    names = tuned["vectorizer"].get_feature_names_out()
    weights = coefficients(tuned)
    order = np.argsort(weights)
    fig, axes = plt.subplots(1, 2, figsize=(10, 6.5))
    for ax, ix, title, color in zip(axes, (order[:15], order[-15:][::-1]),
                                    ("Negatīva noskaņa", "Pozitīva noskaņa"), (red, green)):
        ax.barh(names[ix], weights[ix], color=color)
        ax.invert_yaxis()
        ax.set(title=title, xlabel="Pazīmes koeficients")
    fig.suptitle("Tuned modeļa spēcīgākās 15 + 15 pazīmes")
    save(fig, "top_words.png")

    cm = confusion_matrix(y, pred, labels=[0, 1])
    fig, ax = plt.subplots(figsize=(5, 4))
    tags = np.array([["TN", "FP"], ["FN", "TP"]])
    annot = [[f"{tags[i,j]}\n{cm[i,j]:,}".replace(",", " ") for j in range(2)] for i in range(2)]
    sns.heatmap(cm, annot=annot, fmt="", cmap="Blues", cbar=False, ax=ax,
                xticklabels=CLASSES, yticklabels=CLASSES)
    ax.set(title="Gala modeļa kļūdu matrica", xlabel="Prognoze", ylabel="Īstā klase")
    save(fig, "confusion_matrix.png")

    fig, ax = plt.subplots(figsize=(10, 8))
    positions = np.arange(len(rows))
    for key, offset, color in (("accuracy", -0.19, blue), ("f1", 0.19, green)):
        scores = [100 * row[key] for row in rows]
        bars = ax.barh(positions + offset, scores, height=0.36, label=key.upper(), color=color)
        ax.bar_label(bars, fmt="%.2f", padding=3, fontsize=7)
    ax.set_yticks(positions, [("Tuned · " if row["config"] == tuned["config"] else "") +
                                    row["config"]["name"] for row in rows], fontsize=9)
    ax.invert_yaxis()
    ax.set(xlim=(0, 103), xlabel="Rezultāts (%)", title="Eksperimenti vienā un tajā pašā validācijas kopā")
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1))
    save(fig, "experiments.png")

    fig, ax = plt.subplots(figsize=(7, 4))
    confidence = prob.max(axis=1)
    for mask, label, color in ((pred == y, "Pareizas", green), (pred != y, "Kļūdainas", red)):
        ax.hist(confidence[mask], bins=np.linspace(0.5, 1, 21), label=label, alpha=0.68, color=color)
    ax.set(title="Gala modeļa pārliecība testa kopā", xlabel="Izvēlētās klases varbūtība",
           ylabel="Atsauksmju skaits")
    ax.legend()
    save(fig, "confidence_hist.png")

    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 4.3))
    positive = prob[:, 1]
    fpr, tpr, _ = roc_curve(y, positive)
    precision, recall, _ = precision_recall_curve(y, positive)
    left.plot(fpr, tpr, color=blue, label=f"AUC = {roc_auc_score(y, positive):.3f}")
    left.plot([0, 1], [0, 1], linestyle=":", color="gray")
    right.step(recall, precision, where="post", color=green,
               label=f"AP = {average_precision_score(y, positive):.3f}")
    left.legend()
    right.legend()
    left.set(title="ROC līkne", xlabel="Kļūdaini pozitīvo īpatsvars", ylabel="Jutība")
    right.set(title="Precīzija un jutība", xlabel="Jutība", ylabel="Precīzija")
    save(fig, "roc_pr.png")

    lengths = np.array([len(t.split()) for t in test_texts])
    bins = (0, 100, 200, 400, np.inf)
    groups = []
    for low, high in zip(bins, bins[1:]):
        mask = (lengths >= low) & (lengths < high)
        groups.append({"range": f"{low}–{int(high)-1}" if np.isfinite(high) else "400+",
                       "count": int(mask.sum()), "accuracy": float((pred[mask] == y[mask]).mean())})
    fig, ax = plt.subplots(figsize=(7, 4))
    bars = ax.bar([g["range"] for g in groups], [100*g["accuracy"] for g in groups], color=blue)
    ax.bar_label(bars, labels=[f"{100*g['accuracy']:.1f}%\nn={g['count']}" for g in groups], fontsize=9)
    ax.set(ylim=(0, 106), xlabel="Vārdu skaits pēc attīrīšanas", ylabel="Accuracy (%)",
           title="Precizitāte dažāda garuma testa atsauksmēs")
    save(fig, "length_effect.png")
    return {"matrix": cm.tolist(), "roc_auc": float(roc_auc_score(y, positive)),
            "average_precision": float(average_precision_score(y, positive)), "length_groups": groups}


STYLE = """body{font:17px/1.55 system-ui,sans-serif;color:#1b292e;background:#fafbf8;
max-width:980px;margin:auto;padding:2rem 1rem 5rem}h1,h2{line-height:1.2}
h2{margin-top:2.2rem}table{border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td{border-bottom:1px solid #c9d2cd;padding:.35rem .8rem;text-align:right}
th:first-child,td:first-child{text-align:left}figure{margin:1.5rem 0}img{max-width:100%;
height:auto}blockquote{border-left:4px solid #82948c;margin-left:0;padding-left:1rem}
a{color:#145c63}mark{color:#162222;border-radius:2px}.scroll{overflow-x:auto}"""


def html_page(title, body):
    return (f'<!doctype html><html lang="lv"><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>{title}</title><style>{STYLE}'
            f'</style><main><h1>{title}</h1>{body}</main></html>')


def xray(model, texts, labels, pred, confidence):
    vec = model["vectorizer"]
    weights = coefficients(model)
    names = vec.get_feature_names_out()
    stops = vec.get_stop_words() or set()
    parts = ['<p>Zaļš vārds virza lēmumu uz pozitīvo klasi, sarkans uz negatīvo. '
             'Intensitāte rāda ieguldījumu attiecībā pret lielāko šajā atsauksmē. '
             'Bigrammas ieguldījumu abi vārdi dala uz pusēm. Neitrāls fons nozīmē nulli.</p>']
    for i in random.Random(SEED).sample(range(len(texts)), 5):
        text = texts[i]
        matches = list(re.finditer(r"(?u)\b\w+\b", text))
        tokens = [m.group() for m in matches]
        active = [j for j, t in enumerate(tokens) if len(t) >= 2 and t not in stops]
        positions = {}
        for k, j in enumerate(active):
            positions.setdefault(tokens[j], []).append((j,))
            if k:
                prev = active[k-1]
                positions.setdefault(tokens[prev] + " " + tokens[j], []).append((prev, j))
        contributions = np.zeros(len(matches))
        row = vec.transform([text]).tocsr()
        for col, value in zip(row.indices, row.data):
            hits = positions[names[col]]
            share = value * weights[col] / (len(hits) * len(hits[0]))
            for hit in hits:
                for j in hit:
                    contributions[j] += share
        scale = max(abs(contributions), default=0) or 1
        parts.append(f'<h2>Testa atsauksme #{i}</h2><p>Īstā klase: {CLASSES[labels[i]]}. '
                     f'Prognoze: {CLASSES[pred[i]]} ({confidence[i]:.1%}).</p><p lang="en">')
        pos = 0
        for match, value in zip(matches, contributions):
            color = "44,165,99" if value >= 0 else "210,66,61"
            parts.append(html.escape(text[pos:match.start()]) +
                         f'<mark style="background:rgba({color},{0.7*abs(value)/scale:.3f})" '
                         f'title="{value:+.4f}">{html.escape(match.group())}</mark>')
            pos = match.end()
        parts.append(html.escape(text[pos:]) + "</p>")
    (REPORT / "xray.html").write_text(html_page("Piecu atsauksmju teksta rentgens", "".join(parts)),
                                      encoding="utf-8")


# Manuāli izlasīto atsauksmju piezīmes ir piesaistītas stabilam testa rindas numuram.
ERROR_NOTES = {
    18147: ("However, there is a fine line between plain awful and absolutely hilarious "
            "and believe me this film is the latter.",
            "Autors piekrīt, ka tēlojums un sižets ir slikti, bet tieši tāpēc filma viņu "
            "uzjautrina. Vairākkārtējās negatīvās frāzes aizēno secinājumu, ka skatīties bija vērts."),
    12061: ("I give it 9.5/10. Rent it today!",
            "Atsauksmē ir gan tiešas uzslavas aktieriem, gan vērtējums 9,5/10. Tie saskan ar "
            "modeļa pozitīvo prognozi. Iespējama neatbilstība starp tekstu un datu kopas negatīvo "
            "etiķeti. Tās izcelsmi no teksta vien noteikt nevar."),
    7109: ("The cinematography is excellent too, probably the best ever. This movie was great; "
           "and I have the brain capacity of an earth worm.",
           "Noslēguma pašizsmiekls maina iepriekšējo pārspīlēto uzslavu nozīmi. Vārdu un "
           "bigrammu modelis saskaita uzslavas, taču nesasaista tās ar ironisko pēdējo teikumu."),
}


def error_examples(model, texts, labels, pred, confidence):
    wrong = np.flatnonzero(pred != labels)
    top = wrong[np.argsort(-confidence[wrong], kind="stable")[:3]]
    vec = model["vectorizer"]
    weights = coefficients(model)
    names = vec.get_feature_names_out()
    errors = []
    for index in top:
        row = vec.transform([texts[index]]).tocsr()
        signed = weights[row.indices] * row.data * (1 if pred[index] else -1)
        evidence = names[row.indices[np.argsort(signed)[-4:][::-1]]].tolist()
        fragment, note = ERROR_NOTES.get(int(index), ("", ""))
        if not fragment:
            fragment = texts[index][:600]
        if not note:
            note = ("Modeļa izvēlēto klasi visvairāk atbalsta pazīmes "
                    + ", ".join(evidence) + ". To kopējais svars pārsniedz pretējās klases signālus.")
        errors.append(dict(index=int(index), actual=CLASSES[labels[index]], predicted=CLASSES[pred[index]],
                           confidence=float(confidence[index]), excerpt=fragment,
                           explanation=note, evidence=evidence))
    return errors


def assessment(results):
    rows = {r["config"]["name"]: 100*r["accuracy"] for r in results["validation"]}
    return [
        f"Validācijā vienvārdu Baseline sasniedza {rows['Baseline']:.2f}%, bet, pievienojot "
        f"bigrammas bez vārdnīcas limita, precizitāte bija {rows['+Bigrammas']:.2f}%.",
        f"Ar min_df=1 vārdnīcas palielināšana no 5000 līdz 50 000 pazīmēm mainīja "
        f"validācijas precizitāti no {rows['5k · df1']:.2f}% uz {rows['50k · df1']:.2f}%.",
        f"Standarta stop-vārdu saraksts deva {rows['Stop · English']:.2f}%, bet noliegumu "
        f"saglabāšana deva {rows['Stop · ar noliegumiem']:.2f}%.",
        f"Pēc atlases gala modeļa precizitāte uz neatkarīgā testa bija "
        f"{results['test']['selected']['accuracy']:.2%}, pozitīvās klases F1 bija "
        f"{results['test']['selected']['f1']:.4f}."
    ]


def write_report(results):
    errors = results["errors"]
    markdown = ["# Trīs pārliecinātākās kļūdas testa kopā\n"]
    error_html = []
    for e in errors:
        title = f"Atsauksme #{e['index']} · {e['confidence']:.2%}"
        decision = f"Īstā klase: {e['actual']}. Prognoze: {e['predicted']}."
        evidence = "Lielākie ieguldījumi prognozētās klases virzienā: " + ", ".join(e["evidence"]) + "."
        markdown.append(f"## {title}\n\n{decision}\n\n> {e['excerpt']}\n\n{e['explanation']}\n\n{evidence}\n")
        error_html.append(f"<h3>{title}</h3><p>{decision}</p><blockquote lang='en'>"
                          f"{html.escape(e['excerpt'])}</blockquote><p>{html.escape(e['explanation'])} "
                          f"{html.escape(evidence)}</p>")
    (REPORT / "errors.md").write_text("\n".join(markdown), encoding="utf-8")
    (REPORT / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    def table(rows):
        return ("<div class='scroll'><table><thead><tr><th>Eksperiments</th><th>Accuracy</th>"
                "<th>F1 (+)</th><th>Laiks (s)</th></tr></thead><tbody>" + "".join(
                    f"<tr><td>{html.escape(name)}</td><td>{r['accuracy']:.2%}</td>"
                    f"<td>{r['f1']:.4f}</td><td>{r['seconds']:.2f}</td></tr>" for name, r in rows)
                + "</tbody></table></div>")
    body = (f"<p>Eduards Smilga · IMDB · 50 000 atsauksmju</p><p>Gala modelis: "
            f"<strong>{html.escape(results['selected']['name'])}</strong>. "
            "20 000 atsauksmju izmantotas apmācībai un 5000 validācijai. "
            "Pēc izvēles modeļi pārapmācīti uz visām 25 000 treniņa atsauksmēm.</p>"
            "<h2>Neatkarīgais tests · 25 000 atsauksmju</h2>"
            + table([("Baseline", results["test"]["baseline"]), ("Tuned", results["test"]["tuned"])])
            + "<h2>Eksperimentu salīdzinājums validācijā</h2><p>Atlase pēc accuracy, vienāda "
              "rezultāta gadījumā pēc F1. Laiks ietver vektorizāciju, apmācību un vērtēšanu.</p>"
            + table([(r["config"]["name"], r) for r in results["validation"]]))
    if results["selected"] != results["tuned"]:
        body += "<h3>Validācijas uzvarētājs testā</h3>" + table([(results["selected"]["name"],
                                                                results["test"]["selected"])])
    for name, caption in (("experiments", "Eksperimentu rezultāti validācijas kopā"),
                          ("top_words", "Tuned modeļa koeficienti pirms reizināšanas ar TF-IDF"),
                          ("confusion_matrix", "Gala klasifikatora prognozes testa kopā"),
                          ("confidence_hist", "Pārliecība par izvēlēto klasi"),
                          ("roc_pr", "Rezultāti, mainot pozitīvās klases lēmuma slieksni"),
                          ("length_effect", "Testa kopas precizitāte pēc teksta garuma")):
        body += f'<figure><img src="{name}.png" alt="{caption}"><figcaption>{caption}</figcaption></figure>'
    body += ('<p><a href="xray.html">Atvērt piecu testa atsauksmju teksta rentgenu</a></p>'
             '<h2>Trīs pārliecinātākās kļūdas</h2>' + "".join(error_html) +
             '<h2>Secinājumi</h2><ul>' + "".join(f"<li>{p}</li>" for p in assessment(results)) + '</ul>')
    (REPORT / "report.html").write_text(html_page("Filmu atsauksmju sentimenta klasifikācija", body),
                                        encoding="utf-8")


def main():
    REPORT.mkdir(exist_ok=True)
    raw, train_y, test_raw, test_y = fetch_data()
    train_y, test_y = np.asarray(train_y), np.asarray(test_y)
    for i in random.Random(SEED).sample(range(len(raw)), 4):
        print(f"Treniņš #{i} · {CLASSES[train_y[i]]}: {raw[i][:250]}")
    texts = list(map(clean_text, raw))
    print("Salīdzinu modeļus uz treniņa datiem…", flush=True)
    rows = validate(texts, train_y)
    chosen = best(rows)["config"]
    tuned = best([r for r in rows if r["config"]["sublinear"]])["config"]
    results = dict(seed=SEED, split={"fit": 20000, "validation": 5000, "test": len(test_y)},
                   selected=chosen, tuned=tuned, validation=rows, test={})
    # Tikai tagad atveram testa tekstus vērtēšanai. Parametri jau ir fiksēti.
    test = list(map(clean_text, test_raw))
    tested = {}
    for key, cfg in (("baseline", rows[0]["config"]), ("tuned", tuned), ("selected", chosen)):
        if cfg["name"] not in tested:
            start = perf_counter()
            model = fit_model(cfg, texts, train_y)
            prob, pred, scores = evaluate(model, test, test_y)
            scores["seconds"] = round(perf_counter() - start, 3)
            tested[cfg["name"]] = (model, prob, pred, scores)
        results["test"][key] = tested[cfg["name"]][3]
        score = results["test"][key]
        print(f"Tests · {key}: accuracy={score['accuracy']:.4f}, F1={score['f1']:.4f}", flush=True)
    model, prob, pred, _ = tested[chosen["name"]]
    tuned_model = tested[tuned["name"]][0]
    atomic_save(model)
    results["errors"] = error_examples(model, test, test_y, pred, prob.max(axis=1))
    results.update(figures(tuned_model, rows, test_y, pred, prob, test))
    xray(model, test, test_y, pred, prob.max(axis=1))
    write_report(results)
    print("Atskaite:", REPORT / "report.html")


if __name__ == "__main__":
    main()
