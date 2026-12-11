# Eduarda labirinta risinātājs

Izvēlies karti un vēro, kā BFS, DFS vai A* atrod ceļu no **A** līdz **B**. Pa eju var pārvietoties uz augšu, leju, pa kreisi un pa labi. Katrs gājiens maksā vienu soli.

## Palaišana

Vajadzīgs Python 3 ar tkinter. No repozitorija saknes izpildi komandu

```sh
python maze/eduards_smilga/maze.py
```

Ja terminālī Python 3 komanda ir `python3`, lieto to `python` vietā. No pašas programmas mapes pietiek ar `python maze.py`.

## Kā lietot

- Sarakstā **Karte** izvēlies failu. Sākumā ir izvēlēta Eduarda 21 × 41 karte. Programma atrod teksta failus visā `maze/` mapē pēc programmas atrašanās vietas. Sarakstā redzams ceļš līdz failam, tāpēc var atšķirt arī vienādi nosauktas kartes.
- Izvēlies **Algoritms** un spied **Risināt**. Zilā krāsā parādās pārbaudītās šūnas, oranžā krāsā iezīmējas atrastais ceļš. Tad dzeltenais PacMan to noiet no zaļā sākuma līdz sarkanajam mērķim.
- Ar slīdni **Ātrums** regulē animācijas gaitu. **Bez animācijas** uzreiz parāda rezultātu. Šo pogu var nospiest arī animācijas laikā, piemēram, lielajā 201 × 301 kartē.
- **Salīdzināt visus** atver trīs algoritmu rezultātu tabulu izvēlētajai kartei. **Salīdzināt visas kartes** parāda vienu rindu katram derīgās kartes un algoritma pārim. Tabulu var ritināt.
- Ja kāds fails ir bojāts, poga **Karšu kļūdas** parāda faila nosaukumu un iemeslu. Derīga karte, kurā mērķis nav sasniedzams, paliek sarakstā un iegūst rezultātu **Nav ceļa**.

## Algoritmi un mērījumi

| Algoritms | Kā izvēlas nākamo šūnu | Vai garantē īsāko ceļu? |
| --- | --- | --- |
| BFS (meklēšana platumā) | Ar rindu pārbauda visus viena attāluma kaimiņus pirms nākamā slāņa. | Jā |
| DFS (meklēšana dziļumā) | Ar steku seko vienam atzaram un pēc tam atgriežas pie atlikušajiem. | Nē |
| A* | Saskaita jau noietos soļus un Manhetenas attālumu līdz mērķim jeb rindu un kolonnu starpību absolūtās vērtības. | Jā |

**Ceļš** rāda gājienu skaitu no A līdz B. **Apmeklētās šūnas** ir šūnas, ko algoritms izņēma no rindas vai steka pārbaudei, ieskaitot sākumu un sasniegto mērķi. **Laiks** milisekundēs ietver meklēšanu un ceļa atjaunošanu. Kartes nolasīšana, zīmēšana un animācija šajā laikā neietilpst.

### Secinājums

Eduarda kartē BFS un A* atrada īsāko ceļu **88 soļos**. DFS izvēlējās garāku atzaru un nogāja **164 soļus**. A* pārbaudīja 343 šūnas, BFS pārbaudīja 388. Tomēr šajā kartē no septiņiem mērījumiem mazākais mediānas laiks bija BFS (0,24 ms). Kopīgajā 201 × 301 kartē ātrākais bija DFS (14,56 ms), un visi trīs atrada 5848 soļu ceļu. Laiki mainās atkarībā no datora un kartes.

## Kartes formāts

Saglabā karti kā UTF-8 teksta failu ar paplašinājumu `.txt` jebkurā `maze/` apakšmapē un pārstartē programmu. Siena ir `#` vai `X`, eja ir atstarpe vai punkts. Vajadzīgs tieši viens sākums (`A` vai `S`) un viens mērķis (`B` vai `E`). Īsākās rindas programma labajā pusē papildina ar sienām.

## Testi

No repozitorija saknes palaid

```sh
python -m unittest discover -s maze/eduards_smilga -v
```

Testi pārbauda īsāko ceļu, nesasniedzamu mērķi, abu simbolu kopu nolasīšanu, bojātu failu izlaišanu, atrasto karšu ielādi un Eduarda kartes atrisināmību.
