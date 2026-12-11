# IMDB sentiment classifier — Daniels

## Datu sagatavošana
Atsauksmēm noņemti HTML tagi, HTML entītijas pārveidotas par tekstu, atstarpes normalizētas un burti pārveidoti mazajos. TF‑IDF vektorizators iemācās vārdnīcu tikai no treniņa datiem.

Treniņa paraugi pirms un pēc tīrīšanas ir `training_samples.txt`.

## Eksperimenti
Izmantoti 25 000 treniņa un 25 000 testa piemēru. Mērījumi ir uz testa kopas.

| Eksperiments | Accuracy | F1 | Features |
|---|---:|---:|---:|
| Baseline: unigrams, LogisticRegression C=1 | 0.8896 | 0.8898 | 20,000 |
| + Bigrams (1–2), LogisticRegression C=1 | 0.8996 | 0.9001 | 20,000 |
| + 5,000 features | 0.8914 | 0.8919 | 5,000 |
| + 50,000 features | 0.8994 | 0.8998 | 50,000 |
| + English stop words (negations kept) | 0.8905 | 0.8910 | 20,000 |
| Classifier: MultinomialNB | 0.8682 | 0.8672 | 20,000 |
| Classifier: LogisticRegression C=10 | 0.8965 | 0.8965 | 20,000 |
| Classifier: LinearSVC C=0.5 | 0.8972 | 0.8972 | 20,000 |

Labākais salīdzinātais eksperiments pēc accuracy: **+ Bigrams (1–2), LogisticRegression C=1** (89.96%; F1 90.01%).
Gala varbūtību modelis: LogisticRegression C=10, TF‑IDF (1–2 grami), min_df=2, sublinear_tf=True. Accuracy 90.63%, F1 90.64%.

### Ko parādīja izmaiņas
Bigrams ļauj modelim uztvert īsas frāzes, piemēram, *not good*, un parasti dod nelielu ieguvumu pret unigrammām. `max_features` ierobežošana samazina vārdnīcas izmēru un apmācības izmaksas, taču var izslēgt retus noderīgus vārdus. Stop‑vārdu izņemšana var pasliktināt rezultātu, ja tiek pazaudēti noliegumi; tāpēc salīdzinājumā tie tika saglabāti. MultinomialNB un lineārie modeļi dod iespēju salīdzināt atšķirīgas klasifikācijas pieejas.

## Grafiki un analīze
- `report/1_feature_importance.png` — 15 svarīgākie pozitīvie un negatīvie vārdi/frāzes.
- `report/2_confusion_matrix.png` — patiesi un kļūdaini pozitīvās/negatīvās prognozes.
- `report/3_experiment_comparison.png` — Accuracy un F1 salīdzinājums.
- `report/4_confidence_histogram.png` — pārliecības sadalījums pareizām un kļūdainām prognozēm.
- `report/5_roc_precision_recall.png` — ROC un Precision–Recall līknes.
- `report/errors.txt` — trīs pārliecinošākās kļūdainās prognozes un to iespējamie iemesli.
- `report/word_highlighting.html` — vārdu svaru vizualizācija piemēru atsauksmēs.

## Interaktīva pārbaude
Palaid `python imdb_project.py --interactive-only`, lai ievadītu savu atsauksmi angļu valodā. Modelis parāda klasi un pārliecību.

## Parauga pārbaude
Apmācībai pirms modeļa izveides tika apskatīti 5 nejauši treniņa piemēri; pilnie fragmenti ir `training_samples.txt`.
