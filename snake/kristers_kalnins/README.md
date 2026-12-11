# Čūska, kas mācās (Kristers Kalniņš)

## Palaišana

No šīs mapes:

```bash
../../.venv/bin/python live.py
```

```bash
../../.venv/bin/python train.py
```

`live.py` parāda mācīšanos logā; tajā var arī skatīties iemācīto čūsku ("Gudrā čūska") un spēlēt pašam
("Spēlēju pats": bultiņas vai WASD, atstarpe sāk no jauna). `train.py` veic visus eksperimentus (apmēram 1 minūte), saglabā `q_table.json` un
izveido [atskaiti](report/report.html). Bibliotēkas: `matplotlib` (tikai atskaitei).

## Kā tas strādā

Stāvoklis ir jā/nē skaitļu virkne. Q tabulā katram stāvoklim ir 3 skaitļi (taisni, pa labi, pa kreisi).
Pēc katra soļa: `Q(s,a) ← Q(s,a) + α · (r + γ · max Q(s',a') − Q(s,a))`, kur α = 0.1, γ = 0.9.

Savas pazīmes (kopā ar 11 `basic_features` ir 17):

- 3 pazīmes: vai briesmas ir 2 šūnas uz priekšu taisni, pa labi vai pa kreisi (pa pagrieziena virzienu);
- 3 pazīmes: vai gājiens ved strupceļā. Saskaita no tās šūnas sasniedzamās brīvās šūnas (līdz čūskas garumam).
  Tā ir tikai pazīme: ceļu līdz ābolam nemeklē, un gājienu izvēlas Q tabula.

## Eksperimenti

Katrā 3000 treniņa spēles, katrs pievieno vienu izmaiņu. Vidējie āboli 20 spēlēs (seed 42–61).

| Versija | karte_1 | karte_2 | karte_3 | mana karte | Izvēlei (seed 200–219) |
|---|---:|---:|---:|---:|---:|
| Nejaušais | 0.0 | 0.1 | 0.0 | 0.0 | |
| Bāzes (ε = 0.1, karte_1) | 22.9 | 8.6 | 4.4 | 2.6 | 12.7 |
| + ε samazināšana | 22.9 | 5.6 | 6.5 | 0.9 | 9.9 |
| + savas pazīmes | 32.8 | 4.9 | 1.6 | 2.5 | 13.1 |
| **+ treniņš 3 kartēs** (izvēlēts) | 28.1 | 29.4 | 7.5 | 5.5 | **24.5** |
| + atalgojuma palīgs | 28.1 | 24.7 | 16.8 | 10.1 | 24.2 |

Labāko versiju izvēlas pēc atsevišķiem seed (200–219, vidēji karte_1–3), nevis pēc turnīra seed.
Pēdējās divas versijas izvēles testā ir gandrīz vienādas (24.5 un 24.2). Turnīra seed atalgojuma palīgs būtu
nedaudz labāks, īpaši karte_3, bet pēc turnīra rezultāta izvēli nemainīju.
Atalgojuma palīgs (tikai treniņā): +0.1 par soli tuvāk ābolam, −0.15 par soli tālāk.

## Secinājumi

- **ε samazināšana** stipri uzlabo treniņa līkni (mazāk nejaušu gājienu), bet testā bez izpētes karte_1 rezultāts
  nemainās.
- **Savas pazīmes** dod labāko rezultātu karte_1 (32.8), bet, trenējot tikai karte_1, rezultātu kartēs ar sienām
  pasliktina: karte_2 5.6 → 4.9, karte_3 6.5 → 1.6 (pret bāzes aģentu: 8.6 un 4.4). Neredzēti stāvokļi to
  neizskaidro: tie ir tikai 1.4% un 1.1% gājienu. Iespējams, pie iekšējām sienām tās pašas pazīmes nozīmē citu
  situāciju nekā atklātā kartē.
- **Treniņš 3 kartēs** deva lielāko lēcienu karte_2 (4.9 → 29.4).
- **Kāpēc bāzes aģents sliktāk spēlē ar sienām:** tas redz tikai briesmas blakus šūnā un ābola pusi. Ja ābols ir
  aiz sienas, tas velk taisni sienas virzienā, un čūska sāk riņķot. 100 spēlēs riņķošana: karte_1 0, karte_2 55,
  karte_3 79, mana karte 78 (4. attēls atskaitē).
- **Pārnese uz manu karti** (nav trenēta): 5.5 āboli, 70 no 100 spēlēm beidzas ar riņķošanu.

## Faili

`agent.py` turnīram, `train.py` treniņš un atskaite, `live.py` animācija, `karte.txt` mana karte,
`q_table.json` iemācītā tabula, `report/` atskaite.
