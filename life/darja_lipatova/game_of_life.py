import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import random
import json

# --- KONSTANTES UN KONFIGURĀCIJA ---
CELL_SIZE = 14
GRID_WIDTH = 58
GRID_HEIGHT = 40

# 0 = tukša šūna
# Pozitīvi skaitļi (1, 2, 3...) = 1. spēlētājs (vērtība = šūnas vecums paaudzēs)
# Negatīvi skaitļi (-1, -2, -3...) = 2. spēlētājs (|vērtība| = šūnas vecums paaudzēs)

PATTERNS = {
    "Viena šūna": [(0, 0)],
    "Planieris (Glider)": [(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)],
    "LWSS": [
        (0, 1), (0, 4), (1, 0), (2, 0), (2, 4),
        (3, 0), (3, 1), (3, 2), (3, 3)
    ],
    "Pulsārs (Pulsar)": [
        (-6, -4), (-6, -3), (-6, -2), (-6, 2), (-6, 3), (-6, 4),
        (-4, -6), (-3, -6), (-2, -6), (-4, -1), (-3, -1), (-2, -1),
        (-4, 1), (-3, 1), (-2, 1), (-4, 6), (-3, 6), (-2, 6),
        (-1, -4), (-1, -3), (-1, -2), (-1, 2), (-1, 3), (-1, 4),
        (1, -4), (1, -3), (1, -2), (1, 2), (1, 3), (1, 4),
        (2, -6), (3, -6), (4, -6), (2, -1), (3, -1), (4, -1),
        (2, 1), (3, 1), (4, 1), (2, 6), (3, 6), (4, 6),
        (6, -4), (6, -3), (6, -2), (6, 2), (6, 3), (6, 4)
    ],
    "Gospera lielgabals": [
        (5, 1), (5, 2), (6, 1), (6, 2),
        (5, 11), (6, 11), (7, 11), (4, 12), (8, 12), (3, 13), (9, 13), (3, 14), (9, 14),
        (6, 15), (4, 16), (8, 16), (5, 17), (6, 17), (7, 17), (6, 18),
        (3, 21), (4, 21), (5, 21), (3, 22), (4, 22), (5, 22), (2, 23), (6, 23),
        (1, 25), (2, 25), (6, 25), (7, 25),
        (3, 35), (4, 35), (3, 36), (4, 36)
    ]
}

# B = Birth (dzimšana), S = Survival (izdzīvošana)
RULESETS = {
    "Conway (B3/S23)": {"B": {3}, "S": {2, 3}},
    "HighLife (B36/S23)": {"B": {3, 6}, "S": {2, 3}},
    "Seeds (B2/S)": {"B": {2}, "S": set()},
    "Day & Night (B3678/S34678)": {"B": {3, 6, 7, 8}, "S": {3, 4, 6, 7, 8}},
}

PROGRAM_INFO = (
    "PROGRAMMAS APRAKSTS\n"
    "Šī ir Konveja \"Dzīves spēles\" (Conway's Game of Life) simulācija ar grafisko "
    "saskarni, kas veidota ar Python un Tkinter.Canvas.\n\n"
    "GALVENĀS FUNKCIJAS\n"
    "• Zīmēšana ar peli: kreisais klikšķis/vilkšana liek šūnas vai figūras, "
    "labais klikšķis dzēš šūnas, kursors rāda figūras priekšskatījumu.\n"
    "• Gatavās figūras: viena šūna, planieris, LWSS, pulsārs un Gospera lielgabals.\n"
    "• 2 spēlētāju režīms: divi spēlētāji sacenšas par teritoriju; jauna šūna "
    "pārmanto to spēlētāju, kura kaimiņu ir vairāk.\n"
    "• Noteikumi un vide: pārslēgšanās starp B3/S23, HighLife, Seeds un Day & Night, "
    "kā arī bezgalīgs (toroidāls) laukums.\n"
    "• Stāvokļa saglabāšana: lauku un iestatījumus var saglabāt un ielādēt JSON failā.\n\n"
    "PROGRAMMAS ATTĪSTĪBA\n"
    "1. Posms: pamata režģis, kaimiņu skaitīšana un klasiskie Konveja noteikumi.\n"
    "2. Posms: pievienota interaktīva zīmēšana ar peli, gatavās figūras un ātruma regulēšana.\n"
    "3. Posms: ieviesti alternatīvi noteikumi, toroidālās malas un JSON saglabāšana.\n"
    "4. Posms: pievienots 2 spēlētāju režīms, šūnu vecuma krāsošana un apraksta logs."
)


class GameOfLifeApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Conway's Game of Life — Simulācija")
        self.root.resizable(False, False)

        # Simulācijas pamata stāvoklis
        self.grid = [[0 for _ in range(GRID_WIDTH)] for _ in range(GRID_HEIGHT)]
        self.running = False
        self.generation = 0
        self.speed_ms = 100

        # Papildinājumu iestatījumi
        self.two_players = tk.BooleanVar(value=True)
        self.active_player = tk.IntVar(value=1)
        self.wrap_edges = tk.BooleanVar(value=True)
        self.selected_pattern = tk.StringVar(value="Viena šūna")
        self.selected_rule = tk.StringVar(value="Conway (B3/S23)")

        self._build_ui()
        self.draw_grid()

    def _build_ui(self):
        # Galvenais konteiners
        container = ttk.Frame(self.root, padding=10)
        container.pack(fill=tk.BOTH, expand=True)

        # Grafiskais laukums (Canvas)
        self.canvas = tk.Canvas(
            container,
            width=GRID_WIDTH * CELL_SIZE,
            height=GRID_HEIGHT * CELL_SIZE,
            bg="#121212",
            highlightthickness=1,
            highlightbackground="#3A3A3A"
        )
        self.canvas.pack(side=tk.LEFT, padx=(0, 10))

        # Peles notikumu piesaiste
        self.canvas.bind("<Button-1>", self.on_left_click)
        self.canvas.bind("<B1-Motion>", self.on_left_drag)
        self.canvas.bind("<Button-3>", self.on_right_click)
        self.canvas.bind("<B3-Motion>", self.on_right_click)
        self.canvas.bind("<Motion>", self.on_hover)

        # Labās puses vadības panelis
        panel = ttk.Frame(container, width=270)
        panel.pack(side=tk.RIGHT, fill=tk.Y)

        # Statistika
        stats = ttk.LabelFrame(panel, text="Statistika", padding=8)
        stats.pack(fill=tk.X, pady=(0, 8))

        self.lbl_gen = ttk.Label(stats, text="Paaudze: 0", font=("Arial", 10, "bold"))
        self.lbl_gen.pack(anchor=tk.W)
        self.lbl_p1 = ttk.Label(stats, text="1. spēlētājs (Zaļš): 0", foreground="#00E676")
        self.lbl_p1.pack(anchor=tk.W)
        self.lbl_p2 = ttk.Label(stats, text="2. spēlētājs (Oranžs): 0", foreground="#FF9100")
        self.lbl_p2.pack(anchor=tk.W)

        # Simulācijas vadība
        controls = ttk.LabelFrame(panel, text="Vadība", padding=8)
        controls.pack(fill=tk.X, pady=(0, 8))

        row1 = ttk.Frame(controls)
        row1.pack(fill=tk.X, pady=2)
        self.btn_play = ttk.Button(row1, text="▶ Sākt", command=self.toggle_run)
        self.btn_play.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        ttk.Button(row1, text="⏭ Solis", command=self.step).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 0))

        row2 = ttk.Frame(controls)
        row2.pack(fill=tk.X, pady=2)
        ttk.Button(row2, text="🎲 Nejauši", command=self.randomize).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        ttk.Button(row2, text="🗑 Notīrīt", command=self.clear_grid).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 0))

        ttk.Label(controls, text="Ātrums (aizture ms):").pack(anchor=tk.W, pady=(6, 0))
        ttk.Scale(controls, from_=15, to=500, value=100, command=self.change_speed).pack(fill=tk.X)

        # Spēlētāju režīms
        players_box = ttk.LabelFrame(panel, text="Spēlētāju režīms", padding=8)
        players_box.pack(fill=tk.X, pady=(0, 8))

        ttk.Checkbutton(
            players_box, text="2 spēlētāju režīms",
            variable=self.two_players, command=self.draw_grid
        ).pack(anchor=tk.W)

        p_btns = ttk.Frame(players_box)
        p_btns.pack(fill=tk.X, pady=(4, 0))
        ttk.Radiobutton(p_btns, text="Spēlētājs 1", variable=self.active_player, value=1).pack(side=tk.LEFT, expand=True)
        ttk.Radiobutton(p_btns, text="Spēlētājs 2", variable=self.active_player, value=2).pack(side=tk.LEFT, expand=True)

        # Noteikumi un gatavās figūras
        extra_box = ttk.LabelFrame(panel, text="Noteikumi un figūras", padding=8)
        extra_box.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(extra_box, text="Noteikumu kopums:").pack(anchor=tk.W)
        ttk.Combobox(
            extra_box, textvariable=self.selected_rule,
            values=list(RULESETS.keys()), state="readonly"
        ).pack(fill=tk.X, pady=(2, 6))

        ttk.Label(extra_box, text="Figūra:").pack(anchor=tk.W)
        ttk.Combobox(
            extra_box, textvariable=self.selected_pattern,
            values=list(PATTERNS.keys()), state="readonly"
        ).pack(fill=tk.X, pady=(2, 6))

        ttk.Checkbutton(
            extra_box, text="Bezgalīgs laukums (toroidāls)",
            variable=self.wrap_edges
        ).pack(anchor=tk.W)

        ttk.Label(
            extra_box, text="Kreisais klikšķis: zīmēt | Labais: dzēst",
            font=("Arial", 8), foreground="#777777"
        ).pack(anchor=tk.W, pady=(4, 0))

        # Failu saglabāšana un apraksts
        io_box = ttk.LabelFrame(panel, text="Faili un informācija", padding=8)
        io_box.pack(fill=tk.X)

        io_row = ttk.Frame(io_box)
        io_row.pack(fill=tk.X, pady=(0, 4))
        ttk.Button(io_row, text="💾 Saglabāt", command=self.save_state).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        ttk.Button(io_row, text="📂 Ielādēt", command=self.load_state).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 0))

        ttk.Button(io_box, text="ℹ Apraksts un attīstība", command=self.show_info).pack(fill=tk.X)

    def get_neighbors_info(self, r, c):
        # Saskaita 8 apkārtējos kaimiņus (kopā un atsevišķi katram spēlētājam)
        total = 0
        p1_count = 0
        p2_count = 0
        wrap = self.wrap_edges.get()

        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if wrap:
                    nr %= GRID_HEIGHT
                    nc %= GRID_WIDTH
                elif not (0 <= nr < GRID_HEIGHT and 0 <= nc < GRID_WIDTH):
                    continue

                val = self.grid[nr][nc]
                if val > 0:
                    total += 1
                    p1_count += 1
                elif val < 0:
                    total += 1
                    p2_count += 1

        return total, p1_count, p2_count

    def step(self):
        # Aprēķina nākamo paaudzi visām šūnām vienlaikus
        rules = RULESETS[self.selected_rule.get()]
        birth = rules["B"]
        survival = rules["S"]

        new_grid = [[0 for _ in range(GRID_WIDTH)] for _ in range(GRID_HEIGHT)]

        for r in range(GRID_HEIGHT):
            for c in range(GRID_WIDTH):
                total, p1_n, p2_n = self.get_neighbors_info(r, c)
                val = self.grid[r][c]

                if val > 0:
                    if total in survival:
                        new_grid[r][c] = val + 1
                elif val < 0:
                    if total in survival:
                        new_grid[r][c] = val - 1
                else:
                    if total in birth:
                        if self.two_players.get():
                            new_grid[r][c] = 1 if p1_n >= p2_n else -1
                        else:
                            new_grid[r][c] = 1

        self.grid = new_grid
        self.generation += 1
        self.draw_grid()

    def run_loop(self):
        if self.running:
            self.step()
            self.root.after(self.speed_ms, self.run_loop)

    def toggle_run(self):
        self.running = not self.running
        self.btn_play.config(text="⏸ Pauze" if self.running else "▶ Sākt")
        if self.running:
            self.run_loop()

    def change_speed(self, val):
        self.speed_ms = int(float(val))

    def cell_color(self, val):
        # Krāso šūnu atkarībā no spēlētāja un šūnas vecuma
        if not self.two_players.get():
            age = abs(val)
            if age == 1:
                return "#80D8FF"
            if age <= 4:
                return "#00E676"
            return "#FFD740"

        if val > 0:
            return "#00E676" if val < 4 else "#00B0FF"
        else:
            return "#FF9100" if abs(val) < 4 else "#FF4081"

    def draw_grid(self, hover_cells=None):
        self.canvas.delete("all")
        p1_total = 0
        p2_total = 0

        for r in range(GRID_HEIGHT):
            for c in range(GRID_WIDTH):
                val = self.grid[r][c]
                if val != 0:
                    if val > 0:
                        p1_total += 1
                    else:
                        p2_total += 1

                    x1, y1 = c * CELL_SIZE, r * CELL_SIZE
                    x2, y2 = x1 + CELL_SIZE, y1 + CELL_SIZE
                    self.canvas.create_rectangle(
                        x1, y1, x2, y2,
                        fill=self.cell_color(val),
                        outline="#1E1E1E"
                    )

        if hover_cells:
            for r, c in hover_cells:
                if 0 <= r < GRID_HEIGHT and 0 <= c < GRID_WIDTH:
                    x1, y1 = c * CELL_SIZE, r * CELL_SIZE
                    self.canvas.create_rectangle(
                        x1, y1, x1 + CELL_SIZE, y1 + CELL_SIZE,
                        outline="#FFFFFF", dash=(2, 2)
                    )

        self.lbl_gen.config(text=f"Paaudze: {self.generation}")
        self.lbl_p1.config(text=f"1. spēlētājs (Zaļš): {p1_total}")
        self.lbl_p2.config(text=f"2. spēlētājs (Oranžs): {p2_total}")

    def _current_cell_value(self):
        if not self.two_players.get():
            return 1
        return 1 if self.active_player.get() == 1 else -1

    def _pattern_coords(self, event):
        c = event.x // CELL_SIZE
        r = event.y // CELL_SIZE
        return [(r + dr, c + dc) for dr, dc in PATTERNS[self.selected_pattern.get()]]

    def on_left_click(self, event):
        val = self._current_cell_value()
        coords = self._pattern_coords(event)
        for r, c in coords:
            if 0 <= r < GRID_HEIGHT and 0 <= c < GRID_WIDTH:
                if self.selected_pattern.get() == "Viena šūna":
                    self.grid[r][c] = 0 if self.grid[r][c] == val else val
                else:
                    self.grid[r][c] = val
        self.draw_grid()

    def on_left_drag(self, event):
        if self.selected_pattern.get() == "Viena šūna":
            c = event.x // CELL_SIZE
            r = event.y // CELL_SIZE
            if 0 <= r < GRID_HEIGHT and 0 <= c < GRID_WIDTH:
                self.grid[r][c] = self._current_cell_value()
                self.draw_grid()

    def on_right_click(self, event):
        c = event.x // CELL_SIZE
        r = event.y // CELL_SIZE
        if 0 <= r < GRID_HEIGHT and 0 <= c < GRID_WIDTH:
            self.grid[r][c] = 0
            self.draw_grid()

    def on_hover(self, event):
        if not self.running:
            self.draw_grid(hover_cells=self._pattern_coords(event))

    def clear_grid(self):
        self.running = False
        self.btn_play.config(text="▶ Sākt")
        self.grid = [[0 for _ in range(GRID_WIDTH)] for _ in range(GRID_HEIGHT)]
        self.generation = 0
        self.draw_grid()

    def randomize(self):
        self.generation = 0
        self.grid = []
        for _ in range(GRID_HEIGHT):
            row = []
            for _ in range(GRID_WIDTH):
                if random.random() < 0.25:
                    if self.two_players.get():
                        row.append(1 if random.random() < 0.5 else -1)
                    else:
                        row.append(1)
                else:
                    row.append(0)
            self.grid.append(row)
        self.draw_grid()

    def save_state(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON faili", "*.json")],
            title="Saglabāt simulācijas stāvokli"
        )
        if not path:
            return
        data = {
            "generation": self.generation,
            "rule": self.selected_rule.get(),
            "wrap_edges": self.wrap_edges.get(),
            "two_players": self.two_players.get(),
            "grid": self.grid
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        messagebox.showinfo("Saglabāts", "Simulācijas stāvoklis veiksmīgi saglabāts!")

    def load_state(self):
        path = filedialog.askopenfilename(
            filetypes=[("JSON faili", "*.json")],
            title="Ielādēt simulācijas stāvokli"
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.grid = data["grid"]
            self.generation = data.get("generation", 0)
            if data.get("rule") in RULESETS:
                self.selected_rule.set(data["rule"])
            self.wrap_edges.set(data.get("wrap_edges", True))
            self.two_players.set(data.get("two_players", False))
            self.draw_grid()
        except Exception as e:
            messagebox.showerror("Kļūda", f"Neizdevās ielādēt failu:\n{e}")

    def show_info(self):
        messagebox.showinfo("Apraksts un attīstība", PROGRAM_INFO)


if __name__ == "__main__":
    root = tk.Tk()
    app = GameOfLifeApp(root)
    root.mainloop()
