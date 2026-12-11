# IMDB sentimenta klasifikators (Kristers Kalniņš)

## Palaišana

No šīs mapes:

```bash
../../.venv/bin/python imdb_model.py
```

Pašam ierakstīt atsauksmi:

```bash
../../.venv/bin/python imdb_model.py --interactive
```

Bibliotēkas: `datasets scikit-learn matplotlib pandas pyarrow`.

## Kā tas strādā

1. Teksts tiek attīrīts: noņem HTML tagus, liekās atstarpes, visus burtus pārvērš mazajos.
2. `TfidfVectorizer` pārvērš tekstu skaitļos: vārds saņem lielāku skaitli, ja tas bieži ir šajā atsauksmē, bet reti citās.
3. `LogisticRegression` katram vārdam iemācās svaru (plus = pozitīvs, mīnus = negatīvs) un saskaita tos varbūtībā.

## Eksperimenti (25 000 testa atsauksmes)

| Versija | Accuracy | F1 | Secinājums |
|---|---:|---:|---|
| Baseline (TF-IDF, atsevišķi vārdi, LogReg) | 88.35% | 88.33% | sākumpunkts |
| + Bigrami | 88.68% | 88.77% | redz pārus, piemēram, "not good" |
| Bigrami, `max_features=5000` | 88.85% | 88.92% | gandrīz tas pats ar daudz mazāku vārdnīcu: retie pāri maz palīdz |
| Bigrami, `stop_words="english"` | 87.35% | 87.40% | sliktāk: izmet arī "not", "no", "never" |
| Naive Bayes (bigrami, `min_df=2`) | 86.78% | 86.21% | sliktāk par LogReg: pieņem, ka vārdi ir neatkarīgi |
| **Tuned** (bigrami, `min_df=2`, `sublinear_tf`, `C=10`) | **90.63%** | **90.64%** | labākais |

Tuned versijā mainīti trīs parametri uzreiz, tāpēc katra atsevišķo ieguldījumu šie eksperimenti nerāda.

## Grafiki

![Eksperimenti](experiments.png)
![Stiprākie vārdi](top_words.png)
![Kļūdu matrica](confusion_matrix.png)

## Trīs pārliecinātākās kļūdas

| Testa nr. | Datu kopā | Modelis | Iemesls |
|---|---|---|---|
| 6245 | negatīva | pozitīva, 99.7% | Daudz slavas vārdu attiecas uz citām filmām un aktieriem, bet par pašu filmu vērtējums ir remdens ("flopped", "worth a 3-4 dollar rental"). Modelis saskaita visus pozitīvos vārdus un nezina, par kuru filmu tie ir. |
| 12061 | negatīva | pozitīva, 99.6% | "pure genius", "i give it 9.5/10". Etiķete datu kopā izskatās nepareiza. |
| 4118 | negatīva | pozitīva, 99.6% | "one of the best kung fu movies". Iespējams, pārspīlēta ironija, ko vārdu skaitīšana neredz (vai nepareiza etiķete). |

Interesanti: vārds "today" ir starp pozitīvākajiem. Iespējams, tāpēc, ka cilvēki raksta, piemēram, "rent it today!". Modelis mācās sakritības, nevis nozīmi.
