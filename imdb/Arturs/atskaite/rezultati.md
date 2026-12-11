# Eksperimentu rezultāti (testa kopa, 25 000 atsauksmju)

| Eksperiments | Accuracy | F1 | Pazīmju skaits |
|---|---:|---:|---:|
| Bāze: vārdu skaits + Naive Bayes | 81.43% | 80.16% | 74,839 |
| TF-IDF + LogReg | 88.28% | 88.26% | 74,839 |
| TF-IDF + LogReg, bez stop-vārdiem | 88.00% | 88.02% | 74,528 |
| + bigrammas, 5 000 pazīmju | 88.84% | 88.90% | 5,000 |
| + bigrammas, 20 000 pazīmju | 89.57% | 89.60% | 20,000 |
| + bigrammas, 50 000 pazīmju | 89.42% | 89.45% | 50,000 |
| + bigrammas, visas (min_df=2) | 89.08% | 89.14% | 436,587 |
| bigrammas + Naive Bayes | 86.78% | 86.21% | 436,587 |
| bigrammas + LinearSVC | 90.30% | 90.28% | 436,587 |
| Uzlabots: sublinear TF-IDF, max_df, C=30 | 90.61% | 90.60% | 436,582 |
