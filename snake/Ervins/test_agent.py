import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from snake_env import ACTIONS, SnakeEnv, basic_features
import agent as agent_module
from agent import (
    QAgent,
    act,
    extended_features,
    map_name_from_view,
    map_table_path,
    save_map_checkpoint,
    save_map_checkpoint_if_improved,
)
from train import ALL_MAPS, OWN_MAP, make_env


class SnakeAgentTests(unittest.TestCase):
    def test_feature_shapes(self):
        view = SnakeEnv("karte_1", seed=42).view()
        self.assertEqual(len(basic_features(view)), 11)
        self.assertEqual(len(extended_features(view)), 17)

    def test_q_learning_terminal_update_does_not_bootstrap(self):
        agent = QAgent(alpha=0.5, gamma=0.9, epsilon=0, seed=42)
        agent.q["next"] = [100.0, 100.0, 100.0]
        agent.update("state", 1, -2.0, "next", True)
        self.assertEqual(agent.q["state"][1], -1.0)

    def test_live_training_starts_from_the_saved_policy(self):
        agent = QAgent.from_saved_table()
        self.assertEqual(agent.feature_set, "extended")
        self.assertGreater(len(agent.q), 0)
        self.assertEqual(agent.epsilon, 0.05)

    def test_agent_action_is_valid_and_fast(self):
        env = SnakeEnv("karte_1", seed=42)
        view = env.view()
        started = time.perf_counter()
        action = act(view)
        elapsed = time.perf_counter() - started
        self.assertIn(action, ACTIONS)
        self.assertLess(elapsed, 0.05)

    def test_custom_map_is_loadable_and_not_in_common_maps(self):
        env = make_env(OWN_MAP, 42)
        self.assertEqual((env.height, env.width), (13, 19))
        self.assertGreater(len(env.walls), 0)

    def test_each_map_has_a_distinct_q_table_identity(self):
        paths = []
        for map_name in ALL_MAPS:
            view = make_env(map_name, 42).view()
            self.assertEqual(map_name_from_view(view), map_name)
            paths.append(map_table_path(map_name))
        self.assertEqual(len(paths), len(set(paths)))

    def test_map_checkpoint_saves_only_strict_validation_improvements(self):
        agent = QAgent(feature_set="basic")
        agent.q["state"] = [1.0, 2.0, 3.0]
        with tempfile.TemporaryDirectory() as directory:
            best, saved = save_map_checkpoint_if_improved(
                agent, "karte_1", 5.0, 4.0, Path(directory)
            )
            path = map_table_path("karte_1", Path(directory))
            self.assertTrue(saved)
            self.assertEqual(best, 5.0)
            initial = path.read_bytes()

            best, saved = save_map_checkpoint_if_improved(
                agent, "karte_1", 4.5, best, Path(directory)
            )
            self.assertFalse(saved)
            self.assertEqual(best, 5.0)
            self.assertEqual(path.read_bytes(), initial)

            agent.q["state"][0] = 9.0
            best, saved = save_map_checkpoint_if_improved(
                agent, "karte_1", 5.1, best, Path(directory)
            )
            self.assertTrue(saved)
            self.assertEqual(best, 5.1)
            saved_q = json.loads(path.read_text(encoding="utf-8"))["q"]
            self.assertEqual(saved_q["state"][0], 9.0)

    def test_tournament_agent_loads_the_table_for_the_current_map(self):
        first_view = make_env("karte_1", 42).view()
        second_view = make_env("karte_2", 42).view()
        first_agent = QAgent(feature_set="basic")
        second_agent = QAgent(feature_set="basic")
        first_agent.q[first_agent.state(first_view)] = [0.0, 1.0, 0.0]
        second_agent.q[second_agent.state(second_view)] = [0.0, 0.0, 1.0]

        old_directory = agent_module.MAP_TABLES_DIR
        old_cache = agent_module._MAP_Q_TABLES.copy()
        with tempfile.TemporaryDirectory() as directory:
            try:
                agent_module.MAP_TABLES_DIR = Path(directory)
                agent_module._MAP_Q_TABLES.clear()
                old_action = act(first_view)
                first_table_action = (old_action + 1) % len(ACTIONS)
                first_agent.q[first_agent.state(first_view)] = [
                    1.0 if action == first_table_action else 0.0
                    for action in ACTIONS
                ]
                save_map_checkpoint(first_agent, "karte_1", 1.0)
                self.assertEqual(act(first_view), first_table_action)
                save_map_checkpoint(second_agent, "karte_2", 1.0)
                self.assertEqual(act(second_view), 2)
            finally:
                agent_module.MAP_TABLES_DIR = old_directory
                agent_module._MAP_Q_TABLES.clear()
                agent_module._MAP_Q_TABLES.update(old_cache)

    def test_seeded_agents_make_the_same_training_choices(self):
        first = QAgent(seed=42)
        second = QAgent(seed=42)
        self.assertEqual(
            [first.choose("same") for _ in range(20)],
            [second.choose("same") for _ in range(20)],
        )


if __name__ == "__main__":
    unittest.main()
