# Ceļa zīmju atpazīšana (GTSRB) — Martins Vaivods

Uzdevuma prasības: [signs/RULES.md](../RULES.md).

## Palaišana

Pirmā datu ielāde lejupielādē ap 365 MB. No repozitorija saknes:

```bash
pip install pandas pillow matplotlib scikit-learn torch
python signs/martins_vaivods/live.py
python signs/martins_vaivods/train.py
python signs/martins_vaivods/evaluate.py
```

`live.py` atver atjaunojamu logu ar ātru treniņu katram 8. treniņa attēlam un 9 validācijas attēliem. Tas
neizmanto testa kopu. `train.py` veic pilno treniņu un piecus salīdzināmus eksperimentus; modeļa izvēle balstās
tikai uz validācijas kopu. `evaluate.py` vienu reizi novērtē labāko modeli testa kopā un izveido
[HTML atskaiti](report/report.html) ar grafikiem un testa kļūdu analīzi.
Zīmju režģī ir tumši un mazāk asi testa attēli; divi papildu paraugi ir nedaudz pagriezti tikai
vizualizācijai, un tie neietekmē testa metrikas.

## Eksperimenti

| Eksperiments | Validācijas accuracy | Labākā epoha |
|---|---:|---:|
| Bāzes CNN | 93,23% | 11 |
| + Roi izgriešana | 95,75% | 11 |
| + BatchNorm | 98,01% | 9 |
| + Dropout | 97,97% | 11 |
| + Augmentācija un klašu svari | **98,05%** | 9 |

Uzlabojumi tiek pievienoti pakāpeniski, un eksperiments tiek izvēlēts pēc validācijas kopas.

## Gala vērtējums un kļūdu analīze

| Metrika | Rezultāts |
|---|---:|
| Testa accuracy | **97,89%** |
| Macro F1 | **0,9743** |

Mērķis — vismaz 95% testa accuracy — ir sasniegts. Labākajam modelim izmantota Roi izgriešana, BatchNorm,
Dropout (0,3), augmentācija un klašu svari. Treniņa līknēs labākā validācijas loss ir 12. epohā; pēc tās
validācijas loss nedaudz svārstās, tāpēc pārmācīšanās sākums nav izteikts.

**Trīs pārliecinošākās kļūdas** (skat. 7. att. atskaitē):

1. `Test/11616.png`: “Apbraukt pa labi” → “Taisni vai pa kreisi” (100,0%). Abas ir zilas virziena zīmes;
   attēlā smalkā bultas forma var būt grūti atšķirama.
2. `Test/02494.png`: “50 km/h” → “30 km/h” (99,8%). Attēls ir tumšs, un ciparu atšķirīgās līnijas ir
   grūtāk saskatāmas.
3. `Test/07330.png`: “100 km/h” → “120 km/h” (99,8%). Mazajā ātruma zīmē cipari ir izplūduši un tiem ir
   līdzīga forma.

Šie skaidrojumi ir vizuālas hipotēzes; testa kopa izmantota tikai gala vērtējumam, nevis modeļa izvēlei.

Modeļa svari (`best.pt`), lejupielādētie dati un lokālie rezultātu JSON faili nav jāiesniedz. Tos izslēdz
`.gitignore`; atskaites HTML un PNG attēli ir iesniedzami.
