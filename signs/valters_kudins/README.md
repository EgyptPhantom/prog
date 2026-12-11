# Ceļa zīmju atpazīšana (GTSRB) — Valters Kudiņš

Uzdevums: [signs/RULES.md](../RULES.md).

**Testa kopā (12 630 attēli): Accuracy 99.05 %, macro F1 98.89 %** (mērķis ≥ 95 %).
CNN no nulles (PyTorch), 3 Conv2D slāņi, 48×48 attēli.

📄 **Atskaite ar visiem grafikiem: [report/report.html](report/report.html)**

## Palaišana

```bash
pip install pandas pillow matplotlib scikit-learn torch torchvision
cd signs/valters_kudins
python live.py       # A. grafiskā vide: logs ar treniņu tiešraidē (~1–2 min)
python train.py      # B. visi eksperimenti (~20 min ar GPU), saglabā svarus un līknes
python evaluate.py   # B. gala vērtējums testa kopā + report/report.html
```

| Fails | Ko dara |
|---|---|
| `live.py` | Ātrs treniņš uz katra 8. attēla. Logā redzama loss un validācijas precizitāte, epohas numurs un 9 validācijas zīmes ar zaļu vai sarkanu rāmīti. |
| `train.py` | Datu izpēte, 7 eksperimenti, svari `models/*.pt`. Līknes `report/training_curves.png` atjaunojas katras epohas beigās. |
| `evaluate.py` | Novērtē `models/best.pt` testa kopā, izveido grafikus un `report/report.html`. |
| `common.py` | Kopīgais kods: attēlu ielāde, normalizācija, augmentācija, modelis. |

Svari (`*.pt`) un attēlu kešs (`data/`) Git repozitorijā netiek likti. Visur ir `seed=42`, tāpēc pēc
`train.py` + `evaluate.py` palaišanas jāiegūst tāds pats vai ļoti līdzīgs rezultāts.

## Modelis

```
ieeja 3×48×48 (Roi izgriezums)
→ [Conv2D 3×3, 32] → BatchNorm → ReLU → MaxPool 2×2      → 32×24×24
→ [Conv2D 3×3, 64] → BatchNorm → ReLU → MaxPool 2×2      → 64×12×12
→ [Conv2D 3×3, 128] → BatchNorm → ReLU → MaxPool 2×2     → 128×6×6
→ Dropout 0.4 → Linear 4608→256 → ReLU → Dropout 0.4 → Linear 256→43
```
Adam (lr 0.001, cosine samazināšana), 25 epohas, partija 128. Svari tiek saglabāti epohā ar labāko
validācijas precizitāti. Augmentācija: pagriešana ±12°, mērogs ±10 %, nobīde ±10 %, spilgtums un kontrasts
±30 %. **Spoguļošanas nav**, jo tā "pa labi" pārvērstu par "pa kreisi".

## Eksperimenti (validācijas kopa, 7 830 attēli, dalīta pa sērijām)

| # | Izmaiņa | Val. accuracy | Ieguvums | Labākā epoha |
|---|---|---|---|---|
| 1 | Bāze: 3× Conv2D, 32×32, viss kadrs | 91.98 % | | 11 |
| 2 | + Roi izgriešana (zīme bez fona) | 96.40 % | +4.42 | 12 |
| 3 | + BatchNorm | 97.73 % | +1.33 | 16 |
| 4 | + Dropout 0.4 | 98.56 % | +0.83 | 15 |
| 5 | + augmentācija | 98.56 % | ±0.00 | 10 |
| 6 | + klašu svari | 98.66 % | +0.10 | 24 |
| 7 | 48×48 attēli (uz 5. bāzes) | **99.23 %** | +0.67 pret 5. | 24 |

Grafiki: 5. att. (salīdzinājums), 3. un 4. att. (treniņa līknes) atskaitē.

- **Roi izgriešana** dod lielāko ieguvumu. Bez tās zīme aizņem tikai daļu no 32×32 kadra, un
  pikseļi tiek tērēti fonam.
- **BatchNorm** stabilizē treniņu. Validācijas loss nokrīt no 0.30 līdz 0.13.
- **Dropout** mazina pārmācīšanos: val loss nokrīt no 0.13 līdz 0.075.
- **Augmentācija** labāko precizitāti nemainīja, bet val loss vēl samazinājās (0.075 → 0.060), un
  labākā precizitāte tika sasniegta 10. epohā, nevis 15. Tātad tā vēl mazina pārmācīšanos.
- **Klašu svari** deva tikai +0.10 pp. Pat mazākajā klasē ir 210 attēli, un tas tīklam pietiek.
  Tāpēc 7. eksperimentu veidoju uz 5. bāzes, bez svariem.
- **48×48** ļauj saskatīt sīkas detaļas, piemēram, ciparus un simbolus trijstūros. Parametru skaits
  pieaug divreiz (629k → 1.28M).

## Gala vērtējums testa kopā

| Metrika | Vērtība |
|---|---|
| Accuracy | **99.05 %** (120 kļūdas no 12 630) |
| macro F1 | **98.89 %** |
| Vājākā klase | Nelīdzens ceļš, F1 0.957 |

Kļūdu īpatsvars ir 0.95 % visos attēlos, 2.4 % tumšākajos 10 %, 2.3 % izplūdušākajos 10 % un
1.9 % attēlos, kas šaurāki par 35 px.

**Biežāk jauktās "dvīņu zīmes"** (7. att.):
1. **120 km/h → 80 km/h** (21×): vienāds aplis, un "12" un "8" mazā, izplūdušā attēlā izskatās līdzīgi.
   Kļūda notiek tikai vienā virzienā.
