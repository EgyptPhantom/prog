"""bjmaster: Hi-Lo betting with S17 basic strategy and selected count deviations."""

BOT_NAME = "bjmaster"

MIN_BET = 10
MAX_BET = 200
_shoe_state = {"decks": 4.0, "history_len": 0}


def _rank(card):
    """Return the normalized card rank, accepting both T and 10 tens."""
    if not isinstance(card, str) or len(card) < 2:
        return None
    value = card[:-1].upper()
    return "T" if value in ("T", "10", "J", "Q", "K") else value


def _value(card):
    rank = _rank(card)
    if rank == "A":
        return 11
    if rank == "T":
        return 10
    try:
        number = int(rank)
    except (TypeError, ValueError):
        return 0
    return number if 2 <= number <= 9 else 0


def _running_count(history):
    count = 0
    for card in history:
        value = _value(card)
        if 2 <= value <= 6:
            count += 1
        elif value == 10 or _rank(card) == "A":
            count -= 1
    return count


def _true_count(history, decks_remaining):
    try:
        decks = max(0.5, float(decks_remaining))
    except (TypeError, ValueError):
        decks = 0.5
    return _running_count(history) / decks


def place_bet(bankroll: int, history: list[str], decks_remaining: float) -> int:
    """Bet 10–80 chips according to the Hi-Lo true count, within table limits."""
    try:
        bankroll = int(bankroll)
        _shoe_state["decks"] = max(0.5, float(decks_remaining))
        _shoe_state["history_len"] = len(history)
        cap = min(MAX_BET, bankroll)
        if cap < MIN_BET:
            return MIN_BET

        true_count = _true_count(history, decks_remaining)
        if true_count < 1:
            units = 1
        elif true_count < 2:
            units = 2
        elif true_count < 3:
            units = 3
        elif true_count < 4:
            units = 4
        elif true_count < 5:
            units = 6
        else:
            units = 8
        return max(MIN_BET, min(cap, MIN_BET * units))
    except Exception:
        return MIN_BET


def _hand_info(hand):
    total = sum(_value(card) for card in hand)
    aces = sum(_rank(card) == "A" for card in hand)
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total, aces > 0


def _true_count_for_action(history):
    seen_after_bet = max(0, len(history) - _shoe_state["history_len"])
    decks_left = _shoe_state["decks"] - seen_after_bet / 52.0
    return _true_count(history, max(0.5, decks_left))


def _split_decision(hand, dealer, true_count):
    if len(hand) != 2 or _value(hand[0]) != _value(hand[1]):
        return False
    pair = _value(hand[0])
    if pair in (11, 8):
        return True
    if pair == 10:
        # Illustrious 18: split tens against 5/6 only at very high counts.
        return (dealer == 5 and true_count >= 5) or (dealer == 6 and true_count >= 4)
    if pair == 9:
        return dealer in (2, 3, 4, 5, 6, 8, 9)
    if pair == 7:
        return 2 <= dealer <= 7
    if pair == 6:
        return 2 <= dealer <= 6
    if pair == 4:
        # Assumes the table permits doubling after a split when can_double is true.
        return dealer in (5, 6)
    if pair in (2, 3):
        return 2 <= dealer <= 7
    return False


def _soft_action(total, dealer, true_count, can_double):
    if total >= 20:
        return "STAND"
    if total == 19:
        if can_double and ((dealer == 6 and true_count >= 1) or (dealer == 5 and true_count >= 3)):
            return "DOUBLE"
        return "STAND"
    if total == 18:
        if 3 <= dealer <= 6:
            return "DOUBLE" if can_double else "STAND"
        if dealer == 2 and can_double and true_count >= 1:
            return "DOUBLE"
        if dealer in (7, 8):
            return "STAND"
        return "HIT"
    if total == 17:
        return "DOUBLE" if can_double and 3 <= dealer <= 6 else "HIT"
    if total in (15, 16):
        return "DOUBLE" if can_double and 4 <= dealer <= 6 else "HIT"
    if total in (13, 14):
        return "DOUBLE" if can_double and 5 <= dealer <= 6 else "HIT"
    return "HIT"


def _hard_action(total, dealer, true_count, can_double):
    if total >= 17:
        return "STAND"
    if total >= 13:
        if total == 16 and dealer == 10 and true_count >= 0:
            return "STAND"
        if total == 16 and dealer == 9 and true_count >= 4:
            return "STAND"
        if total == 16 and dealer == 11 and true_count >= 3:
            return "STAND"
        if total == 15 and dealer == 10 and true_count >= 4:
            return "STAND"
        return "STAND" if dealer <= 6 else "HIT"
    if total == 12:
        if dealer == 2:
            return "STAND" if true_count >= 3 else "HIT"
        if dealer == 3:
            return "STAND" if true_count >= 2 else "HIT"
        if dealer in (4, 5, 6):
            return "STAND"
        return "HIT"
    if total == 11:
        if can_double and (dealer != 11 or true_count >= 1):
            return "DOUBLE"
        return "HIT"
    if total == 10:
        if can_double and (2 <= dealer <= 9 or (dealer == 10 and true_count >= 4) or (dealer == 11 and true_count >= 4)):
            return "DOUBLE"
        return "HIT"
    if total == 9:
        if can_double and (3 <= dealer <= 6 or (dealer == 2 and true_count >= 1) or (dealer == 7 and true_count >= 3)):
            return "DOUBLE"
        return "HIT"
    return "HIT"


def decide_action(
    hand: list[str],
    dealer_upcard: str,
    history: list[str],
    can_double: bool,
    can_split: bool,
) -> str:
    """Play multi-deck, dealer-stands-on-soft-17 basic strategy."""
    try:
        if not hand:
            return "STAND"
        dealer = _value(dealer_upcard)
        if dealer not in range(2, 12):
            return "STAND"

        total, soft = _hand_info(hand)
        if total >= 21:
            return "STAND"

        true_count = _true_count_for_action(history)
        if can_split and _split_decision(hand, dealer, true_count):
            return "SPLIT"

        if soft:
            action = _soft_action(total, dealer, true_count, can_double)
        else:
            action = _hard_action(total, dealer, true_count, can_double)
        if action == "DOUBLE" and not can_double:
            return "HIT"
        return action
    except Exception:
        return "STAND"
