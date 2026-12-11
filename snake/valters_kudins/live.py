"""Animēta mācīšanās: logā redzams, kā čūska mācās.

    python live.py

Logā: laukums (čūska, ābols, sienas), mācīšanās līkne (āboli katrā spēlē un slīdošais vidējais),
spēles numurs, ε, labākais rezultāts; ātruma, kartes un pazīmju izvēle. Vajadzīgs tikai tkinter.
"""
import tkinter as tk
from tkinter import ttk

from qlearn import MAPS, OWN_MAP, TRAIN_SEED0, QAgent, make_env

CELL = 26
SPEEDS = {                     # nosaukums: (soļi vienā kadrā, pauze ms, zīmēt laukumu?)
    "Lēni": (1, 120, True),
    "Vidēji": (1, 25, True),
    "Ātri": (40, 1, True),
    "Turbo (bez zīmēšanas)": (4000, 1, False),
}
MAP_CHOICES = {"karte_1": "karte_1", "karte_2": "karte_2", "karte_3": "karte_3",
               "mana karte": OWN_MAP, "visas 3 maiņus": "all"}
FEATURE_CHOICES = {"savas pazīmes (plus)": "plus", "basic_features": "basic"}


class Live:
    def __init__(self, root):
        self.root = root
        root.title("Čūska, kas mācās — Valters Kudiņš")
        self.map_var = tk.StringVar(value="karte_1")
        self.speed_var = tk.StringVar(value="Vidēji")
        self.feat_var = tk.StringVar(value="savas pazīmes (plus)")
        self.running = True

        bar = ttk.Frame(root, padding=6)
        bar.pack(fill="x")
        ttk.Label(bar, text="Karte:").pack(side="left")
        ttk.Combobox(bar, textvariable=self.map_var, values=list(MAP_CHOICES), width=15,
                     state="readonly").pack(side="left", padx=4)
        ttk.Label(bar, text="Pazīmes:").pack(side="left")
        ttk.Combobox(bar, textvariable=self.feat_var, values=list(FEATURE_CHOICES), width=20,
                     state="readonly").pack(side="left", padx=4)
        ttk.Button(bar, text="Sākt no jauna", command=self.restart).pack(side="left", padx=4)
        ttk.Label(bar, text="Ātrums:").pack(side="left", padx=(12, 0))
        for name in SPEEDS:
            ttk.Radiobutton(bar, text=name, value=name, variable=self.speed_var).pack(side="left")
        self.pause_btn = ttk.Button(bar, text="Pauze", command=self.toggle)
        self.pause_btn.pack(side="left", padx=8)

        body = ttk.Frame(root, padding=6)
        body.pack(fill="both", expand=True)
        self.board = tk.Canvas(body, width=16 * CELL, height=16 * CELL, bg="#181a20", highlightthickness=0)
        self.board.pack(side="left")
        right = ttk.Frame(body, padding=(10, 0))
        right.pack(side="left", fill="both", expand=True)
        self.info = ttk.Label(right, font=("Segoe UI", 11), justify="left")
        self.info.pack(anchor="w")
        self.chart = tk.Canvas(right, width=520, height=330, bg="white", highlightthickness=1,
                               highlightbackground="#ccc")
        self.chart.pack(fill="both", expand=True, pady=6)
        self.chart.bind("<Configure>", lambda e: self.draw_chart())
        self.restart()
        self.tick()

    # -- treniņa stāvoklis ---------------------------------------------------
    def restart(self):
        choice = MAP_CHOICES[self.map_var.get()]
        self.maps = MAPS if choice == "all" else [choice]
        self.agent = QAgent(FEATURE_CHOICES[self.feat_var.get()], eps_start=1.0, eps_end=0.01,
                            eps_decay=0.99, seed=42)
        self.envs = {m: make_env(m, TRAIN_SEED0) for m in self.maps}
        self.scores, self.best, self.episode = [], 0, 0
        self.new_episode()
        self.draw_chart()

    def new_episode(self):
        self.map_name = self.maps[self.episode % len(self.maps)]
        self.env = self.envs[self.map_name]
        self.env.rng.seed(TRAIN_SEED0 + self.episode)
        self.view = self.env.reset()
        self.state = self.agent.state(self.view)
        self.steps = 0
        w, h = self.env.width * CELL, self.env.height * CELL
        self.board.configure(width=w, height=h)

    def step(self):
        """Viens treniņa solis (izvēle -> vide -> Q atjaunošana). Atgriež True, ja spēle beidzās."""
        a = self.agent.choose(self.state)
        view2, r, done = self.env.step(a)
        s2 = self.agent.state(view2)
        self.agent.update(self.state, a, r, s2, done)
        self.view, self.state = view2, s2
        self.steps += 1
        if done or self.steps >= 5000:
            score = self.env.score
            self.scores.append(score)
            self.best = max(self.best, score)
            self.agent.end_episode()
            self.episode += 1
            self.new_episode()
            return True
        return False

    def toggle(self):
        self.running = not self.running
        self.pause_btn.configure(text="Pauze" if self.running else "Turpināt")

    def tick(self):
        steps, delay, draw = SPEEDS[self.speed_var.get()]
        if self.running:
            ended = False
            for _ in range(steps):
                ended |= self.step()
            if draw:
                self.draw_board()
            if ended or draw:
                self.update_info()
            if ended:
                self.draw_chart()
        self.root.after(delay, self.tick)

    # -- zīmēšana ------------------------------------------------------------
    def draw_board(self):
        c, v = self.board, self.view
        c.delete("all")

        def box(cell, color, pad):
            r, k = cell
            c.create_rectangle(k * CELL + pad, r * CELL + pad, (k + 1) * CELL - pad, (r + 1) * CELL - pad,
                               fill=color, outline="")

        for w in v.walls:
            box(w, "#5a5e6e", 0)
        if v.food:
            box(v.food, "#e64646", 5)
        for i, cell in enumerate(v.snake):
            box(cell, "#78e678" if i == 0 else "#3caa50", 2)

    def update_info(self):
        recent = self.scores[-100:]
        avg = sum(recent) / len(recent) if recent else 0
        self.info.configure(text=(
            f"Spēle: {self.episode + 1}   karte: {self.map_name}\n"
            f"Šajā spēlē: {self.env.score} āboli, {self.steps} soļi\n"
            f"ε (izpēte): {self.agent.eps:.3f}   Q stāvokļi: {len(self.agent.q)}\n"
            f"Labākais: {self.best}   vidēji pēdējās 100: {avg:.1f}"))

    def draw_chart(self):
        c = self.chart
        c.delete("all")
        W, H = max(c.winfo_width(), 200), max(c.winfo_height(), 150)
        L, R, T, B = 40, 10, 22, 26
        c.create_text(W // 2, 11, text="Mācīšanās līkne: āboli katrā spēlē (pelēks) un vidējais pa 50 (zils)")
        s = self.scores
        if not s:
            return
        ymax = max(5, max(s))
        n = len(s)

        def xy(i, y):
            return L + (W - L - R) * i / max(1, n - 1), H - B - (H - T - B) * y / ymax

        c.create_line(L, H - B, W - R, H - B)
        c.create_line(L, T, L, H - B)
        for k in range(5):
            y = ymax * k / 4
            _, py = xy(0, y)
            c.create_text(L - 6, py, text=f"{y:.0f}", anchor="e", font=("Segoe UI", 8))
        c.create_text(W - R, H - 8, text=f"{n} spēles", anchor="e", font=("Segoe UI", 8))
        stride = max(1, n // 800)
        pts = [coord for i in range(0, n, stride) for coord in xy(i, s[i])]
        if len(pts) >= 4:
            c.create_line(*pts, fill="#bbbbbb")
        avg, acc = [], 0.0
        for i, v in enumerate(s):
            acc += v - (s[i - 50] if i >= 50 else 0)
            avg.append(acc / min(i + 1, 50))
        pts = [coord for i in range(0, n, stride) for coord in xy(i, avg[i])]
        if len(pts) >= 4:
            c.create_line(*pts, fill="#1f6fd1", width=2)


if __name__ == "__main__":
    root = tk.Tk()
    Live(root)
    root.mainloop()
