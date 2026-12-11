"""Blackjack bots, kas lēmumus pieņem pēc sagaidāmās vērtības (EV).

Ideja: no `history` zināms, kuras kārtis jau izspēlētas, tātad zināms, kas palicis kurpē.
No atlikušajām kārtīm aprēķina varbūtību katrai nākamajai kārtij un tad
- `decide_action` izrēķina EV darbībām STAND, HIT, DOUBLE un SPLIT un izvēlas lielāko;
- `place_bet` izrēķina visas nākamās partijas EV. Ja tā ir negatīva (kā parasti),
  liek minimālo likmi, ja pozitīva, liek vairāk.

Svarīga šī turnīra īpatnība: dīleris otro kārti neskatās, kamēr boti nav nospēlējuši.
Ja dīlerim ir blackjack, zaudē arī dubultotās un dalītās likmes. Tāpēc pret dīlera
dūzi un desmitnieku bots dubulto un dala retāk nekā parastajā pamatstratēģijā.

Aprēķinā pieņemts, ka kārts varbūtības spēles laikā nemainās (kā bezgalīgā kavā
ar pašreizējo sastāvu). Tas ir ātri (dažas milisekundes) un pietiekami precīzi.
"""

BOT_NAME = "Arturs EV bots"

MIN_BET = 10
MAX_BET = 200
CARDS_PER_DECK = 52

# Kavu skaits nav padots tieši: to nosaka `place_bet` no vēstures un atlikušo kāršu skaita.
_decks = 4

# Rangi aprēķinā: 1 = dūzis, 2..9, 10 = T/J/Q/K.
RANK_VALUE = {"A": 1, "T": 10, "J": 10, "Q": 10, "K": 10}
for _n in range(2, 10):
    RANK_VALUE[str(_n)] = _n

BUST = 22
DEALER_BJ = 0  # atsevišķs iznākums: dīlera blackjack


def card_value(card: str) -> int:
    return RANK_VALUE[card[:-1]]


def hand_total(values) -> tuple[int, bool]:
    """Atgriež (punkti, vai roka ir mīkstā), dūzi skaitot kā 11, ja var."""
    hard = sum(values)
    if 1 in values and hard + 10 <= 21:
        return hard + 10, True
    return hard, False


def remaining_probabilities(history: list[str], decks: int) -> list[float]:
    """Varbūtība, ka nākamā kārts būs rangs 1..10 (indekss 0 neizmanto)."""
    counts = [0] + [4 * decks] * 9 + [16 * decks]
    for card in history:
        counts[card_value(card)] -= 1
    counts = [max(c, 0) for c in counts]
    total = sum(counts)
    if total == 0:  # nevajadzētu notikt, bet tad pieņem pilnu kavu
        counts = [0] + [4] * 9 + [16]
        total = 52
    return [c / total for c in counts]


class Calculator:
    """EV aprēķini vienam kāršu sastāvam un vienai dīlera atvērtajai kārtij."""

    def __init__(self, p: list[float], upcard: int):
        self.p = p
        self.dealer = self._dealer_outcomes(upcard)
        self._stand = {}
        self._best = {}

    # --- dīleris ---
    def _dealer_outcomes(self, upcard: int) -> dict[int, float]:
        """Dīlera beigu punktu sadalījums: 17..21, BUST vai DEALER_BJ."""
        memo = {}

        def rec(hard: int, ace: bool, first_draw: bool) -> dict[int, float]:
            key = (hard, ace, first_draw)
            if key in memo:
                return memo[key]
            total = hard + 10 if ace and hard + 10 <= 21 else hard
            result = {}
            if total > 21:
                result = {BUST: 1.0}
            elif total >= 17 and not first_draw:
                result = {total: 1.0}
            else:
                for r in range(1, 11):
                    pr = self.p[r]
                    if pr == 0:
                        continue
                    new_hard, new_ace = hard + r, ace or r == 1
                    if first_draw and (new_hard + 10 if new_ace else new_hard) == 21:
                        sub = {DEALER_BJ: 1.0}  # dūzis + desmitnieks ar pirmajām 2 kārtīm
                    else:
                        sub = rec(new_hard, new_ace, False)
                    for k, v in sub.items():
                        result[k] = result.get(k, 0.0) + pr * v
            memo[key] = result
            return result

        return rec(upcard, upcard == 1, True)

    @property
    def dealer_bj(self) -> float:
        return self.dealer.get(DEALER_BJ, 0.0)

    # --- spēlētājs ---
    def stand(self, total: int) -> float:
        """EV, ja stāv ar `total` punktiem (ne blackjack)."""
        if total > 21:
            return -1.0
        if total in self._stand:
            return self._stand[total]
        ev = 0.0
        for outcome, prob in self.dealer.items():
            if outcome == DEALER_BJ:
                ev -= prob
            elif outcome == BUST or total > outcome:
                ev += prob
            elif total < outcome:
                ev -= prob
        self._stand[total] = ev
        return ev

    def best(self, hard: int, ace: bool) -> float:
        """Labākā EV no STAND un HIT (bez dubultošanas) rokai ar šādiem punktiem."""
        total = hard + 10 if ace and hard + 10 <= 21 else hard
        if total > 21:
            return -1.0
        if total == 21:  # pēc HIT ar 21 roka beidzas automātiski
            return self.stand(21)
        key = (hard, ace)
        if key not in self._best:
            self._best[key] = max(self.stand(total), self.hit(hard, ace))
        return self._best[key]

    def hit(self, hard: int, ace: bool) -> float:
        return sum(self.p[r] * self.best(hard + r, ace or r == 1) for r in range(1, 11))

    def double(self, hard: int, ace: bool) -> float:
        ev = 0.0
        for r in range(1, 11):
            total = hard + r
            if (ace or r == 1) and total + 10 <= 21:
                total += 10
            ev += self.p[r] * self.stand(total)
        return 2 * ev

    def split(self, rank: int) -> float:
        """EV abām rokām kopā pēc SPLIT (pārdalīt nevar, pēc dalīšanas drīkst dubultot)."""
        ev = 0.0
        for r in range(1, 11):
            hard, ace = rank + r, rank == 1 or r == 1
            if rank == 1:  # dalītiem dūžiem tikai viena kārts
                ev += self.p[r] * self.stand(hand_total([1, r])[0])
            else:
                ev += self.p[r] * max(self.best(hard, ace), self.double(hard, ace))
        return 2 * ev

    def options(self, values: list[int], can_double: bool, can_split: bool) -> dict[str, float]:
        hard, ace = sum(values), 1 in values
        result = {"STAND": self.stand(hand_total(values)[0]), "HIT": self.hit(hard, ace)}
        if can_double:
            result["DOUBLE"] = self.double(hard, ace)
        if can_split and len(values) == 2 and values[0] == values[1]:
            result["SPLIT"] = self.split(values[0])
        return result


