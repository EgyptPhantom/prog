# Rezultāti

| Versija | Accuracy | F1 | Pazīmes | Piezīme |
|---|---:|---:|---:|---|
| 1. Bāze: vārdu skaits + Naive Bayes | 81.26% | 79.94% | 74430 | bāzes modelis |
| 2. TF-IDF + LogReg | 88.40% | 88.40% | 74430 | bieži vārdi (the, a) saņem mazāku svaru |
| 3. TF-IDF + LogReg, bez stop-vārdiem | 87.99% | 88.01% | 74119 | sarakstā ir not, no, never – tie ir svarīgi |
| 4. + bigrammas, max_features=5000 | 88.94% | 89.01% | 5000 | vārdnīcas izmērs |
| 4. + bigrammas, max_features=20000 | 89.58% | 89.61% | 20000 | vārdnīcas izmērs |
| 4. + bigrammas, max_features=50000 | 89.71% | 89.75% | 50000 | vārdnīcas izmērs |
| 5. + bigrammas, min_df=2, sublinear_tf | 90.72% | 90.73% | 434789 | visas bigrammas, kas atkārtojas vismaz 2 reizes |
| 6. bigrammas + Naive Bayes | 85.41% | 84.82% | 434795 | otrs algoritms salīdzinājumam |
| 7. bigrammas + LinearSVC | 90.74% | 90.75% | 434789 | trešais algoritms |
| 8. Gala: NB-LogReg, 1–3 grammas (C=8.0) | 91.24% | 91.27% | 888775 | C izvēlēts uz validācijas daļas |

Gala modelim C = 8.0 (izvēlēts uz validācijas daļas).

## 3 pārliecinātākās kļūdas

### 1. Patiesībā pozitīva, modelis: pozitīva ar 0.0%

> haggard the movie is the real life story of ryan dunn and his girlfriend who cheated on him also with the help from his two friend 1 a skate boarder who lives for nothing and 2 a trying to be funny scientist which does not really work played by bam margera and brandom dicamillo the film haggard the movie also has a lot of the characters from jackass etc but to say it was written by bam margera and co this is a very weak attempt seems to me like it was written when he was bored or as a project with they did not pay a lot of attention to the films also stars bam's girlfriend jennifer rivell who plays glauren ryan's girlfriend who basically cheated on him again very bad acting by jennifer anoth...

**Iemesls:** noliegums (not/never) maina vārdu nozīmi; modeli maldināja: 'worst', 'boring', 'terrible'

### 2. Patiesībā pozitīva, modelis: pozitīva ar 0.0%

> 2001 a space odyssey is set in 2001 and the main character is hal a computer that's right a computer who talks and thinks entirely on its own this was made in 1968 and to think by 2001 it would be conceivable that computers would talk is a joke if this was in 3064 a talking computer that had emotions and made its own decisions would be considered just as moronic as this there is nothing in this film that provokes any kind of emotion it provokes two reactions and one is called sleep it starts with nothing but a pitch black shot for well over two minutes then the first shot we see that has some kind of lighting is the dawn of man sequence so if it's in chronological order the blackness prior t...

**Iemesls:** noliegums (not/never) maina vārdu nozīmi; gara atsauksme ar pozitīvām un negatīvām daļām; modeli maldināja: 'is joke', 'boring', 'terrible'

### 3. Patiesībā pozitīva, modelis: pozitīva ar 0.0%

> i have not read the anne rice novel that this movie was based on but who knows maybe reading the book is cheaper than renting queen of the damned and is probably better for your health it is not that this movie is necessarily bad for your health but a book can be very relaxing and certainly exercises the active part of your brain more so than this movie you can count the number of pages by anne rice that i've read on one hand but after seeing this movie and interview with a vampire i get the feeling that she writes really good novels the plots for both movies hint at a whole sea of deep and interwoven vampire history still stuart townsend's voice over narration gets a heck of a lot more anno...

**Iemesls:** noliegums (not/never) maina vārdu nozīmi; gara atsauksme ar pozitīvām un negatīvām daļām; modeli maldināja: 'save this', 'redeeming', 'than this'
