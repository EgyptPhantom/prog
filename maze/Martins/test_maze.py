import unittest

from maze_utils import discover_maze_files, load_maze_file
from pacman import find_paths


class MazeProjectTests(unittest.TestCase):
    def test_discovers_personal_and_classmate_maps_with_unique_labels(self):
        maps = discover_maze_files()

        self.assertIn("Martins/maze_25x41.txt", maps)
        self.assertIn("Gundars/maze_25x41.txt", maps)
        self.assertIn("maze_25x41.txt", maps)
        self.assertNotEqual(
            maps["Martins/maze_25x41.txt"].read_text(encoding="utf-8"),
            maps["maze_25x41.txt"].read_text(encoding="utf-8"),
        )

    def test_personal_map_is_valid_and_has_four_ordered_routes(self):
        maps = discover_maze_files()
        maze = load_maze_file(maps["Martins/maze_25x41.txt"])

        self.assertEqual((len(maze), len(maze[0])), (25, 41))
        paths = find_paths(maze)
        self.assertEqual(len(paths), 4)
        self.assertEqual(
            [len(path) for path in paths],
            sorted(len(path) for path in paths),
        )

    def test_large_tree_map_returns_its_only_route(self):
        maps = discover_maze_files()
        maze = load_maze_file(maps["maze_201x301.txt"])

        paths = find_paths(maze)

        self.assertEqual(len(paths), 1)


if __name__ == "__main__":
    unittest.main()
