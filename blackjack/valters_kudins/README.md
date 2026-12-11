# Blackjack — Valters Kudiņš

Uzdevums: [blackjack/RULES.md](../RULES.md). Bots ir `bot.py`, tikai Python standarta bibliotēka.

```bash
python bot.py          # parāda dažus lēmumus un katras darbības sagaidāmo peļņu
python ../tournament.py   # turnīrs ar visiem botiem
```

## 1. Lēmumi: aprēķināta sagaidāmā peļņa

Tabula ("basic strategy") netiek izmantota. Katru reizi:

1. No 4 kavām (208 kārtis) atņem visas `history` kārtis, tātad atlikušo kāršu sastāvs ir zināms.
2. Izrēķina dīlera iznākuma varbūtības ar šo sastāvu: 17, 18, 19, 20, 21, bust vai blackjack.
   Dīleris ņem kārtis līdz 17 un stāv arī uz soft 17.
3. Izrēķina katras atļautās darbības sagaidāmo peļņu (EV, likmes vienībās):
   - **STAND:** P(dīleris bust) + P(dīlerim mazāk) − P(dīlerim vairāk) − P(dīlerim blackjack);
   - **HIT:** visas iespējamās nākamās kārtis, un pēc katras vēlreiz labākais no HIT/STAND (rekursīvi);
   - **DOUBLE:** 2 × (viena kārts, tad STAND);
   - **SPLIT:** 2 × rokas EV, ja tā sākas ar vienu kārti; pēc dalīšanas var dubultot, bet ne dalīt vēlreiz.
     Dalītie dūži saņem tikai vienu kārti, un 21 pēc dalīšanas nav blackjack.
4. Izvēlas darbību ar lielāko EV.

Šajā turnīrā dīleris nepārbauda blackjack pirms spēlētāju gājieniem, tāpēc dīlera blackjack
paņem arī dubultoto vai dalīto likmi. Tas ir iekļauts aprēķinā, un tāpēc bots, piemēram, nedala
8+8 un nedubulto 11 pret dīlera 10 vai dūzi. Parastā tabula šo neņem vērā.

Viens lēmums aizņem līdz ~0.01 s (limits ir 0.5 s).

## 2. Likme: kāršu skaitīšana (Hi-Lo)

Redzētās kārtis skaita: 2–6 = +1, 7–9 = 0, 10/J/Q/K/A = −1. Summu dala ar atlikušo kavu skaitu
("true count"). Ja tas ir pozitīvs, kurpē ir palikuši daudz desmitnieku un dūžu, kas ir izdevīgi
spēlētājam (vairāk blackjack 3:2, dīleris biežāk pārsniedz 21).

Turnīrā uzvar tikai tas, kam beigās ir visvairāk žetonu, tāpēc ar 10 žetonu likmēm 100 partijās
nepietiek: bankroll gandrīz nemainās. Tāpēc likmei ir divi režīmi:

| Stāvoklis | Likme |
|---|---|
| bankroll < 1500, true count ≤ −1 | 50 |
| bankroll < 1500, citādi | 100 × (1 + 0.5 × true count), līdz 200 |
| bankroll ≥ 1500 (pārsvars sasniegts) | 10; ja true count ≥ 2, tad 50 × true count |

Likme nekad nepārsniedz `bankroll`. Mērķi 1500 un bāzes likmi 100 izvēlējos ar simulāciju (1500
turnīri katram variantam): vidējais rezultāts paliek tāds pats, bet varbūtība beigās būt virs 1500
pieaug no 27 % līdz 47 %.

## 3. Pārbaude

- Lēmumi + skaitīšana ar mazām likmēm (4000 simulēti turnīri pa 100 partijām): vidējā peļņa
  **+53 ± 13 žetoni** turnīrā. Kazino parasti ir priekšrocība, bet šis bots ilgtermiņā ir plusos.
- 20 simulēti turnīri ar visiem pārējiem botiem: šis bots ieņēma 1. vietu **5 reizes no 20**, vairāk nekā
  jebkurš cits bots.
