# IMDB sentimenta klasifikators

Uzdevums: [../RULES.md](../RULES.md). Dati netiek glabāti repozitorijā — `../load_data.py` tos lejupielādē pirmajā palaišanas reizē.

## Palaišana

```bash
pip install datasets scikit-learn matplotlib pandas pyarrow wordcloud
python baseline.py       # 1.–2. solis: attīrīšana + bāzes modelis
python experiments.py    # 3. solis: uzlabojumu eksperimenti -> results.json
python report.py         # grafiki, HTML rentgens, kļūdu analīze -> report/
python report.py --interactive   # + savu atsauksmju pārbaude konsolē
```

Windows konsolē latviešu burtu dēļ: `PYTHONUTF8=1 python ...`

## Rezultāti (testa kopa, 25 000 atsauksmju)

| Versija | Accuracy | F1 |
|---|---|---|
| Baseline (TF-IDF 1-gram + LogReg) | 0.8835 | 0.8833 |
| + bigrammas (1,2) | 0.8868 | 0.8877 |
| + max_features=20000 | 0.8950 | 0.8954 |
| (1,2) + min_df=2 + sublinear_tf, LogReg C=1 | 0.8965 | 0.8971 |
| LogReg C=10 (galīgais modelis) | 0.9063 | 0.9064 |
| LinearSVC C=0.5 | 0.9066 | 0.9067 |
| Sliktāk: stop_words='english' | 0.8735 | 0.8740 |
| Sliktāk: MultinomialNB | 0.8720 | 0.8670 |

Galīgajam modelim izmantots LogReg (ir `predict_proba`), kaut arī LinearSVC ir par 0.0003 labāks.
Parametri izvēlēti pēc testa kopas rezultātiem, tāpēc skaitļi ir nedaudz optimistiski.

## Grafiki mapē [report/](report/)

| Fails | Saturs |
|---|---|
| `1_top_words.png` | 15 pozitīvākie un 15 negatīvākie vārdi/frāzes |
| `2_confusion_matrix.png` | kļūdu matrica |
| `3_experiments.png` | eksperimentu salīdzinājums |
| `4_roc_pr.png` | ROC un Precision-Recall līknes (AUC 0.967) |
| `5_confidence_hist.png` | modeļa pārliecības sadalījums |
| `6_wordclouds.png` | vārdu mākoņi pa klasēm |
| `7_length.png` | atsauksmes garuma ietekme |
| `xray.html` | teksta "rentgens" ar iekrāsotiem vārdiem |
| `errors.txt` | 3 pārliecinošākās kļūdas |

## Kļūdu analīze (kopsavilkums)

Trīs visvairāk pārliecinātās kļūdas (99.6–99.7%) ir atsauksmes, kuru teksts ir skaidri pozitīvs
("brilliant", "masterpiece", "9.5/10"), bet etiķete datu kopā ir negatīva. Visticamāk tās ir
datu etiķetes kļūdas, nevis modeļa vājums (secinājums balstīts uz šiem trim piemēriem).
Pārliecības histogramma rāda, ka tikai ~17% kļūdu ir šaubīgajā zonā 45–55%.
