# IMDB sentimenta klasifikators — Valters Kudiņš

Uzdevums: [imdb/RULES.md](../RULES.md). Dati tiek ielādēti ar [imdb/load_data.py](../load_data.py).

**Rezultāts uz testa kopas (25 000 atsauksmes): Accuracy 90.66 %, F1 90.66 %**
(TF-IDF ar vārdiem un bigrammām + Logistic Regression).

## Palaišana

```bash
pip install datasets scikit-learn matplotlib seaborn pandas pyarrow
python imdb.py                  # viss darbs (~4 min) + beigās interaktīvā pārbaude
python imdb.py --bez-dialoga    # tas pats bez interaktīvās daļas
python imdb.py --tikai-dialogs  # ielādē jau uztrenēto modeli un uzreiz ļauj rakstīt atsauksmes
```

Visi grafiki un faili tiek saglabāti mapē [atskaite/](atskaite/). Uztrenētais modelis tiek
saglabāts failā `data/modelis.joblib`, ko Git ignorē.

## 1. Teksta attīrīšana

Programma izdrukā 4 nejaušus treniņa ierakstus pirms un pēc attīrīšanas. Funkcija `clean()`:
- atkodē HTML entītijas un izņem tagus (`<br /><br />` sastopams gandrīz katrā atsauksmē);
- pārvērš visu mazajos burtos;
- pārveido `n't` par ` not` (`didn't` → `did not`), lai noliegums vienmēr būtu viens un tas pats vārds `not`;
- saspiež liekās atstarpes.

## 2.–3. Bāzes modelis un eksperimenti

![Eksperimenti](atskaite/3_eksperimenti.png)

| # | Izmaiņa | Accuracy | F1 | Pazīmju skaits |
|---|---|---|---|---|
| 1 | Bāze: `TfidfVectorizer()` + `LogisticRegression` | 88.39 % | 88.38 % | 74 827 |
| 2 | + `stop_words="english"` | 87.91 % | 87.93 % | 74 516 |
| 3 | + `ngram_range=(1, 2)` (bez stop-vārdiem) | 88.67 % | 88.76 % | 1 513 327 |
| 4 | + `min_df=2, max_df=0.9` | 89.18 % | 89.23 % | 434 709 |
| 5 | + `sublinear_tf=True` | 89.62 % | 89.68 % | 434 709 |
| 6 | + `C=30` (izvēlēts uz validācijas kopas) | **90.66 %** | **90.66 %** | 434 709 |

Citi eksperimenti (ar 6. modeļa iestatījumiem):

| Eksperiments | Accuracy |
|---|---|
| `max_features` = 5 000 / 20 000 / 50 000 / 200 000 / bez ierobežojuma | 87.22 / 89.11 / 89.90 / 90.57 / 90.66 % |
| `min_df` = 1 / 2 / 5 / 10 | 90.68 / 90.66 / 90.50 / 90.22 % |
| Multinomial Naive Bayes (alpha=0.3) | 87.22 % |
| Linear SVM (C=1) | 90.64 % |
| Logistic Regression (C=30) | 90.66 % |

Hiperparametrus (`C` un `alpha`) izvēlējos uz validācijas kopas: 20 % no treniņa datiem.
Testa kopu izmantoju tikai gala mērījumam, citādi rezultāts būtu pārāk optimistisks.

**Secinājumi:**
- **Stop-vārdi pasliktina** rezultātu (−0.5 %). Sklearn angļu stop-vārdu sarakstā ir `not`, `no`,
  `never`, `nothing`, tātad tieši tie vārdi, kas apgriež sentimentu. Turklāt `nothing` ir 5. stiprākais
  negatīvais vārds (skat. grafiku zemāk). Tāpēc tālākajos eksperimentos stop-vārdus neizmantoju.
