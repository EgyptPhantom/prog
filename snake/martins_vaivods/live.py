"""Animēts Q-learning paraugs; palaiž bez argumentiem ar `python live.py`."""
import time
import tkinter as tk
from collections import deque
from tkinter import ttk

from train import (
    BASE_MAPS,
    MAX_STEPS,
    OWN_MAP,
    TRAIN_SEED_BASE,
    Config,
    QLearner,
    epsilon,
)
from snake_env import SnakeEnv

EPISODES = 1200
MAPS = BASE_MAPS + (OWN_MAP,)
MAP_LABELS = {
    "karte_1": "karte_1",
    "karte_2": "karte_2",
    "karte_3": "karte_3",
    OWN_MAP: "Mana karte",
}

BOARD_SIZE = 440
CURVE_WIDTH, CURVE_HEIGHT = 540, 300
PAD_LEFT, PAD_BOTTOM, PAD_TOP, PAD_RIGHT = 42, 30, 18, 12
BACKGROUND, INK, MUTED, GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"
WALL, FOOD, HEAD, BODY = "#3d3d3d", "#ec4647", "#0b6b1b", "#2fa84a"
POINT, LINE = "#c4c4c4", "#257de0"
SPEEDS = {
    "Lēni": (1, 120),
    "Vidēji": (1, 25),
    "Ātri": (25, 1),
    "Turbo": (None, 1),
}


class LiveTrainer:
    def __init__(self, map_name):
        self.config = Config(
            name="Tiešraide",
            features="blocked",
            maps=(map_name,),
            episodes=EPISODES,
            seed=42,
        )
        self.learner = QLearner(self.config.features, seed=self.config.seed)
        self.env = SnakeEnv(map_name, seed=TRAIN_SEED_BASE)
        self.episode = 0
        self.scores = []
        self.best = 0
        self.demo_scores = deque(maxlen=20)
        self._start_episode()

    @property
    def training(self):
        return self.episode < self.config.episodes

    @property
    def current_epsilon(self):
        return epsilon(self.config, self.episode) if self.training else 0.0

    def _start_episode(self):
        self.view = self.env.reset()
        self.state = self.learner.features(self.view)
        self.steps = 0

    def step(self):
        if self.training:
            action = self.learner.choose(self.state, self.current_epsilon)
        else:
            action = self.learner.best(self.state)
        next_view, reward, done = self.env.step(action)
        next_state = self.learner.features(next_view)
        if self.training:
            self.learner.update(self.state, action, reward, next_state, done)
        self.view, self.state = next_view, next_state
        self.steps += 1
        if done or self.steps >= MAX_STEPS:
            score = self.env.score
            if self.training:
                self.scores.append(score)
                self.best = max(self.best, score)
                self.episode += 1
            else:
                self.demo_scores.append(score)
            self._start_episode()
            return True
        return False


