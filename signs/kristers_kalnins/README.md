# Ceļa zīmju atpazīšana (Kristers Kalniņš)

**Atskaite:** [report/report.html](report/report.html)

## Palaišana

Bibliotēkas: `torch pandas pillow matplotlib scikit-learn`.

```bash
python signs/kristers_kalnins/live.py      # logs, kurā redzams, kā modelis mācās (ap 1 min)
python signs/kristers_kalnins/train.py     # visi eksperimenti (ap 12 min uz Apple M3)
python signs/kristers_kalnins/evaluate.py  # testa rezultāts un report.html
```

`common.py` satur kopīgo kodu (attēlu ielāde, modelis, treniņš), `notes.py` secinājumus par attēliem.

## Modelis

32×32 attēls → 3 × (Conv2D 3×3, BatchNorm, ReLU, MaxPool) ar 32, 64, 128 filtriem → Linear 256 → Dropout → 43 klases.
20 epohas, Adam, mācīšanās solis pakāpeniski samazinās, seed 42.

## Eksperimenti (validācija, dalīta pa sērijām)

Katra versija pieliek vienu uzlabojumu iepriekšējai.

| Versija | Labākā accuracy | Secinājums |
|---|---:|---|
| 1. Bāzes modelis | 90.89% | stipri pārmācās |
| 2. + Roi izgriešana | 95.17% | fons vairs netraucē, lielākais ieguvums |
| 3. + BatchNorm | 97.69% | stabilāka un labāka mācīšanās |
| 4. + Dropout 0.5 | **98.77%** | mazāka pārmācīšanās, izvēlētais modelis |
| 5. + augmentācija | 98.71% | praktiski tāpat |
| 6. + klašu svari | 98.61% | praktiski tāpat |

Atšķirības starp 4., 5. un 6. versiju ir ļoti mazas un mērītas ar vienu seed, tāpēc no tām nevar secināt, kura
patiesībā ir labāka.

## Testa rezultāts

**Accuracy 98.49%, macro F1 97.75%** (12 630 attēli; mērķis bija vismaz 95%).

## Pārmācīšanās

Bāzes modelim mazākais validācijas loss ir 8. epohā (0.456). Pēc tam treniņa loss krītas līdz 0.0002 un treniņa
accuracy sasniedz 100%, bet validācijas loss pieaug līdz 0.573 un accuracy paliek ap 91%. Izvēlētajā modelī ar
Roi izgriešanu, BatchNorm un Dropout starpība ir daudz mazāka (treniņš 99.97%, validācija 98.6% pēdējā epohā).

## Biežāk jauktās zīmes

- 60 km/h → 80 km/h (17 no 450): cipari 6 un 8 mazā attēlā ir ļoti līdzīgi.
- 80 km/h beigas → Visu ierobežojumu beigas (13 no 150): abas ir pelēkas ar slīpu svītru.
- 80 km/h beigas → Apdzīšanas aizlieguma beigas kravas auto (9 no 150): tā pati forma un svītra.
- Bīstami pagriezieni → Krustojums ar mazāk svarīgu ceļu (9 no 90): trīsstūris ar tumšu simbolu centrā.

## Trīs pārliecinātākās kļūdas

| Testa nr. | Patiesībā | Modelis | Iemesls |
|---|---|---|---|
| 2054 | Citas briesmas | Luksofors | pāreksponēts attēls, krāsu nobīde uz izsaukuma zīmes izskatās kā luksofora gaismas |
| 7330 | 100 km/h | 120 km/h | ļoti tumšs un izplūdis, atšķiras tikai vidējais cipars |
| 2494 | 50 km/h | 30 km/h | tumšs, mazs kontrasts, 5 un 3 grūti atšķirt |
