"""
Blackjack bots, kas rēķina pēc atlikušajām kārtīm.
Autors: Enrijs Sapunovs

Ideja
-----
Bots zina, kuras kārtis jau ir izspēlētas (`history`), tātad zina, kas vēl ir
kurpē. No tā tas aprēķina:

1. Dīlera iznākumu varbūtības (17, 18, 19, 20, 21, blackjack, bust) pēc atvērtās
   kārts un atlikušajām kārtīm.
2. Katras darbības sagaidāmo vērtību (EV): STAND, HIT, DOUBLE un SPLIT, un izvēlas
   lielāko. Tā ir "pamatstratēģija", bet pielāgota tieši šai kurpei.
3. Likmi: pirms partijas aprēķina, cik vidēji varētu vinnēt nākamajā partijā
   (pāri visām iespējamajām sākuma kārtīm). Ja kurpe ir izdevīga, liek vairāk,
   ja nē – minimālo likmi 10.

Turnīra īpatnība: dīleris neskatās, vai viņam ir blackjack, pirms spēlētāji
spēlē. Ja dīlerim ir blackjack, zaudē arī dubultotā un dalītā likme. Tas ir
iekļauts aprēķinos, tāpēc pret dūzi vai desmitnieku bots dubulto un dala retāk.

Aprēķinā pieņemts, ka katras kārts varbūtība visu partiju paliek tāda pati kā
tagad (kārtis "neizbeidzas"). Ar 4 kavām tā ir ļoti laba tuvināšana.
"""

BOT_NAME = "Enrijs Sapunovs"

DECKS = 4
RANKS = (2, 3, 4, 5, 6, 7, 8, 9, 10, 11)        # 11 = dūzis
VALUE = {"2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7, "8": 8, "9": 9,
         "T": 10, "J": 10, "Q": 10, "K": 10, "A": 11}

MIN_BET, MAX_BET = 10, 200
EDGE_FOR_MAX = 0.004         # jau pie 0,4% priekšrocības liekam maksimālo likmi


# ------------------------------------------------------------ kurpes sastāvs
def remaining_probs(history):
    """Katras kārts vērtības varbūtība nākamajai kārtij."""
    counts = {r: 4 * DECKS for r in RANKS}
    counts[10] = 16 * DECKS
    for card in history:
        v = VALUE.get(card[:-1])
        if v is not None and counts[v] > 0:
            counts[v] -= 1
    total = sum(counts.values())
    if total <= 0:
        counts = {r: (16 if r == 10 else 4) for r in RANKS}
        total = 52
    return {r: counts[r] / total for r in RANKS}


def add_card(total, soft, card):
    """Pieskaita kārti. soft = rokā ir dūzis, kas skaitās kā 11."""
    total += card
    if card == 11:
        soft += 1
    while total > 21 and soft:
        total -= 10
        soft -= 1
    return total, soft


def hand_state(cards):
    total, soft = 0, 0
    for c in cards:
        total, soft = add_card(total, soft, VALUE[c[:-1]])
    return total, soft > 0


# ------------------------------------------------------------ dīlera iznākumi
def dealer_outcomes(up, p):
    """Varbūtības: {17..21, 'bj', 'bust'} dīlerim ar atvērto kārti up."""
    memo = {}

    def go(total, soft, ncards):
        if total > 21:
            return {"bust": 1.0}
        if total >= 17:
            if total == 21 and ncards == 2:
                return {"bj": 1.0}
            return {total: 1.0}
        key = (total, soft, ncards == 1)
        if key in memo:
            return memo[key]
        out = {}
        for c in RANKS:
            t, s = add_card(total, soft, c)
            for k, v in go(t, s, ncards + 1).items():
                out[k] = out.get(k, 0.0) + p[c] * v
        memo[key] = out
        return out

    t, s = add_card(0, 0, up)
    return go(t, s, 1)


def stand_ev_table(dealer):
    """EV par 1 likmes vienību, ja stājamies ar summu t (rokai, kas nav blackjack)."""
    bj = dealer.get("bj", 0.0)
    bust = dealer.get("bust", 0.0)
    table = {}
    for t in range(4, 22):
        ev = bust - bj
        for d in range(17, 22):
            pd = dealer.get(d, 0.0)
            if t > d:
                ev += pd
            elif t < d:
                ev -= pd
        table[t] = ev
    return table


