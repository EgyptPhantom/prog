"""Eduarda Blackjack bots četru kavu turnīram ar Hi-Lo skaitīšanu."""

BOT_NAME = "EduardsBot"
POINTS = {"2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7, "8": 8, "9": 9,
          "T": 10, "J": 10, "Q": 10, "K": 10, "A": 11}
HI_LO = {"2": 1, "3": 1, "4": 1, "5": 1, "6": 1, "7": 0, "8": 0, "9": 0,
         "T": -1, "J": -1, "Q": -1, "K": -1, "A": -1}

# Kolonnas atbilst dīlera kārtīm 2, 3, 4, 5, 6, 7, 8, 9, 10, A.
# H = ņemt, S = stāvēt, D = dubultot. Ārpus tabulas uz 17+ cietas
# summas un 19+ mīkstas summas stāvam, uz mazākajām summām ņemam.
HARD = {
    9:  "HDDDDHHHHH",
    10: "DDDDDDDDHH",
    11: "DDDDDDDDDH",
    12: "HHSSSHHHHH",
    13: "SSSSSHHHHH",
    14: "SSSSSHHHHH",
    15: "SSSSSHHHHH",
    16: "SSSSSHHHHH",
}
SOFT = {
    13: "HHHDDHHHHH",
    14: "HHHDDHHHHH",
    15: "HHDDDHHHHH",
    16: "HHDDDHHHHH",
    17: "HDDDDHHHHH",
    18: "SDDDDSSHHH",
}
# Katram pārim norādītas tās dīlera kārtis, pret kurām roku dala.
SPLIT_AGAINST = {
    2: (2, 3, 4, 5, 6, 7), 3: (2, 3, 4, 5, 6, 7), 4: (5, 6),
    6: (2, 3, 4, 5, 6), 7: (2, 3, 4, 5, 6, 7), 8: range(2, 12),
    9: (2, 3, 4, 5, 6, 8, 9), 11: range(2, 12),
}
# (Cietā summa, dīleris) -> (TC slieksnis, darbība pie sliekšņa vai virs tā).
INDICES = {
    (16, 10): (0, "S"), (15, 10): (4, "S"), (16, 9): (5, "S"),
    (12, 2): (3, "S"), (12, 3): (2, "S"), (12, 4): (0, "S"),
    (12, 5): (-2, "S"), (12, 6): (-1, "S"), (13, 2): (-1, "S"),
    (13, 3): (-2, "S"), (9, 2): (1, "D"), (9, 7): (3, "D"),
    (10, 10): (4, "D"), (10, 11): (4, "D"), (11, 11): (1, "D"),
}


def hand_total(hand):
    """Atgriež punktus un to, vai viens no dūžiem skaitās kā 11."""
    total = 0
    has_ace = False
    for card in hand:
        value = POINTS[card[:-1]]
        if value == 11:
            has_ace = True
            value = 1
        total += value
    soft = has_ace and total + 10 <= 21
    return (total + 10 if soft else total), soft


def true_count(history, decks_remaining):
    running = sum(HI_LO[card[:-1]] for card in history)
    return running / max(decks_remaining, 0.5)


def place_bet(bankroll: int, history: list[str], decks_remaining: float) -> int:
    try:
        count = true_count(history, decks_remaining)
        for threshold, amount in ((5, 200), (4, 100), (3, 50), (2, 25)):
            if count >= threshold:
                return max(10, min(amount, int(bankroll) // 10))
        return 10
    except Exception:
        return 10


def decide_action(hand: list[str], dealer_upcard: str, history: list[str],
                  can_double: bool, can_split: bool) -> str:
    fallback = "STAND"
    try:
        total, soft = hand_total(hand)
        fallback = "STAND" if total >= 17 else "HIT"
        if total >= 21:
            return "STAND"
        dealer = POINTS[dealer_upcard[:-1]]
        if can_split and len(hand) == 2:
            first, second = (POINTS[card[:-1]] for card in hand)
            if first == second and dealer in SPLIT_AGAINST.get(first, ()):
                return "SPLIT"

        table = SOFT if soft else HARD
        if total in table:
            action = table[total][dealer - 2]
        else:
            action = "S" if total >= (19 if soft else 17) else "H"

        if not soft and (total, dealer) in INDICES:
            threshold, high_action = INDICES[total, dealer]
            # history jau ietver roku un dīlera atklāto kārti. Skaitām katru tikai vienreiz.
            count = true_count(history, 4 - len(history) / 52)
            action = high_action if count >= threshold else "H"

        if action == "D":
            if can_double and len(hand) == 2:
                return "DOUBLE"
            return "STAND" if soft and total == 18 else "HIT"
        return "STAND" if action == "S" else "HIT"
    except Exception:
        return fallback
