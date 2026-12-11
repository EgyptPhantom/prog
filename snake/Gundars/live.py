"""Animēta mācīšanās: logā redzams, kā čūska mācās.

    python snake/Gundars/live.py

- laukums ar sienām, čūsku un ābolu, kas kustas treniņa laikā;
- mācīšanās līkne (āboli katrā spēlē un slīdošais vidējais), kas pati atjaunojas;
- spēles numurs, ε un labākais rezultāts;
- ātrums: no "lēni" (redzams katrs gājiens) līdz "ļoti ātri" (treniņš pabeidzas 1–2 minūtēs);
- kartes izvēle (mainot karti, mācīšanās sākas no jauna).
Tikai standarta bibliotēka (tkinter).
"""
import time
import tkinter as tk
from tkinter import ttk

from gundars_qlearn import QAgent, Trainer, all_maps, linear_decay

GAMES = 6000                    # cik spēles trenē logā ("Ļoti ātri" — ap minūti)
CELL = 30
SPEEDS = {                      # nosaukums: (gājieni vienā kadrā, pauze ms, zīmēt katru gājienu?)
    "Lēni": (1, 120, True),
    "Vidēji": (1, 30, True),
    "Ātri": (20, 1, False),
    "Ļoti ātri": (600, 1, False),
}
BG, WALL, FOOD, HEAD, BODY, GRID = "#101418", "#56606b", "#e63946", "#ffd166", "#2a9d8f", "#1a2026"


