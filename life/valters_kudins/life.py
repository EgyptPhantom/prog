"""Game of Life — Valters Kudiņš.

    python life.py          # grafiskā saskarne
    python life.py --test   # noteikumu pārbaude bez loga

Vajadzīgs tikai Python ar tkinter (papildu bibliotēkas nav vajadzīgas).

Vadība:
    peles kreisā poga / vilkšana   zīmēt šūnas (vai novietot izvēlēto figūru)
    peles labā poga / vilkšana     dzēst šūnas
    peles ritenis vai Q            pagriezt figūru par 90°
    Space   start / pauze          N   viens solis
    R       nejauši aizpildīt      C   notīrīt
    W       ieslēgt/izslēgt torusu (malas savienotas)
    Esc     atpakaļ uz zīmēšanu
"""
import argparse
import random
import re
import sys
from collections import Counter, deque
from pathlib import Path

NEIGHBOURS = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx, dy) != (0, 0)]

RULES = {
    "Konveja Life (B3/S23)": "B3/S23",
    "HighLife: replikatori (B36/S23)": "B36/S23",
    "Day & Night (B3678/S34678)": "B3678/S34678",
    "Seeds: sprādzieni (B2/S)": "B2/S",
    "Labirints (B3/S12345)": "B3/S12345",
    "Koraļļi (B3/S45678)": "B3/S45678",
}


def parse_rule(text):
    """'B3/S23' -> (dzimšanas kaimiņu skaiti, izdzīvošanas kaimiņu skaiti)."""
    m = re.fullmatch(r"\s*B([0-8]*)\s*/\s*S([0-8]*)\s*", text, re.IGNORECASE)
    if not m:
        raise ValueError("Noteikumam jābūt formā B3/S23 (B = dzimst, S = izdzīvo; cipari 0–8).")
    birth, survive = frozenset(map(int, m[1])), frozenset(map(int, m[2]))
    if 0 in birth:
        raise ValueError("B0 netiek atbalstīts: tad tukšās šūnas atdzimtu visur.")
    return birth, survive


# ---------------------------------------------------------------------------
# Figūras (.cells formāts: 'O' = komanda A, 'X' = komanda B, '.' = tukšs, '!' = komentārs)
# ---------------------------------------------------------------------------
def parse_cells(text):
    pattern, y = {}, 0
    for line in text.splitlines():
        if line.startswith("!"):
            continue
        for x, ch in enumerate(line.rstrip()):
            if ch in "O*":
                pattern[(x, y)] = 0
            elif ch in "Xx":
                pattern[(x, y)] = 1
        y += 1
    return pattern


def to_cells(cells, name="Valters Kudiņš / Game of Life"):
    if not cells:
        return f"!Name: {name}\n"
    xs = [x for x, _ in cells]
    ys = [y for _, y in cells]
    x0, y0 = min(xs), min(ys)
    lines = [f"!Name: {name}"]
    for y in range(y0, max(ys) + 1):
        row = "".join("." if (x, y) not in cells else "OX"[cells[(x, y)]]
                      for x in range(x0, max(xs) + 1))
        lines.append(row.rstrip(".") or ".")
    return "\n".join(lines) + "\n"


def rotate(pattern):
    """Pagriež figūru par 90° pulksteņrādītāja virzienā."""
    h = max(y for _, y in pattern) if pattern else 0
    return {(h - y, x): team for (x, y), team in pattern.items()}


def _p(*rows):
    return parse_cells("\n".join(rows))


