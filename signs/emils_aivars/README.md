# Ceļa zīmju atpazīšana – Emīls Aivars

Attēli pārveidoti uz 32×32 pikseļiem, vērtības normalizētas uz [0,1]. Dati sadalīti pa sērijām ar seed=42. CNN apmācīts no nulles. Uzlabojumi: BatchNorm, Dropout un nelielas attēlu nobīdes/spilgtuma izmaiņas. Testa dati izmantoti tikai gala novērtējumā.

## Eksperimenti
| Modelis | Labākā epoha | Validācijas accuracy |
|---|---:|---:|
| Bāzes CNN | 10 | 83.79% |
| BatchNorm | 7 | 96.17% |
| BatchNorm + Dropout | 10 | 97.57% |
| BatchNorm + Dropout + augmentācija | 18 | 97.66% |

## Rezultāts
Izvēlētais modelis: BatchNorm + Dropout + augmentācija, epoha 18. Testa accuracy: 97.59%, macro F1: 0.9615.

Pēc loss līknēm nav konstatēta skaidra pārmācīšanās pazīme ar šo vienkāršo kritēriju.

Biežākie sajaukumi: 50 km/h → 30 km/h (23); 120 km/h → 60 km/h (20); Bīstami pagriezieni → Savvaļas dzīvnieki (17) (skat. 6. att.).

## Kļūdu analīze (skat. 8. att.)
1. Test/07725.png: patiesā Citas briesmas, prognoze 30 km/h, pārliecība 99.9%. Iemesls: Iespējams, modelis nepareizi interpretēja zīmes formu un simbolu tās centrā..

2. Test/02235.png: patiesā 120 km/h, prognoze 60 km/h, pārliecība 99.8%. Iemesls: Iespējams, attēla kvalitātes dēļ modelis nepareizi atpazina ātruma ierobežojuma ciparus..

3. Test/11017.png: patiesā 120 km/h, prognoze 60 km/h, pārliecība 99.8%. Iemesls: Abām ātruma ierobežojuma zīmēm ir līdzīgs dizains. Iespējams, modelis vairāk ņēma vērā kopējo formu nekā ciparus..

## Atskaite
[HTML atskaite](report/report.html)

## Palaišana
```bash
python signs/emils_aivars/live.py
python signs/emils_aivars/train.py
python signs/emils_aivars/evaluate.py
```
