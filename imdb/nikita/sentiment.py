"""IMDB filmu atsauksmju sentimenta klasifikators — Nikita Kotovs.

Palaišana (no repozitorija saknes vai no šīs mapes):

    python imdb/nikita/sentiment.py            # visi eksperimenti + grafiskā atskaite report/
    python imdb/nikita/sentiment.py --quick    # ātrā pārbaude ar 5000 atsauksmēm
    python imdb/nikita/interactive.py          # ieraksti savu atsauksmi un redzi prognozi

Darba gaita:
  1. teksta attīrīšana (HTML tagi, atstarpes, mazie burti) un dažu ierakstu izpēte;
  2. bāzes modelis: TF-IDF (tikai vārdi) + loģistiskā regresija;
  3. eksperimenti: n-grammas, vārdnīcas izmērs / min_df, stop-vārdi, noliegumu apstrāde, NB pret LR pret SVM, NB-SVM;
  4. kļūdu analīze un interaktīvā pārbaude.
Parametrus izvēlas pēc VALIDĀCIJAS kopas (20 % no treniņa); testa kopa tiek lietota tikai gala skaitļiem.
"""
import argparse
import html
import json
import random
import re
import sys
import time
from pathlib import Path

import numpy as np
from scipy import sparse
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, CountVectorizer, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))           # mape imdb/, kur ir load_data.py
from load_data import get_imdb_data  # noqa: E402

SEED = 42
REPORT_DIR = HERE / "report"
MAX_INPUT_CHARS = 20_000                       # interaktīvajā režīmā garāku tekstu apgriež

# ---------------------------------------------------------------------------
# 1. solis: teksta attīrīšana
# ---------------------------------------------------------------------------

TAG_RE = re.compile(r"<[^>]{0,200}>")          # ierobežots garums: nav katastrofālas atkāpšanās
SPACE_RE = re.compile(r"\s+")
NEGATIONS = {"not", "no", "never", "nothing", "nobody", "none", "nor", "neither", "cannot", "without"}
NEG_STOP_RE = re.compile(r"[.,!?;:()]")
TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?|[.,!?;:()]")

# Stop-vārdi BEZ noliegumiem: "not", "no", "never" sentimentam ir ļoti svarīgi
STOP_WORDS_KEEP_NEG = sorted(set(ENGLISH_STOP_WORDS) - NEGATIONS - {"nowhere", "cant", "couldnt"})


def clean_text(text):
    """HTML entītijas -> simboli, tagi (<br />) -> atstarpe, mazie burti, viena atstarpe."""
    text = html.unescape(str(text))
    text = TAG_RE.sub(" ", text)
    text = text.lower().replace("n't", " not")
    return SPACE_RE.sub(" ", text).strip()


def mark_negations(text):
    """Pēc nolieguma vārda nākamajiem (līdz 3) vārdiem pieliek priedēkli neg_, līdz pieturzīmei.

    "not good at all." -> "not neg_good neg_at neg_all ."  Tad "good" un "neg_good" ir dažādas pazīmes.
    """
    out, left = [], 0
    for token in TOKEN_RE.findall(text):
        if NEG_STOP_RE.fullmatch(token):
            left = 0
            out.append(token)
        elif token in NEGATIONS:
            left = 3
            out.append(token)
        elif left:
            out.append("neg_" + token)
            left -= 1
        else:
            out.append(token)
    return " ".join(out)


def clean_with_negations(text):
    return mark_negations(clean_text(text))


# ---------------------------------------------------------------------------
# NB-SVM (Wang & Manning, 2012): Naive Bayes svari + loģistiskā regresija
# ---------------------------------------------------------------------------

