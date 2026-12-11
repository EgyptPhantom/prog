# Ceļa zīmju atpazīšana (GTSRB): Artūrs

Konvolūcijas neironu tīkls (PyTorch, trenēts no nulles), kas atpazīst 43 Vācijas ceļa zīmju klases.

Pilna atskaite ar visiem grafikiem: **[report/report.html](report/report.html)**

## Rezultāts testa kopā

| Modelis | Accuracy | Macro F1 | Kļūdas |
|---|---:|---:|---:|
| E5: 5 Conv2D + BatchNorm + Dropout, Roi izgriešana, augmentācija, klašu svari | **99,27 %** | **98,91 %** | 92 no 12 630 |

Mērķis (≥ 95 %) ir sasniegts. Modelis izvēlēts pēc validācijas kopas, un testa kopā vērtēts tikai tas.
Vājākās klases pēc F1: „Velosipēdisti” (90,5 %), „Sniegs / apledojums” (91,3 %), „Gājēji” (96,0 %).

## Palaišana

```
pip install torch torchvision pandas pillow matplotlib scikit-learn
python signs/load_data.py          # dati (~365 MB, vienreiz)
python signs/Arturs/live.py        # grafiskā vide: ātrs treniņš tiešraidē (~70 s)
python signs/Arturs/train.py       # visi eksperimenti (~30 min uz CPU) -> models/*.pt
python signs/Arturs/evaluate.py    # tests + report/report.html
```

Svari (`models/*.pt`) un dati nav repozitorijā. Ar fiksētām sēklām (`seed=42`) `train.py` dod tos pašus vai ļoti
līdzīgus rezultātus.

| Fails | Ko dara |
|---|---|
| `common.py` | Datu sagatavošana (Roi izgriešana, 32×32, normalizācija, kešs), modeļi, augmentācija, treniņa cikls |
| `live.py` | Logs: loss un precizitātes līknes, epoha, 16 validācijas zīmes ar minējumu un pārliecību (zaļš/sarkans) |
| `train.py` | Eksperimenti E1–E5 ar visiem datiem; līknes pārzīmē katras epohas beigās; labāko nokopē uz `models/best.pt` |
| `evaluate.py` | Testa kopa (accuracy, macro F1), visi grafiki un `report/report.html` |

## Dati un sagatavošana

- 39 209 treniņa attēli, kas dalīti pa **sērijām** ar `split_train_val` (seed 42): 31 379 treniņam un 7830
  validācijai. Testa kopā ir 12 630 attēli, un to izmanto tikai gala vērtējumam.
- Zīme izgriezta pēc `Roi` ar 1–2 px malu, attēla izmērs 32×32, katrs krāsu kanāls normalizēts ar treniņa kopas
  vidējo un standartnovirzi.
- Augmentācija: pagrieziens ±12°, mērogs 0,9–1,1, nobīde ±2 px, spilgtums un kontrasts. Spoguļošana netiek
  lietota, jo „pa labi” kļūtu par „pa kreisi”.

## Eksperimenti

Katrs eksperiments pievieno vienu izmaiņu iepriekšējam. Visi trenēti 15 epohas (Adam, OneCycle, maks. lr 0,001,
partija 128). Saglabāti svari no epohas ar labāko validācijas precizitāti.

| Nr. | Izmaiņa | Labākā epoha | Val. precizitāte | Val. loss | Pārmācīšanās no epohas |
|---|---|---:|---:|---:|---:|
| E1 | Bāze: 2 Conv2D, 32×32, viss attēls | 11 | 92,90 % | 0,405 | 5 |
| E2 | + zīmes izgriešana pēc Roi | 11 | 95,03 % | 0,316 | 8 |
| E3 | + 5 Conv2D ar BatchNorm un Dropout | 13 | 98,98 % | 0,034 | — |
| E4 | + augmentācija | 13 | 99,20 % | 0,021 | — |
| **E5** | **+ klašu svari** | **15** | **99,34 %** | **0,018** | — |

- **Roi izgriešana (E2)** dod +2,1 punktus: tīkls vairs netērē pikseļus fonam, un zīme aizņem visu 32×32 attēlu.
- **BatchNorm un Dropout (E3)** dod lielāko lēcienu (+4 punkti) un novērš pārmācīšanos. E1 un E2 treniņa
  precizitāte sasniedz 100 %, bet validācijas loss pēc 5./8. epohas sāk augt (report, 3. att.).
- **Augmentācija (E4)** un **klašu svari (E5)** dod vēl nedaudz (+0,2 un +0,1 punkti). Ar klašu svariem retāko
  klašu (no 210 attēliem) kļūdas treniņā maksā vairāk nekā lielo klašu (līdz 2250 attēliem) kļūdas.

## Kļūdu analīze

Trīs testa attēli, kuros modelis kļūdījās ar vislielāko pārliecību (report, 8. att.):

1. **100 km/h → 120 km/h (100 %)**, `Test/07330.png`: zīme ir tikai 29 px plata un izplūdušāka par 87 % testa
   attēlu. Cipari saplūst, un modelis tos nolasa kā „120”. Abām zīmēm ir vienāds sarkanais aplis.
2. **50 km/h → 30 km/h (100 %)**, `Test/02494.png`: tumšs attēls ar zemu kontrastu (tumšāks par 76 % testa
   attēlu). Cipariem „5” un „3” ir vienāda apakšējā daļa, un augšējā horizontālā svītra pie šāda kontrasta gandrīz
   nav redzama.
3. **60 km/h → 80 km/h (99,7 %)**, `Test/10135.png`: zīme ir tikai 16 px plata un izplūdušāka par 92 % testa
   attēlu. Cipari „6” un „8” atšķiras tikai ar to, vai augšējā cilpa ir aizvērta.

Visas trīs kļūdas ir starp **ātruma ierobežojuma zīmēm**: forma un krāsa sakrīt, un atšķiras tikai cipars, kas
32×32 attēlā ir dažus pikseļus liels. Kopumā 68 no 92 kļūdām ir starp vienas „ģimenes” zīmēm (vienāda forma un krāsa).
Biežāk jauktie pāri: „Velosipēdisti” ↔ „Sniegs / apledojums” (18), 60 ↔ 80 km/h (12), „Citas briesmas” ↔ „Luksofors” (6).
No pārējām 24 kļūdām 11 ir 10 % tumšāko vai izplūdušāko testa attēlu vidū.

## Aizstāvēšana

Atbildes uz visiem 5 jautājumiem ir atskaitē ([report.html, 7. sadaļa](report/report.html#aizst)).
