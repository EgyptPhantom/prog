# IMDB sentimenta klasifikators — Nikita

Uzdevums: [imdb/RULES.md](../RULES.md). Grafiskā atskaite: **[report/report.html](report/report.html)**,
teksta “rentgens”: [report/xray.html](report/xray.html).

## Palaišana

```bash
pip install datasets scikit-learn matplotlib seaborn pandas pyarrow
python imdb/nikita/sentiment.py            # visi eksperimenti + report/ (~3 min)
python imdb/nikita/sentiment.py --quick    # ātrā pārbaude ar 5000 atsauksmēm (~30 s)
python imdb/nikita/interactive.py          # ieraksti savu atsauksmi -> prognoze un pārliecība
python imdb/nikita/interactive.py "I expected it to be terrible but it was great"
python -m unittest discover -s imdb/nikita -p "test_*.py"
```

| Fails | Ko dara |
|---|---|
| `sentiment.py` | attīrīšana, eksperimenti, labākā modeļa izvēle pēc validācijas, gala tests, kļūdu analīze |
| `report.py` | grafiki un `report.html` / `xray.html` |
| `interactive.py` | konsoles pārbaude ar `predict_proba` |
| `test_sentiment.py` | vienībtesti |

## Darba gaita

1. **Attīrīšana.** `html.unescape`, HTML tagi (`<br /><br />`) → atstarpe, mazie burti, `n't` → ` not`,
   liekās atstarpes. Programma izdrukā 4 nejaušus ierakstus pirms un pēc attīrīšanas.
2. **Bāze.** `TfidfVectorizer(max_features=20000)` + `LogisticRegression`.
3. **Eksperimenti.** Treniņa kopa sadalīta 80/20 (`random_state=42`, stratificēti); parametrus izvēlas pēc
   **validācijas**, testa kopa lietota tikai beigās.

| ID | Izmaiņa | Pazīmes | Val accuracy | Val F1 |
|---|---|---:|---:|---:|
| E0 | Bāze: TF-IDF vārdi + LR | 20 000 | 88,86 % | 88,99 % |
| E1 | + bigrammas `(1,2)` | 20 000 | 89,60 % | 89,67 % |
| E2a | bigrammas, `max_features=5000` | 5 000 | 88,88 % | 88,99 % |
| E2b | bigrammas, `max_features=50000` | 50 000 | 89,80 % | 89,90 % |
| E2c | bigrammas, visa vārdnīca, `min_df=2`, `sublinear_tf` | 364 099 | 89,54 % | 89,63 % |
| E3a | `stop_words="english"` | 245 145 | 89,10 % | 89,28 % |
| E3b | stop-vārdi, bet `not/no/never` paliek | 249 826 | 89,44 % | 89,59 % |
| E4 | noliegumu apstrāde: `not good` → `not neg_good` | 386 800 | 90,22 % | 90,28 % |
| E5a | Multinomial Naive Bayes | 364 099 | 87,38 % | 87,14 % |
| E5b | LinearSVC | 364 099 | 90,86 % | 90,90 % |
| E6 | LR, `C=10`, `(1,3)`-grammas | 720 952 | 90,86 % | 90,91 % |
| **E7** | **NB-SVM: NB log-attiecība × LR, `(1,3)`-grammas** | 720 952 | **90,98 %** | **91,04 %** |

**Testa kopa (25 000):**

| Modelis | Accuracy | F1 |
|---|---:|---:|
| E0 bāze | 88,44 % | 88,44 % |
| E1 + bigrammas | 89,57 % | 89,60 % |
| **E7 NB-SVM** | **91,28 %** | **91,30 %** |

Mērķis (> 88–90 %) sasniegts. Kļūdu matrica: 11 386 TN, 1 114 FP, 1 065 FN, 11 435 TP — kļūdas simetriskas.

### Secinājumi

- **Bigrammas** (+0,7 pp) ļauj atšķirt `good` no `not good`, `waste` no `waste of time`.
- **Vārdnīcas izmērs:** 5000 vārdu par maz (89,9 → 88,9), bet bez ierobežojuma un ar `min_df=2` retās frāzes
  (kas parādās 1 reizi un ir troksnis) tiek izmestas.