class NBLogisticRegression(BaseEstimator, ClassifierMixin):
    """Katru pazīmi pareizina ar Naive Bayes log-attiecību r = log(p/q), tad trenē loģistisko regresiju.

    Tā NB "zināšanas" par to, kurš vārds ir pozitīvs, apvienojas ar LR spēju nosvērt pazīmes kopā.
    """

    def __init__(self, C=4.0, alpha=1.0):
        self.C = C
        self.alpha = alpha

    def fit(self, X, y):
        y = np.asarray(y)
        p = self.alpha + X[y == 1].sum(axis=0)
        q = self.alpha + X[y == 0].sum(axis=0)
        self.r_ = np.asarray(np.log((p / p.sum()) / (q / q.sum()))).ravel()
        self.lr_ = LogisticRegression(C=self.C, max_iter=2000, random_state=SEED)
        self.lr_.fit(X.multiply(self.r_).tocsr(), y)
        self.classes_ = self.lr_.classes_
        return self

    def _scaled(self, X):
        return sparse.csr_matrix(X.multiply(self.r_))

    def predict(self, X):
        return self.lr_.predict(self._scaled(X))

    def predict_proba(self, X):
        return self.lr_.predict_proba(self._scaled(X))

    def decision_function(self, X):
        return self.lr_.decision_function(self._scaled(X))

    @property
    def coef_(self):
        """Efektīvais svars katrai pazīmei (LR svars × NB attiecība)."""
        return self.lr_.coef_ * self.r_


# ---------------------------------------------------------------------------
# Eksperimenti
# ---------------------------------------------------------------------------

def lr(C=1.0):
    return LogisticRegression(C=C, max_iter=2000, random_state=SEED)


# (id, nosaukums, ko maina, priekšapstrāde, vektorizators, klasifikators)
EXPERIMENTS = [
    ("E0", "Bāze: TF-IDF vārdi + LR", "ngram (1,1), max_features 20000",
     clean_text, lambda: TfidfVectorizer(max_features=20000), lambda: lr()),
    ("E1", "+ bigrammas", "ngram (1,2)",
     clean_text, lambda: TfidfVectorizer(ngram_range=(1, 2), max_features=20000), lambda: lr()),
    ("E2a", "bigrammas, 5000 vārdi", "max_features 5000",
     clean_text, lambda: TfidfVectorizer(ngram_range=(1, 2), max_features=5000), lambda: lr()),
    ("E2b", "bigrammas, 50000 vārdi", "max_features 50000",
     clean_text, lambda: TfidfVectorizer(ngram_range=(1, 2), max_features=50000), lambda: lr()),
    ("E2c", "bigrammas, visa vārdnīca, min_df=2", "max_features None, min_df 2, sublinear_tf",
     clean_text, lambda: TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True), lambda: lr()),
    ("E3a", "stop_words='english'", "izmet arī not/no/never",
     clean_text, lambda: TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                                         stop_words="english"), lambda: lr()),
    ("E3b", "stop-vārdi bez noliegumiem", "not/no/never paliek",
     clean_text, lambda: TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                                         stop_words=STOP_WORDS_KEEP_NEG), lambda: lr()),
    ("E4", "noliegumu apstrāde neg_", "not good -> not neg_good",
     clean_with_negations, lambda: TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                                                   token_pattern=r"[^ ]+"), lambda: lr()),
    ("E5a", "Naive Bayes", "MultinomialNB, skaiti",
     clean_text, lambda: CountVectorizer(ngram_range=(1, 2), min_df=2), lambda: MultinomialNB(alpha=0.5)),
    ("E5b", "Lineārais SVM", "LinearSVC",
     clean_text, lambda: TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True),
     lambda: LinearSVC(C=0.5, random_state=SEED)),
    ("E6", "LR, C=10, (1,3)-grammas", "regularizācijas un n-grammu skaņošana",
     clean_text, lambda: TfidfVectorizer(ngram_range=(1, 3), min_df=2, sublinear_tf=True), lambda: lr(C=10)),
    ("E7", "NB-SVM, (1,3)-grammas", "NB log-attiecība × LR, binārie skaiti",
     clean_text, lambda: CountVectorizer(ngram_range=(1, 3), min_df=2, binary=True),
     lambda: NBLogisticRegression(C=4.0)),
]


