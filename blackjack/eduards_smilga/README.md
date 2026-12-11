# EduardsBot · Blackjack

Bots spēlē četru kavu turnīrā ar automātisku dīleri, kurš stāv arī uz mīksta 17. No repozitorija saknes var palaist šādas komandas.

| Darbība | Komanda |
| --- | --- |
| Atvērt turnīra logu | `python blackjack/tournament.py` |
| Salīdzināt abus botus bez grafiskā loga | `python blackjack/eduards_smilga/simulate.py` |
| Palaist testus | `python -m unittest discover -s blackjack/eduards_smilga -v` |

Turnīra logā spied **Sākt auto**. Žetonu tabulā un notikumu žurnālā meklē **EduardsBot**.

## Stratēģija

Bots vispirms pārbauda, vai drīkst un ir izdevīgi dalīt pāri. Pēc tam tas izmanto cieto vai mīksto summu tabulu atkarībā no dīlera atklātās kārts. Roka ir mīksta, ja kādu dūzi var skaitīt kā 11. Dūžu un astotnieku pārus bots vienmēr dala, ja tas ir atļauts. Piecinieku un desmit punktu kāršu pārus tas spēlē pēc summas. Ja dubultošana ir liegta, bots ņem kārti, izņemot mīkstu 18, ar kuru tas stāv. [Pamatstratēģijas tabulas](https://wizardofodds.com/games/blackjack/strategy/4-decks/)

Hi-Lo skaitīšanā katra redzētā 2–6 punktu kārts dod +1, 7–9 dod 0, bet desmit punktu kārtis un dūži dod −1. Bots summu dala ar atlikušo kavu skaitu, izmantojot vismaz 0,5 kavas. Likmei atlikumu paziņo turnīrs. Gājiena brīdī bots to novērtē kā `4 − len(history) / 52`. Bots izmanto 15 piemērojamās *Illustrious 18* novirzes. Pārējās trīs attiecas uz apdrošināšanu un desmitnieku dalīšanu. [Hi-Lo un noviržu sliekšņi](https://wizardofodds.com/games/blackjack/card-counting/high-low/)

| Patiesais skaits (TC) | Zem 2 | No 2 | No 3 | No 4 | No 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Likme žetonos | 10 | 25 | 50 | 100 | 200 |

Likmi ierobežo līdz 10 % no bilances, ievērojot turnīra 10 žetonu minimumu. Spēlētājs ar mazāk nekā 10 žetoniem izstājas.

## Simulācija

Pēc noklusējuma abi boti spēlē pie viena galda 100 turnīrus pa 100 partijām. Katrā turnīrā tie sāk ar 1000 žetoniem, un vietu secība mainās starp turnīriem. Salīdzinājuma bots vienmēr liek 10 žetonus un stāv uz 17 vai vairāk. Tabulā redzamas neto žetonu izmaiņas uz izspēlēto partiju un vidējā beigu bilance. Atkārtojumam ar citu kāršu secību izmanto, piemēram, `--seed 43`.
