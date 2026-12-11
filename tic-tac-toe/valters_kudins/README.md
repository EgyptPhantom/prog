# Tic-Tac-Toe (5 rindā, 15×15, Swap2) — Valters Kudiņš

Uzdevums: [tic-tac-toe/RULES.md](../RULES.md). Bots ir `bot.py`, papildu bibliotēkas nav vajadzīgas.

```bash
python tournament.py      # no tic-tac-toe/ mapes: turnīrs starp visiem botiem
python valters_kudins/bot.py   # ātra pārbaude: Swap2 atklātne un viens gājiens
```

## Kā bots izvēlas gājienu

1. **Uzvara uzreiz**, ja kāda rūtiņa dod 5 rindā.
2. **Bloķē** pretinieka četrinieku.
3. **VCF** (uzvara ar nepārtrauktiem četriniekiem): meklē virkni, kur katrs mans gājiens draud ar 5,
   tāpēc pretiniekam vienmēr jābloķē, līdz rodas divi draudi vienlaikus.
4. **Alfa-beta meklēšana** (negamax) ar iteratīvu padziļināšanu un transpozīciju tabulu (Zobrist
   hash). Ja pretiniekam ir atvērts trīnieks, meklēšana apsver tikai tā aizsegšanu vai savus
   četriniekus, tāpēc piespiedu variantus var izrēķināt dziļāk.
5. **Drošības pārbaude**: pēc izvēlētā gājiena pārbauda, vai pretiniekam nerodas VCF uzvara; ja rodas,
   ņem nākamo labāko gājienu.

Novērtēšanai laukumā tiek skaitīti visi 5 rūtiņu "logi": logs, kurā ir tikai vienas puses akmeņi, ir
vērts jo vairāk, jo vairāk akmeņu tajā ir. Novērtējums tiek atjaunots pēc katra gājiena, nevis
pārrēķināts no nulles, tāpēc meklēšana ir ātra.

## Laiks

Turnīrā katram gājienam ir 1 s. Meklēšana beidzas pēc ~0.45 s, drošības pārbaude ne vēlāk kā pēc
0.65 s. Ja laiks beidzas dziļuma vidū, tiek izmantots iepriekšējā (pabeigtā) dziļuma rezultāts.
Kļūdas gadījumā bots atgriež brīvu rūtiņu, kas ir vistuvāk centram, tāpēc nelegāls gājiens nav iespējams.

## Swap2

- Piedāvā līdzsvarotu atklātni centrā: X (7,7), X (8,9), O (8,8).
- Izvēloties krāsu, ņem X: testos pret pārējiem botiem tas deva vairāk uzvaru.

## Rezultāts testos

Pa 2 spēlēm pret katru no 15 pārējiem botiem (abas lomas Swap2): **21 uzvara, 9 zaudējumi**,
garākais gājiens 0.45 s.
