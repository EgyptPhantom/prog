# Gundars — čūska, kas mācās (Q-learning)

Čūska pati iemācās ķert ābolus. Stratēģija nav ierakstīta kodā: gājienu izvēlas Q tabula, kas iemācīta no
atalgojuma. Kopīgā vide `snake_env.py` nav mainīta.

**Atskaite:** [report/report.html](report/report.html)

## Palaišana

No repozitorija saknes:

```bash
pip install matplotlib numpy pillow       # vajag tikai train.py / report.py; live.py un agent.py — standarta bibliotēka
python snake/Gundars/live.py              # animēta mācīšanās
python snake/Gundars/train.py             # pilnais treniņš (~10 min), saglabā q_table.json
python snake/Gundars/report.py            # report/report.html
python snake/tournament.py                # turnīrs
```

## Faili

| Fails | Ko dara |
|---|---|
| `gundars_qlearn.py` | Q-learning kodols: pazīmes, Q tabula, treniņa un vērtēšanas cikls. Lieto visi pārējie faili. |
| `agent.py` | Turnīra aģents: `AGENT_NAME`, `act(view)`. Importējot treniņš nesākas, tabulu nolasa no `q_table.json`. |
| `train.py` | 5 eksperimenti pa 20 000 spēlēm. Labāko izvēlas pēc validācijas spēlēm un saglabā `q_table.json`. |
| `live.py` | Logs, kurā redzams, kā čūska mācās: laukums, līkne, spēle, ε, labākais. Var izvēlēties ātrumu un karti. |
| `report.py` | Izveido `report/report.html` ar 5 numurētiem attēliem un secinājumiem. |
| `karte.txt` | Mana karte: četri stūra „kronšteini” un bloks vidū. |
| `q_table.json` | Iemācītā tabula (4267 stāvokļi). |

Modulim ir unikāls nosaukums `gundars_qlearn.py`, jo citam dalībniekam jau ir `qlearn.py`. Turnīrs visus
aģentus ielādē vienā procesā, un vienādi nosaukumi sajauktos.

## Kā čūska mācās

- **Stāvoklis:** 17 jā/nē pazīmes:
  - 11 no `basic_features`: 3 briesmas, 4 virzieni, 4 ābola puses;
  - 3 pazīmes „siena vai ķermenis pēc 2 soļiem” katrā virzienā;
  - 3 pazīmes „strupceļš”: aiz šī gājiena ir mazāk brīvu šūnu nekā čūskas garums.

  Pazīmes tikai apraksta situāciju. Gājienu izvēlas Q tabula; ceļa meklēšanas aģentā nav.
- **Izvēle:** ar varbūtību ε nejauša darbība, citādi labākā pēc Q tabulas. ε lineāri samazinās no 1 līdz
  0,01 pirmajās 70 % spēļu.
- **Atjaunošana:** `Q(s,a) ← Q(s,a) + α·(r + γ·max Q(s',a') − Q(s,a))`, α = 0,1, γ = 0,9. Kad spēle
  beidzas, `γ·max Q(s',a')` ir 0.
- **Spēles un `seed`:** treniņā `seed` ir 10000+. Labāko eksperimentu izvēlas pēc validācijas spēlēm
  (`seed` 900–919). Turnīra spēles (`seed` 42–61) izmanto tikai gala salīdzinājumam. Izpētes RNG ir `seed=42`.

## Eksperimenti

Katrs eksperiments ir iepriekšējais plus viens uzlabojums, 20 000 treniņa spēles. Tabulā ir vidējais ābolu
skaits 20 turnīra spēlēs katrā kartē.

| Aģents | Stāvokļi | Valid. | k1 | k2 | k3 | k4 | k5 | sava | **Vidēji** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Nejaušais | — | — | 0,0 | 0,1 | 0,0 | 0,1 | 0,0 | 0,0 | **0,03** |
| Bāzes Q tabula (`basic_features`, karte_1, ε=0,1) | 256 | 9,19 | 24,6 | 10,8 | 4,1 | 1,9 | 0,7 | 12,5 | **9,10** |
| + ε samazināšana 1 → 0,01 | 256 | 7,07 | 19,6 | 3,7 | 2,0 | 2,4 | 0,8 | 10,5 | **6,52** |
| + savas pazīmes (siena pēc 2 soļiem, strupceļš) | 5030 | 13,83 | 42,3 | 17,3 | 1,6 | 5,0 | 0,6 | 11,7 | **13,07** |
| **+ treniņš visās 5 kartēs** (labākais) | 4267 | 16,14 | 36,7 | 23,7 | 17,4 | 6,0 | 2,2 | 6,7 | **15,47** |
| + atalgojums par tuvošanos ābolam (±0,1) | 4571 | 11,22 | 24,4 | 13,1 | 8,7 | 7,8 | 0,8 | 6,5 | **10,20** |