def round_ev(p: list[float]) -> float:
    """Visas nākamās partijas EV uz 1 likmes vienību pie šī kāršu sastāva."""
    ev = 0.0
    for up in range(1, 11):
        if p[up] == 0:
            continue
        calc = Calculator(p, up)
        up_ev = 0.0
        for a in range(1, 11):
            for b in range(a, 11):
                prob = p[a] * p[b] * (1 if a == b else 2)
                if prob == 0:
                    continue
                if {a, b} == {1, 10}:  # blackjack: 3:2, ja dīlerim nav blackjack
                    up_ev += prob * 1.5 * (1 - calc.dealer_bj)
                    continue
                up_ev += prob * max(calc.options([a, b], True, a == b).values())
        ev += p[up] * up_ev
    return ev


def bet_size(edge: float, bankroll: int) -> int:
    """Likme pēc priekšrocības: mīnusā minimums, plusā augoši līdz maksimumam."""
    if edge <= 0:
        return MIN_BET
    # Pie +1% liek ~100, pie +2% un vairāk liek maksimumu.
    bet = MIN_BET + (MAX_BET - MIN_BET) * min(1.0, edge / 0.02)
    return int(max(MIN_BET, min(bet, MAX_BET, bankroll)))


def place_bet(bankroll: int, history: list[str], decks_remaining: float) -> int:
    global _decks
    try:
        seen = len(history) + decks_remaining * CARDS_PER_DECK
        _decks = max(1, round(seen / CARDS_PER_DECK))
        edge = round_ev(remaining_probabilities(history, _decks))
        return bet_size(edge, bankroll)
    except Exception:
        return MIN_BET


def decide_action(
    hand: list[str],
    dealer_upcard: str,
    history: list[str],
    can_double: bool,
    can_split: bool,
) -> str:
    values = [card_value(c) for c in hand]
    if hand_total(values)[0] >= 21:
        return "STAND"
    p = remaining_probabilities(history, _decks)
    options = Calculator(p, card_value(dealer_upcard)).options(values, can_double, can_split)
    return max(options, key=options.get)


if __name__ == "__main__":
    import time

    start = time.perf_counter()
    full = remaining_probabilities([], 4)
    print(f"Pilnas 4 kavas: partijas EV {round_ev(full):+.4%}, "
          f"{(time.perf_counter() - start) * 1000:.1f} ms")
    for hand, up in ((["TH", "6S"], "TC"), (["5H", "6S"], "AC"), (["5H", "6S"], "6C"),
                     (["8H", "8S"], "TC"), (["8H", "8S"], "6C"), (["AH", "7S"], "9C"),
                     (["AH", "7S"], "3C"), (["9H", "3S"], "2C"), (["AH", "AS"], "TC")):
        pair = hand[0][:-1] == hand[1][:-1]
        print(hand, "pret", up, "->", decide_action(hand, up, hand + [up], True, pair))
