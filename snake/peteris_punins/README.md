# Čūska, kas mācās: Pēteris Puniņš

Čūska sāk ar **tukšu Q tabulu** un spēlē nejauši. Visu, ko tā prot, tā iemācās no atalgojuma (+10 ābols, −10 nāve,
−0,01 solis) ar Q-learning. Aģentā nav ceļa meklēšanas (BFS, A*) un nav ar roku rakstītu noteikumu, kur iet:
`agent.py` tikai pārvērš laukumu stāvoklī un paskatās Q tabulā, kurš gājiens tur treniņā deva visvairāk.

Atskaite ar visiem grafikiem: **[report/report.html](report/report.html)**

## Rezultāts

Turnīrs (`python tournament.py`, 20 spēles katrā kartē, sēklas 42–61):

| Aģents | karte_1 | karte_2 | karte_3 | Vidēji |
|---|---:|---:|---:|---:|
| Nejaušais | 0,0 | 0,1 | 0,0 | 0,0 |
| Neapmācīta Q tabula (tās pašas pazīmes, 0 spēļu) | 0,15 | 0,15 | 0,15 | 0,15 |
| Bāze: `basic_features`, karte_1 (E1) | 19,9 | 7,5 | 1,7 | 9,7 |
| **Labākais (E11)** | **51,8** | **49,5** | **42,5** | **47,9** |

Pārnese uz savu karti `karte.txt` (20×14, nav trenēta): bāze 3,6 → labākais **24,4** ābolu.

## Faili

| Fails | Ko dara |
|---|---|
| `agent.py` | Turnīra aģents: `AGENT_NAME`, `act(view)`. Pazīmju funkcijas. Tabulu ielādē no `q_table.json` pirmajā gājienā |
| `train.py` | Q-learning kodols un pilnais treniņš (~45 s), saglabā `q_table.json` |
| `live.py` | Animēta mācīšanās (tkinter): laukums, līkne, ε, labākais, ātrums, kartes izvēle |
| `report.py` | Visi eksperimenti (paralēli, ~1,5 min) un `report/report.html` ar attēliem |
| `play.py` | Papildus: spēlē pats ar bultiņām (B: ļauj spēlēt botam) |
| `karte.txt` | Sava karte pārnesei |
| `q_table.json` | Iemācītā tabula (1259 stāvokļi × 3 gājieni) |

```
python live.py      # skaties, kā mācās (Turbo: viss treniņš ~1–2 min)
python train.py     # pilnais treniņš -> q_table.json
python report.py    # eksperimenti -> report/report.html
```

Vajag: Python 3.10+, `numpy`, `matplotlib`, `Pillow` (tikai `report.py`). `agent.py`, `train.py` un `live.py`
izmanto tikai standarta bibliotēku.

## Kā čūska mācās

1. **Stāvoklis** = pazīmes no `view` (`agent.py`, `features_blocked`), 11 skaitļi:
   - attālums līdz šķērslim taisni / pa labi / pa kreisi: 1, 2 vai 3+;
   - 3 strupceļa biti: vai pēc gājiena čūska nonāk kabatā, kurā ir mazāk brīvu šūnu nekā tās garums;
   - ābola puse pret čūskas skatu: priekšā/aizmugurē, pa labi/pa kreisi;
   - 2 biti: vai taisnā līnijā ābola virzienā ir siena vai ķermenis.

   Pazīmes tikai apraksta situāciju, gājienu tās neizvēlas. Neapmācīta tabula ar tām pašām pazīmēm apēd 0,15 ābolus.
2. **Izvēle:** ar varbūtību ε nejaušs gājiens, citādi `argmax Q(s, a)`. Turnīrā ε = 0.
3. **Atjaunošana:** `Q(s,a) ← Q(s,a) + α·(r + γ·max Q(s',a') − Q(s,a))`, spēles beigās bez `γ·max` locekļa.
4. **Labākā iestatījumi:** α 0,1 → 0,01, γ = 0,9, ε 1 → 0,01 pirmajās 60% spēļu, 6000 spēles pa kārtai trijās
   kartēs. Ik pēc 250 spēlēm tabulu pārbauda uz validācijas sēklām 500–509 un patur labāko (agrā apstāšanās).
