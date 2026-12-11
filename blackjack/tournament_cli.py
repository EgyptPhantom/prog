"""Ātrais Blackjack turnīrs terminālī (bez loga).

Spēles noteikumi netiek pārrakstīti: tiek izmantotas tās pašas `tournament.py` metodes (likmes, gājieni, dīleris,
izmaksas, 0,5 s laika limits), tikai bez zīmēšanas un pauzēm. Ik pēc dažām sekundēm tiek izdrukāts, kas notiek,
lai būtu redzams, ka turnīrs iet.

Piemēri:
    python tournament_cli.py                      # 1 turnīrs, 100 partijas, kā logā
    python tournament_cli.py --turniri 20         # 20 turnīri pēc kārtas, uzvaru skaits un vidējie žetoni
    python tournament_cli.py --partijas 1000 --seed 1
    python tournament_cli.py --lidz-pedejam       # spēlē, līdz paliek viens bots (vai 1 000 000 partiju)
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tournament import BlackjackTournament, load_bots, make_shoe  # noqa: E402

MAX_ROUNDS = 1_000_000


def num(value: float, digits: int = 1) -> str:
    """Skaitlis ar komatu."""
    return f"{value:.{digits}f}".replace(".", ",")


class _Off:
    """Aizstāj logu, pogas un atzīmes: jebkura metode neko nedara."""

    def __getattr__(self, _name):
        return lambda *args, **kwargs: None


class HeadlessTournament(BlackjackTournament):
    """`BlackjackTournament` bez Tk loga: tās pašas spēles metodes, zīmēšana izslēgta."""

    def __init__(self, bots, settings, on_event):
        self.bots = bots
        self.settings = settings
        self.on_event = on_event
        self.root = self.table = self.hit_button = self.stand_button = self.auto_button = _Off()
        self.auto_dealer_var = SimpleNamespace(get=lambda: True)   # dīleris velk līdz 17 automātiski
        self.auto_running = False
        self.after_id = None
        self.log_lines = []
        self.round_number = 0
        self.shoe = make_shoe(settings["decks"])
        self.history = []
        self.dealer_hand = []
        self.dealer_hole_hidden = False
        self.phase = "ready"
        for bot in self.bots:
            bot.bankroll = settings["bankroll"]
            bot.hands.clear()
            bot.bet = 0

    # Logs un zīmēšana: tikai notikumi, ko vērts parādīt terminālī.
    def _log(self, line: str):
        if "kļūda" in line or "pārāk daudz" in line:
            self.on_event("kluda", line)
        elif line.startswith("Kava samaisīta"):
            self.on_event("kava", line)

    def _refresh_scoreboard(self):
        pass

    def _draw_table(self):
        pass

    def _set_status(self, text: str):
        pass

    def _finish_tournament(self):
        self.phase = "finished"


def timed(bot, stats):
    """Aizstāj bota moduli ar apvalku, kas mēra katra izsaukuma laiku (bots pats netiek mainīts)."""
    module = bot.module

    def wrap(func):
        def call(*args):
            start = time.perf_counter()
            try:
                return func(*args)
            finally:
                spent = time.perf_counter() - start
                if spent > stats["max_t"]:
                    stats["max_t"] = spent
        return call

    bot.module = SimpleNamespace(place_bet=wrap(module.place_bet), decide_action=wrap(module.decide_action))
    return module


def play_tournament(bots, settings, args, t_index, stats, clock):
    """Izspēlē vienu turnīru. Atgriež partiju skaitu."""
    errors_shown = {}

    def on_event(kind, line):
        if kind == "kluda":
            name = line.split(":", 1)[0]
            stats[name]["errors"] += 1
            shown = errors_shown.get(name, 0)
            if shown < args.kludas:
                print(f"  ! partija {game.round_number}: {line}", flush=True)
            elif shown == args.kludas:
                print(f"  ! {name}: vairāk kļūdu šajā turnīrā netiek drukāts", flush=True)
            errors_shown[name] = shown + 1

    game = HeadlessTournament(bots, settings, on_event)
    playing = {bot.name for bot in bots}
    label = f"Turnīrs {t_index + 1}/{args.turniri}: " if args.turniri > 1 else ""
    while game.phase != "finished":
        if args.lidz_pedejam and sum(bot.bankroll >= 10 for bot in bots) <= 1:
            break
        game.play_next_round()
        for bot in bots:
            stats[bot.name]["peak"] = max(stats[bot.name]["peak"], bot.bankroll)
            if bot.name in playing and bot.bankroll < 10:
                playing.discard(bot.name)
                stats[bot.name]["out"].append(game.round_number)
                print(f"  {label}partija {game.round_number}: {bot.name} izstājas "
                      f"({len(playing)} vēl spēlē)", flush=True)
        if time.perf_counter() - clock["last"] >= args.zinas:
            clock["last"] = time.perf_counter()
            top = sorted(bots, key=lambda b: b.bankroll, reverse=True)[:3]
            leaders = ", ".join(f"{b.name} {game._format_chips(b.bankroll)}" for b in top)
            total = "" if args.lidz_pedejam else f"/{settings['rounds']}"
            print(f"[{num(time.perf_counter() - clock['start'])} s] {label}partija {game.round_number}{total}"
                  f" · spēlē {len(playing)}/{len(bots)} · vadībā: {leaders}", flush=True)
    return game.round_number


def main():
    parser = argparse.ArgumentParser(description="Ātrais Blackjack turnīrs terminālī.")
    parser.add_argument("--partijas", type=int, default=100, help="partiju skaits vienā turnīrā (100)")
    parser.add_argument("--zetoni", type=int, default=1000, help="sākuma žetoni (1000)")
    parser.add_argument("--kavas", type=int, default=4, help="kavu skaits kurpē (4)")
    parser.add_argument("--slieksnis", type=int, default=75, help="pārmaisa, kad izspēlēti %% kāršu (75)")
    parser.add_argument("--turniri", type=int, default=1, help="cik turnīrus izspēlēt pēc kārtas (1)")
    parser.add_argument("--lidz-pedejam", action="store_true", help="spēlēt, līdz paliek viens bots")
    parser.add_argument("--seed", type=int, default=None, help="nejaušības sēkla atkārtojamam rezultātam")
    parser.add_argument("--zinas", type=float, default=2.0, help="cik sekundēs drukāt stāvokli (2)")
    parser.add_argument("--kludas", type=int, default=3, help="cik kļūdas katram botam drukāt turnīrā (3)")
    args = parser.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")   # vecāka konsole var nemācēt ā, ē, ķ
    if args.partijas < 1 or args.zetoni < 10 or args.kavas < 1 or not 50 <= args.slieksnis <= 95:
        parser.error("partijas ≥ 1, žetoni ≥ 10, kavas ≥ 1, slieksnis 50–95")

    bots, load_errors = load_bots()
    for error in load_errors:
        print(f"[IZLAISTS] {error}")
    if not bots:
        sys.exit("Nav atrasts neviens derīgs bots (blackjack/<mape>/bot.py).")

    names = [bot.name for bot in bots]
    if len(set(names)) != len(names):   # vienādi BOT_NAME: pievieno numuru, lai statistika nesajauktos
        for index, bot in enumerate(bots):
            if names.count(bot.name) > 1:
                bot.name = f"{bot.name} #{index + 1}"
    stats = {bot.name: {"wins": 0.0, "chips": 0.0, "rank": 0, "peak": 0.0, "out": [], "errors": 0, "max_t": 0.0}
             for bot in bots}
    for bot in bots:
        timed(bot, stats[bot.name])

    settings = {
        "rounds": MAX_ROUNDS if args.lidz_pedejam else args.partijas,
        "bankroll": args.zetoni,
        "decks": args.kavas,
        "cut_percent": args.slieksnis,
        "delay_ms": 0,
    }
    goal = "līdz pēdējam botam" if args.lidz_pedejam else f"{args.partijas} partijas"
    print(f"{len(bots)} boti, {args.turniri} turnīrs(-i), {goal}, {args.zetoni} žetoni, {args.kavas} kavas, "
          f"pārmaisa pie {args.slieksnis} %.\n", flush=True)

    clock = {"start": time.perf_counter(), "last": time.perf_counter()}
    rounds_total = 0
    for t_index in range(args.turniri):
        if args.seed is not None:
            random.seed(args.seed + t_index)
        rounds = play_tournament(bots, settings, args, t_index, stats, clock)
        rounds_total += rounds
        ranked = sorted(bots, key=lambda b: b.bankroll, reverse=True)
        best = ranked[0].bankroll
        winners = [b for b in bots if b.bankroll == best]
        for bot in winners:
            stats[bot.name]["wins"] += 1 / len(winners)
        for place, bot in enumerate(ranked, 1):
            stats[bot.name]["chips"] += bot.bankroll
            stats[bot.name]["rank"] += place
        if args.turniri > 1:
            print(f"Turnīrs {t_index + 1}/{args.turniri} beidzies pēc {rounds} partijām: "
                  f"uzvar {', '.join(b.name for b in winners)} ({BlackjackTournament._format_chips(best)})",
                  flush=True)

    elapsed = time.perf_counter() - clock["start"]
    n = args.turniri
    print(f"\nGatavs: {rounds_total} partijas {num(elapsed)} s.\n")
    if n == 1:
        header = f"{'Vieta':>5}  {'Bots':<26}{'Žetoni':>9}{'Maks.':>9}{'Izstājās':>10}{'Kļūdas':>8}{'Lēnākais':>11}"
    else:
        header = (f"{'Vieta':>5}  {'Bots':<26}{'Uzvaras':>9}{'Vid. žetoni':>13}{'Vid. vieta':>12}"
                  f"{'Izstājās':>10}{'Kļūdas':>8}{'Lēnākais':>11}")
    print(header)
    print("-" * len(header))
    order = sorted(bots, key=lambda b: (-stats[b.name]["wins"], -stats[b.name]["chips"])) if n > 1 else \
        sorted(bots, key=lambda b: -b.bankroll)
    for place, bot in enumerate(order, 1):
        s = stats[bot.name]
        out = str(len(s["out"])) if n > 1 else (str(s["out"][0]) if s["out"] else "–")
        slow = f"{num(s['max_t'] * 1000)} ms"
        if n == 1:
            print(f"{place:>5}  {bot.name[:25]:<26}{BlackjackTournament._format_chips(bot.bankroll):>9}"
                  f"{BlackjackTournament._format_chips(s['peak']):>9}{out:>10}{s['errors']:>8}{slow:>11}")
        else:
            print(f"{place:>5}  {bot.name[:25]:<26}{num(s['wins']):>9}{num(s['chips'] / n):>13}"
                  f"{num(s['rank'] / n):>12}{out:>10}{s['errors']:>8}{slow:>11}")
    if n == 1:
        print("\nIzstājās — partija, kurā žetonu kļuva mazāk par 10. Lēnākais — ilgākais viena izsaukuma laiks "
              "(limits 500 ms).")
    else:
        print("\nUzvaras — cik turnīros bots beidza ar visvairāk žetoniem (neizšķirts dalās). Izstājās — cikos "
              "turnīros. Lēnākais — ilgākais viena izsaukuma laiks (limits 500 ms).")


if __name__ == "__main__":
    main()
