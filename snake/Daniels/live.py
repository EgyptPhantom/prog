"""Grafiska, animēta Q-learning treniņa programma."""
import json
import queue
import random
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from snake_env import SEED, SnakeEnv, basic_features
from agent import enhanced_features, state_key
from train import ALPHA, EPSILON_DECAY, EPSILON_MIN, GAMMA, MAX_STEPS, make_env

HERE = Path(__file__).resolve().parent


class LiveTrainer:
    def __init__(self, root):
        self.root = root
        self.root.title("Daniels — čūskas Q-learning")
        self.root.geometry("920x680")
        self.messages = queue.Queue(maxsize=120)
        self.stop_event = threading.Event()
        self.worker = None
        self.game_scores = []
        self.best_score = 0
        self.game = 0
        self.epsilon = 1.0
        self.view = None
        self.target_episodes = 2000
        self.selected_map = "karte_1"

        controls = ttk.Frame(root, padding=8)
        controls.pack(fill="x")
        ttk.Label(controls, text="Karte:").pack(side="left")
        self.map_name = tk.StringVar(value="karte_1")
        ttk.Combobox(controls, textvariable=self.map_name,
                     values=("karte_1", "karte_2", "karte_3", "Daniels"),
                     state="readonly", width=12).pack(side="left", padx=5)
        ttk.Label(controls, text="Spēles:").pack(side="left", padx=(12, 0))
        self.episodes = tk.IntVar(value=2000)
        ttk.Spinbox(controls, from_=100, to=50000, textvariable=self.episodes,
                    width=8).pack(side="left", padx=5)
        ttk.Label(controls, text="Ātrums (soļi/atjauninājums):").pack(side="left", padx=(12, 0))
        self.speed = tk.IntVar(value=1)
        ttk.Scale(controls, from_=1, to=20, variable=self.speed,
                  orient="horizontal", length=120).pack(side="left", padx=5)
        self.start_button = ttk.Button(controls, text="Sākt", command=self.start)
        self.start_button.pack(side="left", padx=8)
        self.status = ttk.Label(root, text="Izvēlies karti un sāc treniņu.", padding=8)
        self.status.pack(fill="x")

        self.board = tk.Canvas(root, width=500, height=500, background="white")
        self.board.pack(side="left", padx=12, pady=8)
        self.chart = tk.Canvas(root, width=360, height=500, background="white")
        self.chart.pack(side="left", padx=8, pady=8, fill="both", expand=True)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(100, self.poll)

    def start(self):
        if self.worker and self.worker.is_alive():
            return
        self.stop_event.clear()
        self.game_scores.clear()
        self.best_score = self.game = 0
        self.target_episodes = self.episodes.get()
        self.selected_map = self.map_name.get()
        self.start_button.configure(state="disabled")
        self.worker = threading.Thread(target=self.train, daemon=True)
        self.worker.start()

    def post(self, message):
        while not self.stop_event.is_set():
            try:
                self.messages.put(message, timeout=0.1)
                return
            except queue.Full:
                continue

    def train(self):
        table_path = HERE / "q_table.json"
        try:
            data = json.loads(table_path.read_text(encoding="utf-8"))
            table = data["q_values"]
            feature_mode = data.get("feature_mode", "enhanced")
            if feature_mode not in ("basic", "enhanced"):
                raise ValueError(f"Neatbalstīts pazīmju režīms: {feature_mode!r}")
            feature_fn = basic_features if feature_mode == "basic" else enhanced_features
            rng = random.Random(SEED)
            target = self.target_episodes
            map_name = self.selected_map
            for episode in range(target):
                if self.stop_event.is_set():
                    break
                env = make_env(map_name, 50000 + episode)
                view = env.view()
                epsilon = max(EPSILON_MIN, EPSILON_DECAY ** episode)
                for _ in range(MAX_STEPS):
                    if self.stop_event.is_set():
                        break
                    features = feature_fn(view)
                    key = state_key(features)
                    values = table.setdefault(key, [0.0, 0.0, 0.0])
                    if rng.random() < epsilon:
                        action = rng.randrange(3)
                    else:
                        top = max(values)
                        action = rng.choice([i for i, value in enumerate(values) if value == top])
                    next_view, reward, done = env.step(action)
                    next_key = state_key(feature_fn(next_view))
                    future_values = table.setdefault(next_key, [0.0, 0.0, 0.0])
                    future = 0.0 if done else max(future_values)
                    values[action] += ALPHA * (reward + GAMMA * future - values[action])
                    self.post(("step", next_view, env.score, episode + 1, epsilon))
                    view = next_view
                    if done:
                        break
                self.post(("game", env.score, episode + 1, epsilon))
                if (episode + 1) % 50 == 0:
                    data["q_values"] = table
                    table_path.write_text(json.dumps(data, ensure_ascii=False,
                                                     separators=(",", ":")),
                                          encoding="utf-8")
            data["q_values"] = table
            table_path.write_text(json.dumps(data, ensure_ascii=False,
                                             separators=(",", ":")),
                                  encoding="utf-8")
            self.post(("finished",))
        except Exception as exc:
            self.post(("error", f"{type(exc).__name__}: {exc}"))

    def poll(self):
        count = max(1, min(30, int(self.speed.get())))
        for _ in range(count):
            try:
                message = self.messages.get_nowait()
            except queue.Empty:
                break
            kind = message[0]
            if kind == "step":
                _, self.view, score, game, epsilon = message
                self.game, self.epsilon = game, epsilon
                self.best_score = max(self.best_score, score)
                self.draw_board()
                self.status.configure(text=f"Spēle {game} | ε={epsilon:.3f} | pašreiz: {score} āboli | labākais: {self.best_score}")
            elif kind == "game":
                _, score, game, epsilon = message
                self.game_scores.append(score)
                self.draw_chart()
            elif kind == "finished":
                self.start_button.configure(state="normal")
                self.status.configure(text=f"Treniņš pabeigts: {len(self.game_scores)} spēles; Q tabula saglabāta.")
            elif kind == "error":
                self.start_button.configure(state="normal")
                self.status.configure(text=f"Kļūda: {message[1]}")
        self.root.after(40, self.poll)

    def draw_board(self):
        if self.view is None:
            return
        self.board.delete("all")
        cell = min(30, 470 // max(self.view.height, self.view.width))
        left, top = 15, 15
        for r in range(self.view.height):
            for c in range(self.view.width):
                x1, y1 = left + c * cell, top + r * cell
                fill = "#444" if (r, c) in self.view.walls else "#f4f4f4"
                self.board.create_rectangle(x1, y1, x1 + cell, y1 + cell,
                                            fill=fill, outline="#ddd")
        for index, (r, c) in enumerate(self.view.snake):
            x1, y1 = left + c * cell, top + r * cell
            self.board.create_rectangle(x1 + 1, y1 + 1, x1 + cell - 1, y1 + cell - 1,
                                        fill="#2764b5" if index == 0 else "#75a7d8", outline="")
        if self.view.food:
            r, c = self.view.food
            x, y = left + (c + .5) * cell, top + (r + .5) * cell
            self.board.create_oval(x - 6, y - 6, x + 6, y + 6, fill="#df3030", outline="")

    def draw_chart(self):
        self.chart.delete("all")
        self.chart.create_text(180, 20, text="Āboli katrā spēlē un 50 spēļu vidējais")
        if not self.game_scores:
            return
        values = self.game_scores
        max_y = max(1, max(values))
        points = []
        for index, score in enumerate(values):
            x = 35 + index / max(1, len(values) - 1) * 300
            y = 450 - score / max_y * 390
            points.extend((x, y))
        if len(points) >= 4:
            self.chart.create_line(*points, fill="#aaa", width=1)
        average = []
        for index in range(len(values)):
            sample = values[max(0, index - 49):index + 1]
            average.append(sum(sample) / len(sample))
        smooth = []
        for index, score in enumerate(average):
            x = 35 + index / max(1, len(average) - 1) * 300
            y = 450 - score / max_y * 390
            smooth.extend((x, y))
        if len(smooth) >= 4:
            self.chart.create_line(*smooth, fill="#2764b5", width=2)
        self.chart.create_text(180, 475, text=f"Spēles: {len(values)} | pēdējā: {values[-1]} | labākā: {max(values)}")

    def close(self):
        self.stop_event.set()
        self.root.destroy()


def main():
    root = tk.Tk()
    LiveTrainer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