- **Bigrammas** pašas par sevi dod maz (+0.3 %), jo vārdnīca izaug līdz 1.5 miljoniem pazīmju, no
  kurām lielākā daļa parādās vienu reizi. Ar `min_df=2` šis "troksnis" pazūd, un ieguvums kļūst lielāks.
- **`sublinear_tf`** aizstāj vārda biežumu ar `1 + log(biežums)`. Ja garā atsauksmē 10 reizes atkārtojas
  "film", tas vairs nesver 10 reizes vairāk.
- **`C`** ir lielākais solis (+1 %). Pēc noklusējuma (`C=1`) regularizācija ir pārāk stipra 434 tūkst.
  pazīmēm, un modelis nespēj izmantot retākas, bet nozīmīgas frāzes.
- **`max_features`**: jo vairāk pazīmju, jo labāk, bet ieguvums mazinās (no 200k uz 435k tikai +0.1 %).
- **Naive Bayes** ir ~3.4 % sliktāks, jo pieņem, ka vārdi ir neatkarīgi, bet "not" un "good" nav
  neatkarīgi. Linear SVM un Logistic Regression ir praktiski vienādi. Izvēlējos LogReg, jo tam ir
  `predict_proba` pārliecības procentiem.

## 4. Interaktīvā pārbaude un kļūdu analīze

Interaktīvā daļa ir funkcijās `predict_review()` un `interactive()`. Piemēri:

| Teksts | Prognoze |
|---|---|
| This movie was absolutely wonderful, I loved every minute of it! | POZITĪVA 98.7 % |
| Terrible acting and a boring plot. A complete waste of time. | NEGATĪVA 100.0 % |
| The movie was not good. | NEGATĪVA 99.9 % |
| I expected it to be bad, but it was actually great. | NEGATĪVA 53.8 % ✘ |
| Oh great, another two hours of my life I'll never get back. | NEGATĪVA 59.5 % ✔ (bet nedroši) |

Modelis neredz vārdu secību tālāk par 2 vārdiem, tāpēc teikumā "expected it to be bad, **but** … great"
vārdi `bad` un `great` vienkārši saskaitās. Sarkasmu ("Oh great…") tas atpazīst tikai daļēji, ar
frāzi "never get back".

### 3 pārliecinātākās kļūdas (pilni teksti: [atskaite/kludas.txt](atskaite/kludas.txt))

1. **Ieraksts 6245.** Īstā klase: negatīva. Modelis: pozitīva ar 99.9 % pārliecību. Tas ir garš filmas
   *Killshot* apskats, kurā autors lielāko daļu laika slavē **citas** filmas un aktieru agrākās lomas
   ("wonderful eastern promises", "incredible performances in unfaithful", "powerful dramatic performance").
   Par pašu filmu ir tikai "almost as good" un "worth a 3-4 dollar rental". Modelis neatšķir, par kuru
   filmu ir uzslava.
