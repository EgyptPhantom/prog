"""Blackjack bots — Valters Kudiņš.

Divas idejas:
  1. Lēmums (HIT / STAND / DOUBLE / SPLIT) tiek aprēķināts, nevis ņemts no tabulas: no kurpes
     atņem visas redzētās kārtis, iegūst atlikušo kāršu varbūtības un izrēķina katras darbības
     sagaidāmo peļņu (EV). Izvēlas darbību ar lielāko EV.
  2. Likme pēc kāršu skaitīšanas (Hi-Lo): ja kurpē palikušas daudz desmitnieku un dūžu, spēlētājam
     ir priekšrocība, un tad liek vairāk; citādi liek minimālo likmi.

Turnīra noteikumi, kas ietekmē aprēķinu: 4 kavas, dīleris stāv uz 17 (arī soft 17), dīlera
blackjack uzvar visu (arī dubultotas un dalītas rokas), dubultot drīkst jebkuras 2 kārtis
(arī pēc dalīšanas), dalīt var tikai vienreiz, dalīti dūži saņem tikai vienu kārti.
"""
from functools import lru_cache

BOT_NAME = "Valters Kudins"

DECKS = 4
MIN_BET, MAX_BET = 10, 200
# punkti: dūzis = 1 (vajadzības gadījumā skaita kā 11), T/J/Q/K = 10
POINTS = {"A": 1, "T": 10, "J": 10, "Q": 10, "K": 10}
for _d in range(2, 10):
    POINTS[str(_d)] = _d
HI_LO = {1: -1, 10: -1, 2: 1, 3: 1, 4: 1, 5: 1, 6: 1}   # 7, 8, 9 = 0


def card_points(card):
    return POINTS[card[:-1]]


def hand_total(points):
    """(summa, soft) — soft nozīmē, ka viens dūzis tiek skaitīts kā 11."""
    total = sum(points)
    if 1 in points and total + 10 <= 21:
        return total + 10, True
    return total, False


# ---------------------------------------------------------------------------
# Atlikušās kārtis
# ---------------------------------------------------------------------------
def remaining_counts(history):
    """Cik katras vērtības (1..10) kāršu vēl nav redzētas šajā kurpē."""
    counts = [0] + [4 * DECKS] * 9 + [16 * DECKS]       # indekss = punkti; 10 ietver T, J, Q, K
    for card in history:
        v = POINTS.get(card[:-1])
        if v and counts[v] > 0:
            counts[v] -= 1
    return counts


def probabilities(counts):
    total = sum(counts)
    if total <= 0:                                        # nevajadzētu notikt; tad pilna kava
        counts, total = remaining_counts([]), 52 * DECKS
    return tuple(c / total for c in counts)


# ---------------------------------------------------------------------------
# Dīlera iznākumi: varbūtības, ka dīleris beigs ar 17..21, bust vai blackjack
# ---------------------------------------------------------------------------
def dealer_outcomes(up, p):
    """Atgriež vārdnīcu {17: P, 18: P, ..., 21: P, 'bust': P, 'bj': P}."""

    @lru_cache(maxsize=None)
    def go(total, soft, ncards):
        # total: summa ar dūzi kā 11, ja soft
        if total > 21 and soft:
            total, soft = total - 10, False
        if total > 21:
            return {"bust": 1.0}
        if total >= 17:
            if total == 21 and ncards == 2:
                return {"bj": 1.0}
            return {total: 1.0}
        out = {}
        for v in range(1, 11):
            pv = p[v]
            if pv == 0:
                continue
            if v == 1 and not soft and total + 11 <= 21:
                res = go(total + 11, True, ncards + 1)
            else:
                res = go(total + v, soft, ncards + 1)
            for k, q in res.items():
                out[k] = out.get(k, 0.0) + pv * q
        return out

    if up == 1:
        return go(11, True, 1)
    return go(up, False, 1)


def stand_ev(total, dealer):
    """Sagaidāmā peļņa (likmes vienībās), ja stāv ar `total` punktiem (nav blackjack)."""
    if total > 21:
        return -1.0
    ev = dealer.get("bust", 0.0) - dealer.get("bj", 0.0)
    for d in range(17, 22):
        q = dealer.get(d, 0.0)
        if total > d:
            ev += q
        elif total < d:
            ev -= q
    return ev


