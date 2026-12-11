# Tic-Tac-Toe bots (15 × 15, Swap2)

Bots ir failā `bot.py`. Turnīrs to atrod pats:

```
python tournament.py
```

Vajadzīga tikai Python standarta bibliotēka, tāpēc `requirements.txt` nav.

## Kā bots domā

1. **Līnijas un figūras.** Laukumā ir 72 līnijas, kurās ietilpst 5 pēc kārtas. Katrai līnijai vienreiz
   aprēķina (un saglabā kešā), kādu figūru X vai O radītu katrā brīvajā rūtiņā: pieci, atvērts
   četrinieks, četrinieks, atvērts trijnieks utt. Gājiens maina tikai 4 līnijas.
2. **Piespiedu uzvaras.** VCF (uzvara tikai ar četriniekiem) un VCT (ar četriniekiem un atvērtiem
   trijniekiem). Bots meklē savas piespiedu uzvaras un neizvēlas gājienus, pēc kuriem tāda būtu
   pretiniekam.
3. **Alfa-beta meklēšana** ar iteratīvo padziļināšanu, transpozīciju tabulu (Zobrista heši),
   "killer" gājieniem un gājienu kārtošanu pēc draudiem. Parasti 6–8 gājienu dziļums.
4. **Swap2.** Atklātne ir "slazds" `(6,6)X (7,7)O (8,8)X` ar nejaušu pagriešanu: O izskatās labi,
   bet X ir stiprāks. Atbildot bots ar meklēšanu novērtē pozīciju un ņem O tikai tad, ja tas ir
   skaidri labāks, citādi X.

Laika budžets ir 0,62 s gājienam (limits 1,0 s). Domāšanas laikā izslēgts atkritumu savācējs,
lai nebūtu negaidītu pauzu.

## Rezultāti testos

Testēts ar turnīra `play_match` (tie paši noteikumi un taimauti):

| Pretinieks | Rezultāts |
|---|---|
| Test2, Sabine, Pauls, Nikita | 8 : 0 |
| Test1, Test3, Ervins | 8 : 0 |
| Martins, Test4, Kristers | aptuveni līdzīgi |
| Peteris | pārsvarā zaudē |
