# Čūska, kas mācās (Q-learning)

## 1. Mērķis

Izveidot čūsku, kas **pati iemācās** ķert ābolus un neietriekties sienās. Spēles stratēģiju kodā neraksta: čūska to
atrod, mēģinot un saņemot atalgojumu.

Mērķis: ar treniņu krietni pārspēt nejaušo aģentu un panākt progresu arī kartēs ar sienām.

## 2. Vide

Vide ir failā `snake_env.py`. To nemaina, lai rezultāti būtu salīdzināmi.

| | |
|---|---|
| **Darbības** | `0` taisni, `1` pa labi, `2` pa kreisi (pret kustības virzienu) |
| **Atalgojums** | ābols `+10`, nāve `-10`, parasts solis `-0.01` |
| **Nāve** | siena, kartes mala, paša ķermenis vai pārāk daudz soļu bez ābola |
| **Uzvara** | čūska aizpilda visu karti |

Aģents saņem `view` ar laukiem `height`, `width`, `walls`, `snake` (galva pirmā), `food` un `direction`.

### Kartes

Kartes ir mapē `maps/`: `karte_1` bez iekšējām sienām, `karte_2` ar vienu sienu, `karte_3` ar vairākām,
`karte_4` — četras istabas ar durvīm, `karte_5` — serpentīns ar trim koridoriem. `karte_4` un `karte_5` ir papildu
kartes treniņam un spēlei; turnīrā tās netiek izmantotas.
Teksta failā `#` ir siena, `.` — brīva šūna, `S` — čūskas galvas sākums (čūska skatās pa labi, un pa kreisi no `S`
vajag 2 brīvas šūnas). Katrs izveido arī **vienu savu karti**.

## 3. Kā čūska mācās

1. **Stāvoklis.** `basic_features(view)` dod 11 jā/nē skaitļus: 3 briesmas (taisni, pa labi, pa kreisi), 4 kustības
   virzieni un 4 ābola puses.
2. **Izvēle.** Ar varbūtību ε darbība ir nejauša (izpēte), citādi — labākā pēc Q tabulas.
3. **Atjaunošana** pēc katra soļa:

   `Q(s,a) ← Q(s,a) + α · (r + γ · max Q(s',a') − Q(s,a))`

   Ja spēle beigusies, `γ · max Q(s',a')` vietā ir 0.

## 4. Noteikumi

1. **Aģentam jāmācās.** Gatavu ceļa meklēšanu (BFS, A* u. c.) vai ar roku rakstītu stratēģiju aģentā izmantot nedrīkst.
   BFS drīkst būt tikai salīdzinājumam.
2. **Reproducējamība:** visur `seed=42`.
3. **Treniņš un vērtēšana ir atsevišķi.** Turnīra spēles lieto `seed` 42–61; treniņā lieto citus.
4. **Bāzes aģents ir Q tabula** (`numpy` masīvs vai vārdnīca). Neironu tīkls (DQN) ir papildu līmenis.

## 5. Darba gaita

1. **Nejaušais aģents.** Izmēri, cik ābolu tas apēd: tas ir atskaites punkts.
2. **Bāzes aģents.** Q tabula ar `basic_features` kartē `karte_1`.
3. **Sienas.** Pārbaudi to pašu aģentu kartēs `karte_2` un `karte_3`. Rezultāts stipri krītas. Noskaidro, kāpēc.
4. **Uzlabojumi.** Izmēģini vismaz **3**: savas pazīmes (piemēram, cik tālu ir siena vai vai aiz stūra ir strupceļš),
   α, γ, ε samazināšana, treniņš vairākās kartēs, cits atalgojums treniņā.
5. **Pārnese.** Pārbaudi aģentu savā kartē, kurā tas nav trenēts.

## 6. Animēta mācīšanās

Programmu `live.py` palaiž bez slēdžiem, un uzreiz atveras logs, kurā **redzams, kā čūska mācās**:

- laukums ar sienām, čūsku un ābolu, kas kustas treniņa laikā;
- mācīšanās līkne (āboli katrā spēlē un slīdošais vidējais), kas pati atjaunojas;
- spēles numurs, ε un labākais rezultāts;
- ātruma maiņa: lēni, lai redzētu gājienus, un ātri, lai treniņš pabeigtos 1–2 minūtēs;
- kartes izvēle.

## 7. Vizuālās atskaites

Visi grafiki ir vienā failā `report/report.html`, ko izveido programma. Katram ir numurs, virsraksts un 1–2 teikumu
secinājums, un tekstā uz tiem atsaucas pēc numura. Attēlus ielādē ar relatīvu ceļu.

| Atskaite | Kas jāparāda |
|---|---|
| **Mācīšanās līkne** | Āboli pa spēlēm ar slīdošo vidējo katram eksperimentam |
| **Pirms un pēc** | Čūska pēc 10, 100 un 1000 spēlēm (attēli vai GIF) |
| **Salīdzinājums** | Nejaušais, bāzes un labākais aģents visās kartēs |
| **Nāves iemesli** | Siena, ķermenis vai riņķošana, katrai kartei |
| **Siltumkarte** | Kur čūska visbiežāk iet bojā, uzzīmēts uz kartes |

## 8. Iesniegšana

Ar Pull Request mapi `snake/<vards_uzvards>/`:

```
snake/<vards_uzvards>/
    README.md      eksperimentu tabula, secinājumi, saite uz atskaiti
    live.py        animēta mācīšanās
    train.py       pilnais treniņš, saglabā q_table.json
    agent.py       aģents turnīram
    karte.txt      sava karte
    q_table.json   iemācītā tabula
    report/        report.html un tās attēli
```

`agent.py` satur:

- `AGENT_NAME: str` — nosaukums tabulai;
- `act(view) -> int` — darbība `0`, `1` vai `2`. Laika limits ir **0,05 sekundes** gājienam.

Importējot `agent.py`, treniņš nedrīkst sākties; tabulu ielādē no faila blakus. Importam no kopīgās vides:

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from snake_env import ACTIONS, basic_features
```

## 9. Turnīrs

Katrs aģents katrā kartē spēlē 20 vienādas spēles. Uzvar lielākais vidējais ābolu skaits visās kartēs. Ja aģents kļūdās
vai pārsniedz laiku, spēle beidzas un tiek skaitīti līdz tam apēstie āboli.

## 10. Aizstāvēšana

1. Ko nozīmē katrs loceklis Q atjaunošanas formulā?
2. Kas notiek, ja ε visu laiku ir 0? Ja tas visu laiku ir 1?
3. Kāpēc bāzes aģents kartēs ar sienām spēlē sliktāk?
4. Kāpēc Q tabula nederētu, ja stāvoklis būtu viss laukums?
5. Ar ko atšķiras čūska, kas mācās, no BFS?