2. **Ieraksts 20621.** Īstā klase: pozitīva. Modelis: negatīva ar 99.9 % pārliecību. Tā ir jaukta atsauksme:
   autors kritizē sižetu ("the worst part", "contrived and pointless", "unfortunately is not one of their better
   films"), lai gan kopumā filmai deva ≥ 7/10. Teksts patiesi skan negatīvi, un šādu atsauksmi grūti
   klasificēt pat cilvēkam.
3. **Ieraksts 12061.** Īstā klase: negatīva. Modelis: pozitīva ar 99.9 % pārliecību. Teksts ir nepārprotami
   pozitīvs ("pure genius", "brilliant", "my favorite", **"i give it 9.5/10"**). Šeit kļūdījies nevis modelis,
   bet **datu kopas iezīme** (*label noise*). Modelis faktiski ir pareizs.

Secinājums: pārliecinātākās kļūdas nav sarkasms, bet gan (a) uzslavas citām filmām, (b) jauktas
atsauksmes ar kopumā labu vērtējumu un (c) kļūdaini iezīmēti dati.

## Grafiskā atskaite

### Obligātie grafiki

**Top vārdu svari.** Zaļie vārdi velk uz pozitīvu, sarkanie uz negatīvu. Starp top vārdiem ir arī bigrammas
(`the best`, `the worst`). Interesants ir vārds `today`, kas parādās frāzēs kā "rent it today", "buy it today".
![Top vārdi](atskaite/1_top_vardi.png)

**Kļūdu matrica.** Kļūdas ir simetriskas: FP 1 162 un FN 1 173. Modelis nav "noskaņots" ne uz vienu klasi.
![Kļūdu matrica](atskaite/2_kludu_matrica.png)

Eksperimentu salīdzinājuma grafiks ir 2.–3. sadaļā augstāk.

### Papildu grafiki

**Pārliecības sadalījums.** Lielākā daļa kļūdu ir "šaubīgajā" zonā ap 50 %. Kļūdu īpatsvars pēc pārliecības:
50–60 %: 42.5 %, 60–70 %: 33.3 %, 70–80 %: 21.4 %, 80–90 %: 11.2 %, 90–100 %: 2.1 %. Tātad modeļa
pārliecības procents ir jēgpilns: ja tas saka ">90 %", tam var ticēt.
![Pārliecības histogramma](atskaite/4_parliecibas_histogramma.png)

**ROC un Precision-Recall līknes** (ROC AUC = 0.967).
![ROC un PR](atskaite/5_roc_pr.png)

**Garuma ietekme.** Garums gandrīz neietekmē sentimentu: negatīvo īpatsvars ir 47–52 % visās grupās.
Precizitāte ar garumu nedaudz krīt (no 91.1 % īsākajām līdz 90.1 % garākajām), jo garās atsauksmēs
biežāk ir gan plusi, gan mīnusi, kā arī stāsts par sižetu.
![Garums](atskaite/6_garums.png)

**Teksta rentgens.** Failā [atskaite/rentgens.html](atskaite/rentgens.html) ir 2 pareizi klasificētas
atsauksmes un 2 pārliecinātākās kļūdas. Katrs vārds tajās iekrāsots pēc sava svara modelī.

## Atbildes uz aizstāvēšanas jautājumiem

**1. Kā teksts tiek pārvērsts skaitļos?**
`TfidfVectorizer` no treniņa tekstiem izveido vārdnīcu: katrs vārds vai bigramma iegūst savu kolonnas
numuru. Katra atsauksme kļūst par garu vektoru, kurā lielākā daļa vērtību ir nulles. Pārējās vērtības ir
`TF × IDF`, kur:
- **TF** ir tas, cik bieži vārds parādās šajā atsauksmē (ar `sublinear_tf` tas ir `1 + log(tf)`);
- **IDF** ir tas, cik rets vārds ir visās atsauksmēs. "the" ir visur, tāpēc tā svars ir mazs, bet
  "masterpiece" ir rets, tāpēc tā svars ir liels.

Katrs vektors tiek normalizēts līdz garumam 1, lai garas atsauksmes nedominētu. Logistic Regression katrai
kolonnai iemācās svaru. Prognozi iegūst, saskaitot `svars × vērtība` un ielaižot summu sigmoidā, kas dod
varbūtību no 0 līdz 1.

**2. Kāpēc parametri uzlaboja vai pasliktināja rezultātu?** Skat. secinājumus 2.–3. sadaļā:
- `ngram_range=(1, 2)` ļauj atšķirt "not good" no "good";
- `min_df` izmet troksni;
- `max_features` par mazu nogriež noderīgas frāzes;
- `stop_words` izmet noliegumus;
- `C` regulē, cik stipri tiek "sodīti" lieli svari.

**3. Kāpēc modelis kļūdījās?** Skat. kļūdu analīzi 4. sadaļā. Modelis ir "vārdu maiss": tas neredz
teikuma struktūru, nesaprot, par kuru filmu ir runa, un neatpazīst sarkasmu. Daļa kļūdu ir arī pašā
datu kopā.
