# IMDB sentimenta klasifikators

```
pip install -r requirements.txt
python sentiment.py                # trenē, uzzīmē atskaiti, tad var rakstīt savas atsauksmes
python sentiment.py --bez-dialoga  # tikai trenēšana un atskaite (~2 min)
python sentiment.py --dialogs      # tikai savas atsauksmes, ar saglabāto modeli
```

**Gala modelis: accuracy 90,61%, F1 90,60%** uz 25 000 testa atsauksmēm.

## Darba gaita

1. **Attīrīšana** (`clean`): HTML entītijas pārvērš simbolos, `<br />` tagus — atstarpēs, visu raksta
   mazajiem burtiem, liekās atstarpes izmet.
2. **Bāzes modelis**: vārdu skaits (`CountVectorizer`) un `MultinomialNB` sasniedz 81,4%.
3. **Eksperimenti** (visi rezultāti ir failā [atskaite/rezultati.md](atskaite/rezultati.md)):

| Izmaiņa | Accuracy | Secinājums |
|---|---:|---|
| Bāze: vārdu skaits + Naive Bayes | 81,43% | |
| TF-IDF + LogReg | 88,28% | biežiem vārdiem mazāks svars, LogReg ņem vērā vārdu saistību |
| bez stop-vārdiem | 88,00% | **sliktāk**: sarakstā ir `not`, `no`, `never` |
| + bigrammas, 20 000 pazīmju | 89,57% | `not good`, `waste of`, `the worst` kļūst par atsevišķām pazīmēm |
| + bigrammas, visas 436 587 | 89,08% | par daudz retu pazīmju, modelis pārmācās |
| bigrammas + Naive Bayes | 86,78% | NB pieņem, ka vārdi ir neatkarīgi |
| bigrammas + LinearSVC | 90,30% | |
| **sublinear TF-IDF, max_df=0.9, C=30** | **90,61%** | C izvēlēts uz validācijas daļas, ne uz testa kopas |

`sublinear_tf` nozīmē, ka vārds, kas atkārtojas 10 reizes, nav 10 reizes svarīgāks. Lielāks `C` nozīmē
mazāku regularizāciju, tāpēc modelis vairāk uzticas daudzajām bigrammām.

4. **Kļūdu analīze** — pārliecinātākās kļūdas ar tekstiem ir failā [atskaite/kludas.md](atskaite/kludas.md):
   1. *Killshot* (negatīva, modelis 99,9% pozitīva). Lielākā daļa teksta slavē **citas** filmas un aktierus
      (*wonderful performances*, *equally wonderful eastern promises*). Pašai filmai vērtējums ir remdens:
      *flopped*, *worth a 3–4 dollar rental*. Modelis skaita vārdus, bet nezina, uz kuru filmu tie attiecas.
   2. *John Waters* filma (negatīva, modelis 99,9% pozitīva). Autors raksta *pure genius* un *I give it
      9.5/10*, tātad **kļūda ir datu kopas etiķetē**, nevis modelī.
   3. *Laurel & Hardy* (pozitīva, modelis 99,9% negatīva). Recenzents filmu vērtē pozitīvi, bet lielāko teksta
      daļu kritizē vienu sižeta līniju (*the worst part*, *pointless*, *unconvincing*). Pozitīvais ir
      izteikts maigi (*quite a few laughs*), tāpēc spēcīgie negatīvie vārdi pārsver.
   
   Sarkasmu modelis neatpazīst: *"Oh great, another two hours of my life I will never get back."* tas
   novērtē kā pozitīvu, jo *great* svars ir liels.

## Grafiskā atskaite (mapē `atskaite/`)

**Visa atskaite ir vienā failā [atskaite/rentgens.html](atskaite/rentgens.html):** rezultātu tabula, visi
grafiki, savu teikumu pārbaude, kļūdas un teksta rentgens. Grafiki ir iekļauti pašā HTML failā, tāpēc
to var atvērt jebkurā pārlūkā vai ielikt internetā bez pārējiem failiem.

| Fails | Kas redzams |
|---|---|
| `1_top_vardi.png` | 15 pozitīvākie un 15 negatīvākie vārdi un frāzes |
| `2_kludu_matrica.png` | kļūdu matrica |
| `3_eksperimenti.png` | eksperimentu salīdzinājums |
| `4_parliecība.png` | prognožu varbūtību histogramma, pareizās un kļūdainās atsevišķi |
| `5_roc_pr.png` | ROC un Precision-Recall līknes |
| `6_garums.png` | atsauksmes garums pret negatīvo daļu un precizitāti: garums gandrīz neko neietekmē |
| `rentgens.html` | atsauksmes, kur katrs vārds iekrāsots pēc svara modelī |

Interesants atradums: vārds *today* ir starp spēcīgākajiem pozitīvajiem. Tas nāk no frāzēm kā
*"rent it today!"* un *"still holds up today"*.
