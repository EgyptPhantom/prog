"""Animēta mācīšanās: logā redzams, kā čūska mācās no nulles.

    python live.py

Pa kreisi laukums (čūska trenējas tieši tagad), pa labi mācīšanās līkne: pelēks punkts ir viena spēle,
zilā līnija ir slīdošais vidējais 100 spēlēs. Augšā kartes izvēle, ātrums, pauze un "Sākt no jauna".
"Turbo" ātrumā viss treniņš (6000 spēles) aizņem apmēram minūti. Pēc treniņa čūska turpina spēlēt ar
iemācīto tabulu (ε = 0), lai var redzēt rezultātu.
"""
import sys
import time
import tkinter as tk
from collections import deque
from dataclasses import replace
from pathlib import Path
from tkinter import ttk

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from train import (BASE_MAPS, BEST, MAP_LABELS, MAX_STEPS, OWN_MAP, TRAIN_SEED_BASE,  # noqa: E402
                   QLearner, SnakeEnv, epsilon)

CFG = replace(BEST, checkpoint=0)   # kontrolpunkti bremzētu animāciju
MAPS = BASE_MAPS + (OWN_MAP,)
BOARD_PX = 440
CURVE_W, CURVE_H = 560, 330
PAD_L, PAD_B, PAD_T, PAD_R = 44, 30, 16, 12

COL_BG, COL_INK, COL_INK2, COL_GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"
COL_WALL, COL_FOOD, COL_HEAD, COL_BODY = "#3d3d3d", "#ec4647", "#0b6b1b", "#2fa84a"
COL_DOT, COL_LINE, COL_DEMO = "#c4c4c4", "#257de0", "#f47230"

# nosaukums -> (soļi vienā taktī, pauze ms); None = turbo (cik soļu paspēj ~0,1 s, tad zīmē)
SPEEDS = {"Lēni": (1, 120), "Vidēji": (1, 25), "Ātri": (25, 1), "Turbo": (None, 1)}


class LiveTrainer:
    """Tas pats Q-learning, kas train.py, tikai pa vienam solim, lai to var zīmēt."""

    def __init__(self, map_name):
        self.cfg = CFG
        self.learner = QLearner(CFG.features, CFG.alpha, CFG.gamma, CFG.seed)
        self.env = SnakeEnv(map_name, seed=TRAIN_SEED_BASE)
        self.episode = 0
        self.scores = []
        self.best = 0
        self.demo_scores = deque(maxlen=20)
        self._start()

    @property
    def training(self):
        return self.episode < self.cfg.episodes

    @property
    def eps(self):
        return epsilon(self.cfg, self.episode) if self.training else 0.0

    def _start(self):
        self.view = self.env.reset()
        self.state = self.learner.features(self.view)
        self.steps = 0
        if self.training and self.cfg.alpha_end is not None:
            self.learner.alpha = self.cfg.alpha + (self.cfg.alpha_end - self.cfg.alpha) * self.episode / self.cfg.episodes

    def step(self):
        """Viens solis. Atgriež True, ja spēle beidzās."""
        if self.training:
            action = self.learner.choose(self.state, self.eps)
        else:
            action = self.learner.best(self.state)        # demonstrācija: tikai iemācītais
        view, reward, done = self.env.step(action)
        new_state = self.learner.features(view)
        if self.training:
            self.learner.update(self.state, action, reward, new_state, done)
        self.state, self.view = new_state, view
        self.steps += 1
        if done or self.steps >= MAX_STEPS:
            score = self.env.score
            if self.training:
                self.scores.append(score)
                self.best = max(self.best, score)
                self.episode += 1
            else:
                self.demo_scores.append(score)
            self._start()
            return True
        return False


