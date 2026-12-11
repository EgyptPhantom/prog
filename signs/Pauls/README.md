# Ceļa zīmju atpazīšana — Pauls

## Eksperimentu tabula

| Eksperiments | Validācijas accuracy |
|---|---:|
| baseline | 98.8889% |
| augmentation | 98.9655% |
| batchnorm_dropout | 99.0294% |

**Labākais modelis:** `batchnorm_dropout`

## Gala testa rezultāts

- **Accuracy:** 98.5273%
- **Macro F1:** 0.9762

## Palaišana

```bash
python signs/Pauls/live.py
python signs/Pauls/train.py
python signs/Pauls/evaluate.py
```

## Pilnā atskaite

[Atvērt report/report.html](report/report.html)

## Kļūdu analīze

Pats modelis bija vispārliecinātākais par 3 kļūdām, kas redzamas `report/top_errors.png`. Tās bieži saistītas ar slīpumu, fona pārklājumu, zemu izšķirtspēju vai līdzīgām zīmju formām. Nepieciešams detalizētāks vizuālais salīdzinājums ar pareizu pareizo klasi atrodams pilnā atskaitē.

## Reproducējamība

Viss nejaušo procesu kods lieto `seed=42`; treniņš un validācija dalīti pa GTSRB sērijām ar `split_train_val`. Testa kopa tiek izmantota tikai `evaluate.py`.
