# Labirinta risinātājs

Programma nolasa kopīgo teksta karšu formātu (`#` siena, atstarpe eja, `A` sākums, `B` mērķis), pārbauda kartes formu un simbolus, salīdzina BFS, DFS un A* un izvada karti ar maršrutu, atzīmētu ar `*`.

Palaišana no repozitorija saknes:

```sh
python maze/Enia/maze_solver.py maze/Enia/karte.txt
```

Visu atrasto karšu saraksts (programma automātiski meklē `.txt` failus kopīgajā `maze` mapē un tās apakšmapēs):

```sh
python maze/Enia/maze_solver.py --list
```

Var padot jebkuru citu karti:

```sh
python maze/Enia/maze_solver.py maze/maze_15x25.txt
```

BFS un A* atrod īsāko ceļu, DFS atkarībā no meklēšanas secības var atrast garāku. Salīdzinājumā redzams ceļa soļu skaits, pārbaudīto šūnu skaits un izpildes laiks. Atkarību nav — izmantota Python standarta bibliotēka.
