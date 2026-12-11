"""Viena studenta čūska: izvēlies aģentu (tā iemācīto Q tabulu) un karti, un skaties, kā čūska spēlē.

Aģenti ir tie paši, ko atrod turnīrs (snake/<mape>/agent.py un snake/<mape>/<mape>/agent.py),
kartes ir kopīgās kartes no maps/ un studentu pašu karte.txt.

  * laukums ar čūsku, ābolu un (pēc izvēles) siltumkarti, kur čūska šajā spēlē gājusi;
  * ātruma maiņa, pauze un gājiens pa vienam;
  * nāves iemesls: siena, ķermenis, bads (riņķošana), uzvara vai aģenta kļūda;
  * turnīra 20 spēles (seed 42–61) izvēlētajā kartē kā stabiņi; klikšķis uz stabiņa atskaņo to spēli.

Palaišana: python singleplayer.py
"""
import sys
import time
import tkinter as tk
from collections import Counter
from pathlib import Path
from tkinter import ttk

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from snake_env import ACTIONS, SEED, SnakeEnv, is_deadly, load_map, map_names, next_cell  # noqa: E402
from tournament import GAMES_PER_MAP, MAX_STEPS, MOVE_LIMIT, agent_paths, load_agent  # noqa: E402

ACTION_NAMES = {0: "taisni", 1: "pa labi", 2: "pa kreisi"}
SPEEDS = (1, 2, 5, 10, 20, 40, 80, 150, 300, 600, 1200)   # soļi sekundē
FRAME_MS = 16

# Krāsas
BG = "#1e2329"
PANEL = "#262c33"
TEXT = "#e6e9ee"
MUTED = "#8b96a3"
GRID = "#2b323a"
FLOOR = "#232a31"
WALL = "#55606c"
APPLE = "#e5484d"
LEAF = "#46a758"
GOOD = "#46a758"
BAD = "#e5484d"
GOLD = "#f5b942"

REASON_COLORS = {"uzvara": GOOD, "siena": BAD, "ķermenis": "#f76b15", "bads": "#a77ee0"}


# ---------------------------------------------------------------------------
# Aģenti, kartes un spēle (kopīgi ar race.py)
# ---------------------------------------------------------------------------
class AgentInfo:
    """Aģenta mape un nosaukums. Funkciju act ielādē ar load(), katru reizi jaunu moduļa kopiju."""

    def __init__(self, path, agent_name):
        self.path = path
        self.agent_name = agent_name                     # AGENT_NAME no agent.py
        self.folder = path.parent.relative_to(ROOT).as_posix()
        # Rādām studenta mapes vārdu: AGENT_NAME ne vienmēr satur vārdu
        self.name = path.parent.name.replace("_", " ").title()
        self.loads = 0

    @property
    def label(self):
        return f"{self.name} — {self.agent_name} ({self.folder})"

    def load(self):
        self.loads += 1
        return load_agent(self.path, suffix=f"_gui{self.loads}")[1]


def find_agents():
    """Visi aģenti, kurus izdodas ielādēt. Kļūdainos izlaiž un izdrukā iemeslu."""
    agents = []
    for path in agent_paths():
        try:
            name, _ = load_agent(path, suffix="_probe")
        except Exception as exc:
            print(f"[IZLAISTS] {path.parent.name}: {type(exc).__name__}: {exc}")
            continue
        agents.append(AgentInfo(path, name))
    return agents


def map_options():
    """{etiķete: kartes nosaukums SnakeEnv}: kopīgās kartes un katra studenta karte.txt."""
    options = {name: name for name in map_names()}
    for path in sorted(ROOT.glob("*/karte.txt")) + sorted(ROOT.glob("*/*/karte.txt")):
        # load_map lasa MAPS_DIR / "<nosaukums>.txt"; absolūts ceļš šajā savienojumā paliek absolūts
        key = str(path.with_suffix(""))
        try:
            load_map(key)
        except Exception as exc:
            print(f"[KARTE IZLAISTA] {path.relative_to(ROOT)}: {exc}")
            continue
        options[f"karte ({path.parent.relative_to(ROOT).as_posix()})"] = key
    return options


