# Programmēšanas kursa projekti

## Iesniegtie darbi

Atjaunots 2026-12-11. Skaitlis — darba vērtējums punktos, **X** — iesniegts, vēl nav novērtēts,
**–** — nav iesniegts. **Kopā** — visu novērtēto darbu punktu summa.
Par ko atņemti punkti un jautājumi aizstāvēšanai ir sadaļā [Vērtējumi](#vērtējumi) faila beigās.

| Students | Game of Life | Labirints | Tic-Tac-Toe | Blackjack | IMDB | Ceļa zīmes | Čūska | Kopā |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| [Arturs](#arturs) | X | 1,0 | 1,0 | 1,0 | 1,0 | X | X | **4,0** |
| [Daniels](#daniels) | X | 1,0 | 1,0 | 1,0 | 1,0 | X | X | **4,0** |
| [Darja](#darja) | X | 0,9 | 0,8 | 1,0 | 0,8 | – | – | **3,5** |
| [Eduards](#eduards) | X | 1,0 | 0,9 | 1,0 | 1,0 | X | – | **3,9** |
| [Emīls](#emīls) | X | 0,7 | 1,0 | 1,0 | 1,0 | – | – | **3,7** |
| [Enia](#enia) | – | 0,9 | – | – | – | – | – | **0,9** |
| [Enrijs](#enrijs) | X | 0,7 | 0,9 | 1,0 | 0,9 | – | – | **3,5** |
| [Ervīns](#ervīns) | – | 0,8 | 0,9 | 1,0 | – | – | X | **2,7** |
| [Gundars](#gundars) | – | 1,0 | 0,9 | 1,0 | 0,9 | X | X | **3,8** |
| [Kristers](#kristers) | X | 0,6 | 0,9 | 1,0 | 1,0 | X | X | **3,5** |
| [Martins](#martins) | X | 1,0 | 1,0 | 1,0 | 0,9 | X | X | **3,9** |
| [Nikita](#nikita) | – | 0,8 | 1,0 | 1,0 | 1,0 | X | X | **3,8** |
| [Pauls](#pauls) | – | 0,7 | 1,0 | 1,0 | 0,8 | – | X | **3,5** |
| [Pēteris](#pēteris) | X | 0,7 | 0,9 | 1,0 | 0,9 | X | X | **3,5** |
| [Sabīne](#sabīne) | – | 0,7 | 1,0 | 1,0 | – | – | – | **2,7** |
| [Valters](#valters) | X | 0,7 | 1,0 | 1,0 | 1,0 | X | X | **3,7** |
| [Žanete](#žanete) | – | 0,8 | – | – | – | – | – | **0,8** |

Ja tavs darbs ir gatavs, bet tabulā nav atzīmēts, iesūti to ar Pull Request.

## Darbi

- **Game of Life** — Konveja šūnu simulācija ar grafisko saskarni un paša izdomātiem papildinājumiem. [Noteikumi](life/RULES.md) · [Apraksts](life/README.md)
- **Labirints** — programma, kas nolasa labirintu no teksta faila, atrod un parāda ceļu no sākuma līdz mērķim. [Noteikumi](maze/RULES.md) · [Apraksts](maze/README.md)
- **Tic-Tac-Toe** — bots 15 × 15 laukumam: uzvar 5 simboli pēc kārtas, atklātne Swap2. [Noteikumi](tic-tac-toe/RULES.md) · [Apraksts](tic-tac-toe/README.md)
- **Blackjack** — bots, kas izvēlas likmi un gājienus un sacenšas turnīrā ar citiem botiem. [Noteikumi](blackjack/RULES.md) · [Apraksts](blackjack/README.md)
- **IMDB** — modelis, kas pēc filmas atsauksmes teksta nosaka, vai tā ir pozitīva vai negatīva. [Noteikumi](imdb/RULES.md) · [Apraksts](imdb/README.md)
- **Ceļa zīmes** — neironu tīkls, kas attēlā atpazīst vienu no 43 ceļa zīmju klasēm. [Noteikumi](signs/RULES.md) · [Apraksts](signs/README.md)
- **Čūska** — čūska, kas spēlē pati un mācās no atalgojuma (Q-learning) kartēs ar sienām. [Noteikumi](snake/RULES.md) · [Apraksts](snake/README.md)

<!-- vertejumi:sakums -->

## Vērtējumi

Novērtētajiem darbiem tabulā X vietā ir punkti. Iesniegts darbs dod 0,5 punktus, un vēl 0,1 par katru izpildīto
kritēriju (kritēriji ir zemāk). Ja punkti nav pilni, pie darba ir norādīts, par ko atņemts: to var izlabot un
iesūtīt ar Pull Request. Uz jautājumiem jāspēj atbildēt aizstāvēšanā, izskaidrojot savu darbu.

### Arturs

**Labirints: 1,0**

Jautājumi:

1. Kāpēc BFS un A* dod vienādu soļu skaitu, bet A* apskata mazāk šūnu?
2. Kāpēc alkatīgā meklēšana ne vienmēr atrod īsāko ceļu?
3. Kā tavs ģenerators izveido labirintu un ko dara parametrs `loops`?
4. Kāpēc DFS ceļš var būt daudz garāks par BFS ceļu?
5. Kāpēc kartes salīdzināšanai izmanto saturu (`to_text`), nevis faila nosaukumu?

**Tic-Tac-Toe: 1,0**

Jautājumi:

1. Kas ir VCF un kāpēc to meklē pirms alfa-beta?
2. Kā strādā alfa-beta nogriešana negamax formā?
3. Kāpēc iteratīvā padziļināšana palīdz ievērot laiku?
4. Kā tu klasificē „atvērtu četrinieku” un kāpēc tas nozīmē uzvaru?
5. Kāpēc novērtējumu var atjaunot inkrementāli, mainot tikai 4 līnijas?

**Blackjack: 1,0**

Jautājumi:

1. Kā tu aprēķini dīlera iznākumu varbūtības (17–21, bust) no atvērtās kārts?
2. Kā aprēķina HIT sagaidāmo vērtību? Kāpēc vajag rekursiju?
3. Kāpēc pret dīlera dūzi vai desmitnieku tavs bots dubulto retāk nekā pamatstratēģijā?
4. Kā no EV iegūsti likmi? Kāpēc pie +2 % liek maksimumu?
5. Ko parādīja `simulacija.py`?

**IMDB: 1,0**

Jautājumi:

1. Kā `TfidfVectorizer` pārvērš atsauksmi skaitļos? Kāpēc vektors ir „retināts”?
2. Kāpēc C izvēlies uz validācijas daļas, nevis testa kopas?
3. Kāpēc Naive Bayes bija vājāks par loģistisko regresiju? Ko nozīmē „naivais” pieņēmums?
4. Izvēlies vienu no 3 kļūdām un paskaidro, kāpēc modelis kļūdījās.
5. Ko rāda garuma analīze?

### Daniels

**Labirints: 1,0**

Jautājumi:

1. Kāpēc DFS ceļš nav īsākais? Kāpēc tas var būt ātrāks par BFS?
2. Kā A* izvēlas nākamo šūnu? Kas ir `heappush` prioritāte?
3. Ko tabulā nozīmē „apskatīti mezgli”, un kāpēc tas atšķiras starp algoritmiem?
4. Kā tu izveidoji 201×301 karti?
5. Kā programma atšķir derīgu karti no cita `.txt` faila?

**Tic-Tac-Toe: 1,0**

Jautājumi:

1. Kāpēc `get_move` bloķē tikai tad, ja pretiniekam ir tieši viena uzvaras rūtiņa? Kas notiek, ja divas?
2. Ko nozīmē svars 0,92 aizsardzībai un 0,72 pretinieka draudiem?
3. Kā `_pick_swap_two` izvēlas divus akmeņus?
4. Kāpēc tikai 10 kandidāti otrajā pārbaudē?
5. Kā tu bota domāšanu padziļinātu vēl vienu gājienu?

**Blackjack: 1,0**

Jautājumi:

1. Kā aprēķina Hi-Lo *running count* un *true count*?
2. Kāpēc likme aug, kad *true count* ir pozitīvs?
3. Kuras novirzes no pamatstratēģijas tu izmanto un kāpēc tieši pie tiem sliekšņiem?
4. Kāpēc maksimālā likme ir 80, nevis 200?
5. Kas mainītos, ja dīleris pārbaudītu blackjack (peek)?

**IMDB: 1,0**

Jautājumi:

1. Kā `TfidfVectorizer` pārvērš atsauksmi skaitļos? Kāpēc vektors ir „retināts”?
2. Kāpēc saglabāji modeli `imdb_model.joblib`? Kas notiek, ja maina `scikit-learn` versiju?
3. Kāpēc stop-vārdu izmešana rezultātu pasliktināja?
4. Pārliecinātākās kļūdas ir ar uzslavām pilnas atsauksmes, kas datos atzīmētas kā negatīvas. Ko tas saka par datiem?
5. Ko atgriež `predict_proba` un kā no tā iegūst pārliecību?

### Darja

**Labirints: 0,9**

Atņemts:

- L5 Sava karte (−0,1): Savas kartes `.txt` faila nav.

Jautājumi:

1. Kāpēc BFS atrod īsāko ceļu, bet DFS ne vienmēr?
2. Ko dara funkcija `manhattan` un kāpēc tā der A*?
3. Kā `reconstruct_path` atjauno ceļu no `parent` vārdnīcas?
4. Kā programma atrod `maze` mapi, ja to palaiž no citas vietas?
5. Uzzīmē savu karti un pievieno to: kāds formāts jāievēro?

**Tic-Tac-Toe: 0,8**

Atņemts:

- T4 Laiks (−0,1): Viens gājiens 1,2–3,8 s.
- T5 Spēlējams (−0,1): Gājiens ilgst ilgāk par 1 s limitu, tāpēc turnīrā tas būtu tehnisks zaudējums.

Jautājumi:

1. Kāpēc tavs bots domā vairāk nekā 1 sekundi? Kur ir lielākais darbs?
2. Kā `_line_score` novērtē līniju?
3. Ko nozīmē formula `score * 0.4 + worst_reply * 0.6`?
4. Kāpēc gājienam pieskaita `random.randint(0, 5)`?
5. Kā tu bota failu iesniegtu pareizi, lai turnīrs to atrastu?

**Blackjack: 1,0**

Jautājumi:

1. Kā tavs bots aprēķina *true count*?
2. Kāpēc likme ir 10, ja *true count* ir zem 1,5?
3. Kāpēc ar bankroll zem 400 likme tiek samazināta?
4. Kad tavs bots dala pārus un kāpēc?
5. Kā tu pārbaudīji, ka bots strādā?

**IMDB: 0,8**

Atņemts:

- I3 Interaktīvi, 3 kļūdas izskaidrotas (−0,1): Nav interaktīvas ievades: tiek pārbaudīts viens iebūvēts teikums. 3 kļūdas tiek izdrukātas, bet nav izskaidrotas.
- I5 Palaižams, bez datiem, atskaite (−0,1): Palaižams (43 s), dati nav repozitorijā, bet nav README vai atskaites; grafiki nav iesniegti.

Jautājumi:

1. Kā `TfidfVectorizer` pārvērš atsauksmi skaitļos? Kāpēc vektors ir „retināts”?
2. Kā lietotājs var pārbaudīt savu atsauksmi tavā programmā?
3. Kāpēc Naive Bayes bija vājāks par loģistisko regresiju? Ko nozīmē „naivais” pieņēmums?
4. Pārliecinātākās kļūdas ir ar uzslavām pilnas atsauksmes, kas datos atzīmētas kā negatīvas. Ko tas saka par datiem?
5. Kāpēc bigrammas uzlaboja rezultātu?

### Eduards

**Labirints: 1,0**

Jautājumi:

1. Kā viena funkcija `queue_search` var būt gan BFS, gan DFS?
2. Kāpēc A* ar Manhetenas attālumu atrod īsāko ceļu?
3. Ko pārbauda tavi testi `test_maze.py`?
4. Kāpēc laiks ir milisekundēs un kāpēc mazās kartēs tas svārstās?
5. Ko programma dara ar karti, kurā nav `B`?

**Tic-Tac-Toe: 0,9**

Atņemts:

- T4 Laiks (−0,1): Lielākais laiks 0,68 s (laika budžets kodā 0,68 s); kritērijs ir zem 0,5 s.

Jautājumi:

1. Kāpēc laukums glabāts kā bitu maskas? Kā pārbaudīt, vai rūtiņa ir aizņemta?
2. Ko dara `_forcing_win` un kāpēc tam ir savs laika ierobežojums?
3. Kāpēc `_balance` ņem vidējo no diviem meklēšanas dziļumiem?
4. Kāpēc piespiedu gājiens nesamazina dziļumu (`next_depth = depth if forced`)?
5. Ko pārbauda `test_bot.py`?

**Blackjack: 1,0**

Jautājumi:

1. Kas ir *Illustrious 18* un kāpēc 16 pret 10 pie TC ≥ 0 jāstāv?
2. Kāpēc likmi ierobežo līdz 10 % bankroll?
3. Ko pārbauda tavi testi `test_bot.py`?
4. Ko rāda `simulate.py` salīdzinājums?
5. Kā mainītos stratēģija, ņemot vērā, ka dīleris šeit nepārbauda blackjack?

**IMDB: 1,0**

Jautājumi:

1. Kā `TfidfVectorizer` pārvērš atsauksmi skaitļos? Kāpēc vektors ir „retināts”?
2. Kas ir NB-TF-IDF un kāpēc tas bija labāks par parasto TF-IDF?
3. Kāpēc eksperimentus salīdzini uz validācijas, nevis testa kopas?
4. Kļūda #7109: kāpēc vārdu modelis nesaprot ironiju beigās?
5. Kāpēc `model.joblib` ir `.gitignore`?

### Emīls

**Labirints: 0,7**

Atņemts:

- L3 Soļi un laiks (−0,1): Tikai soļu skaits, laiku nemēra, algoritmi netiek salīdzināti.
- L4 Pats atrod kartes (−0,1): Meklē tikai `maze_*.txt` savā mapē.
- L5 Sava karte (−0,1): Abas kartes ir kopīgo karšu kopijas.

Jautājumi:

1. Kāpēc BFS atrod īsāko ceļu?
2. Ko pārbauda tavs tests `test_abi_labirinti`?
3. Kā tu izmērītu algoritma darbības laiku?
4. Kā programma atrastu kursa biedru kartes apakšmapēs?
5. Kā izveidot savu karti, kas atšķiras no kopīgajām?

**Tic-Tac-Toe: 1,0**

Jautājumi:

1. Kā `line_score` atšķir atvērtu trijnieku no slēgta?
2. Kāpēc aizsardzībai ir koeficients 1,1?
3. Ko pārbauda `window_score`, ko neredz `line_score`?
4. Kas notiek, ja pretiniekam ir divi draudi vienlaikus?
5. Kā `swap2_final_choice` izvēlas krāsu?

**Blackjack: 1,0**

Jautājumi:

1. Kāpēc pret dīlera 2–6 tu stāvi ar 13–16?
2. Kāpēc vienmēr dala 8 un dūžus?
3. Kā `hand_value` saskaita dūžus?
4. Kā tu izmantotu `history`, lai mainītu likmi?
5. Kāpēc likme ir 20, nevis 10?

**IMDB: 1,0**

Jautājumi:

1. Kā `TfidfVectorizer` pārvērš atsauksmi skaitļos? Kāpēc vektors ir „retināts”?
2. Kāpēc modeli izvēlies pēc validācijas F1, nevis pēc testa rezultāta?
3. Kāpēc Naive Bayes bija vājāks par loģistisko regresiju? Ko nozīmē „naivais” pieņēmums?
4. Paskaidro savu otro kļūdu: kāpēc pozitīva atsauksme saņēma 99 % negatīvu prognozi?
5. Ko atgriež `predict_proba` un kā no tā iegūst pārliecību?

### Enia

**Labirints: 0,9**

Atņemts:

- L5 Sava karte (−0,1): `karte.txt` ir kopīgās `maze_15x25.txt` kopija.

Jautājumi:

1. Kāpēc BFS atrod īsāko ceļu, bet DFS ne vienmēr?
2. Ko dara rinda `if cost != costs[current]: continue` A* algoritmā?
3. Kāpēc A* pārbauda mazāk šūnu nekā BFS?
4. Kā tu izveidotu savu karti, lai BFS un DFS ceļi atšķirtos?
5. Ko vajadzētu mainīt, lai programma pati atrisinātu visas atrastās kartes?

### Enrijs

**Labirints: 0,7**

Atņemts:

- L3 Soļi un laiks (−0,1): Tikai viens algoritms (BFS); rāda soļus un iešanas laiku, bet nesalīdzina algoritmus vai kartes.
- L4 Pats atrod kartes (−0,1): Meklē tikai `maze_*.txt` savā mapē un neeksistējošā `#uzdevumi/maze`; kursa biedru kartes neatrod.
- L5 Sava karte (−0,1): Savas kartes faila nav; iebūvētais labirints ir kopīgā `maze_15x25`.

Jautājumi:

1. Kāpēc BFS atrod īsāko ceļu?
2. Kā `shortest_path` atjauno ceļu, kad mērķis atrasts?
3. Kā tu aprēķini, uz kuru pusi skatās Pacman mute?
4. Ko vajadzētu mainīt `available_mazes()`, lai atrastu kursa biedru kartes apakšmapēs?
5. Kā tu salīdzinātu BFS ar citu algoritmu pēc laika?

**Tic-Tac-Toe: 0,9**

Atņemts:

- T4 Laiks (−0,1): Lielākais laiks 0,63 s (laika budžets kodā 0,62 s); kritērijs ir zem 0,5 s.

Jautājumi:

1. Kāda ir atšķirība starp VCF un VCT?
2. Kas ir Zobrista hešs un kāpēc to var atjaunot ar XOR?
3. Ko dara transpozīciju tabula un ko nozīmē karogi (precīzs, apakšējā, augšējā robeža)?
4. Kas ir PVS (meklēšana ar nulles logu)?
5. Kāpēc pietiek pārrēķināt 4 līnijas pēc gājiena?

**Blackjack: 1,0**

Jautājumi:

1. Kā tu aprēķini dīlera iznākumu varbūtības?
2. Ko nozīmē „pamatstratēģija, pielāgota šai kurpei”?
3. Kā aprēķini nākamās partijas priekšrocību `round_edge`?
4. Kāpēc pret dūzi dubulto un dala retāk?
5. Kāpēc likme jau pie TC +2,6 ir 200? Kāds ir risks?

**IMDB: 0,9**

Atņemts:

- I3 Interaktīvi, 3 kļūdas izskaidrotas (−0,1): Interaktīvi strādā (varbūtība un stiprākie vārdi), bet kļūdu „iemesli” ģenerēti pēc šablona (noliegums, garums, vārdi). Pirmās trīs kļūdas tekstā ir skaidri negatīvas, tātad etiķetes kļūda, bet skaidrojums to neatpazīst. Virsrakstā kļūda: „modelis: pozitīva ar 0.0%”.

Jautājumi:

1. Kas ir NB-LogReg? Kā Naive Bayes attiecības tiek izmantotas loģistiskajā regresijā?
2. Izlasi kļūdu 1 („Haggard”). Vai atsauksme tiešām ir pozitīva? Ko tas nozīmē?
3. Kā tavs kods izvēlas kļūdas „iemeslu”? Vai tas der katrai atsauksmei?
4. Kāpēc stop-vārdu izmešana rezultātu pasliktināja?
5. Kāpēc LinearSVC nedod `predict_proba`?

### Ervīns

**Labirints: 0,8**

Atņemts:

- L4 Pats atrod kartes (−0,1): Kartes atver ar dialogu vai komandrindā; kursabiedru kartes pats nemeklē. Kursabiedru *risinātāju* ceļi ir ierakstīti kodā, un 2 no 6 (`Nezinams/solve_maze.py`, `Valters K/pacman.py`) `prog` repozitorijā nav.
- L5 Sava karte (−0,1): Savas kartes faila nav (ir ģenerators un saglabāšana, bet mapē `.txt` nav).

Jautājumi:

1. Kā tavs BFS atjauno ceļu no A līdz B? Kam vajadzīga vārdnīca `parents`?
2. Ar ko A* atšķiras no BFS, un kāpēc abi dod vienādu soļu skaitu?
3. Kā strādā meklēšanas atskaņošana (`Replay`): kas ir viens „notikums”?
4. Kāpēc „Compare” rāda kļūdu `Nezinams` un `Valters K`? Kā programmai pašai atrast kursabiedru kartes un risinātājus?
5. Kāpēc tavi testi `prog` repozitorijā neiziet?

**Tic-Tac-Toe: 0,9**

Atņemts:

- T4 Laiks (−0,1): Lielākais laiks 0,91 s (laika budžets kodā 0,88 s); kritērijs ir zem 0,5 s.

Jautājumi:

1. Kāpēc meklēšanas platums ir 12 saknē, bet 5 dziļāk?
2. Ko dara `_vcf_move`?
3. Kāpēc 0,88 s budžets ir riskants, ja limits ir 1 s?
4. Kā `_balanced_swap_moves` izvēlas `PLACE_TWO` pāri?
5. Kāpēc `_validate_board` met kļūdu? Kas notiktu turnīrā?

**Blackjack: 1,0**

Jautājumi:

1. Kā aprēķina *true count*?
2. Kāpēc pie TC ≥ 4 uzreiz 200?
3. Kad tavs bots dubulto?
4. Kāpēc mīkstu 18 pret 9 ņem kārti?
5. Kā pārbaudīji, ka bots nekad neatgriež neatļautu likmi?

### Gundars

**Labirints: 1,0**

Jautājumi:

1. Kāpēc A* pārbauda mazāk šūnu nekā BFS, bet atrod tikpat īsu ceļu?
2. Kā tavs ģenerators izveido cilpas? Kāpēc kopīgajās kartēs visi algoritmi atrod vienu ceļu?
3. Kāpēc labās rokas likums ne vienmēr atrod īsāko ceļu?
4. Kā programma atpazīst, ka divas kartes ir vienādas?
5. Kāpēc mazām kartēm laiku mēri kā vidējo no vairākām palaišanām?

**Tic-Tac-Toe: 0,9**

Atņemts:

- T4 Laiks (−0,1): Lielākais laiks 0,85 s (laika budžets kodā 0,84 s); kritērijs ir zem 0,5 s.

Jautājumi:

1. Ko satur `Knight_bot_learning.json` un kā tas ietekmē gājienu?
2. Kāpēc rakstīt failu katrā gājienā ir riskanti turnīrā?
3. Kā strādā `_negamax` ar transpozīciju tabulu?
4. Ko dara `_threat_moves`?
5. Kāpēc laika budžets ir 0,84 s?

**Blackjack: 1,0**

Jautājumi:

1. Kas ir Kelly formula un kāpēc tu liec tikai daļu no Kelly likmes?
2. Ko nozīmē `DEALER_PEEKS = True`? Vai šajā turnīrā dīleris pārbauda blackjack?
3. Kā tu aprēķini sagaidāmo vērtību, kad kārtis uz galda vēl nav `history`?
4. Kāpēc vajag laika budžetu, ja aprēķins ir ātrs?
5. Kā tu pārbaudītu, ka modelis atbilst turnīram?

**IMDB: 0,9**

Atņemts:

- I3 Interaktīvi, 3 kļūdas izskaidrotas (−0,1): `--interactive` strādā, bet visām 3 kļūdām viens un tas pats teikums ar ievietotiem vārdiem („Teksts satur daudz pozitīvi vērtētu leksisku pazīmju (…)”).

Jautājumi:

1. Kā `TfidfVectorizer` pārvērš atsauksmi skaitļos? Kāpēc vektors ir „retināts”?
2. Kā tavs kods izveido kļūdas skaidrojumu? Vai tas ir tavs secinājums vai šablons?
3. Pārliecinātākās kļūdas ir ar uzslavām pilnas atsauksmes, kas datos atzīmētas kā negatīvas. Ko tas saka par datiem?
4. Kāpēc stop-vārdiem saglabāji noliegumus?
5. Kāpēc Naive Bayes bija vājāks par loģistisko regresiju? Ko nozīmē „naivais” pieņēmums?

### Kristers

**Labirints: 0,6**

Atņemts:

- L1 Kopīgais formāts, atrisina (−0,1): Spēle: kustas spēlētājs, programma pati labirintu neatrisina un ceļu nerāda (BFS tikai ienaidnieku attālumiem).
- L3 Soļi un laiks (−0,1): Algoritmu vai karšu salīdzinājuma nav.
- L4 Pats atrod kartes (−0,1): Trīs fiksēti līmeņi (divi faili un ģenerēts).
- L5 Sava karte (−0,1): Kartes failos aiz labirinta ir zīmēts risinājums un teksts „Shortest path: 42 steps”: tas nav kopīgais formāts.

Jautājumi:

1. Kā ienaidnieki izmanto `distances()` (BFS), lai dzītos pēc spēlētāja?
2. Kāpēc BFS no viena punkta dod attālumu līdz visām šūnām?
3. Kā tu pievienotu režīmu, kurā programma pati atrod ceļu no A līdz B?
4. Kāpēc tavas kartes failā ir teksts un zīmējums aiz labirinta? Ko tas nozīmē citām programmām?
5. Kā `generate_maze` izveido lielo līmeni?

**Tic-Tac-Toe: 0,9**

Atņemts:

- T4 Laiks (−0,1): Lielākais laiks 0,80 s (laika budžets kodā 0,80 s); kritērijs ir zem 0,5 s.

Jautājumi:

1. Kā tu virkni līnijā pārvērt figūrās (`_analyze`)?
2. Kas ir VCT un kāpēc tas ir dārgāks par VCF?
3. Ko nozīmē transpozīciju tabulas karogi 0, 1, 2?
5. Kā `_o_is_better` izlemj Swap2 krāsu?

**Blackjack: 1,0**

Jautājumi:

1. Kā tu aprēķini dīlera iznākumu sadalījumu ar kāršu izņemšanu?
2. Kāpēc Kelly reizini ar 3? Ko tas nozīmē riskam?
3. Kā tu pārbaudīji priekšrocības novērtējumu ar 400 000 partijām?
4. Kāpēc šajā turnīrā 11 pret dūzi nav vienmēr jādubulto?
5. Kam ir `play_gui.py`?

**IMDB: 1,0**

Jautājumi:

1. Kā `TfidfVectorizer` pārvērš atsauksmi skaitļos? Kāpēc vektors ir „retināts”?
2. Kāpēc stop-vārdu izmešana rezultātu pasliktināja?
3. Kāpēc Naive Bayes bija vājāks par loģistisko regresiju? Ko nozīmē „naivais” pieņēmums?
4. Izvēlies vienu no 3 kļūdām un paskaidro, kāpēc modelis kļūdījās.
5. Ko atgriež `predict_proba` un kā no tā iegūst pārliecību?

### Martins

**Labirints: 1,0**

Jautājumi:

1. Kā `find_paths` atrod otro, trešo un ceturto īsāko ceļu?
2. Kāpēc kokveida kartē ir tikai viens ceļš, un kā `_is_tree_component` to pārbauda?
3. Ko mēra algoritma laiks un ko animācijas laiks? Kāpēc tie atšķiras?
4. Kā tu pārveidoji kopīgo karti, lai būtu 4 dažādi ceļi?
5. Ko pārbauda tavi testi `test_maze.py`?

**Tic-Tac-Toe: 1,0**

Jautājumi:

1. Kāpēc laukums ir 23×23 ar apmali, nevis 15×15?
2. Kā strādā 4^8 tabula: ko kodē 8 kaimiņi?
3. Kā tu analizēji Pētera botu un ko mainīji Swap2 atklātnē?
4. Kas ir draudu paplašināšana un kāpēc piespiedu gājiens nesamazina dziļumu?
5. Kāpēc importā izsauc `gc` un būvē tabulas? Cik ilgi tas aizņem?

**Blackjack: 1,0**

Jautājumi:

1. Kā aprēķina *true count*?
2. Kāpēc pie TC 0 liec 20, nevis 10? Kāda ir spēlētāja priekšrocība pie TC 0?
3. Kā strādā `_pair_action`?
4. Ko dara globālais `_true_count_now`?
5. Kā uzlabotu botu?

**IMDB: 0,9**

Atņemts:

- I3 Interaktīvi, 3 kļūdas izskaidrotas (−0,1): `--interactive` strādā, bet 3 kļūdām viens un tas pats šablona skaidrojums.

Jautājumi:

1. Paskaidro `experiments.py` ciklu: kā tiek veidoti un salīdzināti eksperimenti?
2. Kā `TfidfVectorizer` pārvērš atsauksmi skaitļos? Kāpēc vektors ir „retināts”?
3. Kāpēc trigrammas bija sliktākas par bigrammām?
4. Pārliecinātākās kļūdas ir ar uzslavām pilnas atsauksmes, kas datos atzīmētas kā negatīvas. Ko tas saka par datiem?
5. Kāpēc labākais modelis ir ar C=10, nevis C=1?

### Nikita

**Labirints: 0,8**

Atņemts:

- L4 Pats atrod kartes (−0,1): Atver noklusēto karti vai failu ar dialogu; pats neatrod.
- L5 Sava karte (−0,1): Mapē `mazes/` ir tikai trīs kopīgo kartu kopijas; redaktors var saglabāt karti, bet savas kartes faila nav.

Jautājumi:

1. Kā klase `Search` vienā kodā realizē BFS, DFS un A*?
2. Kāpēc A* nosacījums `cost >= self.costs[neighbor]` ir vajadzīgs?
3. Kā `generate_maze` izveido labirintu un ko maina `loops`?
4. Ko pārbauda `validate_maze`?
5. Kā programma varētu pati atrast visas `.txt` kartes `maze/` mapē?

**Tic-Tac-Toe: 1,0**

Jautājumi:

1. Kā `_prepare_geometry` sagatavo 5 rūtiņu logus bitu maskās?
2. Kā `_winning_cells` atrod uzvaras rūtiņas ar bitu operācijām?
3. Kāpēc `_search` pie bloka nesamazina dziļumu tāpat kā parastam gājienam?
4. Kā `swap2_respond` izvēlas `PLACE_TWO` pāri?
5. Kāpēc laika budžets ir 0,45 s, ja limits ir 1 s?

**Blackjack: 1,0**

Jautājumi:

1. Kāpēc sākumā liec ~100 arī pie neitrālas kurpes? Kā tas palīdz uzvarēt turnīrā?
2. Kāda atšķirība starp `finite=True` un `False` dīlera modelī?
3. Kā aprēķini nākamās partijas priekšrocību?
4. Kāpēc likme nekad nepārsniedz trešdaļu bankroll?
5. Kāpēc tavs bots ir lēnākais? Kā to paātrināt?

**IMDB: 1,0**

Jautājumi:

1. Ko dara noliegumu apstrāde `neg_` un kāpēc tā palīdzēja?
2. Kāpēc NB-SVM varbūtības ir tik tuvu 0 un 1?
3. Kāpēc `interactive.py` neielādē saglabātu modeli no pickle?
4. Ko pārbauda `test_sentiment.py`?
5. Kāpēc stop-vārdu izmešana rezultātu pasliktināja?

### Pauls

**Labirints: 0,7**

Atņemts:

- L3 Soļi un laiks (−0,1): Laiku mēra spēlētājiem, nevis algoritmiem; algoritmu vai karšu salīdzinājuma nav.
- L4 Pats atrod kartes (−0,1): Meklē tikai `maze_*.txt` savā mapē.
- L5 Sava karte (−0,1): `maze_25x41.txt` ir kopīgās kartes kopija; lielās kartes ģenerē nejauši.

Jautājumi:

1. Kā `find_paths` atrod dažādus ceļus un kāpēc vajag limitu `max_paths`?
2. Kāpēc BFS ceļš ir īsākais?
3. Kā tiek ģenerēts nejaušais labirints?
4. Kā tiek aprēķināti spēlētāju punkti?
5. Kā tu salīdzinātu divus algoritmus pēc laika?

**Tic-Tac-Toe: 1,0**

Jautājumi:

1. Kā `_line_score` novērtē rūtiņu?
2. Kāpēc vērtības aug tik strauji (3, 24, 320, 40 000)?
3. Kāpēc O vērtību reizina ar 1,15?
4. Bots skatās tikai vienu gājienu. Kāds pretinieka gājiens to pieķer?
5. Kā `gui.py` atdala spēli no bota?

**Blackjack: 1,0**

Jautājumi:

1. Kā `_model` aprēķina dīlera iznākumus?
2. Ko nozīmē `(edge − 0,001) / 1,3` likmes formulā?
3. Kāpēc likme ir ne vairāk par ceturtdaļu bankroll?
4. Kā tu ņem vērā, ka dīleris nepārbauda blackjack?
5. Kā tu pārbaudīji, ka bots ir izdevīgāks par pamatstratēģiju?

**IMDB: 0,8**

Atņemts:

- I3 Interaktīvi, 3 kļūdas izskaidrotas (−0,1): Interaktīvi strādā ar pārliecību, bet 3 kļūdas tikai izdrukātas, nav izskaidrotas.
- I5 Palaižams, bez datiem, atskaite (−0,1): Palaižams (966 s, ļoti lēni), dati nav repozitorijā, bet README ir tikai palaišanas instrukcija: nav rezultātu un secinājumu.

Jautājumi:

1. Kā `TfidfVectorizer` pārvērš atsauksmi skaitļos? Kāpēc vektors ir „retināts”?
2. Kāpēc programma darbojas 16 minūtes? Kura daļa ir lēnākā?
3. Kāpēc Naive Bayes bija vājāks par loģistisko regresiju? Ko nozīmē „naivais” pieņēmums?
4. Pārliecinātākās kļūdas ir ar uzslavām pilnas atsauksmes, kas datos atzīmētas kā negatīvas. Ko tas saka par datiem?
5. Ko atgriež `predict_proba` un kā no tā iegūst pārliecību?

### Pēteris

**Labirints: 0,7**

Atņemts:

- L3 Soļi un laiks (−0,1): Salīdzina spēlētāja ceļu ar īsāko, bet ne algoritmus vai kartes; laiks ir spēlētāja laiks.
- L4 Pats atrod kartes (−0,1): Fiksēta karte vai fails komandrindā.
- L5 Sava karte (−0,1): Savas kartes faila nav.

Jautājumi:

1. Kā tu no BFS attālumiem atrodi visus īsākos ceļus, nevis tikai vienu?
2. Kāpēc vajag divus BFS (no A un uz B), vai pietiek ar vienu?
3. Kā strādā atsaukšana (U)?
4. Kāpēc divi gandrīz vienādi faili? Kā to apvienot vienā programmā?
5. Kā tu salīdzinātu BFS ar A*?

**Tic-Tac-Toe: 0,9**

Atņemts:

- T4 Laiks (−0,1): Lielākais laiks 0,73 s (laika budžets kodā 0,70 s); kritērijs ir zem 0,5 s.

Jautājumi:

1. Kā tu atrodi pretinieka piespiedu uzvaras un kāpēc izmet gājienus, kas tās pieļauj?
2. Kas ir „killer” gājieni un kāpēc tie paātrina alfa-beta?
3. Kāpēc Swap2 atklātnei ir nejauša simetrija?
4. Ko tu pārbaudīji ar `v2_izstrade/arena.py`? Kas mainījās no v1 uz v2?

**Blackjack: 1,0**

Jautājumi:

1. Kā tavs bots zina, cik partiju vēl atlicis? Kas notiks, ja turnīrā būs 200 partijas?
2. Kāpēc beigās, esot priekšā, liec minimumu, bet atpaliekot — vairāk?
3. Kā aprēķini priekšrocību `_edge` no kurpes sastāva?
4. Kā izvēlējies parametrus `TARGET`, `BASE_BET`, `EDGE_GAIN`?
5. Ko parādīja `table_sim.py` pret YOLO botu?

**IMDB: 0,9**

Atņemts:

- I3 Interaktīvi, 3 kļūdas izskaidrotas (−0,1): `--interactive` strādā; `errors.txt` šablona skaidrojums, README viena kopīga rindkopa par visām trim (etiķešu kļūdas).

Jautājumi:

1. Paskaidro `experiments.py` ciklu: kā tiek veidoti un salīdzināti eksperimenti?
2. Pārliecinātākās kļūdas ir ar uzslavām pilnas atsauksmes, kas datos atzīmētas kā negatīvas. Ko tas saka par datiem?
3. Ko rāda garuma analīze?
4. Kā `TfidfVectorizer` pārvērš atsauksmi skaitļos? Kāpēc vektors ir „retināts”?
5. Kāpēc trigrammas bija sliktākas par bigrammām?

### Sabīne

**Labirints: 0,7**

Atņemts:

- L3 Soļi un laiks (−0,1): Tikai ceļa garums, laiks netiek mērīts, salīdzinājuma nav.
- L4 Pats atrod kartes (−0,1): Katram failam fiksēta karte un izmērs (15 × 25 kodā).
- L5 Sava karte (−0,1): Savas kartes nav.

Jautājumi:

1. Kā strādā `find_path`? Kāpēc izmanto `deque`?
2. Ko glabā `previous`, un kā no tā iegūst ceļu?
3. Kāpēc vajag divus failus? Kā viena programma varētu strādāt ar jebkura izmēra karti?
4. Kā tu izmērītu, cik ilgi meklē BFS?
5. Izveido savu karti: kādi simboli atļauti?

**Tic-Tac-Toe: 1,0**

Jautājumi:

1. Kāpēc vērtība ir `attack ** 3 + defense ** 3`?
2. Kāpēc pārbauda visas 225 rūtiņas, nevis tikai tuvās?
3. Kāpēc `swap2_respond` vienmēr ņem O? Kad tas ir slikti?
4. Kas notiek, ja pretiniekam ir atvērts trijnieks?
5. Ko tu uzlabotu vispirms?

**Blackjack: 1,0**

Jautājumi:

1. Kāpēc vienmēr dala dūžus un astotniekus?
2. Kāpēc pret dīlera 2–6 stāv jau ar 13?
3. Kāpēc tavs bots neizmanto `history`? Kā to varētu izmantot?
4. Kāpēc likme vienmēr 10? Vai ar to var uzvarēt turnīrā?
5. Kas ir mīksta roka, un kā tavs `hand_value` to apstrādā?

### Valters

**Labirints: 0,7**

Atņemts:

- L3 Soļi un laiks (−0,1): BFS, A*, DFS soļi un apskatītās šūnas, bet algoritma laiks netiek mērīts (laiks ir animācijas laiks).
- L4 Pats atrod kartes (−0,1): Automātiski ielādē tikai `maze/maze_*.txt`; kursa biedru kartes apakšmapēs neatrod.
- L5 Sava karte (−0,1): Savas kartes faila nav.

Jautājumi:

1. Kāpēc meklēšana ir sadalīta soļos (`step`)?
2. Ko pārbauda `--check` režīms un kāpēc BFS un A* garumam jāsakrīt?
3. Kāpēc DFS ceļš ir garāks?
4. Kā tu izmērītu algoritma laiku atsevišķi no animācijas?
5. Kā atrast arī kartes apakšmapēs?

**Tic-Tac-Toe: 1,0**

Jautājumi:

1. Kā logu skaitītāji (4 mani, 0 pretinieka) parāda uzvaras rūtiņu?
2. Kā `vcf` meklē piespiedu uzvaru un kāpēc tam ir dziļuma ierobežojums?
3. Kāpēc pēc izvēlētā gājiena pārbauda pretinieka VCF?
4. Kāpēc budžets ir 0,45 s, lai gan limits ir 1 s?
5. Kā `ordered_moves` kārto gājienus un kāpēc tas svarīgi alfa-beta?

**Blackjack: 1,0**

Jautājumi:

1. Kā aprēķini STAND sagaidāmo vērtību?
2. Kāpēc lēmumiem lieto EV, bet likmei Hi-Lo?
3. Kāpēc mērķis 1500 un bāzes likme 100? Kā to pārbaudīji?
4. Ko nozīmē „+53 ± 13 žetoni”?
5. Kāpēc 8+8 pret 10 nedala?

**IMDB: 1,0**

Jautājumi:

1. Kā `TfidfVectorizer` pārvērš atsauksmi skaitļos? Kāpēc vektors ir „retināts”?
2. Ko dara `sublinear_tf=True`?
3. Kāpēc stop-vārdu izmešana rezultātu pasliktināja?
4. Izvēlies vienu no 3 kļūdām un paskaidro, kāpēc modelis kļūdījās.
5. Kāpēc C=30 bija labāks par C=1?

### Žanete

**Labirints: 0,8**

Atņemts:

- L4 Pats atrod kartes (−0,1): Meklē `.txt` tikai savā mapē (`maze/zanete_zunda/`), kursa biedru kartes neatrod.
- L5 Sava karte (−0,1): `karte.txt` sākas ar tukšu rindu, tāpēc nav taisnstūris: pati programma to noraida („Kartei jābūt taisnstūrveida!”).

Jautājumi:

1. Kāpēc tava programma neatver tavu karti? Kā to labot?
2. Kā mainīt programmu, lai tā atrastu kursa biedru kartes?
3. Kāpēc BFS un DFS var būt dažāds soļu skaits?
4. Kāpēc vienā funkcijā der gan BFS, gan DFS (`popleft` un `pop`)?
5. Kā tiek atjaunots ceļš no `apmekleti` vārdnīcas?

### Kritēriji

#### Labirints (`maze/RULES.md`)

| # | Kritērijs | Punkti |
|---|---|:---:|
| L1 | Nolasa kopīgo formātu (`#`, atstarpe, `A`, `B`) un atrisina kursa kartes | 0,1 |
| L2 | Vizuāli parāda karti un risinājumu (ceļu vai kustību) | 0,1 |
| L3 | Salīdzina soļu skaitu **un** laiku dažādiem algoritmiem vai kartēm | 0,1 |
| L4 | Pats atrod kursa biedru `.txt` kartes mapē `maze/` | 0,1 |
| L5 | Sava karte mapē `maze/`, kopīgajā formātā | 0,1 |

#### Tic-Tac-Toe (`tic-tac-toe/RULES.md`)

| # | Kritērijs | Punkti |
|---|---|:---:|
| T1 | `tic-tac-toe/<vārds>/bot.py` ar `BOT_NAME` un visām 4 funkcijām; importējot nekas nepalaižas, nav `input()` | 0,1 |
| T2 | `get_move` vienmēr atgriež brīvu rūtiņu laukumā un nemaina `board` | 0,1 |
| T3 | `swap2_propose`, `swap2_respond`, `swap2_final_choice` atgriež noteikumos prasīto formātu | 0,1 |
| T4 | Ievēro laika limitu 1 s (lielākais izmērītais laiks zem 0,5 s) | 0,1 |
| T5 | Spēlējams: turnīrā un pret cilvēku nospēlē pilnas partijas bez tehniskiem zaudējumiem | 0,1 |

#### Blackjack (`blackjack/RULES.md`)

| # | Kritērijs | Punkti |
|---|---|:---:|
| B1 | `blackjack/<vārds>/bot.py` ar `BOT_NAME`, `place_bet`, `decide_action`; tikai standarta bibliotēka; importējot nekas netiek rēķināts | 0,1 |
| B2 | `place_bet` vienmēr atgriež `int` robežās 10–`min(200, bankroll)` | 0,1 |
| B3 | `decide_action` atgriež tikai atļautas darbības un nemet kļūdas | 0,1 |
| B4 | Ievēro laika limitu 0,5 s (lielākais izmērītais laiks zem 0,25 s) | 0,1 |
| B5 | Kārtīga mape: nav lieku failu, apraksts atbilst kodam | 0,1 |

#### IMDB (`imdb/RULES.md`)

| # | Kritērijs | Punkti |
|---|---|:---:|
| I1 | Teksta attīrīšana un bāzes modelis; *accuracy* un *F1* testa kopā | 0,1 |
| I2 | Vismaz 3 eksperimenti (n-grammas, vārdnīca, stop-vārdi, cits klasifikators), rezultāti pierakstīti | 0,1 |
| I3 | Interaktīva pārbaude ar `predict_proba` un 3 pārliecinātākās kļūdas izskaidrotas | 0,1 |
| I4 | Obligātie grafiki: 15 + 15 svarīgākie vārdi, kļūdu matrica, eksperimentu salīdzinājums | 0,1 |
| I5 | Palaižams; datu kopa nav repozitorijā; atskaite iesniegta | 0,1 |

#### Ceļa zīmes (`signs/RULES.md`)

| # | Kritērijs | Punkti |
|---|---|:---:|
| S1 | `live.py` bez slēdžiem atver logu: līknes, epoha, ≥ 9 zīmes ar rāmīšiem; darbs beidzas 1–2 minūtēs | 0,1 |
| S2 | Savs CNN no nulles; `split_train_val`, `seed=42`; testa kopa tikai gala vērtējumam | 0,1 |
| S3 | ≥ 3 eksperimenti tabulā; testa *accuracy* un *macro F1*; 3 kļūdas izskaidrotas | 0,1 |
| S4 | `report/report.html` ģenerē programma: līknes, minēšanas režģis, 43 × 43 matrica, *feature maps*; numuri, satura rādītājs, relatīvi ceļi | 0,1 |
| S5 | Testa precizitāte ≥ 95 %; iesniegšanas struktūra (README ar saiti, `train.py`, `evaluate.py`, nav svaru un datu) | 0,1 |

#### Čūska (`snake/RULES.md`)

| # | Kritērijs | Punkti |
|---|---|:---:|
| C1 | Aģents mācās ar Q tabulu; nav BFS vai ar roku rakstītas stratēģijas; kopīgā `snake_env.py` nav mainīta | 0,1 |
| C2 | `agent.py`: `AGENT_NAME`, `act(view)`, zem 0,05 s; importējot netrenē; `q_table.json` blakus | 0,1 |
| C3 | `live.py`: laukums, mācīšanās līkne, spēles numurs, ε, labākais rezultāts, ātruma maiņa, kartes izvēle | 0,1 |
| C4 | ≥ 3 uzlabojumi, salīdzinājums ar nejaušo aģentu, sava karte un pārnese uz to | 0,1 |
| C5 | `report/report.html` ar 5 atskaitēm (līkne, pirms/pēc, salīdzinājums, nāves iemesli, siltumkarte) | 0,1 |

<!-- vertejumi:beigas -->
