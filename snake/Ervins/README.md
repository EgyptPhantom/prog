# Ervins — Q-learning čūska

Turnīra aģents `agent.py` izvēlas darbību no Q tabulas; tā stratēģija netiek ierakstīta ar roku.
Treniņš, tiešraides mācīšanās un vizuālā atskaite:

```sh
python train.py
python live.py
```

`train.py` izmanto tikai Python standarta bibliotēku. Tas salīdzina bāzes pazīmes, epsilon samazināšanu,
papildu lokālās pazīmes, treniņu vairākās kartēs un atalgojuma palīgu. Validācijai izmanto seed 200–219;
turnīra seed 42–61 treniņā vai modeļa izvēlē netiek lietoti. Katrai kartei ir atsevišķs
`q_tables/<kartes_nosaukums>.json`; vecais `q_table.json` tiek izmantots tikai sākuma modeļa avotam.
Atskaite ir `report/report.html`.

`live.py` pēc noklusējuma rāda trenēto Ervins botu un ļauj ar izvēlni pārslēgties starp visiem
`snake/` mapē atrastajiem turnīra botu aģentiem. Ātruma slīdnis maina soļu skaitu vienā ekrāna kadrā.
Režīmā “Turpināt Ervins apmācību” pēc noklusējuma cikliski trenē trīs kopīgās kartes, katru ar savu
Q tabulu. Ik pēc 20 spēlēm attiecīgās kartes
politiku pārbauda uz 20 fiksētām sēklām 300–319; tabulu automātiski saglabā tikai tad, ja vidējais
ābolu skaits pārsniedz iepriekšējo labāko. Sliktāks vai vienāds rezultāts saglabāto failu nepārraksta.
Treniņš sākas ar 10% izpēti; validācijā darbības izvēlas bez izpētes.

Papildu pazīmes ir briesmas divus soļus uz priekšu un sasniedzamās lokālās telpas lielums pēc iespējamā gājiena.
Tās tikai apraksta stāvokli; darbību izvēlas apmācītā Q tabula. Sava karte `karte.txt` tiek izmantota
tikai pārneses vērtēšanai, nevis treniņam.

## Rezultāti

Skaitļi un secinājumi tiek aizpildīti, palaižot `train.py`; skatīt [vizuālo atskaiti](report/report.html).
