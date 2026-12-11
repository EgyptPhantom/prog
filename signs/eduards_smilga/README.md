# Ceļa zīmju atpazīšana ar CNN

Eduards Smilga · GTSRB · 43 zīmju klases

CNN ar augmentāciju un zīmes apgabala izgriešanu (ROI) pareizi atpazina **12 509 no 12 630** testa zīmēm. Testa precizitāte ir **99,04 %**, macro F1 ir **0,9849**. [Atvērt ilustrēto atskaiti](report/report.html)

## Kā palaist

No repozitorija saknes sagatavo Python vidi. Pārbaudīts ar Python 3.13 uz Mac ar Apple M4.

```bash
cd signs/eduards_smilga
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

- **Lai redzētu, kā tīkls mācās**, palaid `python live.py`. Pēc katras epohas logā atjaunojas zudums, validācijas precizitāte un deviņu zīmju prognozes. Zaļš rāmis apzīmē pareizu minējumu, sarkans rāmis apzīmē kļūdu. Pēc sestās epohas logu vari aizvērt.
- **Lai atkārtotu pilno eksperimentu**, palaid `python train.py`, tad `python evaluate.py`. Pirmā komanda izvēlas modeli pēc validācijas un saglabā svarus `best_model.pt`. Otrā novērtē šo modeli testa datos un no jauna ģenerē atskaiti. Gatavo [report/report.html](report/report.html) var atvērt lokāli pārlūkā arī bez Python.
- **Īsai treniņa pārbaudei** izmanto `python train.py --quick`. Rezultātus un pagaidu svarus tā glabā atsevišķā mapē `.quick/`.

Pirmajā palaišanā kursa ielādētājs lejupielādē ap 365 MB. Attēli un 32 × 32 RGB masīvu kešatmiņa atrodas `signs/data/`. Programma izmanto pieejamo MPS, CUDA vai CPU. Mac M4 ar MPS un jau sagatavotiem datiem tiešraides logs atvērās **0,54 s**, un viss sešu epohu paraugs aizņēma **7,6 s** (3 923 treniņa attēli, sākot no programmas palaišanas). Ar Mac noklusējuma logu pārbaudīju arī palaišanu pilnā treniņa laikā. Logs atvērās 0,58 s, sešas epohas aizņēma 25,2 s. Pirmajā reizē papildus jāgaida lejupielāde un kešatmiņas izveide.

## Eksperimenti

No 39 209 sākotnējiem treniņa attēliem 31 379 izmantoju mācībām un 7 830 validācijai. Katrā klasē dalīju pa fizisko zīmju sērijām ar sēklu 42. Bāzes tīklam ir divi konvolūcijas slāņi. Otrajam tīklam ir trīs bloki ar 32, 64 un 128 filtriem, BatchNorm un 30 % Dropout pirms izvades. Trešajā variantā treniņa attēliem nejauši mainīju leņķi līdz 12°, nobīdi, mērogu, spilgtumu un kontrastu. Spoguļošana mainītu bultu virzienu. Ceturtajā variantā pirms izmēra maiņas izgriezu zīmes apgabalu (ROI).

| Variants | Validācijas precizitāte | Macro F1 | Labākā / visas epohas | Laiks (s) |
|---|---:|---:|---:|---:|
| Bāzes CNN | 93,23 % | 0,8770 | 7 / 12 | 31,8 |
| BN + Dropout | 97,93 % | 0,9597 | 15 / 20 | 111,9 |
| + augmentācija | 98,24 % | 0,9707 | 20 / 22 | 142,7 |
| + ROI | 98,39 % | 0,9730 | 22 / 22 | 160,8 |

Salīdzinājumā ar iepriekšējo variantu jaunā arhitektūra palielināja precizitāti par 4,70 procentpunktiem, augmentācija palielināja precizitāti par 0,31 procentpunktiem, bet ROI izgriešana palielināja precizitāti par 0,15 procentpunktiem. Katram variantam saglabāju epohas svarus ar mazāko validācijas zudumu. No šīm četrām epohām izvēlējos variantu ar lielāko validācijas precizitāti. Ar testa datiem strādā tikai `evaluate.py`. [Rezultāti katrai testa klasei](report/classification_report.txt)

## Trīs pārliecinātākās kļūdas

Vispirms norādīta īstā klase, tad modeļa minējums un tam piešķirtā softmax varbūtība. Iemesli ir pieņēmumi pēc attēlu apskates.

1. **50 km/h → 30 km/h** (99,9988 %). Foto ir tumšs, un uz pirmā cipara krīt gaišs plankums. Cipara 5 kreisā mala pazūd ēnā, tāpēc pārējie vilcieni var izskatīties pēc 3. [Attēls](report/error_1.png)
2. **Sniegs / apledojums → Slidens ceļš** (99,9570 %). Zīmes iekšpuse ir gandrīz balta. Sniegpārslas stari saplūst dažos tumšos, slīpos vilcienos, kas var atgādināt sānslīdes pēdas. [Attēls](report/error_2.png)
3. **60 km/h → 80 km/h** (99,9022 %). Zīme ir ēnā, un tumšās pikseļu rindas saplūst. Cipara 6 augšējais atvērums ir grūti saskatāms, tāpēc tas var līdzināties 8. [Attēls](report/error_3.png)

## Aizstāvēšanai

1. **Ko dara konvolūcija?** Viens neliels filtrs slīd pāri attēlam. Katrā vietā tas saskaita tuvāko pikseļu vērtības ar apmācītajiem svariem. Rezultāts ir pazīmju karte. Šajā «30 km/h» attēlā ar gaišo un tumšo laukumu izvietojumu visciešāk saistīta 4. filtra atbilde, bet ar spilgtuma maiņu pie malām — 5. filtra atbilde. Katras pelēktoņu kartes kontrasts pielāgots atsevišķi, lai var saskatīt detaļas. [6. attēls](report/report.html#att-6)
2. **Kad sākas pārmācīšanās?** Atzīmēju pirmo no divām secīgām epohām, kurās treniņa zudums ir zemāks, bet validācijas zudums augstāks nekā līdzšinējā labākajā validācijas epohā. Uzvarējušajam variantam pirmā šāda pazīme bija 9. epohā. Augmentācija un Dropout palīdz vispārināt. Pēc piecām epohām bez jauna zemākā validācijas zuduma treniņu pārtraucu. Izvēlētā modeļa saglabātie svari ir no 22. epohas. [1. attēls](report/report.html#att-1)
3. **Kāpēc dalīt pa sērijām?** Vienu fizisko zīmi kamera fotografē vairākas reizes. Ja gandrīz identiski kadri būtu gan treniņā, gan validācijā, modelis varētu atpazīt to pašu fonu un zīmi. Turot katru sēriju vienā kopā, validācijā pārbaudu spēju atpazīt citas fiziskas zīmes.
4. **Kuras zīmes jauc visbiežāk?** Modelis 16 reizes sniega vai apledojuma zīmi atpazina kā slidena ceļa zīmi. Visas šā pāra kļūdas bija šajā virzienā. Abām zīmēm ir sarkans trīsstūris. Ja sniegpārslas smalkie stari izplūst vai saplūst gaišā fonā, atlikušais tumšais raksts var atgādināt saslīdējušas automašīnas pēdas. [5. attēls](report/report.html#att-5)
5. **Kāpēc vajag macro F1?** Kopējā precizitātē katram attēlam ir viena balss, tāpēc biežās zīmes nosaka lielu daļu rezultāta. Katras klases F1 apvieno pareizu minējumu īpatsvaru starp tās prognozēm un atrasto īsto piemēru īpatsvaru. Macro F1 ir šo 43 vērtību vidējais. Retai zīmei tajā ir tikpat liels svars kā biežai.
