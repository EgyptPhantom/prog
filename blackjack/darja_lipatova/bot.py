BOT_NAME = "DarjaHiLoBot"

CARD_VALUES = {
    "2": 2,
    "3": 3,
    "4": 4,
    "5": 5,
    "6": 6,
    "7": 7,
    "8": 8,
    "9": 9,
    "T": 10,
    "J": 10,
    "Q": 10,
    "K": 10,
    "A": 11,
}

HILO_TAGS = {
    "2": 1,
    "3": 1,
    "4": 1,
    "5": 1,
    "6": 1,
    "7": 0,
    "8": 0,
    "9": 0,
    "T": -1,
    "J": -1,
    "Q": -1,
    "K": -1,
    "A": -1,
}


def _rank(card: str) -> str:
    return card[:-1]


def _card_points(card: str) -> int:
    return CARD_VALUES.get(_rank(card), 0)


def _hand_total(hand: list[str]) -> tuple[int, bool]:
    """Atgriež (punktu_summa, vai_ir_soft_roka)."""
    total = 0
    aces = 0
    for c in hand:
        r = _rank(c)
        if r == "A":
            total += 11
            aces += 1
        else:
            total += CARD_VALUES.get(r, 0)

    while total > 21 and aces > 0:
        total -= 10
        aces -= 1

    return total, (aces > 0)


def _true_count(history: list[str], decks_remaining: float) -> float:
    running = sum(HILO_TAGS.get(_rank(c), 0) for c in history)
    decks = max(0.5, float(decks_remaining))
    return running / decks


def place_bet(bankroll: int, history: list[str], decks_remaining: float) -> int:
    if bankroll <= 10:
        return max(10, int(bankroll))

    tc = _true_count(history, decks_remaining)
    max_allowed = min(200, int(bankroll))

    # Bāzes likme pie neitrāla vai negatīva skaita ir minimums (10)
    if tc < 1.5:
        bet = 10
    elif tc < 2.5:
        bet = 25
    elif tc < 3.5:
        bet = 50
    elif tc < 4.5:
        bet = 90
    else:
        bet = 140

    # Piesardzība, ja bankrolls ir mazāks par sākuma 1000
    if bankroll < 400:
        bet = min(bet, max(10, bankroll // 10))

    return int(max(10, min(max_allowed, bet)))


def decide_action(
    hand: list[str],
    dealer_upcard: str,
    history: list[str],
    can_double: bool,
    can_split: bool,
) -> str:
    dealer = _card_points(dealer_upcard)
    total, is_soft = _hand_total(hand)

    if total >= 21:
        return "STAND"

    # 1. Pāru dalīšana (SPLIT), ja atļauts un rokā ir 2 kārtis
    if can_split and len(hand) == 2:
        r1 = _rank(hand[0])
        r2 = _rank(hand[1])
        v1 = _card_points(hand[0])
        v2 = _card_points(hand[1])

        if r1 == "A" and r2 == "A":
            return "SPLIT"
        if v1 == 8 and v2 == 8:
            return "SPLIT"
        if v1 == 10 and v2 == 10:
            return "STAND"
        if v1 == 9 and v2 == 9:
            return "SPLIT" if dealer in (2, 3, 4, 5, 6, 8, 9) else "STAND"
        if v1 == 7 and v2 == 7:
            return "SPLIT" if 2 <= dealer <= 7 else "HIT"
        if v1 == 6 and v2 == 6:
            return "SPLIT" if 2 <= dealer <= 6 else "HIT"
        if v1 == 4 and v2 == 4:
            return "SPLIT" if dealer in (5, 6) else "HIT"
        if v1 in (2, 3) and v2 in (2, 3) and v1 == v2:
            return "SPLIT" if 2 <= dealer <= 7 else "HIT"

    # 2. Mīkstās rokas (Soft total, kur viens dūzis skaitās kā 11)
    if is_soft:
        if total >= 19:
            if total == 19 and dealer == 6 and can_double:
                return "DOUBLE"
            return "STAND"
        if total == 18:
            if 2 <= dealer <= 6 and can_double:
                return "DOUBLE"
            if dealer in (2, 7, 8):
                return "STAND"
            return "HIT"
        if total == 17:
            if 3 <= dealer <= 6 and can_double:
                return "DOUBLE"
            return "HIT"
        if total in (15, 16):
            if 4 <= dealer <= 6 and can_double:
                return "DOUBLE"
            return "HIT"
        if total in (13, 14):
            if 5 <= dealer <= 6 and can_double:
                return "DOUBLE"
            return "HIT"
        return "HIT"

    # 3. Cietās rokas (Hard total)
    if total >= 17:
        return "STAND"
    if 13 <= total <= 16:
        return "STAND" if 2 <= dealer <= 6 else "HIT"
    if total == 12:
        return "STAND" if 4 <= dealer <= 6 else "HIT"
    if total == 11:
        return "DOUBLE" if can_double else "HIT"
    if total == 10:
        return "DOUBLE" if (2 <= dealer <= 9 and can_double) else "HIT"
    if total == 9:
        return "DOUBLE" if (3 <= dealer <= 6 and can_double) else "HIT"

    return "HIT"


if __name__ == "__main__":
    sample_history = ["2H", "3D", "5S", "6C", "4H", "2S", "5D", "6H"]
    print("BOT_NAME:", BOT_NAME)
    print("Bet:", place_bet(1000, sample_history, 3.2))
    print("Action (8,8 vs 6):", decide_action(["8H", "8S"], "6C", sample_history, True, True))
    print("Action (11 vs 5):", decide_action(["6H", "5D"], "5S", sample_history, True, False))
    print("Action (16 vs 10):", decide_action(["9H", "7D"], "KD", sample_history, False, False))