class LiveApp:
    def __init__(self, root):
        self.root = root
        root.title("Čūska mācās — Q-learning (Gundars)")
        root.configure(bg=BG)
        self.map_var = tk.StringVar(value="karte_3")
        self.speed_var = tk.StringVar(value="Vidēji")

        top = ttk.Frame(root, padding=6)
        top.pack(fill="x")
        ttk.Label(top, text="Karte:").pack(side="left")
        box = ttk.Combobox(top, textvariable=self.map_var, values=all_maps(), state="readonly", width=16)
        box.pack(side="left", padx=4)
        box.bind("<<ComboboxSelected>>", lambda e: self.restart())
        ttk.Label(top, text="   Ātrums:").pack(side="left")
        for name in SPEEDS:
            ttk.Radiobutton(top, text=name, value=name, variable=self.speed_var).pack(side="left")
        ttk.Button(top, text="Sākt no jauna", command=self.restart).pack(side="right")

        body = tk.Frame(root, bg=BG)
        body.pack(padx=8, pady=8)
        self.board = tk.Canvas(body, width=16 * CELL, height=16 * CELL, bg=BG, highlightthickness=0)
        self.board.grid(row=0, column=0, rowspan=2)
        self.info = tk.Label(body, font=("Consolas", 13), fg="white", bg=BG, justify="left", anchor="nw")
        self.info.grid(row=0, column=1, sticky="nw", padx=12)
        self.chart = tk.Canvas(body, width=520, height=330, bg="#0c0f12", highlightthickness=0)
        self.chart.grid(row=1, column=1, padx=12, sticky="s")
        self.job = None
        self.restart()

    # ------------------------------------------------ treniņš
    def restart(self):
        if self.job:
            self.root.after_cancel(self.job)
        agent = QAgent("full", alpha=0.1, gamma=0.9)
        # Ar ε samazināšanu: sākumā daudz izpētes, beigās gandrīz tikai iemācītais
        self.trainer = Trainer(agent, [self.map_var.get()], linear_decay(1.0, 0.01, int(GAMES * 0.6)),
                               shaping=0.1)
        self.started = time.time()
        self.best = 0
        env = self.trainer.env
        self.board.config(width=env.width * CELL, height=env.height * CELL)
        self.draw_walls()
        self.job = self.root.after(50, self.tick)

    def tick(self):
        per_frame, delay, draw_each = SPEEDS[self.speed_var.get()]
        finished_games = False
        for _ in range(per_frame):
            if self.trainer.game >= GAMES:
                break
            score_before = self.trainer.env.score
            if self.trainer.step():
                finished_games = True
                self.best = max(self.best, self.trainer.scores[-1])
            else:
                self.best = max(self.best, score_before)
        self.draw_snake()
        self.draw_info()
        if finished_games or draw_each:
            self.draw_chart()
        if self.trainer.game < GAMES:
            self.job = self.root.after(delay, self.tick)
        else:
            self.draw_chart()
            self.info.config(text=self.info.cget("text") + "\n\nGATAVS — treniņš pabeigts.")

    # ------------------------------------------------ zīmēšana
    def draw_walls(self):
        self.board.delete("all")
        env = self.trainer.env
        for r in range(env.height):
            for c in range(env.width):
                x, y = c * CELL, r * CELL
                fill = WALL if (r, c) in env.walls else GRID
                self.board.create_rectangle(x + 1, y + 1, x + CELL - 1, y + CELL - 1, fill=fill, outline="")

    def draw_snake(self):
        self.board.delete("dyn")
        view = self.trainer.view
        if view.food:
            r, c = view.food
            self.board.create_oval(c * CELL + 5, r * CELL + 5, (c + 1) * CELL - 5, (r + 1) * CELL - 5,
                                   fill=FOOD, outline="", tags="dyn")
        for i, (r, c) in enumerate(view.snake):
            self.board.create_rectangle(c * CELL + 3, r * CELL + 3, (c + 1) * CELL - 3, (r + 1) * CELL - 3,
                                        fill=HEAD if i == 0 else BODY, outline="", tags="dyn")

    def draw_info(self):
        t = self.trainer
        recent = t.scores[-100:]
        avg = sum(recent) / len(recent) if recent else 0
        self.info.config(text=(
            f"Spēle:          {min(t.game + 1, GAMES)} / {GAMES}\n"
            f"ε (izpēte):     {t.epsilon:.3f}\n"
            f"Āboli tagad:    {t.env.score}\n"
            f"Labākais:       {self.best}\n"
            f"Vid. (100 sp.): {avg:.2f}\n"
            f"Q stāvokļi:     {len(t.agent.q)}\n"
            f"Laiks:          {time.time() - self.started:.0f} s"))

    def draw_chart(self):
        c = self.chart
        c.delete("all")
        w, h, pad = int(c["width"]), int(c["height"]), 34
        scores = self.trainer.scores
        c.create_text(w // 2, 12, text="Āboli katrā spēlē un slīdošais vidējais (50)", fill="white")
        top = max(5, max(scores, default=0))
        c.create_line(pad, h - pad, w - 8, h - pad, fill="#666")
        c.create_line(pad, 24, pad, h - pad, fill="#666")
        for v in range(0, top + 1, max(1, top // 5)):
            y = h - pad - (h - pad - 24) * v / top
            c.create_text(pad - 6, y, text=str(v), fill="#aaa", anchor="e", font=("Arial", 8))
        c.create_text(w - 8, h - 12, text=f"spēle → {len(scores)}", fill="#aaa", anchor="e", font=("Arial", 8))
        if not scores:
            return
        n = len(scores)

        def xy(i, v):
            return pad + (w - pad - 10) * i / max(1, n - 1), h - pad - (h - pad - 24) * v / top

        step = max(1, n // 800)
        for i in range(0, n, step):
            x, y = xy(i, scores[i])
            c.create_rectangle(x, y, x + 1, y + 1, outline="#4a7fb5")
        window, total, points = 50, 0, []
        for i, v in enumerate(scores):
            total += v - (scores[i - window] if i >= window else 0)
            if i % step == 0 or i == n - 1:
                points += xy(i, total / min(i + 1, window))
        if len(points) >= 4:
            c.create_line(*points, fill="#ff5c5c", width=2)


def main():
    root = tk.Tk()
    LiveApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
