# Konveja dzīves spēle

Uz 50 × 70 šūnu režģa uzzīmē figūru un vēro, kā tā mainās. Katrā solī programma saskaita katras šūnas astoņus kaimiņus un izveido jaunu režģi. Klasiskajā spēlē dzīva šūna izdzīvo ar diviem vai trim dzīviem kaimiņiem. Tukšā vietā šūna piedzimst, ja tai ir tieši trīs dzīvi kaimiņi.

## Palaišana

Vajadzīgs Python 3 ar tkinter. Terminālī no repozitorija saknes izpildi šīs komandas.

```sh
cd life/eduards_smilga
python life.py
```

Ja Python 3 komanda tavā datorā ir `python3`, lieto `python3 life.py`.

## Pogas un ātrums

| Vadīkla | Darbība |
| --- | --- |
| Start / Pauze | Sāk vai aptur automātisku paaudžu maiņu. |
| Viens solis | Aptur automātisko režīmu un aprēķina tieši vienu paaudzi. |
| Notīrīt | Aptur simulāciju, iztukšo režģi un atiestata paaudzi uz nulli. |
| Nejauši aizpildīt | Sāk no nulles paaudzes ar nejaušu izvietojumu. Katrai šūnai ir 25 % iespēja būt dzīvai. |
| Saglabāt | Aptur simulāciju un ļauj izvēlēties JSON failu saglabāšanai. |
| Ielādēt | Aptur simulāciju un atver iepriekš saglabātu JSON failu. Nospied **Start**, lai turpinātu. |
| Ātrums | Iestata automātiskās simulācijas ātrumu no 1 līdz 20 soļiem sekundē. |

Zem režģa redzams paaudzes numurs un pašreizējais dzīvo šūnu skaits.

## Papildinājumi

1. **Zīmēšana ar peli.** Izvēlies rīku **Zīmulis**. Ar kreiso pogu klikšķini vai velc, lai ieslēgtu šūnas. Ar labo pogu klikšķini vai velc, lai tās dzēstu.
2. **Krāsa pēc vecuma.** Jaundzimušās šūnas ir gaišas. Ar katru izdzīvoto paaudzi tonis kļūst tumšāks līdz piektajai vecuma pakāpei.
3. **Gatavas figūras.** Sarakstā **Rīks** izvēlies Glider, Blinker, Pulsar vai Gosper Glider Gun. Ar klikšķi norādi figūras augšējo kreiso stūri. Izmēģini **Blinker** tukšā režģī un divreiz nospied **Viens solis**, lai redzētu abus tā stāvokļus.
4. **Saglabāšana un ielāde.** JSON failā glabājas režģis ar šūnu vecumiem, paaudzes numurs, izvēlētie noteikumi un malu režīms.
5. **Divi noteikumu varianti.** Sarakstā **Noteikumi** izvēlies klasisko B3/S23 vai HighLife B36/S23. HighLife režīmā jauna šūna piedzimst arī tad, ja tai ir seši dzīvi kaimiņi.
6. **Aptinamas malas.** Atzīmē **Aptīt malas**, lai savienotu kreiso malu ar labo un augšējo ar apakšējo. Arī pie malas ievietota figūra tad turpinās pretējā pusē. Ja izvēle ir izslēgta, vietas ārpus režģa skaitās tukšas un tur esošā figūras daļa tiek nogriezta.

## Testi

Mapē `life/eduards_smilga` palaid testus ar šo komandu.

```sh
python -m unittest -v test_life
```

Testi pārbauda Blinker pagriešanos un atgriešanos pēc diviem soļiem, 2 × 2 bloka stabilitāti, HighLife dzimšanu ar sešiem kaimiņiem un malu aptīšanu. Tie izsauc funkciju `next_generation` bez grafiskā loga.
