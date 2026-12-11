"""Uzspēlē pats: čūska ar bultiņām tajā pašā vidē (snake_env) un kartēs.

    python play.py

Bultiņas / WASD - virziens, Atstarpe - jauna spēle / pauze, B - ļaut spēlēt iemācītajam botam (agent.py),
+ / - ātrums. Karti izvēlas augšā.
"""
import random
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import agent  # noqa: E402
from snake_env import LEFT, RIGHT, STRAIGHT, SnakeEnv  # noqa: E402

MAPS = {"karte_1": "karte_1", "karte_2": "karte_2", "karte_3": "karte_3", "sava karte": "../peteris_punins/karte"}
KEYS = {"Up": 0, "w": 0, "Right": 1, "d": 1, "Down": 2, "s": 2, "Left": 3, "a": 3}  # virzienu indeksi
CELL = 28
COL_BG, COL_WALL, COL_FOOD, COL_HEAD, COL_BODY, COL_BOT = "#ffffff", "#3d3d3d", "#ec4647", "#0b6b1b", "#2fa84a", "#257de0"


class Game:
    def __init__(self, root):
        self.root = root
        root.title("Čūska: spēlē pats")
        root.configure(bg=COL_BG)
        self.map_var = tk.StringVar(value="karte_1")
        self.delay = 140
        self.best = {}
        self.bot = False

        top = tk.Frame(root, bg=COL_BG)
        top.pack(fill="x", padx=10, pady=(10, 4))
        tk.Label(top, text="Karte:", bg=COL_BG).pack(side="left")
        box = ttk.Combobox(top, textvariable=self.map_var, values=list(MAPS), state="readonly", width=12)
        box.pack(side="left", padx=4)
        box.bind("<<ComboboxSelected>>", lambda e: (self.new_game(), root.focus_set()))
        self.info = tk.Label(top, bg=COL_BG, font=("Segoe UI", 11))
        self.info.pack(side="left", padx=12)
        tk.Label(root, bg=COL_BG, fg="#666666",
                 text="Bultiņas/WASD: virziens · Atstarpe: jauna spēle/pauze · B: bots spēlē · +/−: ātrums").pack()

        self.canvas = tk.Canvas(root, bg=COL_BG, highlightthickness=0)
        self.canvas.pack(padx=10, pady=10)
        root.bind("<Key>", self.on_key)
        self.new_game()
        self.root.after(self.delay, self.tick)

    def new_game(self):
        self.env = SnakeEnv(MAPS[self.map_var.get()], seed=random.randrange(10**9))
        self.queue = []          # nospiestie virzieni, lai ātri pagriezieni nepazūd
        self.running = False     # sākas ar pirmo bultiņu (vai B)
        self.over = False
        self.canvas.config(width=self.env.width * CELL, height=self.env.height * CELL)
        self.draw()

    def on_key(self, event):
        key = event.keysym if event.keysym in KEYS else event.keysym.lower()
        if key in KEYS:
            if self.over:
                return
            self.queue.append(KEYS[key])
            self.running = True
        elif key == "space":
            if self.over:
                self.new_game()
            else:
                self.running = not self.running
        elif key == "b":
            self.bot = not self.bot
            if not self.over:
                self.running = True
        elif key in ("plus", "equal", "KP_Add"):
            self.delay = max(40, self.delay - 20)
        elif key in ("minus", "KP_Subtract"):
            self.delay = min(400, self.delay + 20)
        self.draw()

    def next_action(self):
        if self.bot:
            return agent.act(self.env.view())
        current = self.env.direction
        while self.queue:
            wanted = self.queue.pop(0)
            if wanted == current:
                continue
            if wanted == (current + 1) % 4:
                return RIGHT
            if wanted == (current - 1) % 4:
                return LEFT
            # pretējais virziens: čūska nevar apgriezties, ignorē
        return STRAIGHT

    def tick(self):
        if self.running and not self.over:
            _, _, done = self.env.step(self.next_action())
            if done:
                self.over = True
                name = self.map_var.get()
                self.best[name] = max(self.best.get(name, 0), self.env.score)
            self.draw()
        self.root.after(self.delay, self.tick)

    def draw(self):
        c, env = self.canvas, self.env
        c.delete("all")
        for r, col in env.walls:
            c.create_rectangle(col * CELL, r * CELL, (col + 1) * CELL, (r + 1) * CELL, fill=COL_WALL, outline=COL_WALL)
        if env.food:
            r, col = env.food
            c.create_oval(col * CELL + 5, r * CELL + 5, (col + 1) * CELL - 5, (r + 1) * CELL - 5, fill=COL_FOOD, outline="")
        head = COL_BOT if self.bot else COL_HEAD
        for i, (r, col) in enumerate(env.snake):
            c.create_rectangle(col * CELL + 1, r * CELL + 1, (col + 1) * CELL - 1, (r + 1) * CELL - 1,
                               fill=head if i == 0 else COL_BODY, outline="")
        w, h = env.width * CELL, env.height * CELL
        if self.over:
            won = env.food is None
            c.create_rectangle(w / 2 - 150, h / 2 - 45, w / 2 + 150, h / 2 + 45, fill="#ffffff", outline="#191919")
            c.create_text(w / 2, h / 2 - 14, text="Uzvara!" if won else f"Spēle beigusies: {env.score} āboli",
                          font=("Segoe UI", 14, "bold"))
            c.create_text(w / 2, h / 2 + 16, text="Atstarpe: vēlreiz", font=("Segoe UI", 11))
        elif not self.running:
            c.create_text(w / 2, h / 2, text="Spied bultiņu, lai sāktu (B: bots)", font=("Segoe UI", 13, "bold"),
                          fill="#191919")
        who = "bots" if self.bot else "tu"
        self.info.config(text=f"Spēlē: {who}    āboli: {env.score}    "
                              f"rekords šajā kartē: {self.best.get(self.map_var.get(), 0)}    "
                              f"ātrums: {1000 // self.delay} soļi/s")


def main():
    root = tk.Tk()
    Game(root)
    root.focus_force()
    root.mainloop()


if __name__ == "__main__":
    main()
