# GTSRB ceļa zīmju atpazīšana — Pēteris

Pilna atskaite ar grafikiem: [report/report.html](report/report.html)

## Palaišana

```bash
python signs/peteris/live.py       # A: ātrs treniņš tiešraidē (logs)
python signs/peteris/train.py      # B: 6 eksperimenti, ~30 min uz CPU, saglabā best.pt
python signs/peteris/evaluate.py   # testa kopa + report/report.html
```

Papildus (nav obligāts): `python signs/peteris/gallery.py` izveido `report/gallery.html` — galeriju ar visām 43 zīmēm un
testa precizitāti pa klasēm. Galerija ielādē attēlus no `signs/data/gtsrb/` (relatīvs ceļš), tāpēc tā darbojas tikai ar
lejupielādētiem datiem un nav daļa no iesniedzamās atskaites.

PyTorch, `seed=42`, treniņš/validācija dalīti pa sērijām (`split_train_val`), attēli 32×32.

## Modelis

Savs CNN no nulles: 3 × (`Conv2D 3×3` → [`BatchNorm`] → `ReLU` → `MaxPool`) ar 32/64/128 filtriem,
tad `Linear(256)` un `Linear(43)`, Adam (lr 1e-3), 15 epohas, labākā epoha pēc validācijas.

## Eksperimenti (validācijas kopa)

Katrs eksperiments pievieno vienu uzlabojumu iepriekšējam.

| Eksperiments | Val accuracy | Labākā epoha |
|---|---|---|
| 0. Bāzes CNN (3 Conv) | 92,07 % | 14 |
| 1. + BatchNorm | 96,53 % | 14 |
| 2. + Augmentācija (nobīde, mērogs, rotācija ±12°, spilgtums; bez spoguļošanas) | 96,41 % | 10 |
| 3. + Dropout 0.3 | 97,48 % | 12 |
| 4. + Klašu svari | 96,51 % | 11 |
| **5. + Roi izgriešana** | **98,28 %** | 12 |

Secinājumi:
- BatchNorm devis lielāko lēcienu (+4,5 pp) un paātrinājis konverģenci.
- Augmentācija un klašu svari atsevišķi uzlabojumu nedeva (starpības ap 1 pp ir viena seed trokšņa līmenī). Augmentācija tomēr
  samazina plaisu starp treniņa un validācijas precizitāti.
- Roi izgriešana palīdz, jo zīme aizņem lielāku attēla daļu un fons traucē mazāk.
- Pārmācīšanās: bāzes modelim treniņa accuracy ~99 % pie val ~90 % un val loss ir svārstīgs un ~10× augstāks par treniņa loss. Galīgajam modelim
  (BatchNorm + augmentācija + Dropout) treniņa un validācijas līknes ir tuvu viena otrai, un val loss minimums ir 14. epohā,
  t.i., būtiskas pārmācīšanās nav.

## Gala rezultāts (testa kopa, 12 630 attēli)

Labākais modelis: eksperiments 5.

| Metrika | Vērtība |
|---|---|
| Accuracy | **97,62 %** (mērķis ≥ 95 % sasniegts) |
| Macro F1 | **0,9673** |

Macro F1 ir zemāks par accuracy, jo retās klases (210 attēli) tiek atpazītas sliktāk nekā biežās; accuracy vien to neparāda.

Biežāk jauktie pāri (kļūdu matrica, 5. att.): *Galvenais ceļš → Visu ierobežojumu beigas* (37×), *60 → 80 km/h* (25×),
*50 → 30 km/h* (18×). Tās ir "dvīņu zīmes": līdzīga forma un krāsa, atšķiras tikai cipars vai diagonāla svītra, ko 32×32 izšķirtspējā
ir grūti saskatīt.

## Kļūdu analīze: 3 pārliecīgākās kļūdas (visas 100 %)

1. `Test/02494.png`: īsta **50 km/h**, minēta **30 km/h**. Attēls ir ļoti tumšs un zems kontrasts, cipars "5" sajaucas ar "3".
2. `Test/00455.png`: īsta **Apbraukt pa labi**, minēta **Taisni vai pa labi**. Zīme ir ļoti tuvu un nogriezta, bultu forma nepilnīga;
   abām zīmēm ir zils fons un līdzīgas bultas.
3. `Test/02054.png`: īsta **Citas briesmas**, minēta **Luksofors**. Trijstūris ar sarkanu apmali ir kopīgs, bet pēc pārāk augsta
   kontrasta un 32×32 izšķirtspējas izsaukuma zīme izskatās kā luksofora gaismu kolonna.

Modelis ir pārliecināts arī kļūdoties, jo softmax neizsaka nenoteiktību uz sliktas kvalitātes attēliem, kas ir ārpus treniņa sadalījuma.

## Filtru redze

Pirmā Conv slāņa feature maps (6. att.) STOP zīmei: daži filtri izceļ zīmes malas un oktagona kontūru, citi reaģē uz sarkano
vai baltu laukumu (burti "STOP" ir redzami kā gaišs raksts uz tumša fona).
