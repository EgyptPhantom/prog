# IMDB sentimenta klasifikators

## Galvenā atskaite

Atver `imdb_viss_viena_lapa.html` pārlūkā. Tā ir gaišā, augsta kontrasta noformējumā, un grafiki ir iegulti pašā HTML failā. Tajā ir rezultāti, eksperimenti, kļūdu analīze, īsi datu paraugi un teksta rentgens.

## Python programma

`imdb_project.py` apmāca klasifikatoru, salīdzina eksperimentus, saglabā grafikus mapē `report/` un ļauj pārbaudīt savu atsauksmi. Atkarības uzskaitītas `requirements.txt`.

No šīs mapes palaid:

```powershell
python -m pip install -r requirements.txt
python imdb_project.py
python build_one_page.py
```

Ja Windows komanda `python` neatver pareizo instalāciju, izmanto šo PowerShell formu:

```powershell
$pythonExe = "$env:LOCALAPPDATA\Programs\Python\Python314\python.exe"
& $pythonExe -m pip install --user -r requirements.txt
& $pythonExe imdb_project.py
& $pythonExe build_one_page.py
```

Pēc apmācības interaktīvo ievadi var palaist ar `python imdb_project.py --interactive-only`. Pirmajā datu ielādes reizē `load_data.py` lejupielādē IMDB kopu uz ignorēto `imdb/data/imdb.parquet`; pati datu kopa nav iesnieguma sastāvdaļa.

## Iesnieguma faili

- `imdb_project.py` — datu apstrāde, eksperimenti, apmācība un interaktīvā prognoze.
- `build_one_page.py` — visu rezultātu apkopošana vienā HTML lapā.
- `imdb_viss_viena_lapa.html` — gatavā vizuālā atskaite.
- `report.md`, `report/` un `training_samples.txt` — tekstuālie rezultāti un grafiku avoti.
- `imdb_model.joblib` — saglabātais modelis interaktīvām prognozēm.
- `requirements.txt` — nepieciešamās bibliotēkas.
