"""Turnīra simulācija bez logiem: daudz turnīru ar visiem botiem, lai salīdzinātu rezultātus.

    python simulacija.py            # 200 turnīri pa 100 partijām
    python simulacija.py 1000       # cits turnīru skaits

Noteikumi un izmaksas ir tādi paši kā `tournament.py` (dīleris velk līdz 17, otro kārti
nepārbauda, blackjack 3:2). Bota funkcijas izsauc tieši, bez pavediena; laika limitu
pārbauda pēc izsaukuma un pārkāpumu ieskaita kā kļūdu.
"""

import importlib.util
import io
import random
import statistics
import sys
import time
from contextlib import redirect_stdout
from pathlib import Path

BLACKJACK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BLACKJACK))
from tournament import hand_value, is_natural, make_shoe  # noqa: E402

ROUNDS, BANKROLL, DECKS, CUT_PERCENT, TIME_LIMIT = 100, 1000, 4, 75, 0.5


def load_bots():
    bots = []
    for index, path in enumerate(sorted(BLACKJACK.rglob("bot.py"))):
        spec = importlib.util.spec_from_file_location(f"sim_bot_{index}", path)
        module = importlib.util.module_from_spec(spec)
        try:
            with redirect_stdout(io.StringIO()):
                spec.loader.exec_module(module)
        except Exception as exc:
            print(f"Neielādējas {path.parent.name}: {exc}")
            continue
        bots.append({"name": str(getattr(module, "BOT_NAME", path.parent.name)),
                     "folder": path.parent.name, "module": module})
    return bots


def call(bot, func_name, *args):
    """Izsauc bota funkciju; kļūda vai laika pārsniegums atgriež None."""
    start = time.perf_counter()
    try:
        with redirect_stdout(io.StringIO()):
            result = getattr(bot["module"], func_name)(*[list(a) if isinstance(a, list) else a
                                                         for a in args])
    except Exception:
        bot["errors"] += 1
        return None
    elapsed = time.perf_counter() - start
    bot["max_time"] = max(bot["max_time"], elapsed)
    if elapsed > TIME_LIMIT:
        bot["errors"] += 1
        return None
    return result


def play_tournament(bots):
    shoe, history = make_shoe(DECKS), []
    for bot in bots:
        bot["bankroll"] = BANKROLL

    def draw(visible=True):
        card = shoe.pop()
        if visible:
            history.append(card)
        return card

    for _ in range(ROUNDS):
        active = [b for b in bots if b["bankroll"] >= 10]
        if not active:
            break
        if len(shoe) < max(2 * len(active) + 2, int(DECKS * 52 * (1 - CUT_PERCENT / 100))):
            shoe, history = make_shoe(DECKS), []
        for bot in active:
            bet = call(bot, "place_bet", int(bot["bankroll"]), history, len(shoe) / 52)
            if isinstance(bet, bool) or not isinstance(bet, int):
                bet = 10
            bet = max(10, min(min(200, int(bot["bankroll"])), bet))
            bot["bankroll"] -= bet
            bot["hands"] = [{"cards": [], "bet": bet, "split": False, "split_used": False}]
        dealer = []
        for _ in range(2):
            for bot in active:
                bot["hands"][0]["cards"].append(shoe.pop())
                history.append(bot["hands"][0]["cards"][-1])
            dealer.append(shoe.pop())
            if len(dealer) == 1:
                history.append(dealer[0])

        for bot in active:
            i = 0
            while i < len(bot["hands"]):
                hand = bot["hands"][i]
                done = is_natural(hand["cards"]) or (hand["split"] and (
                    hand_value(hand["cards"]) >= 21 or hand["cards"][0][:-1] == "A"))
                moves = 0
                while not done and moves < 40:
                    moves += 1
                    can_double = len(hand["cards"]) == 2 and bot["bankroll"] >= hand["bet"]
                    pair = (len(hand["cards"]) == 2 and
                            hand_value([hand["cards"][0]]) == hand_value([hand["cards"][1]]))
                    can_split = pair and not hand["split_used"] and bot["bankroll"] >= hand["bet"]
                    action = call(bot, "decide_action", hand["cards"], dealer[0], history,
                                  can_double, can_split)
                    if action == "DOUBLE" and not can_double or action == "SPLIT" and not can_split:
                        action = "STAND"
                    if action == "HIT":
                        hand["cards"].append(draw())
                        done = hand_value(hand["cards"]) >= 21
                    elif action == "DOUBLE":
                        bot["bankroll"] -= hand["bet"]
                        hand["bet"] *= 2
                        hand["cards"].append(draw())
                        done = True
                    elif action == "SPLIT":
                        first, second = hand["cards"]
                        bot["bankroll"] -= hand["bet"]
                        hand.update(cards=[first, draw()], split=True, split_used=True)
                        bot["hands"].insert(i + 1, {"cards": [second, draw()], "bet": hand["bet"],
                                                    "split": True, "split_used": True})
                        done = hand_value(hand["cards"]) >= 21 or first[:-1] == "A"
                    else:
                        done = True
                i += 1

        history.append(dealer[1])
        while hand_value(dealer) < 17:
            dealer.append(draw())
        d_total, d_nat = hand_value(dealer), is_natural(dealer)
        for bot in active:
            for hand in bot["hands"]:
                total, nat = hand_value(hand["cards"]), is_natural(hand["cards"], hand["split"])
                if total > 21:
                    pay = 0
                elif nat and d_nat:
                    pay = hand["bet"]
                elif nat:
                    pay = hand["bet"] * 2.5
                elif d_nat:
                    pay = 0
                elif d_total > 21 or total > d_total:
                    pay = hand["bet"] * 2
                elif total == d_total:
                    pay = hand["bet"]
                else:
                    pay = 0
                bot["bankroll"] += pay
    return [b["bankroll"] for b in bots]


def main():
    tournaments = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    random.seed(2026)
    bots = load_bots()
    for bot in bots:
        bot.update(errors=0, max_time=0.0, finals=[], wins=0.0)
    for t in range(tournaments):
        finals = play_tournament(bots)
        best = max(finals)
        winners = [b for b, f in zip(bots, finals) if f == best]
        for bot, final in zip(bots, finals):
            bot["finals"].append(final)
        for bot in winners:
            bot["wins"] += 1 / len(winners)
        print(f"\r{t + 1}/{tournaments}", end="", flush=True)
    print()

    rows = sorted(bots, key=lambda b: -b["wins"])
    print(f"\n{tournaments} turnīri, {ROUNDS} partijas, {DECKS} kavas\n")
    print("| Bots | Mape | Uzvaras | Vidēji čipi | Mediāna | Izstājās | Kļūdas | Maks. laiks |")
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    for b in rows:
        busted = sum(f < 10 for f in b["finals"])
        print(f"| {b['name']} | {b['folder']} | {b['wins'] / tournaments:.1%} | "
              f"{statistics.mean(b['finals']):.0f} | {statistics.median(b['finals']):.0f} | "
              f"{busted / tournaments:.0%} | {b['errors']} | {b['max_time'] * 1000:.0f} ms |")


if __name__ == "__main__":
    main()
