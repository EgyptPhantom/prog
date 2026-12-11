"""Simulācijas noteikumu testi. Grafiskais logs tiem nav jāatver."""

import unittest

from life import HIGHLIFE, empty_grid, next_generation


def live_cells(grid):
    # Figūras salīdzinām pēc atrašanās vietas, jo izdzīvojušās šūnas noveco.
    return {(y, x) for y, row in enumerate(grid) for x, age in enumerate(row) if age}


class LifeTests(unittest.TestCase):
    def test_blinker(self):
        grid = empty_grid(5, 5)
        grid[2][1:4] = [1, 1, 1]
        horizontal = {(2, 1), (2, 2), (2, 3)}

        first = next_generation(grid)
        self.assertEqual(live_cells(first), {(1, 2), (2, 2), (3, 2)})
        self.assertEqual(first[2][2], 2)
        self.assertEqual(first[1][2], 1)
        self.assertEqual(live_cells(next_generation(first)), horizontal)
        self.assertEqual(grid[2], [0, 1, 1, 1, 0])  # Sākotnējā paaudze ir saglabāta.

    def test_block(self):
        grid = empty_grid(4, 4)
        block = {(1, 1), (1, 2), (2, 1), (2, 2)}
        for y, x in block:
            grid[y][x] = 1
        for age in range(2, 6):
            grid = next_generation(grid)
            self.assertEqual(live_cells(grid), block)
            self.assertEqual(grid[1][1], age)

    def test_highlife(self):
        grid = empty_grid(5, 5)
        grid[1][1:4] = [1, 1, 1]
        grid[3][1:4] = [1, 1, 1]
        self.assertEqual(next_generation(grid)[2][2], 0)
        self.assertEqual(next_generation(grid, HIGHLIFE)[2][2], 1)

    def test_wrapped_edges(self):
        grid = empty_grid(5, 5)
        grid[0][4] = grid[4][0] = grid[4][4] = 1
        self.assertEqual(next_generation(grid)[0][0], 0)
        self.assertEqual(next_generation(grid, wrap=True)[0][0], 1)


if __name__ == "__main__":
    unittest.main()