PATTERNS = {
    "Glider (lidonis)": _p(".O.", "..O", "OOO"),
    "Kosmosa kuģis (LWSS)": _p(".O..O", "O....", "O...O", "OOOO."),
    "Mirgotājs": _p("OOO"),
    "Pulsārs (periods 3)": _p(
        "..OOO...OOO..", ".............", "O....O.O....O", "O....O.O....O", "O....O.O....O",
        "..OOO...OOO..", ".............", "..OOO...OOO..", "O....O.O....O", "O....O.O....O",
        "O....O.O....O", ".............", "..OOO...OOO.."),
    "Pentadekatlons (periods 15)": _p("..O....O..", "OO.OOOO.OO", "..O....O.."),
    "Gospera lielgabals": _p(
        "........................O...........",
        "......................O.O...........",
        "............OO......OO............OO",
        "...........O...O....OO............OO",
        "OO........O.....O...OO..............",
        "OO........O...O.OO....O.O...........",
        "..........O.....O.......O...........",
        "...........O...O....................",
        "............OO......................"),
    "R-pentomino (1103 paaudzes)": _p(".OO", "OO.", ".O."),
    "Zīle (acorn)": _p(".O.....", "...O...", "OO..OOO"),
    "Diehard (izmirst pēc 130)": _p("......O.", "OO......", ".O...OOO"),
    "Replikators (HighLife)": _p("..OOO", ".O..O", "O...O", "O..O.", "OOO.."),
}