5. **Sēklas:** visur `seed=42` (aģenta nejaušība). Treniņa spēles: env sēklas no 1000, kontrolpunkti: 500–509,
   eksperimentu salīdzināšana: 2000–2019, nāves iemesli un siltumkarte: 3000–3099. Turnīra sēklas 42–61 tikai
   galīgajai vērtēšanai.

## Eksperimenti

Vidēji āboli 20 **izstrādes spēlēs** katrā kartē (sēklas 2000–2019, ε = 0). Tās nav ne treniņa, ne turnīra spēles,
tāpēc labākā iestatījuma izvēle neizmanto turnīru. "Sava" ir pārnese: tur netrenēja neviens aģents.

| # | Kas mainīts | Pazīmes | Kartes | Spēles | Stāvokļi | karte_1 | karte_2 | karte_3 | sava | Vid. 3 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E1 | Bāze: `basic_features`, karte_1, ε = 0,1 | basic | 1 | 2000 | 252 | 24,4 | 8,0 | 4,1 | 2,2 | 12,2 |
| E2 | ε 1 → 0,01 | basic | 1 | 2000 | 254 | 20,0 | 6,8 | 4,0 | 3,5 | 10,3 |
| E3 | Briesmas + ābola puse pret skatu | relative | 1 | 2000 | 64 | 27,8 | 19,1 | 9,9 | 1,1 | 18,9 |
| E4 | Attālums līdz šķērslim + strupceļi | full | 1 | 2000 | 683 | 42,5 | 11,1 | 8,3 | 1,4 | 20,6 |
| E5 | Treniņš 3 kartēs | full | 3 | 3000 | 700 | 49,1 | 37,9 | 11,2 | 11,1 | 32,7 |
| E6 | + "aizšķērsots ābols" | blocked | 3 | 3000 | 1128 | 41,8 | 36,0 | 22,0 | 7,7 | 33,3 |
| E7 | + cits atalgojums treniņā (±0,1 par tuvošanos ābolam) | blocked | 3 | 3000 | 1096 | 41,6 | 36,0 | 15,1 | 9,9 | 30,9 |
| E8 | E11 treniņš bez "aizšķērsots ābols" | full | 3 | 6000 | 554 | 34,6 | 24,7 | 13,6 | 5,7 | 24,3 |
| E9 | E11 ar γ = 0,95 | blocked | 3 | 6000 | 1074 | 40,9 | 41,7 | 33,7 | 16,2 | 38,8 |
| E10 | E11 bez strupceļa bitiem | no_dead_end | 3 | 6000 | 363 | 27,6 | 29,0 | 13,1 | 4,6 | 23,2 |
| **E11** | **E6 + α 0,1 → 0,01, 6000 spēles, kontrolpunkti** | blocked | 3 | 6000 | 1259 | **48,5** | **49,7** | **39,5** | **19,2** | **45,9** |

Turnīra sēklās (42–61) E11 dod 51,8 / 49,5 / 42,5, savā kartē 24,4: tuvu izstrādes sēklu rezultātam, tātad izvēle
nav pielāgota turnīra spēlēm.

## Secinājumi

- **Kāpēc bāze krītas sienu kartēs** (turnīrā karte_1 19,9 → karte_2 7,5 → karte_3 1,7). `basic_features` redz
  tikai 1 šūnu uz priekšu un ābola pusi, tāpēc stāvoklis "ābols pa labi" izskatās vienādi, vai pa vidu ir siena vai
  ne. Tabula abos gadījumos iesaka iet uz ābolu, un aiz sienas tas noved cilpā: kartē karte_2 70% un kartē karte_3
  86% spēļu bāze nomirst no riņķošanas (atskaites 4. attēls). Pazīmēs ir arī absolūtais virziens, tāpēc vienā
  kartes vietā iemācītais neder citā.
