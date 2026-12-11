"""Bota lēmumu, laika limita un simulatora īpašo noteikumu testi."""

from time import perf_counter
import unittest

import bot
from simulate import Hand, Player, Shoe, payout, play_hands


def history_with_count(running):
    # 104 kārtis ir tieši divas kavas. Sastādām iespējamu četru kavu vēsturi.
    low = [r + s for _ in range(4) for r in "23456" for s in "HDCS"]
    high = [r + s for _ in range(4) for r in "TJQKA" for s in "HDCS"]
    neutral = ["8H"] if running % 2 else []
    positives = (104 - len(neutral) + running) // 2
    return low[:positives] + high[:positives-running] + neutral


class BotTests(unittest.TestCase):
    def test_totals(self):
        for hand, expected in ((["AS", "6H"], (17, True)), (["AS", "AH", "5C"], (17, True)),
                               (["AS", "6H", "KD"], (17, False)), (["TH", "KC"], (20, False)),
                               (["AS", "AH", "AD", "TS"], (13, False))):
            self.assertEqual(bot.hand_total(hand), expected)

    def test_hard_and_soft(self):
        cases = [
            (["4C", "5S"], "2H", "HIT"), (["4C", "5S"], "3H", "DOUBLE"),
            (["8H", "4S"], "6D", "STAND"), (["TC", "3S"], "7D", "HIT"),
            (["AS", "2C"], "4D", "HIT"), (["AS", "2C"], "5D", "DOUBLE"),
            (["AS", "4C"], "4D", "DOUBLE"), (["AS", "6C"], "2D", "HIT"),
            (["AS", "6C"], "3D", "DOUBLE"), (["AS", "7C"], "2D", "STAND"),
            (["AS", "7C"], "6D", "DOUBLE"), (["AS", "7C"], "8D", "STAND"),
            (["AS", "7C"], "9D", "HIT"), (["AS", "8C"], "6D", "STAND"),
        ]
        for hand, dealer, expected in cases:
            with self.subTest(hand=hand, dealer=dealer):
                self.assertEqual(bot.decide_action(hand, dealer, [], True, False), expected)

    def test_pairs(self):
        split_dealers = {"A": "23456789TA", "8": "23456789TA", "2": "234567", "3": "234567",
                         "4": "56", "6": "23456", "7": "234567", "9": "2345689",
                         "5": "", "T": ""}
        for rank, dealers in split_dealers.items():
            hand = [rank + "S", ("K" if rank == "T" else rank) + "H"]
            for dealer in "23456789TA":
                with self.subTest(rank=rank, dealer=dealer):
                    action = bot.decide_action(hand, dealer + "D", [], True, True)
                    self.assertEqual(action == "SPLIT", dealer in dealers)
        self.assertEqual(bot.decide_action(["TS", "KH"], "5D", ["2S"]*20, True, True), "STAND")

    def test_restricted_actions(self):
        self.assertEqual(bot.decide_action(["AS", "7D"], "4C", [], False, False), "STAND")
        self.assertEqual(bot.decide_action(["6S", "5H"], "4C", [], False, False), "HIT")
        self.assertEqual(bot.decide_action(["8S", "8H"], "7C", [], True, False), "HIT")
        self.assertEqual(bot.decide_action(["AS", "AH"], "7C", [], True, False), "HIT")
        for a in bot.POINTS:
            for b in bot.POINTS:
                for dealer in bot.POINTS:
                    action = bot.decide_action([a+"S", b+"H"], dealer+"D", [], False, False)
                    self.assertIn(action, ("HIT", "STAND"))

    def test_count_and_indices(self):
        self.assertEqual(bot.true_count(["2C", "6S", "9C", "TH", "AD"], 1), 0)
        self.assertEqual(bot.true_count(["2C", "3S"], 0.1), 4)
        cases = [(["TS", "6D"], "KC", 0, "STAND"), (["9H", "6S"], "TC", 4, "STAND"),
                 (["TS", "2D"], "3C", 2, "STAND"), (["6H", "5S"], "AC", 1, "DOUBLE"),
                 (["TS", "2D"], "5C", -2, "STAND")]
        for hand, dealer, index, action in cases:
            with self.subTest(hand=hand, dealer=dealer):
                at = history_with_count(2*index)
                below = history_with_count(2*index - 1)
                self.assertEqual(bot.decide_action(hand, dealer, at, True, False), action)
                self.assertEqual(bot.decide_action(hand, dealer, below, True, False), "HIT")

    def test_bets_and_fallbacks(self):
        for bankroll in (10, 15, 99, 123, 1000, 5000):
            for count, amount in ((0, 10), (1, 10), (2, 25), (3, 50), (4, 100), (5, 200)):
                bet = bot.place_bet(bankroll, history_with_count(2*count), 2)
                self.assertIs(type(bet), int)
                self.assertEqual(bet, max(10, min(bankroll//10, amount)))
        self.assertEqual(bot.place_bet(5000, [], 4), 10)
        self.assertEqual(bot.place_bet(5000, ["?"], 4), 10)
        self.assertEqual(bot.decide_action(["2C", "3D"], "?", [], False, False), "HIT")
        self.assertEqual(bot.decide_action(["TC", "9D"], "?", [], False, False), "STAND")

    def test_time_limit(self):
        history = (["2S", "9H", "KD"] * 52)
        for _ in range(100):
            for function, args in ((bot.place_bet, (5000, history, 1.0)),
                                   (bot.decide_action, (["TS", "6D"], "KH", history, True, False))):
                start = perf_counter()
                function(*args)
                self.assertLess(perf_counter() - start, 0.5)


class SimulationTests(unittest.TestCase):
    def test_payout(self):
        natural = Hand(25, ["AS", "TC"])
        split = Hand(25, ["AS", "TC"], split=True)
        self.assertEqual(payout(natural, 20, False), 62.5)
        self.assertEqual(payout(natural, 21, True), 25)
        self.assertEqual(payout(split, 20, False), 50)
        self.assertEqual(payout(split, 21, True), 0)

    def test_split_aces_and_double_after_split(self):
        from random import Random
        shoe = Shoe(Random(0))
        shoe.cards = ["5H", "AH"]
        player = Player(bot, 990, [Hand(10, ["AS", "AD"])])
        play_hands(player, "6C", shoe)
        self.assertEqual([h.cards for h in player.hands], [["AS", "AH"], ["AD", "5H"]])
        self.assertEqual(player.balance, 980)

        shoe.cards = ["JS", "KS", "9C", "9H"]
        player = Player(bot, 990, [Hand(10, ["2S", "2D"])])
        play_hands(player, "6C", shoe)
        self.assertEqual([h.bet for h in player.hands], [20, 20])
        self.assertEqual(player.balance, 960)


if __name__ == "__main__":
    unittest.main()