class LiveWindow:
    def __init__(self, root):
        self.root = root
        root.title("Snake, kas mācās — Q-learning")
        root.configure(bg=BACKGROUND)
        self.map_var = tk.StringVar(value=MAP_LABELS[MAPS[0]])
        self.speed_var = tk.StringVar(value="Vidēji")
        self.paused = False

        controls = tk.Frame(root, bg=BACKGROUND)
        controls.pack(fill="x", padx=10, pady=(10, 4))
        tk.Label(controls, text="Karte:", bg=BACKGROUND).pack(side="left")
        map_picker = ttk.Combobox(
            controls,
            textvariable=self.map_var,
            values=[MAP_LABELS[map_name] for map_name in MAPS],
            state="readonly",
            width=12,
        )
        map_picker.pack(side="left", padx=(4, 14))
        map_picker.bind("<<ComboboxSelected>>", lambda _event: self.restart())
        tk.Label(controls, text="Ātrums:", bg=BACKGROUND).pack(side="left")
        for label in SPEEDS:
            tk.Radiobutton(
                controls,
                text=label,
                value=label,
                variable=self.speed_var,
                bg=BACKGROUND,
                indicatoron=False,
                width=7,
                selectcolor="#cce3fd",
            ).pack(side="left", padx=1)
        self.pause_button = tk.Button(controls, text="Pauze", command=self.toggle_pause)
        self.pause_button.pack(side="left", padx=(12, 4))
        tk.Button(controls, text="Sākt no jauna", command=self.restart).pack(side="left")

        self.info = tk.Label(
            root,
            bg=BACKGROUND,
            fg=INK,
            anchor="w",
            justify="left",
            font=("Segoe UI", 10),
        )
        self.info.pack(fill="x", padx=12)

        content = tk.Frame(root, bg=BACKGROUND)
        content.pack(padx=10, pady=10)
        self.board = tk.Canvas(
            content, width=BOARD_SIZE, height=BOARD_SIZE, bg=BACKGROUND, highlightthickness=0
        )
        self.board.pack(side="left")
        self.curve = tk.Canvas(
            content, width=CURVE_WIDTH, height=CURVE_HEIGHT, bg=BACKGROUND, highlightthickness=0
        )
        self.curve.pack(side="left", padx=(14, 0), anchor="n")
        self.restart()
        root.after(10, self.tick)

    def current_map(self):
        return next(name for name in MAPS if MAP_LABELS[name] == self.map_var.get())

    def restart(self):
        self.trainer = LiveTrainer(self.current_map())
        env = self.trainer.env
        self.cell_size = min(BOARD_SIZE // env.width, BOARD_SIZE // env.height)
        self.board.configure(width=self.cell_size * env.width, height=self.cell_size * env.height)
        self.board.delete("all")
        for row, column in env.walls:
            self.board.create_rectangle(
                *self._rect(row, column), fill=WALL, outline=WALL
            )
        self.y_max = 10
        self._draw_curve()
        self.draw_board()
        self.draw_info()

    def toggle_pause(self):
        self.paused = not self.paused
        self.pause_button.configure(text="Turpināt" if self.paused else "Pauze")

    def tick(self):
        if self.paused:
            delay = 50
        else:
            steps_per_tick, delay = SPEEDS[self.speed_var.get()]
            finished_game = False
            if steps_per_tick is None:
                deadline = time.perf_counter() + 0.1
                while time.perf_counter() < deadline:
                    finished_game = self.trainer.step() or finished_game
            else:
                for _ in range(steps_per_tick):
                    finished_game = self.trainer.step() or finished_game
            self.draw_board()
            self.draw_info()
            if finished_game:
                self._draw_curve()
        self.root.after(delay, self.tick)

    def _rect(self, row, column, inset=0):
        size = self.cell_size
        return (
            column * size + inset,
            row * size + inset,
            (column + 1) * size - inset,
            (row + 1) * size - inset,
        )

    def draw_board(self):
        self.board.delete("moving")
        env = self.trainer.env
        if env.food is not None:
            self.board.create_oval(
                *self._rect(*env.food, inset=self.cell_size // 5),
                fill=FOOD,
                outline="",
                tags="moving",
            )
        for index, (row, column) in enumerate(env.snake):
            self.board.create_rectangle(
                *self._rect(row, column, inset=1),
                fill=HEAD if index == 0 else BODY,
                outline="",
                tags="moving",
            )

    def draw_info(self):
        trainer = self.trainer
        latest = trainer.scores[-100:]
        average = sum(latest) / len(latest) if latest else 0.0
        if trainer.training:
            status = f"Treniņš: spēle {trainer.episode + 1}/{trainer.config.episodes}"
        else:
            recent = list(trainer.demo_scores)
            demo_average = f"{sum(recent) / len(recent):.1f}" if recent else "—"
            status = f"Treniņš pabeigts; demonstrācija ε=0, vidēji {demo_average} āboli"
        self.info.configure(
            text=(
                f"{status}\nε={trainer.current_epsilon:.3f}  "
                f"āboli šajā spēlē={trainer.env.score}  labākais={trainer.best}  "
                f"pēdējo 100 spēļu vidējais={average:.1f}  "
                f"Q stāvokļi={len(trainer.learner.q)}"
            )
        )

    def _xy(self, episode, score):
        width = CURVE_WIDTH - PAD_LEFT - PAD_RIGHT
        height = CURVE_HEIGHT - PAD_TOP - PAD_BOTTOM
        x = PAD_LEFT + width * episode / EPISODES
        y = PAD_TOP + height * (1 - score / self.y_max)
        return x, y

    def _draw_curve(self):
        canvas = self.curve
        canvas.delete("all")
        for index in range(6):
            score = self.y_max * index / 5
            _x, y = self._xy(0, score)
            canvas.create_line(PAD_LEFT, y, CURVE_WIDTH - PAD_RIGHT, y, fill=GRID)
            canvas.create_text(
                PAD_LEFT - 6, y, text=f"{score:.0f}", anchor="e", fill=MUTED, font=("Segoe UI", 8)
            )
        canvas.create_text(
            PAD_LEFT, 8, text="Āboli spēlē", anchor="w", fill=MUTED, font=("Segoe UI", 9)
        )
        canvas.create_text(
            CURVE_WIDTH - PAD_RIGHT,
            CURVE_HEIGHT - 4,
            text="Treniņa spēle",
            anchor="e",
            fill=MUTED,
            font=("Segoe UI", 8),
        )
        scores = self.trainer.scores
        if scores and max(scores) > self.y_max:
            while max(scores) > self.y_max:
                self.y_max *= 2
            self._draw_curve()
            return
        for episode, score in enumerate(scores, start=1):
            x, y = self._xy(episode, score)
            canvas.create_rectangle(x, y - 1, x + 1, y + 1, fill=POINT, outline="")
        if scores:
            average = []
            for index in range(len(scores)):
                recent = scores[max(0, index - 99) : index + 1]
                average.append(self._xy(index + 1, sum(recent) / len(recent)))
            if len(average) > 1:
                canvas.create_line(
                    *(coordinate for point in average for coordinate in point),
                    fill=LINE,
                    width=2,
                )


def main():
    root = tk.Tk()
    LiveWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
