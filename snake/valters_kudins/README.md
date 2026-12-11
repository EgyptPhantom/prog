# Čūska, kas mācās (Q-learning) — Valters Kudiņš

Uzdevums: [snake/RULES.md](../RULES.md). Atskaite ar visiem grafikiem: [report/report.html](report/report.html).

```bash
python live.py      # logs: čūska mācās tiešraidē (karte, pazīmes, ātrums izvēlami)
python train.py     # visi eksperimenti (~4 min) -> q_table.json, results.json, report/
python ../tournament.py
```

Vajadzīgs `matplotlib`, `numpy` un `Pillow` (tikai `train.py` atskaitei). `agent.py` un `live.py` izmanto tikai
standarta bibliotēku.

| Fails | Nozīme |
|---|---|
| `agent.py` | turnīra aģents: pazīmes + Q tabulas nolasīšana, `act(view)` |
| `qlearn.py` | Q-learning: aģents (ε-greedy, Q atjaunošana), spēle, treniņš, vērtēšana |
| `train.py` | eksperimenti, labākā aģenta saglabāšana, atskaite |
| `live.py` | animēta mācīšanās |
| `karte.txt` | mana karte (16×16, 6 sienu gabali); treniņā netiek izmantota |
| `q_table.json` | iemācītā tabula (E7) |

## Kā čūska mācās

1. **Stāvoklis** (`plus_features` failā `agent.py`, 9 skaitļi):
   - 3 briesmas: taisni, pa labi, pa kreisi (kā `basic_features`);
   - 3 strupceļi: vai pēc gājiena tajā virzienā čūskai paliek mazāk brīvas vietas nekā tās garums;
   - ābols attiecībā pret kustības virzienu: priekšā/aizmugurē un pa labi/pa kreisi (−1, 0, 1).
2. **Izvēle:** ar varbūtību ε nejauša darbība, citādi darbība ar lielāko Q vērtību.
3. **Atjaunošana** pēc katra soļa: `Q(s,a) ← Q(s,a) + α · (r + γ · max Q(s',a') − Q(s,a))`,
   un, ja spēle beigusies, `γ · max Q(s',a')` vietā ir 0.

Gājienus neviens neieprogrammē: Q tabulā sākumā ir nulles, un čūska visu iemācās no atalgojuma
(ābols +10, nāve −10, solis −0.01). Strupceļa pazīme saskaita brīvās šūnas, bet nemeklē ceļu uz ābolu.
Tā tikai pasaka čūskai, vai virziens ir bīstams; ko darīt, tā iemācās pati.

## Eksperimenti

Visur `seed=42`. Treniņa spēlēm sēklas ir no 100000, validācijai (E7) no 300000. Turnīra sēklas
42–61 izmanto tikai vērtēšanai, bez izpētes (ε = 0). Rezultāts ir vidējais ābolu skaits 20 spēlēs.

| Eksperiments | Kas mainīts | karte_1 | karte_2 | karte_3 | mana karte |
|---|---|---:|---:|---:|---:|
| Nejaušais | gadījuma darbības | 0.0 | 0.0 | 0.0 | 0.0 |
| E1 bāze | `basic_features`, karte_1, α=0.1, γ=0.9, ε=0.1 visu laiku, 3000 spēles | 25.2 | 14.0 | 7.3 | 5.5 |
| E2 ε samazināšana | ε no 1.0 līdz 0.01 (×0.997 pēc katras spēles) | 20.8 | 22.1 | 7.4 | 7.2 |
| E3 savas pazīmes | `plus_features` (strupceļi, relatīvs ābola virziens) | 50.9 | 37.8 | 15.2 | 24.4 |
| E4 visas kartes | treniņš maiņus karte_1, karte_2, karte_3 | 50.3 | 51.2 | 11.3 | 25.1 |
| E5 cits atalgojums | treniņā ±0.1 par tuvošanos/attālināšanos ābolam | 43.5 | 35.6 | 24.1 | 24.9 |
| E6 γ = 0.95 | tālredzīgāks aģents | 45.1 | 42.9 | 13.4 | 37.4 |
| **E7 labākā kopija** | 10000 spēles, ε ×0.999; ik 250 spēles pārbauda 30 validācijas spēlēs un patur labāko Q tabulu | **52.1** | **50.2** | **37.0** | **33.8** |

