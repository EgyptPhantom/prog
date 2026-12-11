"""Animēta mācīšanās: logā redzams, kā čūska mācās.

    python live.py

* laukums ar sienām, čūsku un ābolu treniņa laikā;
* mācīšanās līkne: āboli katrā spēlē (pelēks) un slīdošais vidējais (sarkans);
* spēles numurs, ε, labākais rezultāts;
* ātrums no "lēni" (redzams katrs gājiens) līdz "Turbo" (viss treniņš ~1 min);
* kartes izvēle (arī sava karte un treniņš visās 3 kartēs).

Iestatījumi ir tādi paši kā labākajam eksperimentam (train.py), tikai mazāk spēļu.
Vajag tikai standarta bibliotēku (tkinter).
"""
import dataclasses
import time
import tkinter as tk
from tkinter import ttk

from train import BEST, MAPS, OWN_MAP, TRAIN_SEED0, QAgent, config, make_env

GAMES = 8000
CELL = 26
CURVE_W, CURVE_H = 520, 300
SPEEDS = [  # (nosaukums, gājieni vienā kadrā, pauze ms; 0 gājienu = Turbo: rēķina ~45 ms kadrā)
    ("1 — lēni", 1, 150),
    ("2", 1, 50),
    ("3", 5, 20),
    ("4 — ātri", 60, 15),
    ("5 — Turbo", 0, 1),
]
MAP_CHOICES = {"karte_1": ["karte_1"], "karte_2": ["karte_2"], "karte_3": ["karte_3"],
               "sava karte": [OWN_MAP], "visas 3 kartes": MAPS}


class Trainer:
    """Q-learning soli pa solim, lai pēc katra soļa var uzzīmēt laukumu."""

    def __init__(self, maps):
        self.cfg = dataclasses.replace(config(BEST), maps=maps, games=GAMES)
        self.agent = QAgent(self.cfg.features)
        self.envs = {m: make_env(m, TRAIN_SEED0) for m in maps}
        self.scores, self.game, self.best = [], 0, 0
        self.done_training = False
        self._new_game()

    def _new_game(self):
        if self.game >= self.cfg.games:
            self.done_training = True               # pēc treniņa rāda iemācīto (ε = 0)
        m = self.cfg.maps[self.game % len(self.cfg.maps)]
        self.env = self.envs[m]
        self.env.rng.seed(TRAIN_SEED0 + self.game)
        self.view = self.env.reset()
        self.state = self.agent.state(self.view)

    @property
    def eps(self):
        return 0.0 if self.done_training else self.cfg.eps(self.game)

    def step(self):
        cfg, agent = self.cfg, self.agent
        a = agent.choose(self.state, self.eps)
        self.view, r, done = self.env.step(a)
        s2 = None if done else agent.state(self.view)
        if not self.done_training:
            agent.update(self.state, a, r, s2, done, cfg.alpha_at(self.game), cfg.gamma)
        self.state = s2
        if done or self.env.hunger > 5000:
            if not self.done_training:
                self.scores.append(self.env.score)
                self.best = max(self.best, self.env.score)
                self.game += 1
            self._new_game()
            return True
        return False


