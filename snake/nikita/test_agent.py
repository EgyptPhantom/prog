"""Vienībtesti: python -m unittest discover -s snake/nikita -p "test_*.py" """
import importlib.util
import json
import sys
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from nikita_qlearn import (FEATURES, OWN_MAP, HungerTracker, QTable, make_env, play_game,  # noqa: E402
                           random_policy, train)
from snake_env import ACTIONS, SnakeEnv  # noqa: E402


def load_agent():
    spec = importlib.util.spec_from_file_location("snake_nikita_test", HERE / "agent.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AgentTest(unittest.TestCase):
    def test_interface_and_speed(self):
        agent = load_agent()
        self.assertIsInstance(agent.AGENT_NAME, str)
        for map_name in ("karte_1", "karte_3", "karte_5"):
            env = SnakeEnv(map_name, 42)
            for _ in range(300):
                started = time.perf_counter()
                action = agent.act(env.view())
                self.assertLess(time.perf_counter() - started, 0.05)
                self.assertIn(action, ACTIONS)
                if env.step(action)[2]:
                    break

    def test_beats_random(self):
        agent = load_agent()
        rand = sum(play_game(random_policy(s), "karte_2", s)["apples"] for s in range(5000, 5005))
        mine = sum(play_game(agent.act, "karte_2", s)["apples"] for s in range(5000, 5005))
        self.assertGreater(mine, rand + 10)

    def test_q_table_is_plain_json(self):
        data = json.loads((HERE / "q_table.json").read_text(encoding="utf-8"))
        self.assertIn(data["features"], FEATURES)
        for key, values in data["q"].items():
            self.assertEqual(len(values), 3)
            self.assertTrue(all(isinstance(v, (int, float)) for v in values))


class PartsTest(unittest.TestCase):
    def test_own_map_loads(self):
        env = make_env(OWN_MAP, 1)
        self.assertEqual((env.height, env.width), (16, 16))

    def test_hunger_tracker(self):
        env, tracker = SnakeEnv("karte_1", 1), HungerTracker()
        self.assertEqual(tracker.update(env.view()), 0)
        env.step(0)
        self.assertEqual(tracker.update(env.view()), env.hunger)
        env.reset()                                 # jauna spēle -> skaitītājs no nulles
        self.assertEqual(tracker.update(env.view()), 0)

    def test_features_all_maps(self):
        for name in ("karte_1", "karte_2", "karte_3", "karte_4", "karte_5"):
            view = SnakeEnv(name, 1).view()
            for f in FEATURES.values():
                self.assertTrue(all(isinstance(x, int) for x in f(view, 0)))

    def test_training_learns(self):
        cfg = dict(features="safe", maps=["karte_1"], episodes=300, alpha=0.1, gamma=0.95,
                   eps_start=1.0, eps_end=0.05, eps_decay_frac=0.5, seed=1)
        table, history, snaps = train(cfg, snapshots=(100,))
        self.assertEqual(len(history), 300)
        self.assertIn(100, snaps)
        self.assertGreater(sum(history[-50:]), sum(history[:50]))
        self.assertEqual(QTable.from_json(table.to_json()).q.keys(), table.q.keys())


if __name__ == "__main__":
    unittest.main()
