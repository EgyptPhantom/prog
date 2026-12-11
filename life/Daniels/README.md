# Dzīvības spēle

## Palaišana ar Python

Nepieciešams Python 3.14 vai jaunāks ar `tkinter`. Windows instalētājs pievieno `tkinter` automātiski.

1. Atver `life/Daniels` mapi.
2. Ar dubultklikšķi palaid `Palaist_speli.bat`.

Vai PowerShell terminālī no šīs mapes palaid ar pilno ceļu:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python314\python.exe" game_of_life.py
```

VS Code gadījumā atver `game_of_life.py`, izvēlies **Select Interpreter** un norādi `Python314\python.exe`; pēc instalēšanas var būt jāaizver un no jauna jāatver VS Code.

Vai terminālī no šīs mapes palaid:


## Vadība

- **Sākt / Pauze** un **Solis** vada simulāciju; ātruma slīdnis maina paaudžu tempu.
- Velc ar kreiso peles pogu, lai pievienotu šūnas, vai ar labo, lai tās dzēstu. To var darīt arī simulācijas kustības laikā.
- Dzīvās šūnas laukumā tiek attēlotas vairākās krāsās.
- **Nejauši**, gatavās figūras un JSON saglabāšana/atvēršana palīdz veidot un turpināt simulācijas.

Laukums ir 48 × 32 šūnas. Ārpus lauka šūnas ir nedzīvas.
