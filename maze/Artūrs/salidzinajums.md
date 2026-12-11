# Meklēšanas algoritmu salīdzinājums

Programma [maze.py](maze.py) katru karti atrisina ar 4 algoritmiem: BFS, DFS, Greedy un A*.
Programma automātiski atrod visas kartes mapē `maze/` un kursa biedru apakšmapēs. Vienādas kartes
tā apvieno, tāpēc tabulā ir 6 dažādas kartes.

- **Soļi** — atrastā ceļa garums (cik gājienu no `A` līdz `B`).
- **Apskatītas šūnas** — cik šūnas algoritms izņēma no rindas un pārbaudīja. Jo mazāk, jo mazāk darba.
- **Laiks** — ātrākais no līdz 5 mērījumiem, milisekundēs. Mazās kartēs laiks ir zem 1 ms, tāpēc tur
  tas ir neprecīzs. Šūnu skaits ir uzticamāks rādītājs.

## Īsumā

| Algoritms | Vai ceļš vienmēr īsākais? | Apskatītās šūnas | Piezīmes |
|---|---|---|---|
| BFS | jā | daudz — iet uz visām pusēm vienādi | vienkāršs un drošs |
| DFS | **nē** — manā kartē ceļš 5,8× garāks | dažreiz maz, dažreiz visvairāk | rezultāts atkarīgs no kaimiņu secības |
| Greedy | **nē** — manā kartē +16 soļi | vismazāk visās kartēs | ātrākais, bet var aiziet strupceļā |
| A* | jā | ~2× mazāk nekā BFS atvērtās kartēs | prioritāšu rinda katrai šūnai maksā vairāk |

## Rezultāti

| Karte | Izmērs | Algoritms | Soļi | Apskatītas šūnas | Laiks, ms |
|---|---|---|---:|---:|---:|
| `maze_15x25.txt` (+3 kopijas) | 15×25 | BFS | **42** | 106 | 0,07 |
| | | DFS | 98 | 158 | 0,12 |
| | | Greedy | **42** | **43** | 0,05 |
| | | A* | **42** | 75 | 0,09 |
| `maze_25x41.txt` (+5 kopijas) | 25×41 | BFS | **76** | 286 | 0,19 |
| | | DFS | 240 | 360 | 0,26 |
| | | Greedy | **76** | **77** | 0,09 |
| | | A* | **76** | 222 | 0,28 |
| `Daniels/maze_daniels.txt` | 31×51 | BFS | 268 | 522 | 0,35 |
| | | DFS | 268 | 743 | 0,53 |
| | | Greedy | 268 | **309** | 0,39 |
| | | A* | 268 | 421 | 0,52 |
| **`Artūrs/karte_31x61.txt`** (mana) | 31×61 | BFS | **102** | 994 | 0,68 |
| | | DFS | 594 | 840 | 0,65 |
| | | Greedy | 118 | **169** | 0,25 |
| | | A* | **102** | 477 | 0,67 |
| `Daniels/maze_daniels_large.txt` | 201×301 | BFS | 4104 | 9 699 | 6,8 |
| | | DFS | 4104 | 28 503 | 23,6 |
| | | Greedy | 4104 | **4 810** | 6,8 |
| | | A* | 4104 | 9 513 | 13,2 |
| `maze_201x301.txt` (+2 kopijas) | 201×301 | BFS | 5848 | 27 870 | 20,0 |
| | | DFS | 5848 | 22 467 | 18,6 |
| | | Greedy | 5848 | **14 661** | 21,6 |
| | | A* | 5848 | 26 781 | 39,7 |

Treknrakstā: īsākais ceļš un mazākais apskatīto šūnu skaits katrā kartē.

## Secinājumi

1. **Ceļa garums.** BFS un A* vienmēr atrod īsāko ceļu. DFS ceļš ir 2,3× (15×25), 3,2× (25×41) un
   5,8× (mana karte) garāks par īsāko. Greedy kopīgajās kartēs atrada īsāko ceļu, bet manā kartē
   tā ceļš ir par 16 soļiem garāks (118 pret 102).
2. **Kartes ar vienu ceļu.** Abās lielajās kartēs un Daniela 31×51 kartē no `A` līdz `B` ved tikai
   viens ceļš, tāpēc visi algoritmi atrod to pašu ceļu. Tur atšķiras tikai darba apjoms.
3. **Apskatītās šūnas.** Greedy visās kartēs apskata vismazāk šūnu. Kopīgajās mazajās kartēs tas
   apskata tikai par vienu šūnu vairāk nekā ceļa garums. A* atvērtās kartēs apskata apmēram uz pusi
   mazāk nekā BFS (manā kartē 477 pret 994). Labirintos ar garām, līkumotām ejām A* priekšrocība
   gandrīz pazūd (26 781 pret 27 870). DFS ir neparedzams: kartē 201×301 tas apskatīja mazāk nekā
   BFS, bet Daniela lielajā kartē gandrīz 3× vairāk.
4. **Laiks.** A* apskata mazāk šūnu, taču katra šūna tam maksā vairāk (`heapq` prioritāšu rinda
   pret parastu `deque`). Tāpēc lielajās kartēs A* ir lēnākais (39,7 ms pret 20,0 ms BFS).
   A* atmaksājas tad, ja Manhetenas attālums labi rāda virzienu uz mērķi, t. i., kartēs ar atklātām
   telpām un cilpām.
5. **Kāpēc mana karte.** Kopīgajās kartēs ceļu ir maz, tāpēc algoritmu atšķirības tajās ir grūti
   saskatīt. Manā kartē 31×61 ir cilpas un atklātas istabas, tāpēc tajā redzamas visas četras
   atšķirības: DFS garais ceļš, Greedy neoptimālais ceļš un tas, ka A* apskata divreiz mazāk
   šūnu nekā BFS, lai gan ceļš ir tikpat īss.

**Ko izvēlēties:** ja vajag īsāko ceļu, ņem A* (vai BFS, ja karte ir šaurs labirints bez atklātām
telpām). Ja pietiek ar jebkuru ceļu un svarīgs ātrums, ņem Greedy. DFS ceļa meklēšanai neder. Tas
ir noderīgs, piemēram, labirintu ģenerēšanai vai lai pārbaudītu, vai ceļš vispār eksistē.

---

*Tabulu var atjaunot programmā ar pogu „Salīdzināt visas kartes”. Tā pārraksta šo failu tikai ar
tabulu, bez secinājumiem.*
