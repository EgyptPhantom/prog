# Čūska, kas mācās: Artūrs

Čūska sāk ar **tukšu Q tabulu** un sākumā spēlē nejauši. Visu, ko tā prot, tā iemācās no atalgojuma
(+10 ābols, −10 nāve, −0,01 solis) ar Q-learning. Aģentā nav ceļa meklēšanas un nav ar roku rakstītu noteikumu:
`agent.py` tikai pārvērš laukumu stāvoklī un izvēlas gājienu ar lielāko Q vērtību.

Atskaite ar visiem grafikiem: **[report/report.html](report/report.html)**

## Rezultāts

Vidēji āboli 20 spēlēs katrā kartē ar turnīra sēklām 42–61 (ε = 0, līdz 5000 soļiem):

| Aģents | karte_1 | karte_2 | karte_3 | Vidēji | sava (pārnese) |
|---|---:|---:|---:|---:|---:|
| Nejaušais | 0,1 | 0,0 | 0,1 | 0,1 | 0,0 |
| Bāze E1: `basic_features`, karte_1 | 17,7 | 2,8 | 0,9 | 7,1 | 1,2 |
| **Labākais E7** | **51,6** | **51,0** | **40,6** | **47,7** | **17,9** |

Kopīgais turnīrs (`python tournament.py`) aģentam no `q_table.json` dod 53,2 / 51,9 / 41,0, vidēji **48,7**.
Atšķirība no tabulas augstāk rodas tāpēc, ka failā Q vērtības ir noapaļotas līdz 4 zīmēm, un dažos līdzīgos
gadījumos tas maina gājienu.

Labākais aģents apēd ~6,7× vairāk nekā bāze. Savā kartē, kurā tas nav trenēts, tas apēd 17,9 ābolus (bāze 1,2).

## Palaišana

```
python live.py      # logs: redzams, kā čūska mācās (Turbo: viss treniņš ~1 min)
python train.py     # pilnais treniņš (~3 min) -> q_table.json
python report.py    # visi eksperimenti (~3 min, paralēli) -> report/report.html
```

`agent.py`, `train.py` un `live.py` izmanto tikai standarta bibliotēku. `report.py` vajag `numpy`, `matplotlib` un
`Pillow`.

## Faili

| Fails | Ko dara |
|---|---|
| `agent.py` | Turnīra aģents: `AGENT_NAME`, `act(view)` un pazīmju funkcijas. Tabulu ielādē no `q_table.json` pirmajā gājienā |
| `train.py` | Q-learning kodols, eksperimentu iestatījumi E1–E7 un pilnais treniņš |
| `live.py` | Animēta mācīšanās (tkinter): laukums, līkne, spēle, ε, labākais, ātrums, kartes izvēle |
| `report.py` | Visi eksperimenti un `report/report.html` ar 5 numurētiem attēliem |
| `karte.txt` | Mana karte (14×20, ar „istabu” un ejām) pārnesei |
| `q_table.json` | Iemācītā tabula (849 stāvokļi × 3 gājieni) |

## Kā čūska mācās

1. **Stāvoklis** — manas pazīmes (`agent.py`, `features`), visas relatīvi pret čūskas skatu:
   - attālums līdz šķērslim taisni / pa labi / pa kreisi: 1, 2 vai 3+ šūnas;
   - 3 strupceļa biti: vai pēc gājiena čūska nonāk kabatā, kur brīvo šūnu ir mazāk nekā tās garums.
     Lai to noteiktu, saskaita sasniedzamās brīvās šūnas. Tas tikai apraksta situāciju un ceļu neizvēlas;
   - ābols priekšā / blakus / aizmugurē un pa labi / taisni / pa kreisi.
2. **Izvēle:** ar varbūtību ε nejaušs gājiens, citādi `argmax Q(s, a)`. Turnīrā ε = 0. Neredzētā stāvoklī — taisni.
3. **Atjaunošana:** `Q(s,a) ← Q(s,a) + α·(r + γ·max Q(s',a') − Q(s,a))`, spēles beigās bez `γ·max` locekļa.
4. **Labākā (E7) iestatījumi:** α 0,1 → 0,01, γ = 0,95, ε 1 → 0,01 pirmajās 60 % spēļu, 30 000 spēles pa kārtai
   kartēs karte_1, karte_2, karte_3.
5. **Sēklas:** aģenta nejaušība `random.Random(42)`, treniņa spēlēm vides sēklas no 1000 uz augšu, nāves
   statistikai 2000–2199. Turnīra sēklas 42–61 tiek lietotas tikai vērtēšanai. Treniņš ir deterministisks:
   `train.py` un `report.py` iegūst to pašu tabulu.

## Eksperimenti

Katrs eksperiments pievieno vienu izmaiņu iepriekšējam; E6 ir E5 ar citu atalgojumu.

