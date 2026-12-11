# Game of Life — Valters Kudiņš

Uzdevums: [life/RULES.md](../RULES.md).

```bash
python life.py          # grafiskā saskarne (vajadzīgs tikai Python ar tkinter)
python life.py --test   # 14 noteikumu pārbaudes bez loga
```

Papildu bibliotēkas nav vajadzīgas, tāpēc `requirements.txt` nav.

## Vadība

| Darbība | Kā |
|---|---|
| Start / pauze | poga vai **Space** |
| Viens solis | poga vai **N** |
| Nejauši aizpildīt / notīrīt | **R** / **C** |
| Zīmēt / dzēst šūnas | peles kreisā / labā poga (var vilkt) |
| Novietot figūru | izvēlas sarakstā un klikšķina laukumā; zem peles redzams priekšskatījums |
| Pagriezt figūru | peles ritenis vai **Q** |
| Torus ieslēgt/izslēgt | **W** |
| Atpakaļ uz zīmēšanu | **Esc** |

## Papildinājumi

1. **Zīmēšana ar peli.**
2. **10 gatavas figūras:**
   - glider, kosmosa kuģis, mirgotājs, pulsārs, pentadekatlons;
   - Gospera lielgabals (bezgalīgi šauj lidoņus);
   - R-pentomino, zīle un diehard ("metuzelas", kas dzīvo ilgi no dažām šūnām);
   - HighLife replikators.
3. **Citi noteikumi:** HighLife, Day & Night, Seeds, Labirints, Koraļļi vai paša ierakstīts `B…/S…`
   (piem. `B36/S23`: B = ar cik kaimiņiem dzimst, S = ar cik izdzīvo).
4. **Krāsa pēc vecuma:** jaundzimusi šūna ir gaiša, 20+ paaudzes veca ir tumša. Tāpat redzams, kas ir
   stabils (tumšs) un kas mainās (gaišs).
5. **Divu komandu režīms:** zilā un oranžā kolonija. Jaunā šūna iegūst tās komandas krāsu, kurai pieder
   vairums no 3 vecākiem. Poga "Nejauši" katrai komandai iedod savu pusi.
6. **Torus vai malas:** ar torusu šūnas, kas iziet pa labo malu, parādās kreisajā.
7. **Stabilizācijas noteikšana:** programma atpazīst, kad stāvoklis atkārtojas (nekustīgs vai periodisks)
   vai visas šūnas izmirušas. Tad tā paziņo, kurā paaudzē tas notika, un pēc izvēles aptur simulāciju.
8. **Statistika:** paaudze, dzīvo šūnu skaits (abām komandām atsevišķi) un populācijas grafiks.
9. **Saglabāšana / atvēršana** standarta `.cells` formātā (`O` = dzīva šūna; papildus `X` = komanda B).
   Var atvērt arī figūras no interneta, piemēram, no LifeWiki.
10. **3 režģa izmēri:** 60×40, 90×60, 150×100.

## Pārbaudes (`--test`)

Simulācija ir atsevišķā klasē `Life` bez grafikas, tāpēc to var pārbaudīt automātiski uz figūrām ar zināmu
uzvedību:
- mirgotājs (periods 2), kvadrāts (nekustīgs) un pulsārs (periods 3);
- glider pēc 4 paaudzēm pārvietojas par (1, 1), un torusā 10×10 tas pēc 40 paaudzēm atgriežas sākumā;
- Gospera lielgabals pēc 30 paaudzēm ir 36 + 5 šūnas (viens izšauts lidonis);
- diehard izmirst tieši 130. paaudzē;
- HighLife replikators pēc 12 paaudzēm ir divos eksemplāros;
- divu komandu krāsu noteikums, nepareiza noteikuma noraidīšana, `.cells` saglabāšana un pagriešana.
