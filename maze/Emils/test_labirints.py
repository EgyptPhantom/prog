"""Vienkārši testi labirinta risinājumam (bez papildu bibliotēkām)."""

import unittest
from pathlib import Path
from atrisinat_labirintu import nolasit_labirintu, isakais_cels, iezimet_celu

MAPE = Path(__file__).resolve().parent


class LabirintaTesti(unittest.TestCase):
    def test_abi_labirinti(self):
        for nosaukums in ("maze_15x25.txt", "maze_25x41.txt"):
            with self.subTest(fails=nosaukums):
                labirints = nolasit_labirintu(MAPE / nosaukums)
                cels = isakais_cels(labirints)
                self.assertIsNotNone(cels)
                self.assertEqual(labirints[cels[0][0]][cels[0][1]], "A")
                self.assertEqual(labirints[cels[-1][0]][cels[-1][1]], "B")
                for (y1, x1), (y2, x2) in zip(cels, cels[1:]):
                    self.assertEqual(abs(y1-y2) + abs(x1-x2), 1)
                    self.assertNotEqual(labirints[y2][x2], "#")
                self.assertIn(".", iezimet_celu(labirints, cels))

    def test_mazs_labirints(self):
        labirints = ["#####", "#A B#", "#####"]
        self.assertEqual(len(isakais_cels(labirints)) - 1, 2)

    def test_nav_cela(self):
        self.assertIsNone(isakais_cels(["#####", "#A#B#", "#####"]))


if __name__ == "__main__":
    unittest.main()
