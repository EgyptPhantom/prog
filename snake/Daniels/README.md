# Daniels — čūska, kas mācās

Tabulas Q-learning aģents kopīgajam čūskas turnīram. Spēles vide un citu dalībnieku faili nav mainīti.

## Palaišana

No mapes `snake`:

```powershell
py -3 snake\Daniels\train.py
py -3 snake\tournament.py
py -3 snake\Daniels\live.py
```

Treniņš ir reproducējams (`seed=42`); turnīra pārbaude izmanto sēklas 42–61. Pēc treniņa `q_table.json` satur apmācīto tabulu, bet `report\report.html` — grafikus, rezultātus un secinājumus. Atvēršanai vajadzīga tikai pārlūkprogramma.

## Eksperimentu tabula

| Eksperiments | Pazīmes / apmācība | Vidēji āboli (3 turnīra kartes) |
|---|---|---:|
| Nejaušais atskaites punkts | nejauša darbība, 20 spēles katrā kartē | 0.02 |
| Q pamata | `basic_features`, treniņš tikai `karte_1`, α=0.12, γ=0.90 | 13.63 |
| Q daudzkaršu | `basic_features`, ε samazināts no 1.00 līdz 0.03; treniņš četrās kartēs | 13.07 |
| Q paplašinātais | `basic_features` + otrā soļa briesmas + ābola attālums; treniņš četrās kartēs | 9.93 |

### Secinājumi

1. Divu soļu briesmu un ābola attāluma pazīmes tika izmēģinātas; to ietekmi salīdzini ar Q daudzkaršu rezultātiem atskaitē.
2. Treniņš vairākās kartēs uzlaboja sienu karšu vidējo rezultātu no 8.75 līdz 8.93; nāves iemesli ir HTML atskaitē.
3. Q-learning atrod politiku ar mēģinājumiem un atalgojumu; atšķirībā no BFS tas iepriekš neaprēķina ceļu līdz ābolam.

## Aizstāvēšanas atgādne

- α nosaka jaunā novērojuma svaru, γ — nākotnes atalgojuma svaru, r ir tūlītējais atalgojums, bet `max Q(s', a')` ir labākā nākamā darbība.
- ε=0 pārtrauc izpēti; ε=1 vienmēr izvēlas nejauši.
- Sienas palielina lokālo stāvokļu dažādību un var bloķēt īsāko ceļu.
- Pilna laukuma kodējumam ir ļoti daudz iespējamu stāvokļu, tādēļ tabula būtu reta un grūti apmācāma.
- BFS sistemātiski meklē ceļu zināmā kartē; Q-learning mācās darbību vērtības no mijiedarbības.
