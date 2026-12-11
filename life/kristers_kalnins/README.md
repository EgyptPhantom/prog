# Game of Life (Kristers Kalniņš)

## Palaišana

```bash
python3 life.py
```

Papildu bibliotēkas nav vajadzīgas (tikai `tkinter`).

## Noteikumi

- Dzīva šūna ar 2 vai 3 kaimiņiem paliek dzīva.
- Tukša šūna ar tieši 3 kaimiņiem atdzimst.
- Visas pārējās šūnas ir mirušas.

Nākamo paaudzi `next_generation` raksta jaunā laukumā, tāpēc visas šūnas mainās vienlaikus.

## Papildinājumi

- Zīmēšana un dzēšana ar peli (klikšķis vai vilkšana).
- Pogas `Start`/`Pause` (arī atstarpes taustiņš), `Step`, `Random`, `Clear`.
- Ātruma slīdnis.
- Gatavas figūras: Glider, Blinker, Pulsar, Gosper glider gun.
- Citi noteikumi: Conway, HighLife, Day & Night, Seeds.
- Šūnas krāsa rāda tās vecumu.
- Paaudžu un dzīvo šūnu skaitītājs.
- `Wrap edges`: laukuma malas savienotas.