Ar kopīgo `tournament.py` mans aģents 5 kartēs iegūst vidēji **17,6** ābolu, bez kļūdām un laika
pārsniegumiem. Skaitļi nedaudz atšķiras no tabulas, jo, ja divām darbībām ir vienāda vērtība, izvēli
izšķir nejaušība.

## Secinājumi

1. **Mācīšanās strādā:** nejaušais aģents apēd 0,03 ābolus, bāzes Q tabula 9,1, labākais 15,5. Pilnā
   treniņā līkne vēl kāpj, tāpēc vairāk spēļu to vēl uzlabotu (skat. atskaites 1. att.).
2. **Sienas:** bāzes aģents karte_1 apēd 24,6 ābolus, karte_3 tikai 4,1, karte_5 0,7. Galvenais nāves
   iemesls sienu kartēs ir **riņķošana**, nevis ietriekšanās sienā (4. att.). 11 pazīmes rāda tikai blakus
   šūnas un ābola virzienu. Ja ābols ir aiz sienas, tabula liek iet uz to, čūska atduras, pagriežas un atkal
   iet atpakaļ. Daudzus sienu karšu stāvokļus tā karte_1 nekad nav redzējusi.
3. **Kas palīdzēja:**
   - **Savas pazīmes** palīdzēja visvairāk atvērtā kartē (karte_1: 19,6 → 42,3), jo čūska savlaicīgi redz,
     ka iet uz sava ķermeņa strupceļu.
   - **Treniņš visās kartēs** iemācīja apiet sienas (karte_3: 1,6 → 17,4) un deva labāko vidējo rezultātu.
4. **Kas nepalīdzēja:**
   - **ε samazināšana** šeit pasliktināja rezultātu (9,1 → 6,5). Aģents ilgi pētīja tikai karte_1 un
     iemācījās tās paradumus, kas citās kartēs nestrādā.
   - **Atalgojums par tuvošanos ābolam** arī pasliktināja (15,5 → 10,2). Tas velk čūsku taisni uz ābolu, arī
     tad, ja ceļu aizšķērso siena, un tieši tas ir sienu karšu problēma.
5. **Pārnese uz manu karti** (aģents tajā netika trenēts): 6,7 āboli. Bāzes aģents tajā apēd vairāk (12,5),
   jo karte ir atvērta un līdzīga karte_1, kur bāzes aģents ir specializējies.

## Aizstāvēšana

1. **Q atjaunošanas formula:**
   - `Q(s,a)` ir pašreizējais novērtējums, cik labs ir gājiens `a` stāvoklī `s`;
   - `α` ir mācīšanās ātrums (cik daudz ticēt jaunajai pieredzei);
   - `r` ir tūlītējais atalgojums: +10 ābols, −10 nāve, −0,01 solis;
   - `γ` nosaka, cik svarīgs ir nākotnes atalgojums;
   - `max Q(s',a')` ir labākais, ko var dabūt no nākamā stāvokļa;
   - iekavās ir kļūda starp jauno un veco novērtējumu.
2. **ε = 0 visu laiku:** aģents nekad nepēta. Tas atkārto pirmo, kas nejauši izrādījās „labs”, un var
   iestrēgt sliktā stratēģijā.
   **ε = 1 visu laiku:** aģents vienmēr spēlē nejauši. Tabula gan mācās, bet spēle nekad neuzlabojas.
3. **Bāzes aģents sienu kartēs:** pazīmes neparāda sienu starp čūsku un ābolu, tāpēc tabula iesaka iet uz
   ābolu cauri sienai. Daudzi stāvokļi karte_1 neeksistē, un rezultāts ir riņķošana.
4. **Viss laukums kā stāvoklis:** 196 šūnas, katrā siena, tukšs, ķermenis vai ābols, dod astronomisku
   stāvokļu skaitu. Tabula būtu gandrīz tukša, jo katrs stāvoklis atkārtotos ārkārtīgi reti, un aģents nevarētu
   vispārināt. Tam vajag neironu tīklu (DQN).
5. **Atšķirība no BFS:** BFS katrā gājienā izrēķina ceļu līdz ābolam, zinot visu karti. Q-learning aģents
   karti nezina. Tas no pieredzes ir iemācījies, kurš gājiens kurā situācijā ilgtermiņā dod vairāk atalgojuma,
   tāpēc tas var kļūdīties, bet arī novērtēt nākotnes risku, piemēram, ieslēgšanu sevī.
