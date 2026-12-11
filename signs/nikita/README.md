# Ceļa zīmju atpazīšana (GTSRB) — Nikita

Atskaite: **[report/report.html](report/report.html)**. Uzdevums: [signs/RULES.md](../RULES.md).

```bash
pip install torch torchvision pandas pillow matplotlib scikit-learn
python signs/nikita/live.py       # grafiskā vide: treniņš tiešraidē (1–2 min, katrs 8. attēls)
python signs/nikita/train.py      # visi eksperimenti, svari -> weights/ (Git tos neliek)
python signs/nikita/evaluate.py   # testa kopa + report/report.html
```

## Eksperimenti (validācija dalīta pa sērijām, seed=42)

| ID | Izmaiņa | Val acc | Labākā epoha |
|---|---|---:|---:|
| E0 | Bāze: 2×Conv2D, 32×32 | 94,51 % | 15 |
| E1 | + BatchNorm, Dropout, 3 bloki | 98,35 % | 14 |
| E2 | + Roi izgriešana | 99,05 % | 15 |
| **E3** | **+ augmentācija (rotācija, nobīde, gaišums, bez spoguļošanas)** | **99,09 %** | 12 |
| E4 | + klašu svari | 98,99 % | 14 |

## Testa rezultāts (labākais E3, 12 630 attēli)

**Accuracy 98,03 %, macro F1 96,31 %** (mērķis ≥ 95 %). Kļūdu matrica, dvīņu zīmes, filtru redze un
3 pārliecinātākās kļūdas — atskaitē (6.–8. att.). Kļūdas pārsvarā ir ļoti tumši, izplūduši vai mazi attēli
un līdzīgas ātruma zīmes (cipari atšķiras tikai ar vienu simbolu).

## Drošība

- Svarus ielādē ar `torch.load(..., weights_only=True)`, kešu ar `np.load(..., allow_pickle=False)` —
  svešs fails nevar izpildīt kodu.
- Keša nosaukums no SHA-1 (nevis `hash()`, kas mainās starp palaišanām).