def build_pipeline(experiment):
    _, _, _, prep, make_vec, make_clf = experiment
    return Pipeline([("vec", make_vec()), ("clf", make_clf())]), prep


def scores(y_true, y_pred):
    return {"accuracy": accuracy_score(y_true, y_pred), "f1": f1_score(y_true, y_pred)}


def run_experiments(tr_x, tr_y, va_x, va_y, log=print):
    """Katru eksperimentu trenē uz treniņa daļas un mēra uz validācijas daļas."""
    results = []
    cache = {}
    for exp in EXPERIMENTS:
        started = time.time()
        pipe, prep = build_pipeline(exp)
        if prep not in cache:
            cache[prep] = ([prep(t) for t in tr_x], [prep(t) for t in va_x])
        a, b = cache[prep]
        pipe.fit(a, tr_y)
        s = scores(va_y, pipe.predict(b))
        n_feat = len(pipe.named_steps["vec"].vocabulary_)
        results.append({"id": exp[0], "name": exp[1], "change": exp[2], "features": n_feat,
                        "val_accuracy": s["accuracy"], "val_f1": s["f1"], "seconds": time.time() - started})
        log(f"  {exp[0]:<4} {exp[1]:<40} acc={s['accuracy']:.4f}  F1={s['f1']:.4f}  "
            f"pazīmes={n_feat:>7}  {time.time() - started:5.1f}s")
    return results


# ---------------------------------------------------------------------------
# Labākais modelis, skaidrojumi
# ---------------------------------------------------------------------------

class SentimentModel:
    """Gatavs modelis: priekšapstrāde + vektorizators + klasifikators."""

    def __init__(self, experiment):
        self.experiment = experiment
        self.pipe, self.prep = build_pipeline(experiment)

    def fit(self, texts, labels):
        self.pipe.fit([self.prep(t) for t in texts], labels)
        return self

    def predict_proba(self, texts):
        """Pozitīvās klases varbūtība katram tekstam."""
        texts = [self.prep(str(t)[:MAX_INPUT_CHARS]) for t in texts]
        if hasattr(self.pipe.named_steps["clf"], "predict_proba"):
            return self.pipe.predict_proba(texts)[:, 1]
        # LinearSVC nedod varbūtības: attālumu līdz robežai pārvērš ar sigmoīdu (aptuvena pārliecība)
        return 1.0 / (1.0 + np.exp(-2.0 * self.pipe.decision_function(texts)))

    def predict(self, texts):
        return (self.predict_proba(texts) >= 0.5).astype(int)

    def weights(self):
        """(pazīmju nosaukumi, efektīvie svari)."""
        names = self.pipe.named_steps["vec"].get_feature_names_out()
        coef = np.asarray(self.pipe.named_steps["clf"].coef_).ravel()
        return names, coef

    def word_contributions(self, text):
        """Katram vārdam tekstā — tā unigrammas svars (pozitīvs = uz pozitīvo pusi)."""
        vocab = self.pipe.named_steps["vec"].vocabulary_
        coef = np.asarray(self.pipe.named_steps["clf"].coef_).ravel()
        out = []
        for word in re.findall(r"\S+", clean_text(text)):
            key = re.sub(r"[^a-z0-9']", "", word)
            out.append((word, float(coef[vocab[key]]) if key in vocab else 0.0))
        return out


def best_experiment(results):
    best = max(results, key=lambda r: (r["val_accuracy"], r["val_f1"]))
    return next(e for e in EXPERIMENTS if e[0] == best["id"]), best


