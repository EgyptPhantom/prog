# Eduards · Gomoku

Bots spēlē uz 15 × 15 laukuma ar Swap2 atklātni. Uzvar pieci vai vairāk vienas krāsas akmeņi pēc kārtas. Turnīrs ielādē `bot.py` automātiski. Vajadzīga tikai Python standarta bibliotēka.

## Palaišana

No repozitorija saknes izvēlies komandu.

| Ko darīt | Komanda |
| --- | --- |
| Spēlēt pret Eduardu | `python tic-tac-toe/eduards_smilga/gui.py` |
| Atvērt turnīra logu | `python tic-tac-toe/tournament.py` |
| Palaist bota testus | `python -m unittest discover -s tic-tac-toe/eduards_smilga -v` |

Grafiskajām saskarnēm vajadzīgs Python ar tkinter. Spēles logā izvēlies, kurš sāk, un nospied **Jauna partija**. Klikšķini brīvā rūtiņā, lai noliktu akmeni tās vidū. Uzvaras brīdī līnija savieno uzvarošos akmeņus. Melnie akmeņi ir X, baltie ir O. Swap2 laikā logā redzams, kuras krāsas akmens jānovieto un kad var izvēlēties krāsu. Pēc atklātnes pirmo gājienu izdara O.

## Stratēģija

- Bots vispirms pabeidz savu piecinieku vai bloķē pretinieka nākamo uzvaru. Tas vērtē arī virknes ar spraugu, atvērtus galus un draudus, kas krustojas vienā rūtiņā.
- Tukšā laukumā bots spēlē centrā. Citādi tas atlasa gājienus ne tālāk par divām rūtiņām no esoša akmens un sakārto tos pēc uzbrukuma un aizsardzības vērtības.
- Minimax ar alfa–beta nogriešanu pakāpeniski pārbauda vienu, divus un trīs pusgājienus. Sākumā tas izskata līdz 14 kandidātiem. Piespiedu četrinieku virknes tas pārbauda tālāk. Meklēšanai paredzētas 0,68 sekundes, un bots saglabā līdz šim labāko gājienu.
- Swap2 atklātnē bots salīdzina abu krāsu izredzes, ņemot vērā O nākamo gājienu. Skaidra pārsvara gadījumā tas izvēlas krāsu. Līdzīgā pozīcijā tas meklē divus papildgājienus centra tuvumā, kas pēc iespējas samazina abu krāsu novērtējumu starpību.

## Pārbaudes rezultāts

Turnīra dzinējs atrada botu ar nosaukumu **Eduards**. Pārbaudes sērijā pret Test1, Test2, Test3 un Test4 tas katru uzvarēja abās Swap2 sākuma lomās. Visas astoņas partijas beidzās ar piecinieku. Garākais izmērītais Eduarda pamatspēles gājiens bija 0,681 s, noapaļojot uz augšu līdz milisekundei.