class Evaluator:
    """Spēlētāja EV visām darbībām, pieņemot, ka nākamās kārtis nāk ar varbūtībām p."""

    def __init__(self, up, p):
        self.p = p
        self.dealer = dealer_outcomes(up, p)
        self.stand_cache = {}
        self.hit_cache = {}

    def stand(self, total):
        if total not in self.stand_cache:
            self.stand_cache[total] = stand_ev(total, self.dealer)
        return self.stand_cache[total]

    def _after(self, total, soft, v):
        """Jaunā (summa, soft) pēc kārts v."""
        if v == 1 and not soft and total + 11 <= 21:
            return total + 11, True
        total += v
        if total > 21 and soft:
            return total - 10, False
        return total, soft

    def best_after_hit(self, total, soft):
        """Labākā EV, ja rokā ir (total, soft) un var tikai HIT vai STAND."""
        if total >= 21:                                    # 21 vai bust: roka beidzas automātiski
            return self.stand(total)
        return max(self.stand(total), self.hit(total, soft))

    def hit(self, total, soft):
        key = (total, soft)
        if key not in self.hit_cache:
            ev = 0.0
            for v in range(1, 11):
                if self.p[v]:
                    ev += self.p[v] * self.best_after_hit(*self._after(total, soft, v))
            self.hit_cache[key] = ev
        return self.hit_cache[key]

    def double(self, total, soft):
        ev = 0.0
        for v in range(1, 11):
            if self.p[v]:
                ev += self.p[v] * self.stand(self._after(total, soft, v)[0])
        return 2 * ev

    def split(self, card):
        """Abas rokas kopā: katra sākas ar `card` + jauna kārts; dalīt vēlreiz nedrīkst."""
        ev = 0.0
        for v in range(1, 11):
            if not self.p[v]:
                continue
            total, soft = hand_total([card, v])
            if card == 1 or total >= 21:                   # dalītie dūži saņem tikai vienu kārti
                hand_ev = self.stand(total)                # 21 pēc dalīšanas nav blackjack
            else:
                hand_ev = max(self.stand(total), self.hit(total, soft), self.double(total, soft))
            ev += self.p[v] * hand_ev
        return 2 * ev


def action_evs(hand, dealer_upcard, history, can_double, can_split):
    points = [card_points(c) for c in hand]
    total, soft = hand_total(points)
    ev = Evaluator(card_points(dealer_upcard), probabilities(remaining_counts(history)))
    evs = {"STAND": ev.stand(total)}
    if total < 21:
        evs["HIT"] = ev.hit(total, soft)
    if can_double:
        evs["DOUBLE"] = ev.double(total, soft)
    if can_split:
        evs["SPLIT"] = ev.split(points[0])
    return evs


# ---------------------------------------------------------------------------
# Turnīra funkcijas
# ---------------------------------------------------------------------------
def true_count(history, decks_remaining):
    running = sum(HI_LO.get(card_points(c), 0) for c in history)
    return running / max(decks_remaining, 0.5)


TARGET = 1500       # līdz šim žetonu skaitam spēlē drosmīgi, pēc tam sargā pārsvaru
BASE_BET = 100


def place_bet(bankroll, history, decks_remaining):
    try:
        tc = true_count(history, decks_remaining)
        if bankroll < TARGET:
            # turnīrā uzvar tikai pirmais, tāpēc ar 10 žetonu likmēm nepietiek: liek vairāk,
            # un jo labāka kurpe (lielāks tc), jo vairāk
            if tc <= -1:
                bet = BASE_BET // 2
            else:
                bet = BASE_BET * (1 + 0.5 * max(0.0, tc))
        else:
            # pārsvars sasniegts: minimālā likme, lielāka tikai tad, ja kurpe ir izdevīga
            bet = MIN_BET if tc < 2 else 50 * tc
        return max(MIN_BET, min(int(bet), MAX_BET, int(bankroll)))
    except Exception:
        return MIN_BET


def decide_action(hand, dealer_upcard, history, can_double, can_split):
    try:
        evs = action_evs(hand, dealer_upcard, history, can_double, can_split)
        return max(evs, key=evs.get)
    except Exception:
        total, _ = hand_total([card_points(c) for c in hand])
        return "HIT" if total < 17 else "STAND"


if __name__ == "__main__":
    for hand, up in ((["TH", "6S"], "TD"), (["5H", "6S"], "6D"), (["8H", "8S"], "TD"),
                     (["AH", "7S"], "9D"), (["AH", "AS"], "6D"), (["TH", "2S"], "4D")):
        evs = action_evs(hand, up, [], True, card_points(hand[0]) == card_points(hand[1]))
        best = max(evs, key=evs.get)
        print(hand, "pret", up, "->", best, {k: round(v, 3) for k, v in evs.items()})
