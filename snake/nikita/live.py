"""Animēta mācīšanās: logā redzams, kā čūska mācās ar Q-learning.

    python snake/nikita/live.py

Kreisajā pusē laukums (sienas, čūska, ābols), labajā — mācīšanās līkne (āboli katrā spēlē un slīdošais
vidējais), spēles numurs, ε un labākais rezultāts. Ātrumu un karti var mainīt treniņa laikā; ātrumā "Turbo"
treniņš (3000 spēles) pabeidzas ~1–2 minūtēs. Tikai standarta bibliotēka (tkinter).
"""
import random
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from nikita_qlearn import OWN_MAP, TRAIN_SEED_OFFSET, QTable, make_env  # noqa: E402

GAMES = 3000
ALPHA, GAMMA, EPS_START, EPS_END = 0.1, 0.95, 1.0, 0.01
SPEEDS = {"Lēni (5 soļi/s)": 5, "Vidēji (40 soļi/s)": 40, "Ātri (400 soļi/s)": 400, "Turbo (bez zīmēšanas)": 0}
MAPS = {"karte_1": "karte_1", "karte_2": "karte_2", "karte_3": "karte_3", "karte_4": "karte_4",
        "karte_5": "karte_5", "mana karte": OWN_MAP}
CELL = 26
BG, FLOOR, WALL, SNAKE, HEAD, FOOD = "#1d2127", "#2a3038", "#596273", "#46a758", "#2e7d3e", "#e5484d"