# ---------------------------------------------------------------------------
# Simulācija (bez grafikas, lai to var pārbaudīt ar --test)
# ---------------------------------------------------------------------------
class Life:
    def __init__(self, width, height, wrap=True, rule="B3/S23"):
        self.w, self.h, self.wrap = width, height, wrap
        self.cells = {}  # (x, y) -> (komanda 0/1, vecums paaudzēs)
        self.generation = 0
        self.set_rule(rule)

    def set_rule(self, text):
        self.birth, self.survive = parse_rule(text)
        self.rule = "B{}/S{}".format("".join(map(str, sorted(self.birth))),
                                     "".join(map(str, sorted(self.survive))))

    def clear(self):
        self.cells = {}
        self.generation = 0

    def inside(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h

    def set(self, x, y, team=0):
        if self.inside(x, y):
            self.cells[(x, y)] = (team, 0)

    def remove(self, x, y):
        self.cells.pop((x, y), None)

    def place(self, pattern, x0, y0):
        for (dx, dy), team in pattern.items():
            x, y = x0 + dx, y0 + dy
            if self.wrap:
                x, y = x % self.w, y % self.h
            self.set(x, y, team)

    def resize(self, width, height):
        self.w, self.h = width, height
        self.cells = {p: v for p, v in self.cells.items() if self.inside(*p)}

    def randomize(self, density=0.25, two_teams=False, rng=random):
        self.clear()
        for x in range(self.w):
            for y in range(self.h):
                if rng.random() < density:
                    self.cells[(x, y)] = (1 if two_teams and x >= self.w // 2 else 0, 0)

    def step(self):
        """Visas šūnas pāriet uz nākamo paaudzi vienlaikus."""
        counts, team_b = Counter(), Counter()
        for (x, y), (team, _) in self.cells.items():
            for dx, dy in NEIGHBOURS:
                nx, ny = x + dx, y + dy
                if self.wrap:
                    nx, ny = nx % self.w, ny % self.h
                elif not (0 <= nx < self.w and 0 <= ny < self.h):
                    continue
                counts[(nx, ny)] += 1
                if team:
                    team_b[(nx, ny)] += 1
        new = {}
        for p, n in counts.items():
            old = self.cells.get(p)
            if old is not None:
                if n in self.survive:
                    new[p] = (old[0], old[1] + 1)
            elif n in self.birth:
                b = team_b[p]  # jaunā šūna iegūst vairākuma krāsu no saviem vecākiem
                team = 1 if 2 * b > n else 0 if 2 * b < n else self.generation % 2
                new[p] = (team, 0)
        if 0 in self.survive:  # šūnas bez kaimiņiem Counter neredz
            for p, (team, age) in self.cells.items():
                if p not in counts:
                    new[p] = (team, age + 1)
        self.cells = new
        self.generation += 1

    def population(self, team=None):
        if team is None:
            return len(self.cells)
        return sum(1 for t, _ in self.cells.values() if t == team)


# ---------------------------------------------------------------------------
# Grafiskā saskarne
# ---------------------------------------------------------------------------
SIZES = {
    "Mazs 60×40": (60, 40, 15),
    "Vidējs 90×60": (90, 60, 10),
    "Liels 150×100": (150, 100, 6),
}
BG = "#14161a"
GRID = "#1f232a"
PANEL = "#f4f5f7"
INK = "#191919"
INK_2 = "#666666"
# Komanda A (zila) un B (oranža); no jaunas (gaišas) līdz vecai (tumšai) šūnai
AGE_COLORS = [["#9fd0ff", "#4fa3f7", "#257de0", "#1757ac"],
              ["#ffc49a", "#f99a5c", "#f47230", "#c4500f"]]


def age_bucket(age):
    return 0 if age == 0 else 1 if age < 5 else 2 if age < 20 else 3


class App:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk = tk, ttk
        self.root = root
        root.title("Game of Life — Valters Kudiņš")
        root.configure(bg=PANEL)
        self.size_name = "Vidējs 90×60"
        w, h, self.cs = SIZES[self.size_name]
        self.life = Life(w, h, wrap=True)
        self.running = False
        self.after_id = None
        self.shown = {}            # (x, y) -> pašlaik uzzīmētā krāsa
        self.history = deque(maxlen=300)
        self.seen = {}             # stāvokļa hash -> paaudze (stabilizācijas noteikšanai)
        self.pattern = None
        self.notice = ""

        self.var_speed = tk.IntVar(value=12)
        self.var_wrap = tk.BooleanVar(value=True)
        self.var_age = tk.BooleanVar(value=True)
        self.var_teams = tk.BooleanVar(value=False)
        self.var_team = tk.IntVar(value=0)
        self.var_autostop = tk.BooleanVar(value=True)
        self.var_tool = tk.StringVar(value="draw")
        self.var_rule = tk.StringVar(value=list(RULES)[0])
        self.var_size = tk.StringVar(value=self.size_name)

        self._build()
        self._build_grid()
        self.life.place(PATTERNS["Gospera lielgabals"], 4, 4)
        self.redraw(full=True)

    # -- izkārtojums ---------------------------------------------------------
    def _build(self):
        tk, ttk = self.tk, self.ttk
        style = ttk.Style()
        style.configure(".", font=("Segoe UI", 10), background=PANEL)
        style.configure("Head.TLabel", font=("Segoe UI", 11, "bold"))
        style.configure("Big.TLabel", font=("Segoe UI", 20, "bold"))
        style.configure("Small.TLabel", foreground=INK_2, font=("Segoe UI", 9))

        self.canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0, cursor="crosshair")
        self.canvas.grid(row=0, column=0, padx=(12, 6), pady=12, sticky="n")

        p = ttk.Frame(self.root, padding=(6, 12, 12, 12))
        p.grid(row=0, column=1, sticky="ns")

        stats = ttk.Frame(p)
        stats.pack(fill="x")
        self.lbl_gen = ttk.Label(stats, text="0", style="Big.TLabel")
        self.lbl_gen.grid(row=0, column=0, sticky="w")
        self.lbl_pop = ttk.Label(stats, text="0", style="Big.TLabel")
        self.lbl_pop.grid(row=0, column=1, sticky="w", padx=(24, 0))
        ttk.Label(stats, text="paaudze", style="Small.TLabel").grid(row=1, column=0, sticky="w")
        self.lbl_pop_t = ttk.Label(stats, text="dzīvas šūnas", style="Small.TLabel")
        self.lbl_pop_t.grid(row=1, column=1, sticky="w", padx=(24, 0))
        self.graph = tk.Canvas(p, width=280, height=70, bg="white", highlightthickness=1,
                               highlightbackground="#e7e7e7")
        self.graph.pack(fill="x", pady=(6, 2))
        self.lbl_status = ttk.Label(p, text="", style="Small.TLabel", wraplength=280)
        self.lbl_status.pack(fill="x", pady=(0, 8))

        row = ttk.Frame(p)
        row.pack(fill="x")
        self.btn_run = ttk.Button(row, text="▶ Start", command=self.toggle, width=10)
        self.btn_run.pack(side="left")
        ttk.Button(row, text="Solis", command=self.single_step, width=7).pack(side="left", padx=4)
        ttk.Button(row, text="Nejauši", command=self.randomize, width=8).pack(side="left")
        ttk.Button(row, text="Notīrīt", command=self.clear, width=8).pack(side="left", padx=(4, 0))

        ttk.Label(p, text="Ātrums (paaudzes sekundē)").pack(anchor="w", pady=(10, 0))
        ttk.Scale(p, from_=1, to=60, variable=self.var_speed, orient="horizontal").pack(fill="x")

        ttk.Label(p, text="Noteikumi", style="Head.TLabel").pack(anchor="w", pady=(12, 2))
        self.cb_rule = ttk.Combobox(p, textvariable=self.var_rule, values=list(RULES), width=34)
        self.cb_rule.pack(fill="x")
        self.cb_rule.bind("<<ComboboxSelected>>", self.on_rule)
        self.cb_rule.bind("<Return>", self.on_rule)
        ttk.Label(p, text="Vari ierakstīt savu, piem. B36/S23, un nospiest Enter",
                  style="Small.TLabel").pack(anchor="w")

        ttk.Label(p, text="Rīks", style="Head.TLabel").pack(anchor="w", pady=(12, 2))
        ttk.Radiobutton(p, text="Zīmēt ar peli (labā poga dzēš)", value="draw",
                        variable=self.var_tool, command=self.on_tool).pack(anchor="w")
        ttk.Radiobutton(p, text="Novietot figūru:", value="pattern",
                        variable=self.var_tool, command=self.on_tool).pack(anchor="w")
        self.lst = tk.Listbox(p, height=7, exportselection=False, activestyle="none",
                              font=("Segoe UI", 10), relief="flat", highlightthickness=1,
                              highlightbackground="#e7e7e7", selectbackground="#257de0")
        for name in PATTERNS:
            self.lst.insert("end", name)
        self.lst.pack(fill="x", pady=(2, 0))
        self.lst.bind("<<ListboxSelect>>", self.on_pattern)
        ttk.Label(p, text="Ritenis vai Q - pagriezt figūru", style="Small.TLabel").pack(anchor="w")

        ttk.Label(p, text="Iestatījumi", style="Head.TLabel").pack(anchor="w", pady=(12, 2))
        ttk.Checkbutton(p, text="Torus (malas savienotas)", variable=self.var_wrap,
                        command=self.on_wrap).pack(anchor="w")
        ttk.Checkbutton(p, text="Krāsa pēc šūnas vecuma", variable=self.var_age,
                        command=lambda: self.redraw(full=True)).pack(anchor="w")
        ttk.Checkbutton(p, text="Apturēt, kad nostabilizējas", variable=self.var_autostop).pack(anchor="w")
        ttk.Checkbutton(p, text="Divas komandas (krāsu cīņa)", variable=self.var_teams,
                        command=self.on_teams).pack(anchor="w")
        tf = ttk.Frame(p)
        tf.pack(anchor="w", padx=(22, 0))
        self.rb_a = ttk.Radiobutton(tf, text="zīmēt A (zila)", value=0, variable=self.var_team)
        self.rb_b = ttk.Radiobutton(tf, text="B (oranža)", value=1, variable=self.var_team)
        self.rb_a.pack(side="left")
        self.rb_b.pack(side="left", padx=(6, 0))

        sf = ttk.Frame(p)
        sf.pack(fill="x", pady=(8, 0))
        ttk.Label(sf, text="Režģis").pack(side="left")
        cb = ttk.Combobox(sf, textvariable=self.var_size, values=list(SIZES), width=14, state="readonly")
        cb.pack(side="left", padx=6)
        cb.bind("<<ComboboxSelected>>", self.on_size)

        io = ttk.Frame(p)
        io.pack(fill="x", pady=(10, 0))
        ttk.Button(io, text="Saglabāt…", command=self.save).pack(side="left")
        ttk.Button(io, text="Atvērt…", command=self.load).pack(side="left", padx=4)

        c = self.canvas
        c.bind("<Button-1>", self.on_left)
        c.bind("<B1-Motion>", self.on_left_drag)
        c.bind("<Button-3>", self.on_right)
        c.bind("<B3-Motion>", self.on_right)
        c.bind("<Motion>", self.on_motion)
        c.bind("<Leave>", lambda e: c.delete("ghost"))
        c.bind("<MouseWheel>", self.on_wheel)
        for key, fn in (("<space>", self.toggle), ("n", self.single_step), ("r", self.randomize),
                        ("c", self.clear), ("w", self.toggle_wrap), ("q", self.rotate_pattern),
                        ("<Escape>", self.tool_draw)):
            self.root.bind(key, lambda e, fn=fn: None if self._typing() else fn())
        self.on_teams()

    def _typing(self):
        w = self.root.focus_get()
        return w is not None and w.winfo_class() in ("Entry", "TEntry", "TCombobox")

    def _build_grid(self):
        c, cs = self.canvas, self.cs
        c.delete("all")
        c.config(width=self.life.w * cs, height=self.life.h * cs)
        outline = GRID if cs >= 8 else BG
        self.rects = {}
        for y in range(self.life.h):
            for x in range(self.life.w):
                self.rects[(x, y)] = c.create_rectangle(x * cs, y * cs, (x + 1) * cs, (y + 1) * cs,
                                                        fill=BG, outline=outline)
        self.shown = {}

    # -- zīmēšana ------------------------------------------------------------
    def color(self, team, age):
        if not self.var_teams.get():
            team = 0
        return AGE_COLORS[team][age_bucket(age) if self.var_age.get() else 2]

    def redraw(self, full=False):
        target = {p: self.color(t, a) for p, (t, a) in self.life.cells.items()}
        if full:
            for p in self.shown:
                if p not in target:
                    self.canvas.itemconfig(self.rects[p], fill=BG)
            self.shown = {}
        for p in [p for p in self.shown if p not in target]:
            self.canvas.itemconfig(self.rects[p], fill=BG)
            del self.shown[p]
        for p, col in target.items():
            if self.shown.get(p) != col:
                self.canvas.itemconfig(self.rects[p], fill=col)
                self.shown[p] = col
        self.update_stats()

    def update_stats(self):
        life = self.life
        self.lbl_gen.config(text=f"{life.generation}")
        if self.var_teams.get():
            a, b = life.population(0), life.population(1)
            self.lbl_pop.config(text=f"{a} : {b}")
            self.lbl_pop_t.config(text="dzīvas šūnas A : B")
        else:
            self.lbl_pop.config(text=f"{life.population()}")
            self.lbl_pop_t.config(text="dzīvas šūnas")
        self.lbl_status.config(text=f"Noteikums {life.rule} · {'torus' if life.wrap else 'ar malām'}"
                                    + (f"\n{self.notice}" if self.notice else ""))
        self.draw_graph()

    def draw_graph(self):
        g = self.graph
        g.delete("all")
        if len(self.history) < 2:
            g.create_text(140, 35, text="populācijas grafiks", fill=INK_2, font=("Segoe UI", 9))
            return
        W, H = int(g.winfo_width()) or 280, 70
        top = max(max(a + b, 1) for a, b in self.history)
        n = len(self.history)
        series = [(0, "#257de0")]
        if self.var_teams.get():
            series.append((1, "#f47230"))
        for idx, col in series:
            vals = [h[idx] if self.var_teams.get() else h[0] + h[1] for h in self.history]
            pts = []
            for i, v in enumerate(vals):
                pts += [4 + i * (W - 8) / max(1, self.history.maxlen - 1), H - 4 - v / top * (H - 12)]
            g.create_line(*pts, fill=col, width=2)
        g.create_text(W - 4, 4, text=f"maks. {top}", anchor="ne", fill=INK_2, font=("Segoe UI", 8))
        if n == self.history.maxlen:
            g.create_text(4, 4, text=f"pēdējās {n} paaudzes", anchor="nw", fill=INK_2, font=("Segoe UI", 8))

    # -- simulācija ----------------------------------------------------------
    def toggle(self):
        self.running = not self.running
        self.btn_run.config(text="⏸ Pauze" if self.running else "▶ Start")
        if self.running:
            self.notice = ""
            self.seen.clear()
            self.tick()
        elif self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None

    def tick(self):
        if not self.running:
            return
        self.single_step()
        self.after_id = self.root.after(max(1, int(1000 / max(1, self.var_speed.get()))), self.tick)

    def single_step(self):
        self.life.step()
        self.history.append((self.life.population(0), self.life.population(1)))
        self.check_stable()
        self.redraw()

    def check_stable(self):
        life = self.life
        if not life.cells:
            self.notice = f"Visas šūnas izmirušas ({life.generation}. paaudzē)."
            self.stop_if_auto()
            return
        key = hash(frozenset(life.cells))
        prev = self.seen.get(key)
        if prev is not None:
            period = life.generation - prev
            kind = "nekustīgs" if period == 1 else f"atkārtojas ik pēc {period} paaudzēm"
            self.notice = f"Nostabilizējies: {kind} (kopš {prev}. paaudzes)."
            self.stop_if_auto()
        self.seen[key] = life.generation
        if len(self.seen) > 200:  # atceras tikai pēdējos stāvokļus
            for k in list(self.seen)[:100]:
                del self.seen[k]

    def stop_if_auto(self):
        if self.running and self.var_autostop.get():
            self.toggle()

    def reset_tracking(self):
        self.life.generation = 0
        self.history.clear()
        self.seen.clear()
        self.notice = ""

    def randomize(self):
        self.life.randomize(0.25, self.var_teams.get())
        self.reset_tracking()
        self.redraw()

    def clear(self):
        self.life.clear()
        self.reset_tracking()
        self.redraw()

    # -- notikumi ------------------------------------------------------------
    def cell_at(self, e):
        return e.x // self.cs, e.y // self.cs

    def team(self):
        return self.var_team.get() if self.var_teams.get() else 0

    def on_left(self, e):
        x, y = self.cell_at(e)
        if self.var_tool.get() == "pattern" and self.pattern:
            w = max(px for px, _ in self.pattern) + 1
            h = max(py for _, py in self.pattern) + 1
            pat = {p: self.team() for p in self.pattern}  # figūra iegūst izvēlētās komandas krāsu
            self.life.place(pat, x - w // 2, y - h // 2)
        else:
            self.life.set(x, y, self.team())
        self.redraw()

    def on_left_drag(self, e):
        if self.var_tool.get() == "draw":
            self.on_left(e)

    def on_right(self, e):
        self.life.remove(*self.cell_at(e))
        self.redraw()

    def on_motion(self, e):
        c = self.canvas
        c.delete("ghost")
        if self.var_tool.get() != "pattern" or not self.pattern:
            return
        x, y = self.cell_at(e)
        w = max(px for px, _ in self.pattern) + 1
        h = max(py for _, py in self.pattern) + 1
        cs = self.cs
        for px, py in self.pattern:
            gx, gy = x - w // 2 + px, y - h // 2 + py
            c.create_rectangle(gx * cs + 1, gy * cs + 1, (gx + 1) * cs - 1, (gy + 1) * cs - 1,
                               outline="#ffffff", width=1, tags="ghost")

    def on_wheel(self, e):
        self.rotate_pattern()
        self.on_motion(e)

    def rotate_pattern(self):
        if self.pattern:
            self.pattern = rotate(self.pattern)

    def on_pattern(self, _=None):
        sel = self.lst.curselection()
        if sel:
            self.pattern = dict(PATTERNS[self.lst.get(sel[0])])
            self.var_tool.set("pattern")

    def on_tool(self):
        if self.var_tool.get() == "pattern" and not self.lst.curselection():
            self.lst.selection_set(0)
            self.on_pattern()
        if self.var_tool.get() == "draw":
            self.canvas.delete("ghost")

    def tool_draw(self):
        self.var_tool.set("draw")
        self.on_tool()

    def on_rule(self, _=None):
        text = self.var_rule.get()
        try:
            self.life.set_rule(RULES.get(text, text))
            self.notice = ""
            self.seen.clear()
        except ValueError as err:
            self.notice = f"Kļūda: {err}"
        self.update_stats()
        self.root.focus_set()

    def on_wrap(self):
        self.life.wrap = self.var_wrap.get()
        self.seen.clear()
        self.update_stats()

    def toggle_wrap(self):
        self.var_wrap.set(not self.var_wrap.get())
        self.on_wrap()

    def on_teams(self):
        state = "normal" if self.var_teams.get() else "disabled"
        self.rb_a.config(state=state)
        self.rb_b.config(state=state)
        self.redraw(full=True)

    def on_size(self, _=None):
        name = self.var_size.get()
        w, h, self.cs = SIZES[name]
        self.life.resize(w, h)
        self._build_grid()
        self.redraw(full=True)
        self.root.focus_set()

    def save(self):
        from tkinter import filedialog
        path = filedialog.asksaveasfilename(defaultextension=".cells",
                                            filetypes=[("Life figūra", "*.cells"), ("Visi faili", "*.*")])
        if path:
            pat = {p: t for p, (t, _) in self.life.cells.items()}
            Path(path).write_text(to_cells(pat), encoding="utf-8")
            self.notice = f"Saglabāts: {Path(path).name}"
            self.update_stats()

    def load(self):
        from tkinter import filedialog, messagebox
        path = filedialog.askopenfilename(filetypes=[("Life figūra", "*.cells"), ("Visi faili", "*.*")])
        if not path:
            return
        try:
            pat = parse_cells(Path(path).read_text(encoding="utf-8"))
        except (OSError, UnicodeError) as err:
            messagebox.showerror("Neizdevās atvērt", str(err))
            return
        if any(t for t in pat.values()):
            self.var_teams.set(True)
            self.on_teams()
        self.life.clear()
        if pat:
            w = max(x for x, _ in pat) + 1
            h = max(y for _, y in pat) + 1
            self.life.place(pat, (self.life.w - w) // 2, (self.life.h - h) // 2)
        self.reset_tracking()
        self.notice = f"Atvērts: {Path(path).name} ({len(pat)} šūnas)"
        self.redraw()


# ---------------------------------------------------------------------------
# Pārbaude bez loga
# ---------------------------------------------------------------------------
def run_tests():
    def shape(life):
        xs = min(x for x, _ in life.cells)
        ys = min(y for _, y in life.cells)
        return frozenset((x - xs, y - ys) for x, y in life.cells), (xs, ys)

    checks = []

    def check(name, ok):
        checks.append(ok)
        print(f"  {'OK ' if ok else 'KĻŪDA'}  {name}")

    life = Life(20, 20)
    life.place(PATTERNS["Mirgotājs"], 5, 5)
    life.step()
    check("mirgotājs kļūst vertikāls", set(life.cells) == {(6, 4), (6, 5), (6, 6)})
    life.step()
    check("mirgotājs atgriežas pēc 2 paaudzēm", set(life.cells) == {(5, 5), (6, 5), (7, 5)})

    life = Life(20, 20)
    life.place(_p("OO", "OO"), 3, 3)
    before = set(life.cells)
    life.step()
    check("kvadrāts nemainās", set(life.cells) == before)

    life = Life(30, 30)
    life.place(PATTERNS["Glider (lidonis)"], 2, 2)
    s0, p0 = shape(life)
    for _ in range(4):
        life.step()
    s4, p4 = shape(life)
    check("glider pēc 4 paaudzēm pārvietojas par (1, 1)", s0 == s4 and (p4[0] - p0[0], p4[1] - p0[1]) == (1, 1))

    life = Life(10, 10, wrap=True)
    life.place(PATTERNS["Glider (lidonis)"], 2, 2)
    start = set(life.cells)
    for _ in range(40):
        life.step()
    check("torusā glider pēc 40 paaudzēm atgriežas sākumā", set(life.cells) == start)

    life = Life(5, 5, wrap=False)
    life.place(PATTERNS["Mirgotājs"], 0, 0)
    life.step()
    check("bez torusa mirgotājs stūrī apgriežas pie malas", set(life.cells) == {(1, 0), (1, 1)})

    life = Life(50, 25, wrap=False)
    life.place(PATTERNS["Pulsārs (periods 3)"], 10, 5)
    start = set(life.cells)
    life.step()
    changed = set(life.cells) != start
    life.step()
    life.step()
    check("pulsārs: 48 šūnas, periods 3", len(start) == 48 and changed and set(life.cells) == start)

    life = Life(80, 40, wrap=False)
    life.place(PATTERNS["Gospera lielgabals"], 1, 1)
    for _ in range(30):
        life.step()
    check("Gospera lielgabals: 36 šūnas + 1 glider (5) pēc 30 paaudzēm", life.population() == 41)

    life = Life(40, 40, wrap=False)
    life.place(PATTERNS["Diehard (izmirst pēc 130)"], 15, 15)
    for _ in range(129):
        life.step()
    alive_129 = life.population()
    life.step()
    check("diehard izmirst tieši 130. paaudzē", alive_129 > 0 and life.population() == 0)

    life = Life(60, 60, wrap=False, rule="B36/S23")
    life.place(PATTERNS["Replikators (HighLife)"], 28, 28)
    for _ in range(12):
        life.step()
    check("HighLife replikators pēc 12 paaudzēm ir divos eksemplāros", life.population() == 24)

    life = Life(9, 9)
    life.set(3, 3, 1)   # 3 vecāki ap tukšo šūnu (4, 4): 2 no komandas B, 1 no A
    life.set(5, 3, 1)
    life.set(4, 5, 0)
    life.step()
    check("divas komandas: jaunā šūna iegūst vairākuma (B) krāsu", life.cells.get((4, 4), (None,))[0] == 1)

    try:
        parse_rule("B3S23")
        bad = False
    except ValueError:
        bad = True
    check("nepareizs noteikums tiek noraidīts", bad and parse_rule("b36/s23")[0] == {3, 6})

    pat = {(0, 0): 0, (2, 0): 1, (1, 2): 0}
    check(".cells saglabāšana un ielāde (ar komandām)", parse_cells(to_cells(pat)) == pat)
    check("pagriešana 4 reizes atgriež sākuma figūru",
          rotate(rotate(rotate(rotate(PATTERNS["Zīle (acorn)"])))) == PATTERNS["Zīle (acorn)"])

    print(f"\n{sum(checks)}/{len(checks)} pārbaudes izietas")
    return 0 if all(checks) else 1


def main():
    ap = argparse.ArgumentParser(description="Game of Life — Valters Kudiņš")
    ap.add_argument("--test", action="store_true", help="pārbaudīt noteikumus bez loga")
    args = ap.parse_args()
    if args.test:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(errors="replace")
        return run_tests()
    import tkinter as tk
    root = tk.Tk()
    App(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
