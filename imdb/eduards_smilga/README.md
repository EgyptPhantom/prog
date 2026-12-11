# IMDB filmu atsauksmju sentimenta klasifikators

Eduarda Smilgas gala modelis **NB-TF-IDF · C=8** pareizi klasificēja **22 725 no 25 000** neatkarīgā testa atsauksmēm. Accuracy bija **90,90%**, pozitīvās klases F1 bija **0.9095**. [Atvērt grafisko atskaiti](report/report.html) · [Atsauksmju rentgens](report/xray.html)

## Kā palaist

Pārbaudīts ar Python 3.13. No repozitorija saknes izveido virtuālo vidi un uzstādi bibliotēkas.

```sh
python3.13 -m venv imdb/eduards_smilga/.venv
source imdb/eduards_smilga/.venv/bin/activate
pip install -r imdb/eduards_smilga/requirements.txt
python imdb/eduards_smilga/sentiment.py
python imdb/eduards_smilga/predict.py
```

Ja terminālī jau atrodies mapē `imdb/eduards_smilga/`, tās pašas programmas palaiž ar `python sentiment.py` un `python predict.py`. Pirmajai datu lejupielādei vajadzīgs internets. Programma izmanto kopīgo `get_imdb_data` ielādētāju. Ja kopīgais Parquet fails jau ir datorā, to nolasa turpat. Citādi lokālā kopija tiek izveidota šīs mapes ignorētajā `data/`.

`predict.py` pieņem atsauksmi angliski un izvada klasi un tās varbūtību. Tukša rinda vai `q` beidz darbu. Ja trūkst `model.joblib`, programma atjauno modeli no treniņa datiem, izmantojot atskaitē saglabātos parametrus. Ja trūkst arī atskaites, tā vispirms veic validāciju.

## Mērījumi

No 25 000 treniņa ierakstiem 20 000 izmantoju apmācībai un 5000 validācijai. Katrā daļā saglabāju abu klašu proporcijas (sēkla 42). Vārdnīcu, IDF un NB svarus iemācīju tikai apmācības daļā. Variantu izvēlējos pēc validācijas accuracy, vienāda rezultāta gadījumā pēc F1.

### Eksperimenti validācijas kopā

| Eksperiments | Accuracy | F1 (+) | Laiks (s) |
|---|---:|---:|---:|
| Baseline | 88,94% | 0.8906 | 1.62 |
| +Bigrammas | 88,82% | 0.8896 | 6.25 |
| 5k · df1 | 88,72% | 0.8884 | 5.62 |
| 5k · df5 | 88,74% | 0.8886 | 5.17 |
| 20k · df1 | 89,64% | 0.8970 | 5.20 |
| 20k · df5 | 89,64% | 0.8971 | 5.03 |
| 50k · df1 | 89,80% | 0.8990 | 5.09 |
| 50k · df5 | 89,82% | 0.8992 | 5.18 |
| Stop · English | 89,52% | 0.8970 | 4.10 |
| Stop · ar noliegumiem | 89,56% | 0.8970 | 4.16 |
| MultinomialNB | 87,54% | 0.8740 | 4.71 |
| LinearSVC | 90,66% | 0.9068 | 4.97 |
| TF-IDF · C=0.5 | 88,76% | 0.8887 | 4.02 |
| NB-TF-IDF · C=0.5 | 89,00% | 0.8946 | 3.97 |
| TF-IDF · C=2 | 90,18% | 0.9024 | 4.04 |
| NB-TF-IDF · C=2 | 90,58% | 0.9080 | 4.06 |
| TF-IDF · C=8 | 90,86% | 0.9090 | 4.25 |
| NB-TF-IDF · C=8 | 91,00% | 0.9114 | 4.17 |

`df1` un `df5` ir minimālais dokumentu skaits, kurā pazīmei jāparādās. Pirmās divas versijas izmanto visu vārdnīcu. Stop-vārdu un klasifikatoru eksperimentu kopīgā atsauce ir **50k · df1** ar loģistisko regresiju. Pēdējās sešas versijas izmanto bigrammas, `min_df=2`, sublineāru TF un vārdnīcu bez izmēra limita. NB-TF-IDF papildus sver pazīmes pēc to sastopamības abu klašu dokumentos. Katram laikam pieskaitīta arī tā TF-IDF matricas sagatavošana.

### Gala vērtējums testa kopā

Pēc parametru izvēles pārapmācīju Baseline un Tuned uz visām 25 000 treniņa atsauksmēm.

