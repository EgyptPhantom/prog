"""Konsoles salīdzinājums pie kopīga galda ar automātisku dīleri."""

import argparse
from dataclasses import dataclass, field
import random

import bot


class Stand17:
    BOT_NAME = "Stāv uz 17"

    @staticmethod
    def place_bet(bankroll, history, decks_remaining):
        return 10

    @staticmethod
    def decide_action(hand, dealer_upcard, history, can_double, can_split):
        return "STAND" if bot.hand_total(hand)[0] >= 17 else "HIT"


class Shoe:
    def __init__(self, rng):
        self.cards = [rank + suit for _ in range(4) for suit in "HDCS" for rank in bot.POINTS]
        rng.shuffle(self.cards)
        self.history = []

    def draw(self, visible=True):
        card = self.cards.pop()
        if visible:
            self.history.append(card)
        return card


@dataclass
class Hand:
    bet: int
    cards: list = field(default_factory=list)
    split: bool = False


@dataclass
class Player:
    strategy: object
    balance: float = 1000
    hands: list = field(default_factory=list)
    played: int = 0


def play_hands(player, dealer_upcard, shoe):
    # Dalot ievietojam otru roku saraksta beigās un arī to izspēlējam.
    for hand in player.hands:
        while bot.hand_total(hand.cards)[0] < 21:
            if hand.split and hand.cards[0][:-1] == "A":
                break
            can_double = len(hand.cards) == 2 and player.balance >= hand.bet
            can_split = (can_double and not hand.split
                         and bot.POINTS[hand.cards[0][:-1]] == bot.POINTS[hand.cards[1][:-1]])
            action = player.strategy.decide_action(hand.cards, dealer_upcard, shoe.history,
                                                   can_double, can_split)
            if action == "STAND":
                break
            if action == "HIT":
                hand.cards.append(shoe.draw())
            elif action == "DOUBLE" and can_double:
                player.balance -= hand.bet
                hand.bet *= 2
                hand.cards.append(shoe.draw())
                break
            elif action == "SPLIT" and can_split:
                player.balance -= hand.bet
                first, second = hand.cards
                hand.split = True
                hand.cards = [first, shoe.draw()]
                player.hands.append(Hand(hand.bet, [second, shoe.draw()], split=True))
            else:
                raise ValueError(f"{player.strategy.BOT_NAME}: neatļauta darbība {action!r}")


def payout(hand, dealer_total, dealer_natural):
    """Atgriež izmaksu kopā ar sākotnējo likmi, kas jau noņemta no bilances."""
    total, _ = bot.hand_total(hand.cards)
    natural = total == 21 and len(hand.cards) == 2 and not hand.split
    if total > 21:
        return 0
    if natural:
        return hand.bet if dealer_natural else 2.5 * hand.bet
    if dealer_natural:
        return 0
    if dealer_total > 21 or total > dealer_total:
        return 2 * hand.bet
    return hand.bet if total == dealer_total else 0


def play_round(active, shoe):
    for player in active:
        balance = int(player.balance)
        bet = player.strategy.place_bet(balance, shoe.history, len(shoe.cards) / 52)
        if type(bet) is not int or not 10 <= bet <= min(200, balance):
            raise ValueError(f"{player.strategy.BOT_NAME}: neatļauta likme {bet!r}")
        player.balance -= bet
        player.hands = [Hand(bet)]
        player.played += 1

    dealer = []
    for i in range(2):
        for player in active:
            player.hands[0].cards.append(shoe.draw())
        dealer.append(shoe.draw(visible=i == 0))

    for player in active:
        play_hands(player, dealer[0], shoe)
    shoe.history.append(dealer[1])
    while bot.hand_total(dealer)[0] < 17:
        dealer.append(shoe.draw())
    total, _ = bot.hand_total(dealer)
    for player in active:
        for hand in player.hands:
            player.balance += payout(hand, total, len(dealer) == 2 and total == 21)


def simulate(tournaments, seed):
    rng = random.Random(seed)
    profit = {bot.BOT_NAME: 0.0, Stand17.BOT_NAME: 0.0}
    played = dict.fromkeys(profit, 0)
    rounds = 0
    for number in range(tournaments):
        players = [Player(bot), Player(Stand17)]
        if number % 2:
            players.reverse()  # Abi boti vienādi bieži sēž pirmajā vietā.
        shoe = Shoe(rng)
        for _ in range(100):
            active = [p for p in players if p.balance >= 10]
            if not active:
                break
            if len(shoe.cards) < 52:  # Turnīrs pārmaisa pirms nākamās partijas.
                shoe = Shoe(rng)
            play_round(active, shoe)
            rounds += 1
        for player in players:
            name = player.strategy.BOT_NAME
            profit[name] += player.balance - 1000
            played[name] += player.played
    print(f"Turnīri: {tournaments} | Galda partijas: {rounds} | Sēkla: {seed}")
    print("Bots          Partijas   Neto žetoni/partijā   Vidējā beigu bilance")
    for name in profit:
        print(f"{name:<14}{played[name]:>8} {profit[name]/played[name]:>20.3f}"
              f" {1000 + profit[name]/tournaments:>22.2f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--turniri", type=int, default=100, help="100 partijas katrā turnīrā")
    parser.add_argument("--seed", type=int, default=42, help="kāršu maisīšanas sēkla")
    args = parser.parse_args()
    if args.turniri < 1:
        parser.error("Turnīru skaitam jābūt pozitīvam.")
    simulate(args.turniri, args.seed)