class Game:
    """Viena aģenta spēle pēc turnīra noteikumiem, ar nāves iemeslu un apmeklētajām šūnām."""

    def __init__(self, act, map_key, seed):
        self.act = act
        self.env = SnakeEnv(map_key, seed)
        self.seed = seed
        self.steps = 0
        self.reason = None          # None, kamēr spēle turpinās
        self.last_action = None
        self.ate = False            # vai pēdējā solī apēda ābolu
        self.visits = Counter({self.env.snake[0]: 1})

    @property
    def done(self):
        return self.reason is not None

    @property
    def score(self):
        return self.env.score

    def step(self):
        if self.done:
            return
        env = self.env
        view = env.view()
        started = time.perf_counter()
        try:
            action = self.act(view)
        except Exception as exc:
            self.reason = f"kļūda: {type(exc).__name__}"
            return
        if time.perf_counter() - started > MOVE_LIMIT:
            self.reason = "pārsniegts laiks"
            return
        if action not in ACTIONS:
            self.reason = "nederīga darbība"
            return
        score, cell = env.score, next_cell(view, action)
        done = env.step(action)[2]
        self.steps += 1
        self.last_action = action
        self.ate = env.score > score
        self.visits[env.snake[0]] += 1
        if done:
            if env.food is None:
                self.reason = "uzvara"
            elif is_deadly(view, cell):
                r, c = cell
                inside = 0 <= r < view.height and 0 <= c < view.width
                self.reason = "siena" if not inside or cell in view.walls else "ķermenis"
            else:
                self.reason = "bads"
        elif self.steps >= MAX_STEPS:
            self.reason = "soļu limits"


def reason_color(reason):
    return REASON_COLORS.get(reason, BAD)


def apply_style(root):
    """Tumšs ttk stils (kopīgs ar race.py)."""
    style = ttk.Style(root)
    style.theme_use("clam")
    field = "#323a43"
    style.configure(".", background=PANEL, foreground=TEXT, fieldbackground=field, troughcolor=FLOOR,
                    bordercolor=GRID, lightcolor=PANEL, darkcolor=PANEL, arrowcolor=TEXT)
    style.configure("TLabel", background=PANEL, foreground=TEXT)
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Big.TLabel", font=("Segoe UI", 22, "bold"))
    style.configure("TCheckbutton", background=PANEL, foreground=TEXT, indicatorbackground=field,
                    indicatorforeground=TEXT)
    style.map("TCheckbutton", background=[("active", PANEL)])
    style.configure("TButton", background=field, foreground=TEXT, padding=(8, 4))
    style.map("TButton", background=[("active", "#3d4752")])
    for widget in ("TCombobox", "TSpinbox"):
        style.configure(widget, fieldbackground=field, foreground=TEXT, background=field,
                        selectbackground=field, selectforeground=TEXT)
        style.map(widget, fieldbackground=[("readonly", field), ("disabled", PANEL)],
                  foreground=[("disabled", MUTED)], selectbackground=[("readonly", field)],
                  selectforeground=[("readonly", TEXT)])
    style.configure("Horizontal.TScale", background=MUTED)
    root.option_add("*TCombobox*Listbox.background", field)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", "#3d4752")