| Eksperiments | Accuracy | F1 (+) | Laiks (s) |
|---|---:|---:|---:|
| Baseline | 88,40% | 0.8839 | 2.44 |
| Tuned · NB-TF-IDF · C=8 | 90,90% | 0.9095 | 7.27 |

## Secinājumi

Uz neatkarīgā testa pāreja no Baseline uz Tuned mainīja accuracy par **+2.50 procentpunktiem**. Validācijā pie viena un tā paša C=8 NB svēršana deva 91,00%, parastais TF-IDF deva 90,86%. Dažos tekstos ar skaidri pozitīviem vārdiem arī šis modelis pārliecinoši kļūdās. [Trīs konkrēti gadījumi](report/errors.md)

## Aizstāvēšanai

**1. Kā teksts kļūst par skaitļiem?** Pēc HTML un atstarpju attīrīšanas tekstu pārvēršu mazajos burtos. TF raksturo vārda vai frāzes biežumu vienā atsauksmē. Tuned izmanto `1 + log(biežums)`, tāpēc ceturtajam atkārtojumam ir mazāka nozīme nekā pirmajam. IDF dod mazāku svaru pazīmēm, kas ir gandrīz visās atsauksmēs. TF un IDF reizinājumus normalizē, iegūstot retinātu skaitļu vektoru. Klasifikators saskaita šo pazīmju svērtos ieguldījumus.

**2. Ko parādīja parametru maiņa?** Bigramma saglabā divu secīgu vārdu nozīmi (piemēram, *not good*). Tomēr bigrammas vienas pašas validācijā mainīja accuracy no 88,94% uz 88,82%: rodas arī daudz retu frāžu. Pie `min_df=1` vārdnīcas ar 5000, 20 000 un 50 000 pazīmēm deva attiecīgi 88,72%, 89,64% un 89,80%. Plašāka vārdnīca var paturēt retākus vērtējošus vārdus. Pie 50 000 pazīmēm pāreja uz `min_df=5` mainīja rezultātu uz 89,82%; šajā izmēģinājumā atšķirība bija neliela.

Bez stop-vārdu filtrēšanas rezultāts bija 89,80%, ar angļu sarakstu 89,52%, bet ar saglabātiem noliegumiem 89,56%. Izmetot *not*, frāzes *not good* un *good* var dot vienādas pazīmes. Saīsinājumu *wasn't* pirms vektorizācijas pārvēršu par *was not*.

**3. Kāpēc modelis kļūdījās?** Tālāk minētas trīs kļūdas ar lielāko prognozētās klases varbūtību.

- **#18147** (99,87%, īstā klase **Pozitīva**, prognoze **Negatīva**). Autors piekrīt, ka tēlojums un sižets ir slikti, bet tieši tāpēc filma viņu uzjautrina. Vairākkārtējās negatīvās frāzes aizēno secinājumu, ka skatīties bija vērts.

- **#12061** (99,72%, īstā klase **Negatīva**, prognoze **Pozitīva**). Atsauksmē ir gan tiešas uzslavas aktieriem, gan vērtējums 9,5/10. Tie saskan ar modeļa pozitīvo prognozi. Iespējama neatbilstība starp tekstu un datu kopas negatīvo etiķeti. Tās izcelsmi no teksta vien noteikt nevar.

- **#7109** (99,62%, īstā klase **Negatīva**, prognoze **Pozitīva**). Noslēguma pašizsmiekls maina iepriekšējo pārspīlēto uzslavu nozīmi. Vārdu un bigrammu modelis saskaita uzslavas, taču nesasaista tās ar ironisko pēdējo teikumu.

**4. Ko rāda kļūdu matrica un F1?** Matricas rindās ir īstā klase, kolonnās prognoze. Pareizi atpazītas 11299 negatīvas (TN) un 11426 pozitīvas (TP) atsauksmes. 1201 negatīvas tika nosauktas par pozitīvām (FP), 1074 pozitīvas par negatīvām (FN). Accuracy ir visu pareizo atbilžu daļa. Pozitīvās klases F1 apvieno precīziju un jutību kā to harmonisko vidējo: `2 × TP / (2 × TP + FP + FN)`.

**5. Ko nozīmē pārliecība?** Loģistiskā regresija ar sigmoidfunkciju pārvērš svērto summu pozitīvās klases varbūtībā. `predict_proba` atdod abu klašu vērtības, kuru summa ir 1. Parādām lielāko. Piemēram, 95% nozīmē modeļa aplēsi šim tekstam. Kļūdu piemēri parāda, ka arī tik pārliecinoša prognoze var būt nepareiza.