class App:
    def __init__(self, root):
        self.root = root
        root.title("Čūska, kas mācās — Q-learning")
        root.configure(bg="#eef1f5")
        self.map_var = tk.StringVar(value="visas 3 kartes")
        self.speed = tk.IntVar(value=2)
        self.running = True
        self.info = tk.StringVar()

        top = tk.Frame(root, bg="#eef1f5", pady=6)
        top.pack(fill="x")
        tk.Label(top, text="Karte:", bg="#eef1f5").pack(side="left", padx=(10, 4))
        box = ttk.Combobox(top, textvariable=self.map_var, values=list(MAP_CHOICES),
                           state="readonly", width=14)
        box.pack(side="left")
        box.bind("<<ComboboxSelected>>", lambda e: self.restart())
        tk.Label(top, text="Ātrums:", bg="#eef1f5").pack(side="left", padx=(16, 4))
        self.speed_label = tk.Label(top, width=11, anchor="w", bg="#eef1f5")
        tk.Scale(top, from_=1, to=len(SPEEDS), orient="horizontal", variable=self.speed, showvalue=False,
                 length=150, command=lambda v: self.show_speed(), bg="#eef1f5",
                 highlightthickness=0).pack(side="left")
        self.speed_label.pack(side="left")
        self.pause_btn = tk.Button(top, text="Pauze", width=8, command=self.toggle)
        self.pause_btn.pack(side="left", padx=(12, 4))
        tk.Button(top, text="Sākt no jauna", command=self.restart).pack(side="left")

        body = tk.Frame(root, bg="#eef1f5")
        body.pack(padx=10, pady=(0, 10))
        self.board = tk.Canvas(body, bg="#f8fafc", highlightthickness=0)
        self.board.pack(side="left")
        right = tk.Frame(body, bg="#eef1f5")
        right.pack(side="left", fill="y", padx=(12, 0))
        tk.Label(right, textvariable=self.info, justify="left", font=("Consolas", 11),
                 bg="#eef1f5", anchor="w").pack(anchor="w")
        tk.Label(right, text="Mācīšanās līkne (āboli spēlē)", bg="#eef1f5",
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 2))
        self.curve = tk.Canvas(right, width=CURVE_W, height=CURVE_H, bg="white", highlightthickness=1,
                               highlightbackground="#cbd5e1")
        self.curve.pack()
        tk.Label(right, text="pelēks — katra spēle (vidēji uz pikseli), sarkans — slīdošais vidējais (100 spēles)",
                 bg="#eef1f5", fg="#475569", font=("Segoe UI", 8)).pack(anchor="w")
        self.show_speed()
        self.restart()
        self.tick()

    # ------------------------------------------------------------ vadība
    def show_speed(self):
        self.speed_label.config(text=SPEEDS[self.speed.get() - 1][0])

    def toggle(self):
        self.running = not self.running
        self.pause_btn.config(text="Pauze" if self.running else "Turpināt")

    def restart(self):
        self.trainer = Trainer(MAP_CHOICES[self.map_var.get()])
        self.started = time.perf_counter()
        self.finished_at = None
        env = self.trainer.env
        self.board.config(width=env.width * CELL, height=env.height * CELL)
        self.curve_drawn = -1

    # ------------------------------------------------------------ cikls
    def tick(self):
        _, steps, delay = SPEEDS[self.speed.get() - 1]
        t = self.trainer
        if self.running:
            if steps:
                for _ in range(steps):
                    t.step()
            else:                                   # Turbo: rēķina, cik daudz paspēj ~45 ms
                end = time.perf_counter() + 0.045
                while time.perf_counter() < end:
                    for _ in range(200):
                        t.step()
            if t.done_training and self.finished_at is None:
                self.finished_at = time.perf_counter() - self.started
        self.draw_board()
        if len(t.scores) != self.curve_drawn:
            self.draw_curve()
        self.update_info()
        self.root.after(delay, self.tick)

    # ------------------------------------------------------------ zīmēšana
    def draw_board(self):
        c, v = self.board, self.trainer.view
        c.delete("all")
        for (r, col) in v.walls:
            c.create_rectangle(col * CELL, r * CELL, col * CELL + CELL, r * CELL + CELL, fill="#334155", width=0)
        if v.food:
            r, col = v.food
            c.create_oval(col * CELL + 4, r * CELL + 4, col * CELL + CELL - 4, r * CELL + CELL - 4,
                          fill="#dc2626", width=0)
        for k, (r, col) in enumerate(v.snake):
            c.create_rectangle(col * CELL + 2, r * CELL + 2, col * CELL + CELL - 2, r * CELL + CELL - 2,
                               fill="#14532d" if k == 0 else "#22c55e", width=0)

    def draw_curve(self):
        scores = self.trainer.scores
        self.curve_drawn = len(scores)
        c = self.curve
        c.delete("all")
        pad, w, h = 32, CURVE_W - 40, CURVE_H - 28
        top = max(10, max(scores, default=0))
        for k in range(5):                            # režģis un ass
            y = 8 + h - h * k / 4
            c.create_line(pad, y, pad + w, y, fill="#eef2f7")
            c.create_text(pad - 4, y, text=f"{top * k / 4:.0f}", anchor="e", font=("Segoe UI", 8), fill="#64748b")
        c.create_text(pad + w, 8 + h + 12, text=f"{max(len(scores), 1)} spēles", anchor="e",
                      font=("Segoe UI", 8), fill="#64748b")
        if not scores:
            return
        n = len(scores)
        bins = min(w, n)
        raw, avg = [], []
        window, run = 100, 0.0
        moving = []
        for i, s in enumerate(scores):                # slīdošais vidējais
            run += s
            if i >= window:
                run -= scores[i - window]
            moving.append(run / min(i + 1, window))
        for b in range(bins):
            lo, hi = b * n // bins, max(b * n // bins + 1, (b + 1) * n // bins)
            x = pad + w * (b + 0.5) / bins
            raw += [x, 8 + h - h * (sum(scores[lo:hi]) / (hi - lo)) / top]
            avg += [x, 8 + h - h * moving[hi - 1] / top]
        if len(raw) >= 4:
            c.create_line(*raw, fill="#cbd5e1")
            c.create_line(*avg, fill="#dc2626", width=2)

    def update_info(self):
        t = self.trainer
        last = t.scores[-100:]
        status = "rāda iemācīto (ε = 0)" if t.done_training else "mācās"
        took = f"{self.finished_at:.0f} s" if self.finished_at else f"{time.perf_counter() - self.started:.0f} s"
        self.info.set(
            f"Spēle:       {min(t.game + 1, GAMES)} / {GAMES}\n"
            f"ε:           {t.eps:.3f}\n"
            f"Labākais:    {t.best} āboli\n"
            f"Pēdējās 100: {sum(last) / max(1, len(last)):.1f} āboli vidēji\n"
            f"Šī spēle:    {t.env.score} āboli\n"
            f"Stāvokļi:    {len(t.agent.q)}\n"
            f"Statuss:     {status}, {took}")


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
