# IMDB sentimenta klasifikators - Gundars

Šī mape satur galīgo Python programmu, eksperimentus, grafikus un kļūdu analīzi.

## Palaišana

```bash
pip install datasets scikit-learn matplotlib seaborn pandas pyarrow
cd imdb
python Gundars/main.py
python Gundars/main.py --interactive
```

Pirmā palaišana lejupielādē datu kopu un saglabā to `imdb/data/imdb.parquet`. Dati nav jāpieļauj Git.

## Faili

- `main.py` - datu sagatavošana, eksperimenti, modelis, grafiki un interaktīva pārbaude.
- `results.json` - eksperimentu precizitātes un F1 vērtības.
- `report/` - obligātie grafiki, ROC/PR līknes, pārliecības diagramma, kļūdu saraksts un HTML teksta rentgens.
- `report/index.html` - vienota HTML atskaite ar visiem grafikiem un rezultātiem.
- `report/errors.txt` - trīs pārliecinātākās kļūdas un to skaidrojums.
- `report/xray.html` - kļūdaino atsauksmju teksta svaru vizualizācija.
- `Gundars_complete.html` - vienota vizuāla HTML atskaite ar rezultātiem, grafikiem un rentgenu; tajā nav avota koda fragmentu.
