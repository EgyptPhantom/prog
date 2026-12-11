# Game of Life — Dzīvības observatorija

Konveja šūnu automāts ar grafisko saskarni (py5).

```
pip install -r requirements.txt
python gameoflife_Enrijs.py
```

Vajadzīga bibliotēka `py5`, un tai savukārt vajag **Java 17** vai jaunāku.

## Vadība

| Darbība | Poga | Taustiņš |
|---|---|---|
| Sākt / pauzēt | PAUZĒT / SĀKT SIMULĀCIJU | `Space` |
| Viena paaudze | SOLIS | `N` |
| Notīrīt laukumu | NOTĪRĪT | `C` |
| Nejaušs laukums | JAUNS NEJAUŠS LAUKS | `R` |
| Lēnāk / ātrāk (1–20 paaudzes sekundē) | `−` / `+` | `-` / `+` |
| Sākuma figūra | figūru bibliotēka | `1`–`6` |
| Zīmēt vai dzēst šūnas | klikšķini vai velc pa režģi | |

Ja klikšķini uz tukšas šūnas, vilkšana zīmē. Ja uz dzīvas, vilkšana dzēš.

## Papildinājumi

- **Atstarošanās no malām.** Laukums nav ne tors, ne ar tukšumu aiz malas: kaimiņi aiz malas tiek
  spoguļoti atpakaļ režģī, tāpēc figūras pie malām uzvedas citādi nekā parastajā versijā.
- **Sešas gatavas figūras:** planieris, 92P156 (oscilators ar 156 paaudžu periodu), Gospera lielgabals,
  R-pentomino, ozolzīle un Diehard.
- **Krāsas pēc vecuma.** Jaunas šūnas ir ciāna krāsā, vecākas pāriet violetā.
- **Statistika:** paaudzes numurs, dzīvo šūnu skaits, dzimušās un mirušās šūnas pēdējā solī.
- **Modernizēts logs** ar vadības paneli, taustiņu atgādinājumiem un zvaigžņotu fonu.

Laukums ir 80 × 53 šūnas, logs 1360 × 850 pikseļi.
