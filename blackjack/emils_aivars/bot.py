BOT_NAME = "Emils Aivars"


def card_value(card):
    rank = card[:-1]
    if rank == "A":
        return 11
    if rank in ("T", "J", "Q", "K"):
        return 10
    return int(rank)


def hand_value(hand):
    total = sum(card_value(card) for card in hand)
    aces = sum(card[:-1] == "A" for card in hand)
    while total > 21 and aces > 0:
        total -= 10
        aces -= 1
    return total, aces > 0


def place_bet(bankroll, history, decks_remaining):
    # Neliela, nemainīga likme kursa simulācijā.
    return min(20, max(0, bankroll))


def decide_action(hand, dealer_upcard, history, can_double, can_split):
    total, soft = hand_value(hand)
    dealer = card_value(dealer_upcard)

    if total >= 21:
        return "STAND"

    # Pāru dalīšana, ja to atļauj spēles noteikumi.
    if can_split and len(hand) == 2:
        first = card_value(hand[0])
        second = card_value(hand[1])
        if first == second and first in (8, 11):
            return "SPLIT"
        if first == second == 9 and dealer in (2, 3, 4, 5, 6, 8, 9):
            return "SPLIT"

    if soft:
        if total >= 19:
            return "STAND"
        if total == 18:
            if can_double and dealer in (3, 4, 5, 6):
                return "DOUBLE"
            return "STAND" if dealer <= 8 else "HIT"
        if can_double and 13 <= total <= 17 and dealer in (5, 6):
            return "DOUBLE"
        return "HIT"

    if total >= 17:
        return "STAND"
    if 13 <= total <= 16:
        return "STAND" if dealer <= 6 else "HIT"
    if total == 12:
        return "STAND" if 4 <= dealer <= 6 else "HIT"
    if can_double:
        if total == 11 and dealer != 11:
            return "DOUBLE"
        if total == 10 and dealer <= 9:
            return "DOUBLE"
        if total == 9 and 3 <= dealer <= 6:
            return "DOUBLE"
    return "HIT"