def confident_errors(probs, labels, texts, k=3):
    """k testa atsauksmes, kurās modelis kļūdījās ar vislielāko pārliecību."""
    probs, labels = np.asarray(probs), np.asarray(labels)
    pred = (probs >= 0.5).astype(int)
    wrong = np.flatnonzero(pred != labels)
    conf = np.where(pred[wrong] == 1, probs[wrong], 1 - probs[wrong])
    order = wrong[np.argsort(-conf)][:k]
    return [{"index": int(i), "label": int(labels[i]), "prob_positive": float(probs[i]),
             "text": texts[i]} for i in order]


# ---------------------------------------------------------------------------
# Galvenā programma
# ---------------------------------------------------------------------------

def explore(texts, labels, n=4):
    print("\n=== 1. solis: daži nejauši treniņa ieraksti ===")
    rng = random.Random(SEED)
    for i in rng.sample(range(len(texts)), n):
        print(f"[{'POZ' if labels[i] else 'NEG'}] neapstrādāts: {texts[i][:160]!r}")
        print(f"      attīrīts:     {clean_text(texts[i])[:160]!r}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quick", action="store_true", help="tikai 5000 treniņa/testa atsauksmes (pārbaudei)")
    parser.add_argument("--no-report", action="store_true", help="neveidot grafikus")
    args = parser.parse_args(argv)

    train_x, train_y, test_x, test_y = get_imdb_data()
    if args.quick:
        rng = random.Random(SEED)
        tr_idx, te_idx = rng.sample(range(len(train_x)), 5000), rng.sample(range(len(test_x)), 5000)
        train_x, train_y = [train_x[i] for i in tr_idx], [train_y[i] for i in tr_idx]
        test_x, test_y = [test_x[i] for i in te_idx], [test_y[i] for i in te_idx]
    print(f"Treniņš: {len(train_x)}, tests: {len(test_x)}, pozitīvo daļa treniņā: {np.mean(train_y):.2f}")
    explore(train_x, train_y)

    tr_x, va_x, tr_y, va_y = train_test_split(train_x, train_y, test_size=0.2, random_state=SEED,
                                              stratify=train_y)
    print(f"\n=== 2.–3. solis: eksperimenti (treniņš {len(tr_x)}, validācija {len(va_x)}) ===")
    results = run_experiments(tr_x, tr_y, va_x, va_y)

    exp, best = best_experiment(results)
    print(f"\nLabākais pēc validācijas: {exp[0]} {exp[1]}. Pārtrenē uz visiem {len(train_x)} treniņa ierakstiem.")

    # Gala vērtējums testa kopā: bāze un labākais (tikai šeit tiek lietota testa kopa)
    final = {}
    for e in (EXPERIMENTS[0], EXPERIMENTS[1], exp):
        model = SentimentModel(e).fit(train_x, train_y)
        probs = model.predict_proba(test_x)
        final[e[0]] = {"name": e[1], **scores(test_y, (probs >= 0.5).astype(int))}
        print(f"  TESTS {e[0]:<4} {e[1]:<40} acc={final[e[0]]['accuracy']:.4f}  F1={final[e[0]]['f1']:.4f}")
    # pēdējais modelis ciklā ir labākais
    errors = confident_errors(probs, test_y, test_x)
    print("\n=== 4. solis: 3 kļūdas ar vislielāko pārliecību ===")
    for err in errors:
        print(f"  #{err['index']}: īstā klase {err['label']}, P(poz)={err['prob_positive']:.3f}: "
              f"{clean_text(err['text'])[:200]}...")

    summary = {"quick": args.quick, "experiments": results, "best": best, "test": final,
               "errors": [{**e, "text": clean_text(e["text"])} for e in errors],
               "confusion": confusion_matrix(test_y, (probs >= 0.5).astype(int)).tolist()}
    if not args.no_report:
        import report
        REPORT_DIR.mkdir(exist_ok=True)
        report.build(model, results, final, test_x, test_y, probs, errors, REPORT_DIR, quick=args.quick)
        (REPORT_DIR / "results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1),
                                                encoding="utf-8")
        print(f"\nAtskaite: {REPORT_DIR / 'report.html'}")
    return summary


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    main()