class Evaluator:
    """Visu darbību EV vienai dīlera kārtij un kurpes sastāvam."""

    def __init__(self, up, p):
        self.p = p
        self.stand = stand_ev_table(dealer_outcomes(up, p))
        self.hit_memo = {}

    def best_after_hit(self, total, soft):
        """Labākā EV, ja vairs nevar dubultot (tikai HIT vai STAND)."""
        if total > 21:
            return -1.0
        if total == 21:
            return self.stand[21]
        key = (total, soft > 0)
        if key in self.hit_memo:
            return self.hit_memo[key]
        st = self.stand[total] if total >= 4 else -1.0
        hit = self.hit_ev(total, soft)
        best = max(st, hit)
        self.hit_memo[key] = best
        return best

    def hit_ev(self, total, soft):
        ev = 0.0
        for c in RANKS:
            t, s = add_card(total, soft, c)
            ev += self.p[c] * (-1.0 if t > 21 else self.best_after_hit(t, s))
        return ev

    def double_ev(self, total, soft):
        ev = 0.0
        for c in RANKS:
            t, s = add_card(total, soft, c)
            ev += self.p[c] * (-2.0 if t > 21 else 2.0 * self.stand[t])
        return ev

    def actions(self, total, soft, can_double):
        """EV katrai darbībai (bez SPLIT)."""
        res = {"STAND": self.stand[total] if total >= 4 else -1.0,
               "HIT": self.hit_ev(total, soft)}
        if can_double:
            res["DOUBLE"] = self.double_ev(total, soft)
        return res

    def split_ev(self, card):
        """EV par sākotnējo likmes vienību (abas rokas kopā)."""
        ev = 0.0
        for c in RANKS:
            t, s = add_card(0, 0, card)
            t, s = add_card(t, s, c)
            if card == 11:
                hand = self.stand[t]                  # dalītiem dūžiem tikai viena kārts
            elif t == 21:
                hand = self.stand[21]                 # 21 pēc dalīšanas nav blackjack
            else:
                hand = max(self.actions(t, s, True).values())
            ev += self.p[c] * hand
        return 2.0 * ev


# ------------------------------------------------------------ turnīra funkcijas
def decide_action(hand, dealer_upcard, history, can_double, can_split):
    p = remaining_probs(history)
    up = VALUE[dealer_upcard[:-1]]
    ev = Evaluator(up, p)
    total, soft = hand_state(hand)
    if total >= 21:
        return "STAND"
    options = ev.actions(total, 1 if soft else 0, can_double)
    if can_split and len(hand) == 2:
        options["SPLIT"] = ev.split_ev(VALUE[hand[0][:-1]])
    return max(options, key=options.get)


def round_edge(history):
    """Sagaidāmā peļņa uz 1 likmes vienību nākamajā partijā (ar labāko spēli)."""
    p = remaining_probs(history)
    edge = 0.0
    for up in RANKS:
        ev = Evaluator(up, p)
        dealer_bj = p[10] if up == 11 else (p[11] if up == 10 else 0.0)
        part = 0.0
        for i, a in enumerate(RANKS):
            for b in RANKS[i:]:
                prob = p[a] * p[b] * (1 if a == b else 2)
                if {a, b} == {10, 11}:
                    # mūsu blackjack: 1.5x, ja dīlerim arī nav blackjack
                    part += prob * (1.5 * (1 - dealer_bj))
                    continue
                t, s = add_card(0, 0, a)
                t, s = add_card(t, s, b)
                best = max(ev.actions(t, s, True).values())
                if a == b:
                    best = max(best, ev.split_ev(a))
                part += prob * best
        edge += p[up] * part
    return edge


def place_bet(bankroll, history, decks_remaining):
    top = min(MAX_BET, int(bankroll))
    if top <= MIN_BET:
        return MIN_BET
    try:
        edge = round_edge(history)
    except Exception:
        return MIN_BET
    if edge <= 0:
        return MIN_BET
    bet = MIN_BET + (top - MIN_BET) * min(1.0, edge / EDGE_FOR_MAX)
    return max(MIN_BET, min(top, int(bet)))


if __name__ == "__main__":
    import time
    t = time.perf_counter()
    print("Priekšrocība svaigā kurpē:", round(round_edge([]) * 100, 2), "%")
    print("place_bet laiks:", round(time.perf_counter() - t, 3), "s")
    tests = [(["TH", "6D"], "7C"), (["5H", "6D"], "TC"), (["8H", "8D"], "AC"),
             (["AH", "7D"], "9C"), (["9H", "9D"], "6C"), (["TH", "2D"], "3C")]
    for hand, up in tests:
        print(hand, "pret", up, "->", decide_action(hand, up, [], True, hand[0][0] == hand[1][0]))
