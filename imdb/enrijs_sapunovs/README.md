# IMDB sentimenta klasifikators

```
pip install -r requirements.txt
python sentiment.py                # trenē, saglabā atskaiti, tad var rakstīt savas atsauksmes
python sentiment.py --bez-dialoga  # tikai trenēšana un atskaite
```

Pirmajā palaišanā `../load_data.py` lejupielādē datu kopu (50 000 atsauksmes), pēc tam to lasa no diska.

## Darba gaita

1. **Attīrīšana** (`clean`): HTML entītijas un `<br />` tagi prom, mazie burti, `n't` → ` not`
   (lai `didn't like` un `did not like` būtu viens un tas pats), `!` un `?` kā atsevišķi vārdi,
   liekās zīmes un atstarpes prom. Programma sākumā parāda 3 nejaušus piemērus pirms un pēc attīrīšanas.
2. **Bāzes modelis**: vārdu skaits (`CountVectorizer`) + `MultinomialNB`.
3. **Eksperimenti**: TF-IDF + LogReg, stop-vārdi, bigrammas ar `max_features` 5 000 / 20 000 / 50 000,
   `min_df` un `sublinear_tf`, trīs algoritmi (Naive Bayes, LogReg, LinearSVC).
4. **Gala modelis – NB-LogReg**: vārdi, bigrammas un trigrammas; katru pazīmi pareizina ar to, cik
   reižu biežāk tā ir pozitīvās nekā negatīvās atsauksmēs (Naive Bayes attiecība), un tad trenē
   loģistisko regresiju. `C` izvēlēts uz validācijas daļas (20% no treniņa datiem), nevis uz testa kopas.
5. **Pārbaude**: var ierakstīt savu atsauksmi un redzēt prognozi, varbūtību (`predict_proba`) un
   vārdus, kas visvairāk ietekmēja lēmumu. 3 pārliecinātākās kļūdas ar iemesliem ir `atskaite/rezultati.md`.

Precīzie skaitļi katrai versijai ir `atskaite/rezultati.md` (tos ieraksta programma).

## Atskaite (`atskaite/`)

| Fails | Kas tajā |
|---|---|
| `eksperimenti.png` | accuracy katrai versijai, no bāzes līdz gala modelim |
| `svarigakie_vardi.png` | 15 pozitīvākie (zaļi) un 15 negatīvākie (sarkani) vārdi un frāzes |
| `kludu_matrica.png` | 2 × 2 kļūdu matrica |
| `parliecibas_histogramma.png` | modeļa pārliecība pareizajām prognozēm un kļūdām |
| `roc_pr.png` | ROC un Precision-Recall līknes |
| `garums.png` | vai atsauksmes garums ietekmē sentimentu un precizitāti |
| `rentgens.html` | atsauksmes, kur katrs vārds iekrāsots pēc tā svara |
| `rezultati.md` | eksperimentu tabula un kļūdu analīze |
