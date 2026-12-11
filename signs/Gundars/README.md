# Gundars — ceļa zīmju atpazīšana (GTSRB)

Pašu uzbūvēts un no nulles trenēts konvolūcijas neironu tīkls (CNN, PyTorch). Tas atpazīst 43 Vācijas ceļa
zīmju klases.

**Testa kopā: accuracy 99,06 %, macro F1 0,983** (mērķis ≥ 95 % sasniegts).

**Atskaite:** [report/report.html](report/report.html)

## Palaišana

No repozitorija saknes:

```bash
pip install torch numpy pandas pillow matplotlib scikit-learn
python signs/Gundars/live.py        # grafiskā vide: ātrs treniņš tiešraidē (~1–2 min)
python signs/Gundars/train.py       # pilnais treniņš, 5 eksperimenti (~1 h uz CPU)
python signs/Gundars/evaluate.py    # gala vērtējums testa kopā un report/report.html
```

Pirmajā palaišanā `load_data.py` lejupielādē datus, un `common.py` saglabā attēlus 32×32 kešā `artifacts/`.
Svari (`artifacts/*.pt`) repozitorijā nav. Visur `seed=42`, tāpēc `train.py` un `evaluate.py` dod līdzīgu
rezultātu.

## Faili

| Fails | Ko dara |
|---|---|
| `common.py` | Datu ielāde (pēc izvēles zīmi izgriež pēc `Roi`), normalizācija, augmentācija, CNN modelis `SignNet` un treniņa cikls |
| `live.py` | Logs, kurā redzama loss līkne un validācijas precizitāte, epohas numurs un 9 validācijas zīmes ar minējumu un pārliecību (zaļš/sarkans rāmītis). Trenē uz `train_df.iloc[::8]`, testa kopu nelieto. |
| `train.py` | 5 eksperimenti pa 15 epohām. Labāko izvēlas pēc validācijas kopas. Līknes atjaunojas katras epohas beigās. |
| `evaluate.py` | Tikai labāko modeli pārbauda testa kopā un izveido `report/report.html` ar 9 attēliem |

## Dati un noteikumi

- **Validācija:** `split_train_val` dala treniņa datus pa **sērijām**: 31 379 attēli treniņam, 7830 validācijai.
  Ja dalītu nejauši pa attēliem, gandrīz vienādi kadri no vienas sērijas nonāktu abās pusēs, un validācija
  būtu maldīgi augsta.
- **Testa kopa** (12 630 attēli) izmantota tikai vienreiz, `evaluate.py`, labākajam modelim.
- **Sagatavošana:** attēli pārveidoti uz 32×32 un normalizēti pēc treniņa kopas vidējā un standartnovirzes.
- **Augmentācija:** pagriešana ±12°, mērogs, nobīde, spilgtums un kontrasts. **Bez spoguļošanas**, jo
  „pa labi” kļūtu par „pa kreisi”.

## Eksperimenti

Katrs eksperiments = iepriekšējais + viens uzlabojums. Visiem: Adam, lr 0,001, cosine learning rate,
15 epohas, partija 128.

| Eksperiments | Parametri | Lab. epoha | Validācijas accuracy |
|---|---:|---:|---:|
| Bāzes CNN: 2 × Conv2D, viss attēls, bez BatchNorm/Dropout | 549 355 | 13 | 92,39 % |
| + zīmes izgriešana pēc `Roi` | 549 355 | 11 | 95,25 % |
| + 6 × Conv2D, BatchNorm, Dropout 0,3 | 823 051 | 14 | 99,36 % |
| + augmentācija | 823 051 | 14 | 99,37 % |
| **+ klašu svari zaudējumu funkcijā** (labākais) | 823 051 | 13 | **99,46 %** |

**Gala rezultāts testa kopā** (labākais modelis, 13. epoha): **accuracy 99,06 %, macro F1 0,9834**. Kļūdas ir
119 attēlos no 12 630.

Secinājumi:
- **Zīmes izgriešana pēc `Roi`** (+2,9 p. p.) noņem fonu, tāpēc 32×32 pikseļos zīmei paliek vairāk vietas.
- **Dziļāks tīkls ar BatchNorm un Dropout** deva lielāko pieaugumu (+4,1 p. p.).
- **Augmentācija un klašu svari** validācijā deva tikai +0,01 un +0,09 p. p. Tas ir trokšņa robežās, jo
  pie 99,4 % atlikušās kļūdas ir sarežģīti attēli.