- **Stop-vārdi pasliktina:** `stop_words="english"` izmet arī `not`, `no`, `never` — tie sentimentam ir kritiski.
  Ja noliegumus atstāj (E3b), kritums ir mazāks, bet labāk stop-vārdus neizmest vispār: TF-IDF jau pats
  samazina biežo vārdu svaru.
- **Noliegumu apstrāde** (E4) dod +0,7 pp pret E2c: `neg_good` ir atsevišķa pazīme ar negatīvu svaru.
- **Algoritmi:** NB ir ātrs, bet vājākais (pieņem, ka vārdi ir neatkarīgi); LR un SVM līdzīgi. NB-SVM apvieno abus:
  katru pazīmi pareizina ar NB attiecību `log(P(vārds|poz)/P(vārds|neg))`, un LR mācās uz tām.

## Kļūdu analīze (3 pārliecinātākās kļūdas testa kopā)

Visās trīs modelis ir pārliecināts (P(pozitīva) < 0,0001), ka atsauksme ir **negatīva**, bet datu kopā tā ir
atzīmēta kā **pozitīva**:

1. **#23038 “Haggard: The Movie”** — tekstā: “a very weak attempt”, “very bad acting”, “very boring”,
   “worst of all”. Tā ir acīmredzami negatīva atsauksme: kļūda ir **datu kopas marķējumā**, nevis modelī.
2. **#15093 “2001: A Space Odyssey”** — “a joke”, “moronic”, “provokes … sleep”. Arī šeit teksts ir negatīvs.
   Iespējams, autors ironizē vai vērtējums neatbilst tekstam — modelis redz tikai tekstu.
3. **#24769 “Queen of the Damned”** — jaukta atsauksme: lielākā daļa kritizē (“annoying”, “low budget”,
   “focused its attention in the wrong places”), bet beigās “the soundtrack is excellent”, “very cool”.
   Autors deva ≥ 7/10, bet negatīvo vārdu ir vairāk — bag-of-words modelis nesaprot, ka galvenais ir beigās.

Secinājums: daļa “pārliecināto kļūdu” ir **trokšņaini marķējumi** un **jauktas atsauksmes**. Turklāt NB-SVM
ir pārāk pārliecināts (varbūtības tuvu 0 vai 1), tāpēc P ≈ 0 nenozīmē, ka modelis tiešām ir drošs.
Sarkasmu un ironiju vārdu biežuma modelis atpazīt nevar (sk. pārliecības sadalījumu atskaitē, 4. att.).

## Atbildes aizstāvēšanai

1. **Kā teksts kļūst par skaitļiem?** Vektorizators izveido vārdnīcu (vārds/frāze → kolonna). Katra atsauksme
   ir rinda: TF-IDF = cik bieži vārds ir atsauksmē × cik rets tas ir visās atsauksmēs (NB-SVM: 0/1, vai vārds ir).
   Matrica ir reta (sparse): no 720 000 kolonnām katrā rindā ir tikai daži simti ne-nulles.
   Modelis aprēķina svērtu summu `w·x + b`, un sigmoīda to pārvērš varbūtībā.
2. **Kāpēc `ngram_range` uzlaboja?** Pazīmes `not good`, `waste of time`, `highly recommend` nes nozīmi, ko
   atsevišķi vārdi nenes. **`max_features=5000`** pasliktināja, jo izmeta retas, bet ļoti informatīvas frāzes.
3. **Kāpēc modelis kļūdās?** Sk. kļūdu analīzi: marķējuma kļūdas, jauktas atsauksmes, sarkasms un sižeta
   atstāstījums (šausmu filmu aprakstā “kill”, “blood” nav negatīvs vērtējums).

## Drošība un uzlabojumi

- Atsauksmes satur HTML; atskaitē un `xray.html` viss teksts iet caur `html.escape`, lai pārlūks neizpildītu
  datu kopas tagus/skriptus (XSS).
- HTML tagu regulārā izteiksme ir ierobežota (`<[^>]{0,200}>`), lai garš ievads bez `>` neizraisītu lēnu darbu.
- Interaktīvajā režīmā ievadi apgriež līdz 20 000 simboliem.
- Modeli nesaglabā/neielādē ar `pickle` (tas var izpildīt svešu kodu) — `interactive.py` to uztrenē no jauna.
