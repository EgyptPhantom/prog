# Tic-Tac-Toe botu turnīrs (15 × 15, Swap2)

Noteikumi un bota specifikācija: [RULES.md](RULES.md).

Turnīrs atrod botus pēc ceļa `tic-tac-toe/<mape>/bot.py` un `tic-tac-toe/studenti/<mape>/bot.py`. Citas dziļākas mapes netiek pārbaudītas. Ja failā trūkst kādas
obligātās funkcijas, bots tiek izlaists, un konsolē parādās iemesls.

## Faili

| Fails | Nozīme |
|---|---|
| `tournament.py` | Turnīrs |
| `Test1` | Testa bots „IQ 1”: vājākais; uzvar vai bloķē piecinieku, citādi nejauša rūtiņa blakus akmeņiem |
| `Test2` | Testa bots „GreedyAI 2”: uzvar vai bloķē piecinieku, citādi labākā rūtiņa pēc savām līnijām (bez pārlases) |
| `Test3` | Testa bots „Iterative Negamax”: negamax ar alfa-beta un iteratīvu padziļināšanu |
| `Test4` | Testa bots „Peteris v1”: stiprākais (draudu meklēšana, PVS, transpozīciju tabula) |

## Kur to izmanto praksē

Lēmumi pret pretinieku: gājienu pārlase, pozīcijas novērtēšana, minimax.

| Joma | Kā tas izpaužas |
|---|---|
| Šahs, dambrete, Go | tā pati gājienu koka meklēšana ar lielāku koku |
| Kiberdrošība | aizsardzības izvēle, paredzot uzbrucēja nākamo soli |
| Sarunas un izsoles | piedāvājuma izvēle, rēķinoties ar otras puses labāko atbildi |
| Cenu konkurence | cenas izvēle, paredzot konkurenta reakciju |
| Robotu sacensības | manevra izvēle pret aktīvu pretinieku |
| Godīga dalīšana | Swap2 ideja "viens dala, otrs izvēlas" mantas vai darbu sadalē |
