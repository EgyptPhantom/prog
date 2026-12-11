# Čūska, kas mācās — Martins Vaivods

Uzdevuma prasības: [snake/RULES.md](../RULES.md).

## Palaišana

Nepieciešama Python vide ar `numpy`, `matplotlib` un `Pillow` (atskaitei); spēles vide, aģents un treniņš
izmanto Python standarta bibliotēku.

```powershell
python -m pip install numpy matplotlib pillow
python live.py       # animēts, ātrs treniņa paraugs
python train.py      # pilnie eksperimenti un q_table.json
python report.py     # turnīra vērtējums un report/report.html
```

`live.py` logā izvēlies karti un ātrumu; redzama čūska, ābols, mācīšanās līkne, spēles numurs, ε un labākais
rezultāts. Ātrais paraugs ir atsevišķs no pilnā treniņa. `train.py` salīdzina sešus Q-learning variantus un
tabulu saglabā `q_table.json`. `report.py` salīdzina nejaušo, bāzes un labāko aģentu, tostarp netrenētajā
kartē, un ģenerē [HTML atskaiti](report/report.html).

## Mana karte

`karte.txt` ir 20×14 karte ar iekšējām sienām. Čūska sāk pie `S`, skatās pa labi; pa kreisi ir divas brīvas
šūnas. Tā ir pārneses karte — pilnajā treniņā tā netiek lietota.

## Eksperimenti un rezultāti

Pilnā apmācībā izspēlētas 19 500 spēles. Variantu salīdzinājums veikts ar 20 izstrādes sēklām (2000–2019),
kas atšķiras no treniņa un turnīra sēklām. Vidējais apēsto ābolu skaits trīs standarta kartēs:

| Eksperiments | Izmaiņa | Vidēji āboli |
|---|---|---:|
| E1 | Bāze: `basic_features`, `karte_1`, ε=0,1 | 11,9 |
| E2 | ε samazināšana | 15,4 |
| E3 | Relatīvās briesmu un ābola pazīmes | 18,9 |
| E4 | Attālums līdz šķēršļiem un vietējās izejas pazīmes | 10,6 |
| E5 | Treniņš trīs standarta kartēs | 17,1 |
| E6 | Aizšķērsota ābola pazīmes, ilgāks treniņš, α samazināšana | 21,1 |

Turnīra vērtējumā (sēklas 42–61) aģents salīdzināts ar nejaušo politiku un E1 bāzi:

| Aģents | karte_1 | karte_2 | karte_3 | Mana karte (pārnese) | Vidēji 3 standarta kartēs |
|---|---:|---:|---:|---:|---:|
| Nejaušais | 0,0 | 0,1 | 0,0 | 0,1 | 0,0 |
| E1 bāze | 20,5 | 8,2 | 3,5 | 3,2 | 10,7 |
| E6 labākais | 27,0 | 23,5 | 10,4 | 23,5 | 20,3 |

E6 pārspēj nejaušo aģentu visās kartēs un uzlabo rezultātu arī kartēs ar sienām. Salīdzinājumā ar E1 bāzi,
E6 vidējais pieaugums trīs standarta kartēs ir no 10,7 līdz 20,3 āboliem; netrenētajā kartē rezultāts ir
23,5 āboli. Turnīrā ir arī spēcīgāki iesniegtie aģenti, tāpēc šis modelis nav kopvērtējuma līderis.
Treniņa gaitas, pirms/pēc GIF, salīdzinājums, nāves iemesli un nāves vietu siltumkartes skatāmas
[HTML atskaitē](report/report.html). Labākajā Q tabulā ir 773 stāvokļi.

`agent.py` turnīrā izmanto tikai Q tabulu un pazīmes; tas neplāno ceļu ar BFS vai A*. Tabula un attēlu
atskaites faili tiek glabāti atsevišķi no treniņa starprezultātiem.
