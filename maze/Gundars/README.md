# Gundars — labirints

Programma [`labirints.py`](labirints.py) nolasa labirintus no `.txt` failiem, atrisina tos ar 5 algoritmiem,
parāda risinājumu ar PacMan animāciju un salīdzina soļu skaitu, pārbaudīto šūnu skaitu un laiku.
Vajadzīga tikai Python standarta bibliotēka (`tkinter`).

## Palaišana

No repozitorija saknes:

```bash
python maze/Gundars/labirints.py               # grafiskā programma
python maze/Gundars/labirints.py --salidzinat  # tabula konsolē: visas kartes × visi algoritmi
```

Grafiskajā programmā:

- **Karte**: visas atrastās kartes. Sākumā ir mana karte, tad kopīgās un kursa biedru kartes.
- **Risināt**: vispirms zilā krāsā parāda, kuras šūnas algoritms pārbaudīja. Tad uz atrastā ceļa
  parādās punkti, un PacMan tos apēd.
- **Salīdzināt algoritmus**: visi 5 algoritmi vienā kartē. Tabulā ir soļi, pārbaudītās šūnas un laiks,
  un animācija tos parāda pēc kārtas.
- **Visas kartes**: tabula ar visām kartēm un visiem algoritmiem.
- **Ātrums**: no lēna (redzams katrs solis) līdz ātram.

## Kā tiek atrastas kartes

Programma pati meklē visus `.txt` failus mapē `maze/` un visās tās apakšmapēs (`Path.rglob`), tāpēc
kursa biedru jaunās kartes parādās bez koda izmaiņām.

- **Kopijas**: vienādu karti citā mapē rāda vienu reizi un norāda, kur vēl tā atrodas.
- **Nederīgi faili** (nav taisnstūris, nav tieši viena `A` un `B`, neatļauti simboli) netiek atvērti.
  Programma tos izlaiž un parāda iemeslu. Piemēram, `Kristers/*.txt` ir izvades teksts, nevis karte.

Saprot kopīgo formātu (`#` siena, atstarpe eja, `A` sākums, `B` mērķis) un arī biežākos citus
apzīmējumus (`X` siena, `.` eja, `S` sākums, `E` mērķis).

## Algoritmi

| Algoritms | Kā darbojas | Īsākais ceļš? |
|---|---|---|
| BFS (plašumā) | Rinda: pārbauda šūnas slāni pa slānim | Vienmēr |
| DFS (dziļumā) | Steks: iet dziļi, līdz strupceļam, tad atpakaļ | Nē |
| A* | Prioritāšu rinda pēc noietā ceļa + Manhetenas attāluma līdz mērķim | Vienmēr |
| Alkatīgais (greedy) | Prioritāšu rinda tikai pēc attāluma līdz mērķim | Nē |
| Labās rokas likums | Iet, turot labo roku pie sienas; cilpas beigās izmet | Nē |

Laiku mēra ar `time.perf_counter()` bez animācijas. Mazām kartēm tas ir vidējais no vairākām palaišanām,
jo viena palaišana ir īsāka par milisekundi.

## Mana karte

[`gundars_karte.txt`](gundars_karte.txt) (31×61) ir pilnīgi jauna karte, nevis kopija. To uzģenerēja
pati programma ar `seed=2026`:

```bash
python maze/Gundars/labirints.py --jauna-karte maze/Gundars/gundars_karte.txt --seed 2026 --izmers 31 61
```

1. Labirintu izrok ar dziļuma meklēšanu.
2. Ap 6 % iekšējo sienu nojauc, tāpēc veidojas **cilpas** un uz mērķi ved vairāki ceļi.
3. Vidū ir atvērta **istaba ar kolonnām**.
4. Sākums `A` ir kreisajā malā, mērķis `B` ir augšējā labajā stūrī.

Cilpu skaits kartē ir `malas − šūnas + 1`. Kopīgajās kartēs cilpu ir 0–3, tāpēc tur BFS, DFS, A* un
alkatīgais atrod vienu un to pašu ceļu. Manā kartē ir 122 cilpas, tāpēc ceļu ir daudz un ir redzama algoritmu
atšķirība (skat. rezultātus zemāk).

## Rezultāti (`--salidzinat`)

| Karte | Algoritms | Soļi | Pārbaudītas šūnas | Laiks, ms |
|---|---|---:|---:|---:|
| **gundars_karte** 31×61 | BFS | **116** | 919 | 3,2 |
| | DFS | 152 | 169 | 0,7 |
| | A* | **116** | 790 | 3,8 |
| | Alkatīgais | 228 | 313 | 1,3 |
| | Labās rokas likums | 220 | 281 | 0,5 |
| maze_25x41 | BFS / DFS / A* / Alkatīgais | 76 | 286 / 77 / 222 / 77 | 0,7 / 0,2 / 0,7 / 0,2 |
| | Labās rokas likums | 240 | 405 | 0,7 |
| maze_201x301 | BFS / DFS / A* / Alkatīgais | 5848 | 27 870 / 14 791 / 26 791 / 14 662 | 141 / 63 / 260 / 80 |
| Artūrs/karte_31x61 | BFS / A* | 102 | 995 / 477 | 1,6 / 1,9 |
| | DFS | 266 | 364 | 0,7 |
| | Alkatīgais | 124 | 153 | 0,4 |

Pilnā tabula visām 8 kartēm: `python maze/Gundars/labirints.py --salidzinat`. Laiki dažādos datoros atšķiras.

## Secinājumi

1. **BFS un A\*** vienmēr atrod īsāko ceļu. Manā kartē tas ir 116 soļi, bet DFS atrod 152 un alkatīgais 228.
   A* pārbauda mazāk šūnu nekā BFS (790 pret 919, Artūra kartē 477 pret 995), jo attāluma novērtējums
   to virza uz mērķi.
2. **DFS un alkatīgais** pārbauda vismazāk šūnu un ir visātrākie, bet to ceļš var būt daudz garāks.
3. **Kartēs ar maz cilpām** (kopīgās kartes: 0–3 cilpas) BFS, DFS, A* un alkatīgais atrod vienu un to pašu
   ceļu. Atšķiras tikai darba apjoms: BFS pārbauda gandrīz visu labirintu, DFS un alkatīgais daudz mazāk.
4. **Labās rokas likumam** nevajag atmiņu par visu karti, bet pat dažas cilpas liek tam iet garu
   apkārtceļu gar sienu (maze_25x41: 3 cilpas, 240 soļi pret 76). Kartēs bez cilpām (maze_201x301,
   Daniels) tas atrod to pašu ceļu kā pārējie, tikai pārbauda daudz vairāk šūnu.
5. Lielajā kartē (201×301) A* ir lēnāks par BFS, lai gan pārbauda mazāk šūnu. Iemesls ir prioritāšu rinda
   (`heapq`), kas katram solim prasa vairāk darba nekā parasta rinda (`deque`).
