"""Labirinta testiem nav jāatver tkinter logs."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from maze import ALGORITHMS, MAP_ROOT, OWN_MAP, astar, bfs, dfs, discover_maps, load_map, parse_map


class MazeTests(unittest.TestCase):
    def assert_valid_path(self, maze, path):
        self.assertIsNotNone(path)
        self.assertEqual((path[0], path[-1]), (maze.start, maze.goal))
        for cell, following in zip(path, path[1:]):
            self.assertIn(following, maze.neighbors(cell))

    def test_shortest_path(self):
        # Pa augšu jānoiet četri soļi. Apkārt pa apakšu būtu astoņi.
        maze = parse_map("#######\n#A   B#\n# ### #\n#     #\n#######")
        for search in (bfs, astar):
            path = search(maze)
            self.assert_valid_path(maze, path)
            self.assertEqual(len(path) - 1, 4)

    def test_unreachable(self):
        maze = parse_map("#####\n#A#B#\n#####")
        for algorithm, search in ALGORITHMS.items():
            with self.subTest(algorithm=algorithm):
                self.assertIsNone(search(maze))

    def test_format(self):
        maze = parse_map("S. \nX.E\nX")
        self.assertEqual(maze.rows, ["A  ", "# B", "###"])
        for text in ("", "A#", "#B", "ASB", "ABE", "A?B"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_map(text)

    def test_discovery_skips_invalid_files(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            other = root / "cita"
            other.mkdir()
            (other / "karte.txt").write_text("S.E", encoding="utf-8")
            (root / "requirements.txt").write_text("numpy", encoding="utf-8")
            maps, errors = discover_maps(root)
            self.assertEqual(set(maps), {"cita/karte.txt"})
            self.assertEqual(set(errors), {"requirements.txt"})

    def test_repository_maps_load(self):
        maps, _ = discover_maps()
        for name in ("maze_15x25.txt", "maze_25x41.txt", "maze_201x301.txt",
                     OWN_MAP.relative_to(MAP_ROOT).as_posix()):
            self.assertIn(name, maps)
        for name, maze in maps.items():
            with self.subTest(name=name):
                self.assertEqual(load_map(MAP_ROOT / name), maze)
                self.assertTrue(all(len(row) == len(maze.rows[0]) for row in maze.rows))

    def test_own_map(self):
        maze = load_map(OWN_MAP)
        shortest = bfs(maze)
        detour = dfs(maze)
        self.assert_valid_path(maze, shortest)
        self.assert_valid_path(maze, detour)
        self.assertLess(len(shortest), len(detour))


if __name__ == "__main__":
    unittest.main()
