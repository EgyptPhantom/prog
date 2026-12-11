# Labirints

```
python maze.py
```

Vajadzīga tikai Python standarta bibliotēka (tkinter), tāpēc `requirements.txt` nav.

## Ko programma dara

- **Atrod visas kartes.** Programma pārmeklē mapi `maze/` un visas kursa biedru apakšmapes un nolasa
  katru `.txt` failu. Vienādas kartes sarakstā rāda vienreiz, ar piezīmi, cik kopiju atrastas.
  Ja failā aiz kartes ir tukša rinda un vēl kaut kas (piemēram, pierakstīts atrisinājums), programma
  nolasa tikai karti.
- **Atrisina** ar 4 algoritmiem:

  | Algoritms | Kā meklē | Ceļš |
  |---|---|---|
  | BFS | apskata šūnas pa slāņiem: vispirms visas 1 soļa attālumā, tad 2, ... | vienmēr īsākais |
  | DFS | iet pa vienu eju līdz galam, tad atgriežas | var būt ļoti garš |
  | Greedy | vienmēr iet uz to šūnu, kas tuvāk mērķim (Manhetenas attālums) | ne vienmēr īsākais |
  | A* | kā BFS, bet priekšroku dod šūnām mērķa virzienā | vienmēr īsākais |

- **Parāda vizuāli.** Vispirms redzams, kuras šūnas algoritms apskatīja, tad PacMan noiet atrasto ceļu
  un apēd punktus.
- **Salīdzina.** Poga „Salīdzināt visas kartes” palaiž visus algoritmus uz visām kartēm un parāda
  soļu skaitu, apskatīto šūnu skaitu un laiku. Rezultātu saglabā failā
  [salidzinajums.md](salidzinajums.md).
- **Jaunas kartes.** Poga „Ģenerēt” izveido nejaušu labirintu ar cilpām un istabām, „Saglabāt…”
  to saglabā kopīgajā formātā.

## Mana karte: [karte_31x61.txt](karte_31x61.txt)

Kopīgajās kartēs ceļu ir maz, tāpēc vairums algoritmu atrod vienu un to pašu ceļu. Manā kartē ir
cilpas un atklātas istabas, tāpēc algoritmu atšķirības ir labi redzamas:

| Algoritms | Soļi | Apskatītas šūnas |
|---|---:|---:|
| BFS | 102 | 994 |
| DFS | 594 | 840 |
| Greedy | 118 | 169 |
| A* | 102 | 477 |

BFS un A* atrod īsāko ceļu, bet A* apskata uz pusi mazāk šūnu. Greedy ir ātrākais, bet tā ceļš ir garāks
par 16 soļiem. DFS ceļš ir gandrīz 6 reizes garāks par īsāko.

Lielajā kartē 201×301 ir tikai viens ceļš uz mērķi, tāpēc visi algoritmi atrod to pašu ceļu
(5848 soļi). Tur A* ir lēnākais, jo prioritāšu rinda maksā vairāk, nekā tā ietaupa.
