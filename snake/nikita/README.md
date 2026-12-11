# Čūska, kas mācās (Q-learning) — Nikita

Atskaite: **[report/report.html](report/report.html)**. Uzdevums: [snake/RULES.md](../RULES.md).

```bash
python snake/nikita/live.py       # animēta mācīšanās: karte, ātrums (Turbo ~1 min), līkne, ε, rekords
python snake/nikita/train.py      # visi eksperimenti -> q_table.json, report/results.json
python snake/nikita/report.py     # report/report.html (vajag numpy, matplotlib, Pillow)
python -m unittest discover -s snake/nikita -p "test_*.py"
```

Aģents (`agent.py`) tikai izvēlas darbību ar lielāko Q vērtību; ceļa meklēšanas (BFS/A*) nav.
Moduļa nosaukums `nikita_qlearn.py` ir unikāls, lai turnīrā nesajuktos ar citu studentu `qlearn.py`.

## Pazīmes

- `basic_features` — bāze (11 jā/nē).
- **Manas:** katrai darbībai drošība (0 nāve, 1 strupceļš — vietas mazāk par garumu un aste nav sasniedzama,
  2 šaurs, 3 brīvs), ābols priekšā/aizmugurē un pa labi/pa kreisi (relatīvi pret čūsku), brīvais attālums uz priekšu,
  un **izsalkums** — vai čūska ilgi nav ēdusi (pret riņķošanu). Relatīvās pazīmes der jebkurai kartei.

## Eksperimenti

| ID | Izmaiņa |
|---|---|
| E1 | Bāze: basic_features, karte_1, ε=0,1 |
| E2 | + ε samazināšana 1 → 0,01 |
| E3 | + treniņš 5 kartēs |
| E4 | + savas pazīmes (drošība/strupceļš, relatīvs ābols) |
| E5 | + izsalkuma pazīme, ilgāks treniņš, α samazināšana |

Turnīra sēklas 42–61 (vidēji āboli):

| Aģents | karte_1 | karte_2 | karte_3 | mana karte (pārnese) |
|---|---:|---:|---:|---:|
| Nejaušais | 0,0 | 0,0 | 0,0 | 0,0 |
| Bāze E1 | 14,2 | 1,8 | 0,8 | 1,5 |
| **Labākais E5** | **42,5** | **40,8** | **24,9** | **24,6** |

Pašreizējā tabula un atskaite iegūta ar `train.py --fast` (10× mazāk spēļu). Pilnā `train.py` treniņā
(25 000 spēles) izstrādes sēklās E5 sasniedza ~46 ābolus vidēji.

## Secinājumi

- Bāze kartēs ar sienām krītas (14 → 1–2), jo `basic_features` redz tikai blakus šūnu un nezina, ka aiz
  stūra ir strupceļš.
- Strupceļa pazīme samazina nāvi savā ķermenī un sienās, izsalkuma pazīme — riņķošanu (badu).
- Q tabula der, jo stāvokļu ir ~500; ja stāvoklis būtu viss laukums, kombināciju būtu astronomiski daudz.
