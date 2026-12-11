# IMDB sentimenta klasifikators

Uzdevums un prasības: [RULES.md](RULES.md).

## Palaišana

No šīs mapes izveido virtuālo vidi un uzinstalē bibliotēkas:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install datasets scikit-learn matplotlib seaborn pandas pyarrow wordcloud
```

Pēc tam palaid:

```powershell
python load_data.py
python baseline.py
python experiments.py
python report.py
```

`report.py` izveido vienotu, patstāvīgi atveramu HTML atskaiti:
`report/report.html`. Tajā ir rezultātu skaidrojumi, eksperimentu tabula, grafiki,
kļūdaino prognožu analīze un teksta rentgens.

Interaktīvajai pārbaudei:

```powershell
python report.py --interactive
```

Pirmajā palaišanā `load_data.py` lejupielādē datus un saglabā tos `imdb/data/imdb.parquet`.
Dati netiek saglabāti Git repozitorijā.

## Dati

Datu ielāde ir failā `load_data.py`. Pirmajā reizē tas lejupielādē datu kopu un saglabā to failā
`imdb/data/imdb.parquet`, pēc tam lasa no diska.
Datus Git repozitorijā neliek.

## Kur to izmanto praksē

Teksta klasifikācija: vārdu biežumi, svērta summa, varbūtība.

| Joma | Kā tas izpaužas |
|---|---|
| Surogātpasta un pikšķerēšanas filtri | e-pasts → ir vai nav; dārgi ir bloķēt īstu vēstuli |
| Klientu pieteikumu šķirošana | teksts → atbildīgā nodaļa |
| Toksisku komentāru filtrs | komentārs → ir vai nav; sarkasms ir grūts arī šeit |
| Valodas vai autora noteikšana | vārdu vietā burtu n-grammas vai stop-vārdi |
| Žurnālfailu analīze | "vārdi" ir notikumu kodi; meklē kļūmes |
| DNS sekvences | "vārdi" ir burtu virknes, piemēram, `ATG` |
