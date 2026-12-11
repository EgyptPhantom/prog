import unittest
from pathlib import Path

from maze_visualizer import advance_animation, read_maze, run_bot_comparisons


class MazeBotComparisonTests(unittest.TestCase):
    def test_existing_folder_bots_run_on_the_same_maze(self):
        maze = read_maze(Path(__file__).resolve().parent.parent / "maze_25x41.txt")
        results = run_bot_comparisons(maze)

        self.assertEqual(len(results), 6)
        for result in results:
            with self.subTest(bot=result["name"]):
                self.assertIsNone(result["error"])
                self.assertEqual(result["path"][0], (1, 1))
                self.assertEqual(result["path"][-1], (23, 39))
                self.assertEqual(len(result["path"]), 77)
                self.assertGreaterEqual(result["elapsed_ms"], 0)

    def test_animation_speed_changes_events_per_frame(self):
        position, credit = 0, 0.0
        for _ in range(4):
            position, credit = advance_animation(position, credit, 0.25)
        self.assertEqual(position, 1)
        self.assertEqual(credit, 0.0)

        position, credit = advance_animation(position, credit, 4.0)
        self.assertEqual(position, 5)
        self.assertEqual(credit, 0.0)


if __name__ == "__main__":
    unittest.main()