class Live:
    def __init__(self, root):
        self.root = root
        root.title("Čūska mācās — Q-learning")
        root.configure(bg=BG)
        bar = tk.Frame(root, bg=BG)
        bar.pack(fill="x", padx=8, pady=6)
        tk.Label(bar, text="Karte:", fg="white", bg=BG).pack(side="left")
        self.map_var = tk.StringVar(value="karte_2")
        box = ttk.Combobox(bar, textvariable=self.map_var, values=list(MAPS), width=11, state="readonly")
        box.pack(side="left", padx=4)
        box.bind("<<ComboboxSelected>>", lambda _: self.restart())
        tk.Label(bar, text="Ātrums:", fg="white", bg=BG).pack(side="left", padx=(12, 0))
        self.speed_var = tk.StringVar(value="Vidēji (40 soļi/s)")
        ttk.Combobox(bar, textvariable=self.speed_var, values=list(SPEEDS), width=20,
                     state="readonly").pack(side="left", padx=4)
        tk.Button(bar, text="Sākt no jauna", command=self.restart).pack(side="left", padx=12)
        self.info = tk.Label(root, fg="white", bg=BG, font=("Helvetica", 14), anchor="w")
        self.info.pack(fill="x", padx=8)
        body = tk.Frame(root, bg=BG)
        body.pack(padx=8, pady=8)
        self.board = tk.Canvas(body, width=16 * CELL, height=16 * CELL, bg=FLOOR, highlightthickness=0)
        self.board.pack(side="left")
        self.chart = tk.Canvas(body, width=460, height=16 * CELL, bg="white", highlightthickness=0)
        self.chart.pack(side="left", padx=(10, 0))
        self.restart()
        self.tick()

    def restart(self):
        self.table = QTable("hungry")
        self.rng = random.Random(42)
        self.game, self.best, self.scores = 0, 0, []
        self.env = make_env(MAPS[self.map_var.get()], 0)
        self.board.config(width=self.env.width * CELL, height=self.env.height * CELL)
        self.new_game()

    def eps(self):
        return max(EPS_END, EPS_START + (EPS_END - EPS_START) * self.game / (GAMES * 0.6))

    def new_game(self):
        self.env.rng.seed(TRAIN_SEED_OFFSET + self.game)
        self.view = self.env.reset()
        self.state = self.table.features(self.view, 0)

    def step(self):
        """Viens Q-learning solis. Atgriež True, ja spēle beidzās."""
        if self.rng.random() < self.eps():
            action = self.rng.randrange(3)
        else:
            action = self.table.best_action(self.state)
        self.view, reward, done = self.env.step(action)
        new_state = self.table.features(self.view, self.env.hunger)
        qs = self.table.values(self.state)
        target = reward if done else reward + GAMMA * max(self.table.values(new_state))
        qs[action] += ALPHA * (target - qs[action])
        self.state = new_state
        if done or self.env.score > 400:
            self.scores.append(self.env.score)
            self.best = max(self.best, self.env.score)
            self.game += 1
            self.new_game()
            return True
        return False

    def tick(self):
        speed = SPEEDS[self.speed_var.get()]
        if self.game < GAMES:
            if speed == 0:                      # turbo: trenē ~40 ms, zīmē vienreiz
                until = time.perf_counter() + 0.04
                while time.perf_counter() < until and self.game < GAMES:
                    self.step()
            else:
                for _ in range(max(1, speed // 25)):
                    if self.step():
                        break
        self.draw()
        delay = 40 if speed == 0 or speed >= 25 else int(1000 / speed)
        self.root.after(delay, self.tick)

    def draw(self):
        c, v = self.board, self.view
        c.delete("all")
        for r, col in v.walls:
            c.create_rectangle(col * CELL, r * CELL, col * CELL + CELL, r * CELL + CELL, fill=WALL, outline="")
        if v.food:
            r, col = v.food
            c.create_oval(col * CELL + 3, r * CELL + 3, col * CELL + CELL - 3, r * CELL + CELL - 3, fill=FOOD, outline="")
        for i, (r, col) in enumerate(v.snake):
            c.create_rectangle(col * CELL + 1, r * CELL + 1, col * CELL + CELL - 1, r * CELL + CELL - 1,
                               fill=HEAD if i == 0 else SNAKE, outline="")
        last = sum(self.scores[-100:]) / max(1, len(self.scores[-100:]))
        done = "  ✓ treniņš pabeigts" if self.game >= GAMES else ""
        self.info.config(text=f"Spēle {self.game}/{GAMES}   ε = {self.eps():.3f}   tagad: {self.env.score}   "
                              f"labākais: {self.best}   vidēji pēdējās 100: {last:.1f}{done}")
        self.draw_chart()

    def draw_chart(self):
        ch = self.chart
        ch.delete("all")
        w, h, pad = int(ch["width"]), int(ch["height"]), 30
        ch.create_text(w // 2, 12, text="Āboli katrā spēlē un slīdošais vidējais (50)")
        if not self.scores:
            return
        n, top = max(len(self.scores), 50), max(10, max(self.scores))
        sx, sy = (w - 2 * pad) / n, (h - 2 * pad) / top
        ch.create_line(pad, h - pad, w - pad, h - pad)
        ch.create_line(pad, pad, pad, h - pad)
        ch.create_text(pad - 4, pad, text=str(top), anchor="e", font=("Helvetica", 8))
        ch.create_text(w - pad, h - pad + 10, text=str(n), font=("Helvetica", 8))
        step = max(1, len(self.scores) // 600)                  # ne vairāk par ~600 punktiem
        for i in range(0, len(self.scores), step):
            x, y = pad + i * sx, h - pad - self.scores[i] * sy
            ch.create_rectangle(x, y, x + 1, y + 1, outline="#9aa0a6")
        pts, run = [], 0.0
        for i, s in enumerate(self.scores):
            run += s - (self.scores[i - 50] if i >= 50 else 0)
            if i % step == 0:
                pts += [pad + i * sx, h - pad - run / min(i + 1, 50) * sy]
        if len(pts) >= 4:
            ch.create_line(*pts, fill="#3c6fd1", width=2)


def main():
    root = tk.Tk()
    Live(root)
    root.mainloop()


if __name__ == "__main__":
    main()