# ---------------------------------------------------------------------------
# Laukuma zīmēšana (kopīga ar race.py)
# ---------------------------------------------------------------------------
def mix(color_a, color_b, t):
    """Krāsa starp a un b, t no 0 līdz 1."""
    a = [int(color_a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(color_b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def draw_floor(canvas, x0, y0, cell, env, tag):
    """Statiskā daļa: grīda un sienas."""
    h, w = env.height, env.width
    canvas.create_rectangle(x0, y0, x0 + w * cell, y0 + h * cell, fill=FLOOR, outline=GRID, tags=tag)
    if cell >= 8:
        for r in range(1, h):
            canvas.create_line(x0, y0 + r * cell, x0 + w * cell, y0 + r * cell, fill=GRID, tags=tag)
        for c in range(1, w):
            canvas.create_line(x0 + c * cell, y0, x0 + c * cell, y0 + h * cell, fill=GRID, tags=tag)
    for r, c in env.walls:
        canvas.create_rectangle(x0 + c * cell, y0 + r * cell, x0 + (c + 1) * cell, y0 + (r + 1) * cell,
                                fill=WALL, outline=mix(WALL, FLOOR, 0.4), tags=tag)


def draw_heat(canvas, x0, y0, cell, visits, color, tag):
    """Cik reizes galva bijusi katrā šūnā: jo vairāk, jo spilgtāk."""
    if not visits:
        return
    top = max(visits.values())
    for (r, c), n in visits.items():
        t = 0.15 + 0.6 * (n / top) ** 0.5
        canvas.create_rectangle(x0 + c * cell, y0 + r * cell, x0 + (c + 1) * cell, y0 + (r + 1) * cell,
                                fill=mix(FLOOR, color, t), outline="", tags=tag)


def draw_snake(canvas, x0, y0, cell, env, color, tag, dead=False):
    """Mainīgā daļa: ābols un čūska ar acīm galvā."""
    if env.food:
        r, c = env.food
        m = max(1, cell // 7)
        canvas.create_oval(x0 + c * cell + m, y0 + r * cell + m + cell // 10,
                           x0 + (c + 1) * cell - m, y0 + (r + 1) * cell - m, fill=APPLE, outline="", tags=tag)
        if cell >= 10:
            canvas.create_oval(x0 + c * cell + cell // 2, y0 + r * cell + 1,
                               x0 + c * cell + cell * 3 // 4, y0 + r * cell + cell // 3,
                               fill=LEAF, outline="", tags=tag)
    body = env.snake
    n = len(body)
    head_color = mix(color, "#ffffff", 0.25)
    tail_color = mix(color, FLOOR, 0.55)
    if dead:
        head_color, tail_color = mix(head_color, "#777777", 0.6), mix(tail_color, "#555555", 0.6)
    pad = max(1, cell // 10)
    for i in range(n - 1, -1, -1):
        r, c = body[i]
        fill = head_color if i == 0 else mix(color, tail_color, i / max(1, n - 1))
        p = 0 if i == 0 else pad
        canvas.create_rectangle(x0 + c * cell + p, y0 + r * cell + p,
                                x0 + (c + 1) * cell - p, y0 + (r + 1) * cell - p,
                                fill=fill, outline="", tags=tag)
        if i > 0:   # savienojums ar iepriekšējo posmu, lai ķermenis izskatās vienots
            pr, pc = body[i - 1]
            ax, ay = x0 + (min(c, pc)) * cell + p, y0 + (min(r, pr)) * cell + p
            bx, by = x0 + (max(c, pc) + 1) * cell - p, y0 + (max(r, pr) + 1) * cell - p
            if abs(pr - r) + abs(pc - c) == 1:
                canvas.create_rectangle(ax, ay, bx, by, fill=fill, outline="", tags=tag)
    if cell >= 10 and n:
        r, c = body[0]
        dr, dc = ((-1, 0), (0, 1), (1, 0), (0, -1))[env.direction]
        cx, cy = x0 + c * cell + cell / 2, y0 + r * cell + cell / 2
        for side in (-1, 1):
            ex = cx + dc * cell * 0.18 + (-dr) * side * cell * 0.22
            ey = cy + dr * cell * 0.18 + dc * side * cell * 0.22
            e = max(1.5, cell * 0.1)
            canvas.create_oval(ex - e, ey - e, ex + e, ey + e, fill="#111111", outline="", tags=tag)


# ---------------------------------------------------------------------------
# Logs
# ---------------------------------------------------------------------------
class SinglePlayer:
    SNAKE_COLOR = "#3fb6a8"
    CHART_H = 170

    def __init__(self, root):
        self.root = root
        root.title("Čūska — viena studenta aģents")
        root.configure(bg=BG)
        self.agents = find_agents()
        self.maps = map_options()
        if not self.agents:
            raise SystemExit("Nav atrasts neviens aģents (snake/<mape>/agent.py)")

        self.act = None             # aģents dzīvajai spēlei
        self.game = None
        self.running = False
        self.step_budget = 0.0
        self.last_frame = time.perf_counter()
        self.flash = 0              # kadri, kamēr laukums mirdz pēc ābola
        self.results = {}           # seed -> (āboli, iemesls) turnīra spēlēm šajā kartē
        self.results_job = None     # turnīra spēļu aprēķina stāvoklis
        self.history = []           # (seed, āboli) dzīvajā logā nospēlētajām spēlēm

        self._build_ui()
        self.select_agent()
        self.root.after(FRAME_MS, self.tick)

    # --- saskarne -----------------------------------------------------------
    def _build_ui(self):
        apply_style(self.root)

        self.board = tk.Canvas(self.root, bg=BG, highlightthickness=0, width=560, height=560)
        self.board.grid(row=0, column=0, padx=16, pady=16, sticky="n")

        side = ttk.Frame(self.root, padding=14)
        side.grid(row=0, column=1, sticky="ns", padx=(0, 16), pady=16)

        ttk.Label(side, text="Students (aģents)", style="Muted.TLabel").grid(row=0, column=0, columnspan=4, sticky="w")
        self.agent_var = tk.StringVar(value=self.agents[0].label)
        box = ttk.Combobox(side, textvariable=self.agent_var, state="readonly", width=40,
                           values=[a.label for a in self.agents])
        box.grid(row=1, column=0, columnspan=4, sticky="we", pady=(0, 8))
        box.bind("<<ComboboxSelected>>", lambda e: self.select_agent())

        ttk.Label(side, text="Karte", style="Muted.TLabel").grid(row=2, column=0, columnspan=2, sticky="w")
        ttk.Label(side, text="Spēle (seed)", style="Muted.TLabel").grid(row=2, column=2, columnspan=2, sticky="w")
        self.map_var = tk.StringVar(value=next(iter(self.maps)))
        box = ttk.Combobox(side, textvariable=self.map_var, state="readonly", width=24, values=list(self.maps))
        box.grid(row=3, column=0, columnspan=2, sticky="we", pady=(0, 8))
        box.bind("<<ComboboxSelected>>", lambda e: self.select_map())
        self.seed_var = tk.IntVar(value=SEED)
        spin = ttk.Spinbox(side, from_=0, to=99999, textvariable=self.seed_var, width=8,
                           command=self.new_game)
        spin.grid(row=3, column=2, columnspan=2, sticky="we", pady=(0, 8), padx=(8, 0))
        spin.bind("<Return>", lambda e: self.new_game())

        ttk.Label(side, text="Ātrums", style="Muted.TLabel").grid(row=4, column=0, sticky="w")
        self.speed_label = ttk.Label(side, text="", style="Muted.TLabel")
        self.speed_label.grid(row=4, column=1, columnspan=3, sticky="e")
        self.speed_var = tk.IntVar(value=4)
        ttk.Scale(side, from_=0, to=len(SPEEDS) - 1, variable=self.speed_var, orient="horizontal",
                  command=lambda v: self.speed_var.set(round(float(v)))).grid(
            row=5, column=0, columnspan=4, sticky="we", pady=(0, 8))

        buttons = ttk.Frame(side)
        buttons.grid(row=6, column=0, columnspan=4, sticky="we", pady=(0, 6))
        self.play_btn = ttk.Button(buttons, text="▶ Sākt", command=self.toggle, width=10)
        self.play_btn.pack(side="left")
        ttk.Button(buttons, text="Solis", command=self.single_step, width=6).pack(side="left", padx=4)
        ttk.Button(buttons, text="No sākuma", command=self.new_game, width=10).pack(side="left")
        ttk.Button(buttons, text="Nākamā ▸", command=self.next_game, width=9).pack(side="left", padx=(4, 0))

        self.auto_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(side, text="Pēc nāves sākt nākamo spēli", variable=self.auto_var).grid(
            row=7, column=0, columnspan=4, sticky="w")
        self.heat_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(side, text="Siltumkarte: kur galva bijusi šajā spēlē", variable=self.heat_var,
                        command=self.redraw).grid(row=8, column=0, columnspan=4, sticky="w", pady=(0, 10))

        stats = ttk.Frame(side)
        stats.grid(row=9, column=0, columnspan=4, sticky="we")
        self.stat_vars = {}
        for i, (key, title) in enumerate((("score", "Āboli"), ("length", "Garums"), ("steps", "Soļi"),
                                          ("hunger", "Bez ābola"), ("action", "Gājiens"), ("state", "Stāvoklis"))):
            ttk.Label(stats, text=title, style="Muted.TLabel").grid(row=(i // 3) * 2, column=i % 3, sticky="w",
                                                                   padx=(0, 18))
            var = tk.StringVar(value="–")
            style_name = "Big.TLabel" if i < 3 else "TLabel"
            lbl = ttk.Label(stats, textvariable=var, style=style_name)
            lbl.grid(row=(i // 3) * 2 + 1, column=i % 3, sticky="w", padx=(0, 18), pady=(0, 6))
            self.stat_vars[key] = var
            if key == "state":
                self.state_label = lbl

        ttk.Label(side, text=f"Turnīra spēles šajā kartē (seed {SEED}–{SEED + GAMES_PER_MAP - 1})",
                  style="Muted.TLabel").grid(row=10, column=0, columnspan=4, sticky="w", pady=(10, 2))
        self.chart = tk.Canvas(side, bg=PANEL, highlightthickness=0, width=360, height=self.CHART_H)
        self.chart.grid(row=11, column=0, columnspan=4, sticky="we")
        self.chart.bind("<Button-1>", self.chart_click)
        self.chart_note = ttk.Label(side, text="", style="Muted.TLabel", wraplength=360, justify="left")
        self.chart_note.grid(row=12, column=0, columnspan=4, sticky="w")

        self.root.bind("<space>", lambda e: self.toggle())
        self.root.bind("<Right>", lambda e: self.single_step())
        self.root.bind("<Up>", lambda e: self.speed_var.set(min(len(SPEEDS) - 1, self.speed_var.get() + 1)))
        self.root.bind("<Down>", lambda e: self.speed_var.set(max(0, self.speed_var.get() - 1)))

    # --- izvēles -----------------------------------------------------------
    @property
    def agent(self):
        return next(a for a in self.agents if a.label == self.agent_var.get())

    def select_agent(self):
        self.root.config(cursor="watch")
        self.root.update_idletasks()
        try:
            self.act = self.agent.load()
        finally:
            self.root.config(cursor="")
        self.history.clear()
        self.new_game()
        self.start_results()

    def select_map(self):
        self.history.clear()
        self.seed_var.set(SEED)
        self.new_game()
        self.start_results()

    def new_game(self):
        try:
            seed = int(self.seed_var.get())
        except (tk.TclError, ValueError):
            seed = SEED
            self.seed_var.set(seed)
        self.game = Game(self.act, self.maps[self.map_var.get()], seed)
        self.layout_board()
        self.redraw()
        self.draw_chart()

    def next_game(self):
        self.seed_var.set(self.game.seed + 1)
        self.new_game()

    def toggle(self):
        self.running = not self.running
        self.play_btn.config(text="❚❚ Pauze" if self.running else "▶ Sākt")
        self.last_frame = time.perf_counter()
        self.step_budget = 0.0

    def single_step(self):
        if self.running:
            self.toggle()
        self.advance(1)
        self.redraw()

    # --- spēles gaita ------------------------------------------------------
    def advance(self, steps):
        game = self.game
        for _ in range(steps):
            if game.done:
                break
            game.step()
            if game.ate:
                self.flash = 8
        if game.done and not getattr(game, "counted", False):
            game.counted = True
            self.history.append((game.seed, game.score))
            self.draw_chart()

    def tick(self):
        now = time.perf_counter()
        dt, self.last_frame = now - self.last_frame, now
        rate = SPEEDS[self.speed_var.get()]
        self.speed_label.config(text=f"{rate} soļi/s")
        if self.running:
            if self.game.done:
                self.step_budget += dt
                if self.auto_var.get() and self.step_budget > 1.2:   # brīdi parāda nāvi
                    self.next_game()
                    self.step_budget = 0.0
                elif not self.auto_var.get():
                    self.toggle()
            else:
                self.step_budget = min(self.step_budget + dt * rate, rate * 0.1 + 1)
                steps = int(self.step_budget)
                if steps:
                    self.step_budget -= steps
                    self.advance(steps)
            self.redraw()
        elif self.flash:
            self.redraw()
        self.flash = max(0, self.flash - 1)
        self.compute_results_chunk()
        self.root.after(FRAME_MS, self.tick)

    # --- zīmēšana ----------------------------------------------------------
    def layout_board(self):
        env = self.game.env
        self.cell = max(12, min(40, 600 // max(env.height, env.width)))
        w, h = env.width * self.cell, env.height * self.cell
        self.board.config(width=w + 8, height=h + 46)
        self.board.delete("all")
        draw_floor(self.board, 4, 42, self.cell, env, "floor")

    def redraw(self):
        game, env, cv = self.game, self.game.env, self.board
        cv.delete("dyn")
        x0, y0, cell = 4, 42, self.cell
        w, h = env.width * cell, env.height * cell
        if self.heat_var.get():
            draw_heat(cv, x0, y0, cell, game.visits, GOLD, "dyn")
        draw_snake(cv, x0, y0, cell, env, self.SNAKE_COLOR, "dyn", dead=game.done and game.reason != "uzvara")
        if self.flash:
            cv.create_rectangle(x0 - 2, y0 - 2, x0 + w + 2, y0 + h + 2, outline=mix(PANEL, GOOD, self.flash / 8),
                                width=4, tags="dyn")
        cv.create_text(x0, 18, anchor="w", text=f"{self.agent.name} · {self.agent.agent_name}", fill=TEXT,
                       font=("Segoe UI", 15, "bold"), tags="dyn")
        cv.create_text(x0 + w, 18, anchor="e", text=f"{self.map_var.get()} · seed {game.seed}", fill=MUTED,
                       font=("Segoe UI", 11), tags="dyn")
        if game.done:
            color = reason_color(game.reason)
            cv.create_rectangle(x0 + w / 2 - 150, y0 + h / 2 - 38, x0 + w / 2 + 150, y0 + h / 2 + 38,
                                fill=BG, outline=color, width=2, stipple="gray75", tags="dyn")
            title = "Uzvara! Laukums pilns" if game.reason == "uzvara" else f"Beigas: {game.reason}"
            cv.create_text(x0 + w / 2, y0 + h / 2 - 12, text=title, fill=color, font=("Segoe UI", 15, "bold"),
                           tags="dyn")
            cv.create_text(x0 + w / 2, y0 + h / 2 + 16, text=f"{game.score} āboli, {game.steps} soļi", fill=TEXT,
                           font=("Segoe UI", 12), tags="dyn")

        limit = len(env.free)
        self.stat_vars["score"].set(str(game.score))
        self.stat_vars["length"].set(str(len(env.snake)))
        self.stat_vars["steps"].set(str(game.steps))
        self.stat_vars["hunger"].set(f"{env.hunger} / {limit}")
        self.stat_vars["action"].set(ACTION_NAMES.get(game.last_action, "–"))
        self.stat_vars["state"].set(game.reason or ("spēlē" if self.running else "pauze"))

    # --- turnīra spēles kartē ---------------------------------------------
    def start_results(self):
        """Izspēlē 20 turnīra spēles pa daļām (lai logs nesastingst), ar atsevišķu aģenta kopiju."""
        self.results = {}
        self.results_job = {"act": None, "map": self.maps[self.map_var.get()], "seed": SEED, "game": None,
                            "agent": self.agent}
        self.draw_chart()

    def compute_results_chunk(self, budget=0.012):
        job = self.results_job
        if not job:
            return
        if job["act"] is None:
            job["act"] = job["agent"].load()
            return
        deadline = time.perf_counter() + budget
        while time.perf_counter() < deadline:
            if job["game"] is None:
                job["game"] = Game(job["act"], job["map"], job["seed"])
            game = job["game"]
            for _ in range(200):
                game.step()
                if game.done:
                    break
            if game.done:
                self.results[game.seed] = (game.score, game.reason)
                job["seed"] += 1
                job["game"] = None
                self.draw_chart()
                if job["seed"] >= SEED + GAMES_PER_MAP:
                    self.results_job = None
                    return

    def draw_chart(self):
        cv = self.chart
        cv.delete("all")
        width, height = int(cv["width"]), self.CHART_H
        left, bottom, top = 28, height - 22, 30
        seeds = range(SEED, SEED + GAMES_PER_MAP)
        top_score = max([s for s, _ in self.results.values()] + [g for _, g in self.history] + [5])
        bar_w = (width - left - 4) / GAMES_PER_MAP
        for frac in (0, 0.5, 1):
            y = bottom - (bottom - top) * frac
            cv.create_line(left, y, width, y, fill=GRID)
            cv.create_text(left - 4, y, anchor="e", text=f"{top_score * frac:.0f}", fill=MUTED, font=("Segoe UI", 8))
        for i, seed in enumerate(seeds):
            x = left + i * bar_w
            if i % 5 == 0 or i == GAMES_PER_MAP - 1:
                cv.create_text(x + bar_w / 2, bottom + 10, text=str(seed), fill=MUTED, font=("Segoe UI", 8))
            if seed not in self.results:
                continue
            score, reason = self.results[seed]
            y = bottom - (bottom - top) * score / top_score
            current = self.game and self.game.seed == seed
            cv.create_rectangle(x + 2, y, x + bar_w - 2, bottom, outline=GOLD if current else "",
                                width=2, fill=mix(PANEL, reason_color(reason), 0.85))
        if self.results:
            mean = sum(s for s, _ in self.results.values()) / len(self.results)
            y = bottom - (bottom - top) * mean / top_score
            cv.create_line(left, y, width, y, fill=GOLD, dash=(4, 3))
            cv.create_text(width - 2, y - 7, anchor="e", text=f"vidēji {mean:.1f}", fill=GOLD, font=("Segoe UI", 9))
        counts = Counter(r for _, r in self.results.values())
        x = left
        for reason, count in counts.most_common():
            cv.create_rectangle(x, 6, x + 10, 16, fill=mix(PANEL, reason_color(reason), 0.85), outline="")
            item = cv.create_text(x + 14, 11, anchor="w", text=f"{reason} {count}", fill=MUTED,
                                  font=("Segoe UI", 9))
            x = cv.bbox(item)[2] + 12
        done = len(self.results)
        if done < GAMES_PER_MAP:
            note = f"Aprēķina… {done}/{GAMES_PER_MAP}"
        else:
            note = "Krāsa — kāpēc spēle beidzās. Klikšķis uz stabiņa atskaņo to spēli."
        if self.history:
            last = ", ".join(f"{s}: {g}" for s, g in self.history[-6:])
            note += f"\nŠeit noskatītās (seed: āboli): {last}"
        self.chart_note.config(text=note)

    def chart_click(self, event):
        left, width = 28, int(self.chart["width"])
        i = int((event.x - left) // ((width - left - 4) / GAMES_PER_MAP))
        if 0 <= i < GAMES_PER_MAP:
            self.seed_var.set(SEED + i)
            self.new_game()
            self.draw_chart()
            if not self.running:
                self.toggle()


def main():
    root = tk.Tk()
    SinglePlayer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
