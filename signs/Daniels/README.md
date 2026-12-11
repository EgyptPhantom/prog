# Daniels — GTSRB ceļa zīmju klasifikācija

CNN klasificē 43 GTSRB ceļa zīmju klases. Attēli pārveidoti uz 32×32 RGB. `split_train_val` sadala treniņa attēlus pa fizisko zīmju sērijām (`seed=42`), lai gandrīz identiski kadri nenonāktu abās kopās. CNN ir veidots un trenēts no nulles.

CNN klasificē 43 GTSRB ceļa zīmju klases. Attēli pārveidoti uz 32×32 RGB. `split_train_val` sadala treniņa attēlus pa fizisko zīmju sērijām (`seed=42`), lai gandrīz identiski kadri nenonāktu abās kopās. CNN ir veidots un trenēts no nulles.

## Palaišana

No repozitorija saknes mapes:

```bash
pip install torch matplotlib scikit-learn pandas pillow
python signs/Daniels/live.py
python signs/Daniels/train.py
python signs/Daniels/evaluate.py
```

`live.py` atver īsu grafisku demonstrāciju (katrs astotais treniņa attēls, validācijas kopa, trīs epohas); testa attēlus tas nelasa. `train.py` salīdzina četras konfigurācijas, izvēli balstot tikai validācijā. `evaluate.py` novērtē izvēlēto modeli testa kopā un izveido `report/report.html` un grafikus. Pilnā treniņa svaru un starprezultātu faili atrodas lokālajā `artifacts/` mapē, kas netiek iesniegta.

## Eksperimenti un rezultāti

| Konfigurācija | Labākā epoha | Validācijas accuracy |
|---|---:|---:|
| Bāzes CNN | 8 | 79,14% |
| + BatchNorm un Dropout | 8 | 94,71% |
| + ģeometriskā/fotometriskā augmentācija | 8 | **95,68%** |
| + klašu svari | 7 | 93,69% |

Labākais modelis izvēlēts pēc validācijas accuracy. Gala testa rezultāts uz 12 630 attēliem: **Accuracy 94,97%**, **macro F1 0,9264**. Mērķis ≥95% ir gandrīz sasniegts, bet nav sasniegts. Testa kopa netika izmantota konfigurācijas izvēlei. Klašu svarošana šajā salīdzinājumā rezultātu pasliktināja; neliela rotācijas, nobīdes, mēroga un spilgtuma augmentācija palīdzēja labāk vispārināt.

## Kļūdu analīze

Trīs kļūdainās prognozes ar augstāko pārliecību atskaitē bija `Test/02494.png` (50 km/h → 30 km/h), `Test/10204.png` (Bīstami pagriezieni → Krustojums ar mazāk svarīgu ceļu) un `Test/11016.png` (60 km/h → Ceļa darbi), katra ar 100% modeļa pārliecību. Pārbaudot attēlus, zīmes ir ļoti mazas, neskaidras un/vai tumšas; tādā izšķirtspējā ciparu vai simbola detaļas saplūst, bet CNN pārliecība paliek pārmērīgi augsta. Kļūdu matricā biežāk sajauktas arī 100/120 km/h, 50/30 km/h un vairākas brīdinājuma zīmes.

## Atskaites saturs

Atskaitē ir visu 43 klašu attēlu paraugi un klašu izmēru diagramma, treniņa/validācijas līknes ar iespējamas pārmācīšanās sākuma atzīmi, deviņas testa prognozes, 43×43 kļūdu matrica, biežāk sajauktās zīmes, pirmā konvolūcijas slāņa astoņas feature maps, testa metrikas un trīs kļūdu piemēri.

[Atvērt ģenerēto HTML atskaiti](report/report.html)