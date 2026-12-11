"""Animēta mācīšanās: redzams, kā čūska mācās. Palaišana: python live.py

Režīmi: "Lēni" un "Ātri" (mācīšanās), "Gudrā čūska" (spēlē iemācītais aģents),
"Spēlēju pats" (bultiņas vai WASD, atstarpe sāk no jauna).
Q tabulu šis logs nesaglabā, q_table.json paliek neskarts.
"""
import json
import os
import random
import time
import tkinter as tk

from train import EXPERIMENTS, MAPS, REPORT, Learner  # train pievieno ceļus
from agent import act
from snake_env import LEFT, RIGHT, STRAIGHT, SnakeEnv

CELL = 26
KEYS = {"up": 0, "w": 0, "right": 1, "d": 1, "down": 2, "s": 2, "left": 3, "a": 3}  # DIRECTIONS indekss
TURNS = {0: STRAIGHT, 1: RIGHT, 3: LEFT}                                          # atpakaļ pagriezties nevar
NAMES = {"karte_1": MAPS[0], "karte_2": MAPS[1], "karte_3": MAPS[2], "mana karte": MAPS[3]}


def best_config():
    path = REPORT / "results.json"
    name = json.loads(path.read_text())["best"] if path.exists() else EXPERIMENTS[-1][0]
    return dict(EXPERIMENTS)[name]


class App:
    def __init__(self, root):
        self.root, self.cfg = root, best_config()
        root.title("Čūska, kas mācās")
        bar = tk.Frame(root)
        bar.pack(fill="x", padx=8, pady=6)
        self.map = tk.StringVar(value="karte_1")
        tk.OptionMenu(bar, self.map, *NAMES, command=lambda _: self.restart()).pack(side="left")
        self.mode = tk.StringVar(value="slow")
        for text, value in (("Lēni", "slow"), ("Ātri", "fast"), ("Gudrā čūska", "smart"), ("Spēlēju pats", "me")):
            tk.Radiobutton(bar, text=text, variable=self.mode, value=value,
                           command=self.new_game).pack(side="left")
        root.bind_all("<Key>", self.key)
        tk.Button(bar, text="No sākuma", command=self.restart).pack(side="left", padx=8)
        self.info = tk.Label(root, font=("Menlo", 13))
        self.info.pack()
        self.board = tk.Canvas(root, width=16 * CELL, height=16 * CELL, bg="#111", highlightthickness=0)
        self.board.pack(side="left", padx=8, pady=8)
        self.plot = tk.Canvas(root, width=460, height=16 * CELL, bg="white", highlightthickness=0)
        self.plot.pack(side="left", padx=8, pady=8)
        self.records = {"smart": 0, "me": 0}
        self.restart()
        self.tick()

    def restart(self):
        self.learner = Learner(self.cfg, maps=[NAMES[self.map.get()]])
        self.drawn = -1
        self.records = {"smart": 0, "me": 0}   # rekordi atsevišķi katrā kartē
        self.new_game()

    def new_game(self):
        """Jauna spēle režīmiem "Gudrā čūska" un "Spēlēju pats". Mācīšanos neskar."""
        self.env = SnakeEnv(NAMES[self.map.get()], seed=random.randrange(10**6))
        self.wanted, self.pause = None, 0

    def key(self, event):
        name = event.keysym.lower()
        if name == "space":
            self.new_game()
        elif name in KEYS and (KEYS[name] - self.env.direction) % 4 in TURNS:
            self.wanted = KEYS[name]

    def play_step(self):
        env, smart = self.env, self.mode.get() == "smart"
        if env.done:
            self.pause += 1
            if smart and self.pause > 10:         # gudrā čūska pati sāk nākamo spēli
                self.new_game()
            return
        if smart:
            env.step(act(env.view()))
        elif self.wanted is not None:             # gaida pirmo bultiņu
            env.step(TURNS.get((self.wanted - env.direction) % 4, STRAIGHT))
        mode = self.mode.get()
        self.records[mode] = max(self.records[mode], env.score)

    def tick(self):
        mode = self.mode.get()
        if mode in ("smart", "me"):
            self.play_step()
            self.draw_board(self.env.view())
            end = "   SPĒLE BEIGUSIES" + ("" if mode == "smart" else " (atstarpe)") if self.env.done else ""
            start = "   spied bultiņu" if mode == "me" and self.wanted is None else ""
            self.info.config(text=f"āboli {self.env.score}   rekords {self.records[mode]}{start}{end}")
            self.root.after(70 if mode == "smart" else 140, self.tick)
            return
        if mode == "fast":
            end = time.perf_counter() + 0.05      # trenē 50 ms, tad atjauno logu
            while time.perf_counter() < end:
                self.learner.step()
        else:
            self.learner.step()
        learner = self.learner
        self.draw_board(learner.view)
        self.info.config(text=f"Spēle {learner.episode + 1}   ε = {learner.epsilon:.3f}   "
                              f"āboli {learner.env.score}   rekords {max(learner.scores, default=0)}")
        if self.drawn != self.learner.episode:
            self.drawn = self.learner.episode
            self.draw_plot()
        self.root.after(1 if mode == "fast" else 70, self.tick)

    def draw_board(self, view):
        self.board.delete("all")

        def square(cell, color):
            r, c = cell
            self.board.create_rectangle(c * CELL, r * CELL, (c + 1) * CELL - 1, (r + 1) * CELL - 1,
                                        fill=color, width=0)

        for wall in view.walls:
            square(wall, "#777")
        for i, part in enumerate(view.snake):
            square(part, "#b6ff7a" if i == 0 else "#3caa3c")
        if view.food:
            square(view.food, "#e33")

    def draw_plot(self):
        scores = self.learner.scores
        self.plot.delete("all")
        width, height, pad = 460, 16 * CELL, 36
        top = max(max(scores, default=0), 5)
        self.plot.create_text(width / 2, 14, text="Āboli spēlē (pelēks) un vidējais pēdējās 100 (zils)")
        for i in range(5):
            y = height - pad - (height - 2 * pad) * i / 4
            self.plot.create_line(pad, y, width - 10, y, fill="#eee")
            self.plot.create_text(pad - 14, y, text=f"{top * i / 4:.0f}")
        self.plot.create_text(width / 2, height - 12, text=f"spēles: {len(scores)}")
        if len(scores) < 2:
            return

        def point(i, value):
            return (pad + (width - pad - 10) * i / (len(scores) - 1),
                    height - pad - (height - 2 * pad) * value / top)

        step = max(1, len(scores) // 400)             # zīmē ne vairāk kā ~400 punktus
        picks = range(0, len(scores), step)
        for i in picks:
            x, y = point(i, scores[i])
            self.plot.create_oval(x - 1, y - 1, x + 1, y + 1, outline="#aaa")
        line = []
        for i in picks:
            window = scores[max(0, i - 99):i + 1]
            line += point(i, sum(window) / len(window))
        if len(line) >= 4:
            self.plot.create_line(*line, fill="#1565c0", width=2)


def main():
    root = tk.Tk()
    app = App(root)
    seconds = os.environ.get("SNAKE_LIVE_TEST")       # tikai pārbaudei: ātrais režīms, tad aizver
    if seconds:
        app.mode.set("fast")

        def finish():
            print(f"spēles {app.learner.episode}, rekords {max(app.learner.scores, default=0)}")
            root.destroy()

        root.after(int(float(seconds) * 1000), finish)
    root.mainloop()


if __name__ == "__main__":
    main()
