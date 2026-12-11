import html
import re
import sys
import random
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.metrics import accuracy_score, f1_score, ConfusionMatrixDisplay
from sklearn.model_selection import train_test_split

MAPE = Path(__file__).resolve().parent
sys.path.insert(0, str(MAPE.parent))
from load_data import get_imdb_data


def clean_text(text):
    text = html.unescape(str(text))
    text = re.sub(r'<[^>]+>', ' ', text)
    return ' '.join(text.lower().split())


def modelis(parametri, algoritms, teksti, klases):
    v = TfidfVectorizer(**parametri, sublinear_tf=True)
    x = v.fit_transform(teksti)
    m = LogisticRegression(max_iter=1000, C=4) if algoritms == 'LR' else MultinomialNB()
    m.fit(x, klases)
    return v, m


def main():
    train, y_train, test, y_test = get_imdb_data()
    for i in random.Random(42).sample(range(len(train)), 4):
        print('Paraugs:', y_train[i], clean_text(train[i])[:220])
    train = [clean_text(t) for t in train]
    test = [clean_text(t) for t in test]
    a, b, ya, yb = train_test_split(train, y_train, test_size=0.2,
                                     random_state=42, stratify=y_train)
    varianti = [
        ('Baseline', dict(ngram_range=(1, 1), max_features=5000, min_df=2), 'LR'),
        ('Bigrams', dict(ngram_range=(1, 2), max_features=5000, min_df=2), 'LR'),
        ('Lielaka vardnica', dict(ngram_range=(1, 2), max_features=50000, min_df=2), 'LR'),
        ('Retie vardi', dict(ngram_range=(1, 2), max_features=50000, min_df=5), 'LR'),
        ('Naive Bayes', dict(ngram_range=(1, 2), max_features=50000, min_df=2), 'NB'),
    ]
    rezultati = []
    labakais = None
    max_f1 = -1
    for nos, params, alg in varianti:
        print('Trene:', nos, flush=True)
        v, m = modelis(params, alg, a, ya)
        val_f1 = f1_score(yb, m.predict(v.transform(b)))
        if val_f1 > max_f1:
            max_f1, labakais = val_f1, (nos, params, alg)
        v, m = modelis(params, alg, train, y_train)
        pred = m.predict(v.transform(test))
        rezultati.append({'Modelis': nos, 'Accuracy': accuracy_score(y_test, pred),
                           'F1': f1_score(y_test, pred), 'Validation F1': val_f1})
        print(rezultati[-1], flush=True)
    df = pd.DataFrame(rezultati)
    df.to_csv(MAPE / 'rezultati.csv', index=False)
    ax = df.plot(x='Modelis', y=['Accuracy', 'F1'], kind='bar', figsize=(9, 5), rot=15)
    ax.set_ylim(0, 1)
    ax.set_ylabel('Vertiba')
    ax.set_title('IMDB modelu salidzinajums')
    plt.tight_layout()
    plt.savefig(MAPE / 'eksperimenti.png', dpi=150)
    plt.close()

    nos, params, alg = labakais
    v, m = modelis(params, alg, train, y_train)
    x = v.transform(test)
    pred = m.predict(x)
    probs = m.predict_proba(x)
    ConfusionMatrixDisplay.from_predictions(y_test, pred, display_labels=['Negativa', 'Pozitiva'], cmap='Blues')
    plt.title('Kludu matrica: ' + nos)
    plt.tight_layout()
    plt.savefig(MAPE / 'kludu_matrica.png', dpi=150)
    plt.close()

    vardi = v.get_feature_names_out()
    svari = m.coef_[0] if alg == 'LR' else m.feature_log_prob_[1] - m.feature_log_prob_[0]
    seciba = np.argsort(svari)
    indeksi = np.r_[seciba[:15], seciba[-15:]]
    plt.figure(figsize=(10, 9))
    plt.barh(vardi[indeksi], svari[indeksi], color=['#c43c3c'] * 15 + ['#29904d'] * 15)
    plt.axvline(0, color='black', linewidth=0.7)
    plt.title('15 negativie un 15 pozitivie vardi / frazes')
    plt.xlabel('Svars')
    plt.tight_layout()
    plt.savefig(MAPE / 'vardu_svari.png', dpi=150)
    plt.close()

    kludas = np.where(pred != np.asarray(y_test))[0]
    top = sorted(kludas, key=lambda i: max(probs[i]), reverse=True)[:3]
    with (MAPE / 'kludu_analize.txt').open('w', encoding='utf-8') as f:
        f.write('Izveletais modelis pec validacijas F1: ' + nos + '\n')
        for i in top:
            f.write(f'\nPatiesa klase: {y_test[i]}, prognoze: {pred[i]}, '
                    f'parlieciba: {max(probs[i]):.1%}\n{test[i]}\n')
            # Parādam svarīgākos vārdus, lai kļūdas iemeslu varētu analizēt.
            row = x[i]
            ieguldijumi = row.data * svari[row.indices]
            order = np.argsort(np.abs(ieguldijumi))[-8:][::-1]
            f.write('Ietekmigakie vardi: ' + ', '.join(
                f'{vardi[row.indices[j]]}: {ieguldijumi[j]:+.2f}' for j in order) + '\n')
            f.write('Kludas iemesla skaidrojums: [papildini pec teksta izlasisanas]\n')
    print('Grafiki un rezultati saglabati:', MAPE)
    while True:
        t = input('Ievadi atsauksmi angliski (tuksa rinda = beigt): ').strip()
        if not t:
            break
        p = m.predict_proba(v.transform([clean_text(t)]))[0]
        print('Pozitiva' if p[1] >= p[0] else 'Negativa', f'{max(p):.1%}')


if __name__ == '__main__':
    main()