class App:
    def __init__(self, root):
        self.root = root
        root.title("Čūska, kas mācās (Q-learning)")
        root.configure(bg=COL_BG)
        self.map_var = tk.StringVar(value=MAP_LABELS[MAPS[0]])
        self.speed_var = tk.StringVar(value="Vidēji")
        self.paused = False

        top = tk.Frame(root, bg=COL_BG)
        top.pack(fill="x", padx=10, pady=(10, 4))
        tk.Label(top, text="Karte:", bg=COL_BG).pack(side="left")
        box = ttk.Combobox(top, textvariable=self.map_var, values=[MAP_LABELS[m] for m in MAPS],
                           state="readonly", width=12)
        box.pack(side="left", padx=(4, 16))
        box.bind("<<ComboboxSelected>>", lambda e: self.restart())
        tk.Label(top, text="Ātrums:", bg=COL_BG).pack(side="left")
        for name in SPEEDS:
            tk.Radiobutton(top, text=name, value=name, variable=self.speed_var, bg=COL_BG,
                           indicatoron=False, width=7, selectcolor="#cce3fd").pack(side="left", padx=1)
        self.pause_btn = tk.Button(top, text="Pauze", width=8, command=self.toggle_pause)
        self.pause_btn.pack(side="left", padx=(16, 4))
        tk.Button(top, text="Sākt no jauna", command=self.restart).pack(side="left")

        self.info = tk.Label(root, bg=COL_BG, fg=COL_INK, anchor="w", justify="left", font=("Segoe UI", 11))
        self.info.pack(fill="x", padx=12)

        body = tk.Frame(root, bg=COL_BG)
        body.pack(padx=10, pady=10)
        self.board = tk.Canvas(body, width=BOARD_PX, height=BOARD_PX, bg=COL_BG, highlightthickness=0)
        self.board.pack(side="left")
        self.curve = tk.Canvas(body, width=CURVE_W, height=CURVE_H, bg=COL_BG, highlightthickness=0)
        self.curve.pack(side="left", padx=(16, 0), anchor="n")
        self.restart()
        self.root.after(10, self.tick)

    # ---------------------------------------------------------- vadība
    def current_map(self):
        return next(m for m in MAPS if MAP_LABELS[m] == self.map_var.get())

    def restart(self):
        self.trainer = LiveTrainer(self.current_map())
        env = self.trainer.env
        self.cell = min(BOARD_PX // env.width, BOARD_PX // env.height)
        self.board.config(width=self.cell * env.width, height=self.cell * env.height)
        self.board.delete("all")
        for r, c in env.walls:
            self.board.create_rectangle(*self._rect(r, c), fill=COL_WALL, outline=COL_WALL)
        self.y_max = 10
        self.drawn_dots = 0
        self._draw_curve_frame()
        self.draw_board()
        self.draw_info()

    def toggle_pause(self):
        self.paused = not self.paused
        self.pause_btn.config(text="Turpināt" if self.paused else "Pauze")

    def tick(self):
        if not self.paused:
            per_tick, delay = SPEEDS[self.speed_var.get()]
            finished_game = False
            if per_tick is None:
                deadline = time.perf_counter() + 0.1
                while time.perf_counter() < deadline:
                    finished_game |= self.trainer.step()
            else:
                for _ in range(per_tick):
                    finished_game |= self.trainer.step()
            self.draw_board()
            if finished_game:
                self.draw_curve()
            self.draw_info()
        else:
            delay = 50
        self.root.after(delay, self.tick)

    # ---------------------------------------------------------- zīmēšana
    def _rect(self, r, c, inset=0):
        s = self.cell
        return c * s + inset, r * s + inset, (c + 1) * s - inset, (r + 1) * s - inset

    def draw_board(self):
        self.board.delete("dyn")
        env = self.trainer.env
        if env.food:
            self.board.create_oval(*self._rect(*env.food, inset=self.cell // 5), fill=COL_FOOD, outline="",
                                   tags="dyn")
        for i, (r, c) in enumerate(env.snake):
            self.board.create_rectangle(*self._rect(r, c, inset=1), fill=COL_HEAD if i == 0 else COL_BODY,
                                        outline="", tags="dyn")

    def draw_info(self):
        t = self.trainer
        last = t.scores[-100:]
        avg = sum(last) / len(last) if last else 0.0
        if t.training:
            state = f"Treniņš: spēle {t.episode + 1} / {t.cfg.episodes}"
        else:
            demo = list(t.demo_scores)
            demo_avg = f"{sum(demo) / len(demo):.1f}" if demo else "-"
            state = f"Treniņš pabeigts. Demonstrācija ar ε = 0: vidēji {demo_avg} āboli ({len(demo)} spēles)"
        self.info.config(text=f"{state}\n"
                              f"ε = {t.eps:.3f}    α = {t.learner.alpha:.3f}    "
                              f"āboli šajā spēlē: {t.env.score}    labākais: {t.best}    "
                              f"vidēji pēdējās 100 spēlēs: {avg:.1f}    stāvokļi Q tabulā: {len(t.learner.q)}")

    def _xy(self, episode, score):
        w, h = CURVE_W - PAD_L - PAD_R, CURVE_H - PAD_T - PAD_B
        return PAD_L + w * episode / CFG.episodes, PAD_T + h * (1 - score / self.y_max)

    def _draw_curve_frame(self):
        c = self.curve
        c.delete("all")
        steps = 5
        for i in range(steps + 1):
            v = self.y_max * i / steps
            x0, y = self._xy(0, v)
            c.create_line(PAD_L, y, CURVE_W - PAD_R, y, fill=COL_GRID)
            c.create_text(PAD_L - 6, y, text=f"{v:.0f}", anchor="e", fill=COL_INK2, font=("Segoe UI", 8))
        for i in range(0, CFG.episodes + 1, CFG.episodes // 6):
            x, _ = self._xy(i, 0)
            c.create_text(x, CURVE_H - PAD_B + 12, text=str(i), fill=COL_INK2, font=("Segoe UI", 8))
        c.create_text(PAD_L, 6, text="āboli spēlē", anchor="w", fill=COL_INK2, font=("Segoe UI", 8))
        x = CURVE_W - PAD_R - 250
        c.create_rectangle(x, 4, x + 3, 7, fill=COL_DOT, outline="")
        c.create_text(x + 8, 6, text="viena spēle", anchor="w", fill=COL_INK2, font=("Segoe UI", 8))
        c.create_line(x + 90, 6, x + 108, 6, fill=COL_LINE, width=2)
        c.create_text(x + 113, 6, text="vidēji 100 spēlēs", anchor="w", fill=COL_INK2, font=("Segoe UI", 8))
        c.create_text(CURVE_W - PAD_R, CURVE_H - 4, text="treniņa spēle", anchor="e", fill=COL_INK2,
                      font=("Segoe UI", 8))
        self.drawn_dots = 0

    def draw_curve(self):
        scores = self.trainer.scores
        if scores and max(scores) > self.y_max:
            while max(scores) > self.y_max:
                self.y_max *= 2
            self._draw_curve_frame()
        for i in range(self.drawn_dots, len(scores)):
            x, y = self._xy(i, scores[i])
            self.curve.create_rectangle(x, y - 1, x + 1, y + 1, fill=COL_DOT, outline="")
        self.drawn_dots = len(scores)
        self.curve.delete("avg")
        if len(scores) > 1:
            points, total, window = [], 0.0, deque()
            stride = max(1, len(scores) // 500)
            for i, s in enumerate(scores):
                window.append(s)
                total += s
                if len(window) > 100:
                    total -= window.popleft()
                if i % stride == 0 or i == len(scores) - 1:
                    points.extend(self._xy(i, total / len(window)))
            self.curve.create_line(*points, fill=COL_LINE, width=2, tags="avg")


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