| Nr. | Izmaiņa | karte_1 | karte_2 | karte_3 | Vidēji | sava |
|---|---|---:|---:|---:|---:|---:|
| E1 | Bāze: `basic_features`, 3000 spēles kartē_1 | 17,7 | 2,8 | 0,9 | 7,1 | 1,2 |
| E2 | Treniņš visās 3 kartēs | 21,8 | 17,4 | 9,6 | 16,3 | 4,8 |
| E3 | Savas pazīmes: attālumi līdz šķērslim + ābols relatīvi | 10,3 | 2,6 | 4,3 | 5,8 | 1,9 |
| E4 | + strupceļa biti | 43,6 | 22,9 | 10,3 | 25,6 | 4,8 |
| E5 | + α samazināšana 0,1 → 0,01, γ 0,95 | 39,8 | 37,8 | 18,7 | 32,1 | 9,2 |
| E6 | E5 + treniņā ±0,1 par tuvošanos/attālināšanos no ābola | 23,4 | 21,6 | 17,1 | 20,7 | 3,4 |
| **E7** | **E5 + 30 000 spēles** | **51,6** | **51,0** | **40,6** | **47,7** | **17,9** |

## Secinājumi

- **Kāpēc bāze kartēs ar sienām spēlē slikti (E1).** Tās 11 pazīmes redz tikai vienu šūnu uz priekšu un ābola pusi.
  Ja ābols ir tieši aiz sienas, stāvoklis katrā solī ir vienāds („ābols pa labi, pa labi briesmas”). Tad čūska
  griežas vienā vietā, līdz nomirst badā. Tieši tā bāze beidz lielāko daļu spēļu kartēs 2 un 3. Atskaitē tas
  redzams 4. attēlā, un 5. attēlā ir tumšs punkts pie sienas.
- **Treniņš vairākās kartēs (E2)** vairāk nekā divkāršo rezultātu, jo čūska redz arī situācijas ar sienām.
- **Tikai attālumi (E3)** nepalīdzēja: stāvokļu ir vairāk, bet tie neko jaunu nepasaka par to, kur ir izeja.
  Kopā ar **strupceļa bitiem (E4)** rezultāts pieauga līdz 25,6: čūska iemācās neielīst kabatā un pašai sevī.
- **α samazināšana un lielāka γ (E5)** stabilizē tabulu treniņa beigās un liek vairāk domāt uz priekšu: 32,1.
- **Atalgojums par tuvošanos ābolam (E6)** rezultātu pasliktināja (20,7). Tas māca iet taisni uz ābolu arī tad,
  kad jāapiet siena vai pašas ķermenis.
- **Ilgāks treniņš (E7)** deva lielāko pieaugumu: 47,7. Ar 849 stāvokļiem 3000 spēles nepietiek, lai daudzi no tiem
  tiktu apmeklēti pietiekami bieži.
- **Pārnese.** Savā kartē (nav trenēta) E7 apēd 17,9 ābolus — mazāk nekā trenētajās kartēs, jo tur ir šauras ejas
  un stūri, kur čūska vēl dažreiz riņķo.
  Pazīmes ir relatīvas, nevis piesaistītas koordinātām, tāpēc tabula vispār der arī jaunā kartē.

## Aizstāvēšana

1. **Q atjaunošanas formula.** `Q(s,a)` ir pašreizējais novērtējums, cik izdevīgs ir gājiens `a` stāvoklī `s`.
   `r` ir tūlītējais atalgojums. `γ·max Q(s',a')` ir labākais, ko varēs iegūt no nākamā stāvokļa, ar atlaidi γ
   (cik svarīga ir nākotne). Starpība `r + γ·max Q(s',a') − Q(s,a)` ir kļūda, bet α nosaka, cik lielu tās daļu
   pieņemt vienā solī.
2. **ε = 0 visu laiku:** čūska nekad neizmēģina neko jaunu un iesprūst pirmajā gājienā, kas šķita labs (sākumā
   visas Q ir 0). **ε = 1 visu laiku:** čūska vienmēr spēlē nejauši. Tā gan mācās (tabula atjaunojas), bet savas
   zināšanas nekad neizmanto, tāpēc rezultāts ir kā nejaušajam aģentam.
3. **Bāze kartēs ar sienām:** pazīmes nerāda, ka ābols ir aiz sienas. Stāvoklis atkārtojas, un čūska riņķo (sk.
   secinājumus).
4. **Viss laukums kā stāvoklis:** stāvokļu skaits būtu astronomisks (katrai šūnai 3+ iespējas, 196 šūnas). Gandrīz
   katrs stāvoklis būtu jauns, tāpēc tabula neko nevispārinātu. Tam vajag funkcijas tuvinājumu, piemēram, neironu
   tīklu (DQN).
5. **Atšķirība no BFS:** BFS katru reizi aprēķina ceļu līdz ābolam, zinot visu laukumu un noteikumus, bez
   mācīšanās. Čūska, kas mācās, nezina noteikumus. Tā tikai no pieredzes zina, kuri gājieni līdzīgās situācijās
   deva atalgojumu. Tā var kļūdīties, bet to pašu metodi var lietot arī tur, kur ceļu nevar izrēķināt.
