"""Eduarda bota turnīra līguma un taktikas pārbaudes."""

import unittest
from time import perf_counter
from unittest.mock import patch

import bot


def empty():
    return [["_"] * 15 for _ in range(15)]


class BotTests(unittest.TestCase):
    def call(self, function, board, *args):
        # Katram publiskajam izsaukumam pārbaudām laiku un sākotnējo laukumu.
        before = [row[:] for row in board]
        start = perf_counter()
        answer = function(board, *args)
        self.assertLess(perf_counter() - start, 1.0)
        self.assertEqual(board, before)
        return answer

    def test_win_and_block(self):
        for dr, dc, row, col in ((1, 0, 0, 8), (0, 1, 9, 0),
                                 (1, 1, 0, 2), (1, -1, 0, 14)):
            for stone in ("X", "O"):
                with self.subTest(direction=(dr, dc), stone=stone):
                    board = empty()
                    for i in range(4):
                        board[row+i*dr][col+i*dc] = stone
                    self.assertEqual(self.call(bot.get_move, board, "X"), (row+4*dr, col+4*dc))

    def test_win_before_block_and_overline(self):
        board = empty()
        board[0][:4] = "OOOO"
        board[7][2:8] = "XX_XXX"
        self.assertEqual(self.call(bot.get_move, board, "X"), (7, 4))

    def test_open_four_and_fork(self):
        board = empty()
        board[5][6:9] = "OOO"
        self.assertIn(self.call(bot.get_move, board, "O"), ((5, 5), (5, 9)))
        board = empty()
        for row, col in ((7, 6), (7, 8), (6, 7), (8, 7)):
            board[row][col] = "O"
        for player in ("O", "X"):
            self.assertEqual(self.call(bot.get_move, board, player), (7, 7))

    def test_center_and_time(self):
        board = empty()
        self.assertEqual(self.call(bot.get_move, board, "O"), (7, 7))
        board[7][7:9] = "XO"
        move = self.call(bot.get_move, board, "X")
        self.assertEqual(board[move[0]][move[1]], "_")
        self.assertLessEqual(max(abs(move[0]-7), min(abs(move[1]-7), abs(move[1]-8))), 2)

    def test_nearly_full(self):
        board = [["X" if (r + 2*c) % 4 < 2 else "O" for c in range(15)] for r in range(15)]
        board[14][13] = "_"
        self.assertEqual(self.call(bot.get_move, board, "O"), (14, 13))

    def test_emergency_move(self):
        board = empty()
        board[0][0] = "X"
        with patch.object(bot, "_search", side_effect=RuntimeError):
            r, c = self.call(bot.get_move, board, "O")
        self.assertEqual(board[r][c], "_")

    def moves(self, board, moves, symbols):
        self.assertIsInstance(moves, list)
        self.assertCountEqual([symbol for _, _, symbol in moves], symbols)
        for move in moves:
            self.assertIsInstance(move, tuple)
            r, c, symbol = move
            self.assertTrue(0 <= r < 15 and 0 <= c < 15)
            self.assertEqual(board[r][c], "_")
            board[r][c] = symbol

    def test_swap2(self):
        self.assertEqual(bot.BOT_NAME, "Eduards")
        board = empty()
        self.moves(board, self.call(bot.swap2_propose, board), "XXO")
        response = self.call(bot.swap2_respond, board)
        self.assertIn(response["action"], {"TAKE_O", "TAKE_X", "PLACE_TWO"})
        if response["action"] == "PLACE_TWO":
            self.assertEqual(set(response), {"action", "moves"})
            self.moves(board, response["moves"], "XO")
        else:
            self.assertEqual(set(response), {"action"})
            board[6][5], board[8][9] = "X", "O"
        self.assertIn(self.call(bot.swap2_final_choice, board), ("X", "O"))


if __name__ == "__main__":
    unittest.main()