Turnīrā (`python ../tournament.py`): **52.1 / 50.2 / 37.0, vidēji 46.4** (nejaušais 0.0).

Izmēģināju arī divas papildu pazīmes ("vai starp galvu un ābolu ir siena" un "attālums līdz šķērslim
priekšā"). Tās rezultātu pasliktināja: stāvokļu kļuva 2–4 reizes vairāk, un katru no tiem treniņā
redzēja retāk.

## Secinājumi

- **Savas pazīmes** deva lielāko uzlabojumu (E2 → E3: karte_1 no 21 uz 51 ābolu). Bez strupceļa
  pazīmes gara čūska bieži ielien slēgtā vietā un iet bojā pret savu ķermeni. Relatīvais virziens nozīmē,
  ka viena un tā pati situācija, pagriezta uz citu pusi, ir viens stāvoklis, tāpēc mācīšanās ir ātrāka.
- **Treniņš vairākās kartēs** (E4) palīdz karte_2, bet karte_3 rezultāts ļoti svārstās starp treniņa
  posmiem: čūska bieži iestrēgst, riņķojot aiz sienas, kad ābols ir otrā pusē.
- **Labākās kopijas paturēšana** (E7) šo svārstību novērš: no daudzām Q tabulas versijām izvēlas to,
  kas validācijas spēlēs bija vislabākā. Šīs spēles nav ne treniņā, ne turnīrā.
- **Cits atalgojums** (E5) un **γ = 0.95** (E6) vidēji neuzlaboja, lai gan E6 bija labāks manā kartē.
- **Pārnese:** manā kartē, kurā aģents nav trenēts, E7 apēd 33.8 ābolus (bāze 5.5). Pazīmes ir lokālas
  (briesmas, strupceļi, ābola virziens), tāpēc tās der jebkurai kartei.

## Atbildes uz aizstāvēšanas jautājumiem

1. **Formula:**
   - `Q(s,a)` ir pašreizējais novērtējums, cik izdevīga ir darbība `a` stāvoklī `s`;
   - `α` ir mācīšanās ātrums (cik stipri jaunā pieredze maina veco novērtējumu);
   - `r` ir tūlītējais atalgojums;
   - `γ` nosaka, cik svarīga ir nākotne;
   - `max Q(s',a')` ir labākais, ko var sagaidīt no nākamā stāvokļa.

   Iekavās ir kļūda starp "ko ieguvu + ko vēl sagaidu" un "ko gaidīju".
2. **ε = 0 visu laiku:** aģents vienmēr izvēlas pirmo labāko zināmo darbību un neizmēģina citas, tāpēc
   tas iestrēgst pirmajā atrastajā, bieži sliktajā, stratēģijā. **ε = 1 visu laiku:** tas kustas
   nejauši. Q tabula gan tiek aizpildīta, bet to nekad neizmanto, tāpēc rezultāts ir kā nejaušajam.
3. **Kāpēc bāzes aģents kartēs ar sienām spēlē sliktāk:** `basic_features` redz tikai vienu šūnu uz
   priekšu un ābola pusi. Siena starp čūsku un ābolu stāvoklī nav redzama, tāpēc tas pats stāvoklis prasa
   dažādas darbības. Čūska skrien pret sienu, apgriežas un atkārto to pašu (4. attēls: karte_3 vairāk nekā
   puse bāzes aģenta spēļu beidzas ar riņķošanu).
4. **Kāpēc Q tabula nederētu, ja stāvoklis būtu viss laukums:** 16×16 laukumā ar čūsku un ābolu
   iespējamo stāvokļu ir astronomiski daudz. Lielāko daļu no tiem aģents treniņā neredzētu ne reizi, tāpēc
   tabula būtu tukša un neko nevarētu vispārināt. Te vajadzētu neironu tīklu (DQN), kas līdzīgiem
   stāvokļiem dod līdzīgas vērtības.
5. **Ar ko atšķiras čūska, kas mācās, no BFS:** BFS katrā gājienā meklē ceļu, zinot visu laukumu un
   noteikumus; tā neko neiemācās un nekļūdās, ja ceļš eksistē. Q-learning aģents noteikumus nezina un
   redz tikai 9 pazīmes. Tas pēc tūkstošiem mēģinājumu iemācās, kuras darbības parasti beidzas labi, un
   katrā gājienā tikai paskatās tabulā (ātri, bet neprecīzi).
