# Labirints

Uzdevums un kartes formāts: [RULES.md](RULES.md).

Kopīgās kartes: `maze_15x25.txt`, `maze_25x41.txt`, `maze_201x301.txt`.

| Mape | Programma |
|---|---|
| [Enrijs](Enrijs/) | `pacman_maze.py` |
| [Ervins](Ervins/) | `maze_visualizer.py`, `solve_maze.py` |
| [Gundars](Gundars/) | `solve_maze.py` |
| [Kristers](Kristers/) | `maze_game.py` |
| [Martins](Martins/) | `pacman.py`, `solve_maze.py` |
| [nikita](nikita/) | `maze_visualizer.py`, `solve_maze.py` |
| [Pauls](Pauls/) | `Maze_visualizer.py` |
| [Peteris](Peteris/) | `maze_game.py`, `maze_game_25x41.py` |
| [Sabine](Sabine/) | `sabine_15x25.py`, `sabine_25x41.py` |
| [Valters K](Valters%20K/) | `pacman.py` |

## Ervins labirinta vizualizētājs

Palaišana no repozitorija saknes:

```sh
python3 maze/Ervins/maze_visualizer.py
```

Padod teksta kartes failu kā pirmo argumentu, lai atvērtu citu labirintu.

Izmanto **Play**, **Reset**, algoritma izvēlni un laika joslu, lai skatītu meklēšanu. **Space** aptur vai atsāk atskaņošanu; **← / →** pārvietojas par soli atpakaļ vai uz priekšu. Ātruma slīdnis maina notikumu skaitu vienā kadrā.

Izvēlnē **Search → Show bots side by side** vienā labirintā salīdzina citu mapju risinātājus. Kopīgajā laika joslā var sekot to meklēšanai un maršrutiem; paneļos redzams ceļa garums, izpētīto šūnu skaits, ja tas pieejams, un aprēķina laiks.

Papildu rīki izvēlnē:

- **File** — atvērt, saglabāt vai eksportēt risinājumu SVG / TXT formātā.
- **Search** — izpētīt visus zarus, salīdzināt mapju risinātājus vai iekrāsot šūnas pēc attāluma.
- **Maze** — ģenerēt labirintu, izvēlēties tā izmēru vai ieslēgt redaktoru.

Redaktorā izvēlies rīku un zīmē sienas vai dzēs koridorus. Klikšķini šūnā, lai pārvietotu A vai B. Nospied **Done**, lai atgrieztos meklēšanā. Izmaiņas saglabā ar **File → Save maze**.

Kartes formātā `#` apzīmē sienas, atstarpe — koridorus, `A` — sākumu, `B` — mērķi. Rindām jābūt vienāda garuma, ar tieši vienu A un B. Atļautas horizontālas un vertikālas kustības. BFS un A* atrod īsāko ceļu; DFS var atrast garāku. Neatrisināmas kartes var labot redaktorā. Attālumu iekrāsojums rāda īsāko iešanas attālumu no A.

## Kur to izmanto praksē

Ceļa meklēšana grafā: BFS, DFS, A*.

| Joma | Kā tas izpaužas |
|---|---|
| Navigācija | krustojumi ir virsotnes, ceļi — šķautnes ar garumu vai laiku |
| Robotputekļsūcēji un noliktavu roboti | telpas karte ir režģis ar šķēršļiem |
| Datortīklu maršrutēšana | pakete meklē lētāko ceļu starp maršrutētājiem |
| Spēļu varoņi | pretinieks atrod ceļu līdz spēlētājam |
| Elektronikas plates | celiņu izvietošana bez krustošanās |
| Evakuācijas plānošana | īsākais ceļš no katras telpas līdz izejai |

Pārbaudes:

```sh
python3 -m unittest discover -s maze/Ervins -p 'test_*.py'
```
