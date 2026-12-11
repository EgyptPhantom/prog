# Labirinta meklētājs

## Palaišana

Windows datorā ar Python 3.14 un Tkinter veic dubultklikšķi uz `Palaist_labirintu.bat`.

Vai PowerShell terminālī no šīs mapes palaid:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python314\python.exe" maze_solver.py
```

Nepieciešama tikai Python standarta bibliotēka; `requirements.txt` nav vajadzīgs.

## Iespējas

- Programma automātiski atrod un nolasa derīgās `.txt` kartes visā `maze/` mapē, arī studentu apakšmapēs.
- Karte tiek parādīta grafiski; dzeltenais aplis pārvietojas pa atrasto ceļu no `A` līdz `B`.
- Var palaist BFS, DFS vai A* un salīdzināt algoritmu soļu skaitu, izpildes laiku un apskatīto mezglu skaitu.
- Ātruma slīdnis maina ceļa animācijas tempu.
- `maze_daniels.txt` ir šim darbam izveidota 31 × 51 karte.
- `maze_daniels_large.txt` ir lielā 201 × 301 karte; tā automātiski parādās kartes izvēlnē.

Kartes formāts: `#` ir siena, atstarpe ir eja, `A` ir sākums un `B` ir mērķis. Katrai rindai jābūt vienāda garuma un kartē jābūt tieši vienam `A` un vienam `B`.