## Pārmācīšanās

**Bāzes modelis** skaidri pārmācās (atskaites 3. att.): validācijas loss ir mazākais **7. epohā**, pēc tam aug,
bet treniņa loss krīt līdz 0,0016. Treniņā tas sasniedz 100 %, validācijā tikai 92 %.

**Labākajam modelim** validācijas loss ir mazākais 13. epohā, un pēc tam tas pieaug tikai par 2 %, tātad
pārmācīšanās praktiski nav. To novērš:
- BatchNorm;
- Dropout;
- augmentācija;
- cosine learning rate, kas beigās gandrīz aptur mācīšanos.

## Kļūdu analīze

Biežāk jauktās zīmes (atskaites 6. att.):

| Īstā → minējums | Kļūdas |
|---|---:|
| Sniegs / apledojums → Velosipēdisti | 20 |
| Bīstami pagriezieni → Krustojums ar mazāk svarīgu ceļu | 18 |
| Galvenais ceļš → Braukt aizliegts | 16 |
| 60 km/h → 80 km/h | 7 |

Trīs kļūdas ar vislielāko pārliecību (atskaites 7. att.), visas ar ~100 % pārliecību:

1. **`Test/07330.png`: 100 km/h → 120 km/h.** Abas ir sarkans aplis ar cipariem. 32×32 izšķirtspējā „0” un
   „2” vidējais cipars saplūst, un forma un krāsa ir tieši tādas pašas.
2. **`Test/11756.png`: Galvenais ceļš → Braukt aizliegts.** Mazs attēls (28×29 px) un stipri pārgaismots:
   dzeltenais centrs ir kļuvis balts. Tāpēc tas izskatās pēc balta laukuma ar tumšāku malu, t. i., pēc „Braukt
   aizliegts”.
3. **`Test/02494.png`: 50 km/h → 30 km/h.** Tumšs un izplūdis attēls. Cipari „5” un „3” atšķiras tikai ar
   augšējo daļu, kas izplūdumā pazūd.

Kopējā likumsakarība: modelis kļūdās zīmēs ar vienādu formu un krāsu, kas atšķiras tikai ar sīku iekšējo
simbolu. Tieši tās detaļas zūd mazos, tumšos vai izplūdušos attēlos. Tomēr modelis ir pārāk pārliecināts
(100 %), lai gan attēls ir neskaidrs.

## Aizstāvēšana

1. **Konvolūcijas slānis** slīd ar mazu 3×3 filtru pār attēlu un katrā vietā rēķina svērto summu. Viens filtrs
   atrod vienu pazīmi visur attēlā. Manās *feature maps* (8. att.) daži filtri izceļ sarkano apli, citi
   cipara kontūras vai tumšās vietas.
2. **Pārmācīšanās** bāzes modelim sākās 7. epohā. To mazināja BatchNorm, Dropout, augmentācija un cosine LR.
   Labākajam modelim tās praktiski nav.
3. **Treniņu un validāciju nedrīkst dalīt nejauši pa attēliem,** jo katra zīme nofotografēta ~30 reizes pēc
   kārtas. Nejauši dalot, gandrīz identiski kadri būtu abās pusēs, un modelis „atcerētos”, nevis vispārinātu.
4. **Visbiežāk modelis jauc** „Sniegs” ar „Velosipēdisti” un „Bīstami pagriezieni” ar „Krustojums”. Tie ir
   brīdinājuma trīsstūri ar sīku melnu simbolu, kas 32×32 izšķirtspējā izskatās līdzīgi.
5. **Accuracy vien nepietiek:** klasēs ir 180–1800 attēli. Accuracy ir vidējais pa attēliem, tāpēc lielās
   klases dominē. Macro F1 ir vidējais pa klasēm, tāpēc to ietekmē arī sliktākās retās klases:
   - Bīstami pagriezieni: F1 0,883;
   - Velosipēdisti: F1 0,887;
   - Sniegs: F1 0,906.