- **Kas palīdzēja:** relatīvās pazīmes (E2 10,3 → E3 18,9), attālums un strupceļi (E4), treniņš visās kartēs
  (E5 32,7). Pazīmei "aizšķērsots ābols" vajag ilgāku treniņu: pie 3000 spēlēm (E6) tā gandrīz neko nemaina, bet
  ar ilgo treniņu bez tās (E8) ir 24,3, ar to (E11) 45,9. Strupceļa biti ir tikpat svarīgi: bez tiem (E10) 23,2.
- **Kas nepalīdzēja:** ε samazināšana ar bāzes pazīmēm (E1 12,2 → E2 10,3), jo stāvokļu ir tikai ~250 un ar
  ε = 0,1 izpētes pietiek. Arī papildu atalgojums par tuvošanos ābolam (E7) un γ = 0,95 (E9).
- **Labākais aģents** visvairāk nomirst no sava ķermeņa (72–90% spēļu), tātad tad, kad jau ir garš. Riņķošana
  turnīra kartēs gandrīz pazūd (1–2%).
- **Pārnese:** savā kartē 24,4 ābolu (bāze 3,6), jo pazīmes ir relatīvas pret čūsku un nav atkarīgas no kartes
  izmēra. Tur 70% spēļu beidzas ar riņķošanu ap garajām sienām: tādas situācijas treniņā bija retas.

## Atbildes aizstāvēšanai

1. **Formulas locekļi:** `Q(s,a)` ir pašreizējais novērtējums, cik labs ir gājiens `a` stāvoklī `s`. `r` ir tūlītējais
   atalgojums. `γ·max Q(s',a')` ir labākais, ko var sagaidīt no nākamā stāvokļa: γ nosaka, cik svarīga ir
   nākotne. Iekavās ir kļūda starp jauno un veco novērtējumu. α nosaka, cik lielu daļu no šīs kļūdas izlabo.
2. **ε = 0 visu laiku:** čūska izmēģina tikai to, kas jau šķiet labākais (sākumā visi Q = 0, tātad vienmēr taisni),
   un neatrod labākus gājienus. **ε = 1 visu laiku:** tabula gan mācās, bet čūska spēlē nejauši un rezultāts ir kā
   nejaušajam (0,0).
3. **Kāpēc bāze sliktāka ar sienām:** skat. secinājumus: stāvoklis neatšķir "ceļš brīvs" no "starp mani un ābolu
   ir siena", tāpēc vienam stāvoklim vajag divas dažādas darbības.
4. **Viss laukums kā stāvoklis:** 14×14 laukumam ar čūskas un ābola novietojumu ir astronomiski daudz stāvokļu.
   Tabula nekad netiktu aizpildīta, katrs stāvoklis būtu redzēts ~0 reižu, un zināšanas nepārnestos uz līdzīgām
   situācijām. Tad vajag aproksimāciju (neironu tīklu, DQN).
5. **Atšķirība no BFS:** BFS katrā gājienā izrēķina ceļu līdz ābolam pēc zināmiem noteikumiem, tam nav jāmācās. Q-
   learning čūska ceļu nerēķina: tā atceras, kurš gājiens līdzīgā situācijā agrāk deva vairāk atalgojuma, un var
   kļūdīties situācijās, kuras nav redzējusi.

**Piezīme par strupceļa pazīmi:** to aprēķina, saskaitot brīvās šūnas aiz nākamā gājiena, bet ne vairāk kā čūskas
garums. Tā ir RULES.md 5.4 ieteiktā pazīme "vai aiz stūra ir strupceļš". Tā nemeklē ceļu un neizvēlas gājienu, tikai
dod Q tabulai 1 bitu par katru virzienu.