2. **60 km/h → 80 km/h** (13×): "6" un "8" atšķiras tikai ar vienu līniju.
3. **Nelīdzens ceļš → Ceļa darbi** (8×): abi ir sarkani trijstūri ar tumšu, nelielu simbolu vidū.
4. **Sniegs / apledojums → Slidens ceļš** (5×): abi ir trijstūri ar sīku simbolu, un tie ir arī
   semantiski tuvi.

## Kļūdu analīze: 3 pārliecinātākās kļūdas (10. att.)

1. **`Test/02054.png`: "Citas briesmas" (!) → "Luksofors", 99.99 %.** Attēls ir tikai 30×30 px un
   pārgaismots. Izsaukuma zīme ir izplūdusi dzeltenā un zaļganā krāsā, tāpēc vertikāls "plankums ar
   krāsainiem punktiem" trijstūrī izskatās gandrīz kā luksofora simbols (sarkans–dzeltens–zaļš vertikāli).
   Modelis ir iemācījies "krāsaina vertikāla figūra trijstūrī = luksofors".
2. **`Test/02076.png`: "Pa labi" → "Taisni vai pa labi", 99.98 %.** Bulta ir liekta, un mazā (34×32 px),
   izplūdušā attēlā tās vertikālā daļa ir plata. Tā izskatās kā bulta "taisni", no kuras atzarojas
   "pa labi". Augšā kadrā redzama arī cita zīme, kas Roi izgriezumā daļēji paliek.
3. **`Test/02494.png`: "50 km/h" → "30 km/h", 99.86 %.** Attēls ir ļoti tumšs un ar zemu kontrastu.
   "5" un "3" atšķiras tikai ar augšējo kreiso daļu, kas tumsā saplūst ar fonu. Aplis ir vienāds,
   tāpēc vienīgā atšķirība ir cipars, kuru gandrīz nevar redzēt.

Kopīgais: visas trīs ir **viena zīmju grupa** (forma un krāsa vienāda), un atšķirību nosaka sīka detaļa,
kas **mazā, tumšā vai izplūdušā** attēlā ir pazudusi. Modelis par to ir ļoti pārliecināts, jo softmax nesaka
"nezinu". Tas vienkārši izvēlas tuvāko klasi.

## Atbildes uz aizstāvēšanas jautājumiem

**1. Ko dara konvolūcijas slānis, un ko redzi savās feature maps?**
Konvolūcijas slānim ir 32 filtri, katrs 3×3×3 skaitļu matrica. Filtrs "slīd" pa attēlu un katrā vietā
aprēķina reizinājumu summu ar pikseļiem. Rezultāts ir liels tur, kur attēlā ir filtra raksts. Filtri nav
uzprogrammēti, bet iemācīti. 9. att. (STOP zīme):
- filtri 26 un 17 izceļ astoņstūra slīpās un augšējās malas, tātad tie ir malu detektori;
- filtrs 11 izceļ burtu vertikālās līnijas;
- filtri 16, 19, 24 un 2 reaģē uz gaišajiem burtiem uz sarkanā fona, tātad uz krāsu kontrastu.

Nākamie slāņi no šīm vienkāršajām pazīmēm saliek formas (aplis, trijstūris) un simbolus.

**2. Kurā epohā sākās pārmācīšanās, un kā to mazināji?**
Bāzes modelim (3. att.) validācijas loss ir mazākais **9. epohā**. Pēc tam tas aug (0.42 → 0.59), kamēr
treniņa loss krīt līdz 0.0001 un treniņa precizitāte ir 100 %. Modelis iegaumē treniņa attēlus.
Pārmācīšanos mazināju ar:
- BatchNorm;
- Dropout 0.4;
- augmentāciju;
- svaru saglabāšanu labākajā epohā (early stopping ideja).

Gala modelim (4. att.) validācijas loss krīt līdz pat beigām, un treniņa un validācijas līknes iet kopā.

**3. Kāpēc treniņu un validāciju nedrīkst dalīt nejauši pa attēliem?**
Katra fiziskā zīme ir nofotografēta ~30 reižu pēc kārtas, braucot tai garām. Kadri ir gandrīz vienādi. Ja
dala nejauši, validācijā nonāk "tās pašas" zīmes, kuras modelis jau redzēja treniņā, un validācija mēra
atmiņu, nevis spēju atpazīt jaunu zīmi. Rezultāts būtu maldīgi augsts. `split_train_val` dala pa
sērijām, tātad validācijā ir zīmes, kuras modelis nekad nav redzējis.

**4. Kuras zīmes modelis jauc visbiežāk, un kāpēc?**
Ātruma ierobežojumus (120↔80, 60↔80) un brīdinājuma trijstūrus (nelīdzens ceļš ↔ ceļa darbi,
sniegs ↔ slidens ceļš). Tām ir vienāda forma un krāsa, un atšķiras tikai cipars vai sīks simbols, kas
mazā vai tumšā attēlā saplūst. Skat. "dvīņu zīmes" augšā un 7. att.

**5. Kāpēc ar accuracy vien nepietiek, ja klases nav līdzsvarotas?**
Lielākajā klasē ir 2250 attēli, mazākajā 210 (1. att.). Accuracy skaita visus attēlus kopā, tāpēc lielās
klases dominē. Ja modelis pilnībā nepazītu kādu mazu klasi, accuracy samazinātos tikai par ~0.5 %, un to
nepamanītu. **Macro F1** aprēķina F1 katrai klasei atsevišķi un ņem vidējo, tāpēc katrai klasei ir vienāds
svars. Šeit macro F1 (98.89 %) ir nedaudz zemāks par accuracy (99.05 %), un 8. att. parāda, ka vājākās klases
(Nelīdzens ceļš 0.957, Sniegs / apledojums 0.962) ir tieši mazās klases (390 un 450 attēli treniņā).
