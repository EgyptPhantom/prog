"""Headless multi-bot replay of tournament.py (shared shoe, same rules).

Mode 'record': my bot plays with unit bets; per round we store
    (edge, net_units, extra_units) so any betting policy can be evaluated offline.
Mode 'full'  : every bot, including mine, uses its real place_bet (validation).
"""
import importlib.util, random, sys, pickle
from pathlib import Path

BJ = Path(r"c:\Users\Peteris\Documents\studijas\programmesana\prog\blackjack")
RANKS = ("2","3","4","5","6","7","8","9","T","J","Q","K","A")
SUITS = ("H","D","C","S")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def hand_value(h):
    total = aces = 0
    for c in h:
        r = c[:-1]
        if r == "A": total += 11; aces += 1
        elif r in ("T","J","Q","K"): total += 10
        else: total += int(r)
    while total > 21 and aces:
        total -= 10; aces -= 1
    return total


def is_natural(h, was_split=False):
    return not was_split and len(h) == 2 and hand_value(h) == 21


# ---------- generic "other student" bots ----------
class Generic:
    def __init__(self, mine, kind):
        self.mine, self.kind = mine, kind
    def place_bet(self, bankroll, history, decks_remaining):
        if self.kind == "flat25":
            return 25
        rc = 0
        for c in history:
            r = c[:-1]
            if r in "23456": rc += 1
            elif r in ("T","J","Q","K","A"): rc -= 1
        tc = rc / max(0.5, decks_remaining)
        return 10 if tc < 1 else int(min(200, 25 * tc))
    def decide_action(self, hand, up, history, cd, cs):
        return self.mine.decide_action(hand, up, [], cd, cs)   # basic strategy


def make_field(record_mine=True):
    pauls = load(BJ / "Pauls" / "bot.py", "pauls_bot")
    yolo = load(BJ / "test_neveiklais" / "bot.py", "yolo_bot")
    mine = load(BJ / "Petera_bots" / "bot.py", "mine_bot")
    basic_mod = load(BJ / "Petera_bots" / "bot.py", "basic_bot")  # separate state
    field = [("Pauls", pauls), ("Petera_bots", mine), ("YOLO", yolo),
             ("Flat25", Generic(basic_mod, "flat25")), ("HiLo", Generic(basic_mod, "hilo"))]
    return field, mine


def play_tournament(seed, mode="record", rounds=100, decks=4, cut=75, start=1000):
    random.seed(seed)
    field, mine = make_field()
    if hasattr(mine, "_state"):
        mine._state.update(round=0, start=None, last_bankroll=None)
    bank = {n: float(start) for n, _ in field}
    shoe = []
    history = []
    rec = []
    shoe_size = decks * 52
    cut_size = int(shoe_size * (1 - cut / 100))

    def draw(visible=True):
        c = shoe.pop()
        if visible: history.append(c)
        return c

    for rnd in range(rounds):
        active = [(n, b) for n, b in field if bank[n] >= 10]
        if not active:
            break
        if len(shoe) < max(2 * len(active) + 2, cut_size):
            shoe = [r + s for _ in range(decks) for s in SUITS for r in RANKS]
            random.shuffle(shoe)
            history = []
        hands, my_edge = {}, None
        for n, b in active:
            if n == "Petera_bots" and mode == "record":
                mine._state["decks"] = decks
                my_edge = mine._edge(mine._counts(history, decks))
                bet = 10
            else:
                try:
                    bet = b.place_bet(int(bank[n]), list(history), len(shoe) / 52)
                    bet = max(10, min(min(200, int(bank[n])), int(bet)))
                except Exception:
                    bet = 10
            bank[n] -= bet
            hands[n] = [{"cards": [], "bet": bet, "done": False, "was_split": False,
                         "split_used": False}]
        dealer = []
        for _ in range(2):
            for n, _b in active:
                hands[n][0]["cards"].append(draw())
            dealer.append(draw(visible=(len(dealer) == 0)))

        for n, b in active:
            hs = hands[n]
            record = (n == "Petera_bots" and mode == "record")
            hi = 0
            while hi < len(hs):
                h = hs[hi]
                if is_natural(h["cards"]):
                    h["done"] = True; hi += 1; continue
                guard = 0
                while not h["done"] and guard < 40:
                    guard += 1
                    money = 1e9 if record else bank[n]
                    cd = len(h["cards"]) == 2 and money >= h["bet"]
                    pair = (len(h["cards"]) == 2 and
                            hand_value([h["cards"][0]]) == hand_value([h["cards"][1]]))
                    cs = pair and not h["split_used"] and money >= h["bet"]
                    try:
                        a = b.decide_action(list(h["cards"]), dealer[0], list(history), cd, cs)
                    except Exception:
                        a = "STAND"
                    if a == "DOUBLE" and not cd: a = "STAND"
                    if a == "SPLIT" and not cs: a = "STAND"
                    if a not in ("HIT", "STAND", "DOUBLE", "SPLIT"): a = "STAND"
                    if a == "HIT":
                        h["cards"].append(draw())
                        if hand_value(h["cards"]) >= 21: h["done"] = True
                    elif a == "DOUBLE":
                        bank[n] -= h["bet"]; h["bet"] *= 2
                        h["cards"].append(draw()); h["done"] = True
                    elif a == "SPLIT":
                        f, s2 = h["cards"]
                        bank[n] -= h["bet"]
                        h["cards"] = [f, draw()]
                        h["split_used"] = h["was_split"] = True
                        nh = {"cards": [s2, draw()], "bet": h["bet"], "done": False,
                              "was_split": True, "split_used": True}
                        hs.insert(hi + 1, nh)
                        h["done"] = hand_value(h["cards"]) >= 21 or f[:-1] == "A"
                        if h["done"]: nh["done"] = True
                    else:
                        h["done"] = True
                hi += 1

        history.append(dealer[1])
        while hand_value(dealer) < 17:
            dealer.append(draw())
        dt = hand_value(dealer); dnat = is_natural(dealer); dbust = dt > 21
        for n, _b in active:
            staked = sum(h["bet"] for h in hands[n])
            paid = 0.0
            for h in hands[n]:
                t = hand_value(h["cards"]); nat = is_natural(h["cards"], h["was_split"])
                if t > 21: pay = 0
                elif nat and dnat: pay = h["bet"]
                elif nat: pay = h["bet"] * 2.5
                elif dnat: pay = 0
                elif dbust or t > dt: pay = h["bet"] * 2
                elif t == dt: pay = h["bet"]
                else: pay = 0
                paid += pay
            bank[n] += paid
            if n == "Petera_bots" and mode == "record":
                bank[n] = float(start)          # unit play: keep bankroll fixed
                rec.append((my_edge, (paid - staked) / 10.0, staked / 10.0 - 1.0))
        if mode == "record" and "Petera_bots" not in [n for n, _ in active]:
            rec.append((None, 0.0, 0.0))
    others = {n: v for n, v in bank.items() if n != "Petera_bots"}
    return {"rec": rec, "others": others, "mine": bank["Petera_bots"]}


def worker(args):
    seed, mode = args
    return play_tournament(seed, mode)


if __name__ == "__main__":
    from multiprocessing import Pool
    mode = sys.argv[1]
    n = int(sys.argv[2])
    first = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    out = sys.argv[4] if len(sys.argv) > 4 else f"{mode}.pkl"
    with Pool(11) as pool:
        res = pool.map(worker, [(first + i, mode) for i in range(n)], chunksize=4)
    pickle.dump(res, open(out, "wb"))
    print("saved", len(res), "->", out)
