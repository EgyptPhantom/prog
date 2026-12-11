"""Labirints: nolasa karti, atrod ceļu ar 4 algoritmiem un parāda to kā PacMan.

* Automātiski atrod visas kartes (.txt) mapē maze/ un tās apakšmapēs; vienādas kartes rāda vienreiz.
* Algoritmi: BFS, DFS, Greedy (alkatīgais), A*.
* Animācija: vispirms redzams, kuras šūnas algoritms apskatīja, tad PacMan noiet atrasto ceļu.
* Salīdzinājums: visi algoritmi uz visām kartēm — soļi, apskatītās šūnas, laiks.
  Rezultāts tiek saglabāts arī failā salidzinajums.md.
* Jaunas kartes ģenerēšana (ar cilpām un istabām) un saglabāšana.

Kartes formāts: '#' siena, atstarpe eja, 'A' sākums, 'B' mērķis.
Saprot arī 'X'/'1' sienai, '.'/'0' ejai, 'S' sākumam, 'E' mērķim.

Palaišana:  python maze.py   (vajadzīga tikai standarta bibliotēka)
"""

import heapq
import itertools
import os
import random
import time
from collections import deque
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
MAZE_DIR = os.path.dirname(HERE)          # kopīgā mape maze/
VIEW_W, VIEW_H = 960, 640

OPEN, START, GOAL = set(" .0"), set("AS"), set("BE")

ALGORITHMS = {
    "BFS": "plašumā: vienmēr īsākais ceļš",
    "DFS": "dziļumā: iet līdz galam, ceļš var būt garš",
    "Greedy": "alkatīgais: vienmēr uz mērķa pusi",
    "A*": "īsākais ceļš, mērķa virzienā",
}

WALL_COLOR = "#2240c8"
FLOOR_COLOR = "#05050d"
SEEN_COLOR = "#2a2a55"
TRAIL_COLOR = "#4a3d10"
START_COLOR = "#33cc66"
GOAL_COLOR = "#ff4d4d"
DOT_COLOR = "#ffd9a0"
PAC_COLOR = "#ffe600"


# ================================================================ karte
class Maze:
    def __init__(self, name, wall, start, goal):
        self.name = name
        self.wall = wall                  # wall[r][c] == True -> siena
        self.rows, self.cols = len(wall), len(wall[0])
        self.start, self.goal = start, goal
        self.copies = []                  # citi faili ar tieši tādu pašu karti

    @property
    def label(self):
        extra = f", +{len(self.copies)} kopijas" if self.copies else ""
        return f"{self.name}  ({self.rows}×{self.cols}{extra})"

    @classmethod
    def parse(cls, name, text):
        lines = text.splitlines()
        while lines and not lines[0].strip():
            lines.pop(0)
        # Karte beidzas pie pirmās tukšās rindas (dažos failos aiz tās ir pierakstīts atrisinājums)
        blank = next((i for i, line in enumerate(lines) if not line.strip()), len(lines))
        lines = lines[:blank]
        if not lines:
            raise ValueError("tukšs fails")
        width = max(len(line) for line in lines)
        wall, starts, goals = [], [], []
        for r, line in enumerate(lines):
            row = []
            for c, ch in enumerate(line.ljust(width, "#")):   # īsākas rindas papildina ar sienu
                if ch in START:
                    starts.append((r, c))
                elif ch in GOAL:
                    goals.append((r, c))
                row.append(not (ch in OPEN or ch in START or ch in GOAL))
            wall.append(row)
        if len(starts) != 1 or len(goals) != 1:
            raise ValueError(f"vajag tieši vienu sākumu un mērķi, atrasti {len(starts)} un {len(goals)}")
        return cls(name, wall, starts[0], goals[0])

    def to_text(self):
        lines = []
        for r, row in enumerate(self.wall):
            chars = ["#" if w else " " for w in row]
            if r == self.start[0]:
                chars[self.start[1]] = "A"
            if r == self.goal[0]:
                chars[self.goal[1]] = "B"
            lines.append("".join(chars))
        return "\n".join(lines) + "\n"

    def neighbors(self, cell):
        r, c = cell
        for nr, nc in ((r, c + 1), (r + 1, c), (r, c - 1), (r - 1, c)):
            if 0 <= nr < self.rows and 0 <= nc < self.cols and not self.wall[nr][nc]:
                yield nr, nc


def find_maps():
    """Visas .txt kartes mapē maze/ (arī kursa biedru apakšmapēs). Vienādas kartes apvieno."""
    found, skipped = {}, []
    for root, dirs, files in os.walk(MAZE_DIR):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d != "__pycache__")
        for fname in sorted(files):
            if not fname.lower().endswith(".txt") or fname.lower() == "requirements.txt":
                continue
            path = os.path.join(root, fname)
            rel = os.path.relpath(path, MAZE_DIR).replace("\\", "/")
            try:
                with open(path, encoding="utf-8", errors="replace") as f:
                    text = f.read()
                maze = Maze.parse(rel, text)
                key = maze.to_text()                      # vienādas kartes salīdzina pēc satura
                if key in found:
                    found[key].copies.append(rel)
                else:
                    found[key] = maze
            except (OSError, ValueError) as err:
                skipped.append(f"{rel}: {err}")
    return sorted(found.values(), key=lambda m: (m.rows * m.cols, m.name)), skipped


def generate(rows=31, cols=61, loops=0.12, rooms=5, seed=None):
    """Labirints ar 'rakšanu' (recursive backtracker), tad dažas sienas izņem -> rodas cilpas un istabas."""
    rng = random.Random(seed)
    rows, cols = rows | 1, cols | 1
    wall = [[True] * cols for _ in range(rows)]
    wall[1][1] = False
    stack = [(1, 1)]
    while stack:
        r, c = stack[-1]
        options = [(r + dr, c + dc) for dr, dc in ((0, 2), (2, 0), (0, -2), (-2, 0))
                   if 0 < r + dr < rows - 1 and 0 < c + dc < cols - 1 and wall[r + dr][c + dc]]
        if not options:
            stack.pop()
            continue
        nr, nc = rng.choice(options)
        wall[(r + nr) // 2][(c + nc) // 2] = False
        wall[nr][nc] = False
        stack.append((nr, nc))
    for r in range(1, rows - 1):
        for c in range(1, cols - 1):
            if wall[r][c] and rng.random() < loops:
                horizontal = not wall[r][c - 1] and not wall[r][c + 1] and wall[r - 1][c] and wall[r + 1][c]
                vertical = not wall[r - 1][c] and not wall[r + 1][c] and wall[r][c - 1] and wall[r][c + 1]
                if horizontal or vertical:
                    wall[r][c] = False
    for _ in range(rooms):
        h, w = rng.randint(3, 6), rng.randint(4, 10)
        r0, c0 = rng.randint(1, rows - 1 - h), rng.randint(1, cols - 1 - w)
        for r in range(r0, r0 + h):
            for c in range(c0, c0 + w):
                wall[r][c] = False
    name = f"ģenerēta {rows}×{cols}" + (f" #{seed}" if seed is not None else "")
    return Maze(name, wall, (1, 1), (rows - 2, cols - 2))


# ================================================================ algoritmi
def solve(maze, algo):
    """Atgriež (ceļš vai None, šūnas tādā secībā, kā algoritms tās apskatīja)."""
    start, goal = maze.start, maze.goal
    parent = {start: None}
    order = []

    if algo == "BFS":
        queue = deque([start])
        while queue:
            cur = queue.popleft()
            order.append(cur)
            if cur == goal:
                break
            for n in maze.neighbors(cur):
                if n not in parent:
                    parent[n] = cur
                    queue.append(n)

    elif algo == "DFS":
        stack, closed = [start], set()
        while stack:
            cur = stack.pop()
            if cur in closed:
                continue
            closed.add(cur)
            order.append(cur)
            if cur == goal:
                break
            for n in maze.neighbors(cur):
                if n not in closed:
                    parent[n] = cur
                    stack.append(n)

    else:  # Greedy un A*: prioritāšu rinda
        def h(p):   # Manhetenas attālums līdz mērķim
            return abs(p[0] - goal[0]) + abs(p[1] - goal[1])

        cost, closed, tie = {start: 0}, set(), itertools.count()
        heap = [(h(start), next(tie), start)]
        while heap:
            _, _, cur = heapq.heappop(heap)
            if cur in closed:
                continue
            closed.add(cur)
            order.append(cur)
            if cur == goal:
                break
            for n in maze.neighbors(cur):
                new_cost = cost[cur] + 1
                if n not in closed and new_cost < cost.get(n, float("inf")):
                    cost[n] = new_cost
                    parent[n] = cur
                    priority = new_cost + h(n) if algo == "A*" else h(n)
                    heapq.heappush(heap, (priority, next(tie), n))

    if goal not in parent:
        return None, order
    path, cur = [], goal
    while cur is not None:
        path.append(cur)
        cur = parent[cur]
    return path[::-1], order


def measure(maze, algo):
    """Laiku mēra vairākas reizes un ņem ātrāko, lai mazāk ietekmē citas datora darbības."""
    best, total, runs = float("inf"), 0.0, 0
    while runs < 5 and (runs == 0 or total < 0.2):
        t0 = time.perf_counter()
        path, order = solve(maze, algo)
        dt = time.perf_counter() - t0
        best, total, runs = min(best, dt), total + dt, runs + 1
    return path, order, best


# ================================================================ lietotne
class App:
    def __init__(self, root):
        self.root = root
        root.title("Labirints")
        self.maps, skipped = find_maps()
        for line in skipped:
            print("Izlaista karte —", line)

        self.maze = None
        self.anim = None
        self.after_id = None
        self.algo = tk.StringVar(value="A*")
        self.speed = tk.IntVar(value=5)
        self.status = tk.StringVar()

        self.build_ui()
        own = [i for i, m in enumerate(self.maps) if m.name.startswith(os.path.basename(HERE) + "/")]
        if self.maps:
            self.select_map(own[0] if own else 0)
        else:
            self.add_map(generate(seed=1))

    def build_ui(self):
        side = ttk.Frame(self.root, padding=8)
        side.grid(row=0, column=0, sticky="ns")
        self.canvas = tk.Canvas(self.root, width=VIEW_W, height=VIEW_H, bg="black", highlightthickness=0)
        self.canvas.grid(row=0, column=1)
        ttk.Label(self.root, textvariable=self.status, padding=(8, 4)).grid(
            row=1, column=0, columnspan=2, sticky="we")

        def section(text):
            ttk.Label(side, text=text, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 2))

        section(f"Karte ({len(self.maps)} atrastas)")
        self.map_box = ttk.Combobox(side, state="readonly", width=40,
                                    values=[m.label for m in self.maps])
        self.map_box.pack(fill="x")
        self.map_box.bind("<<ComboboxSelected>>", lambda e: self.select_map(self.map_box.current()))
        row = ttk.Frame(side)
        row.pack(fill="x", pady=2)
        ttk.Button(row, text="Atvērt…", command=self.open_file).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Ģenerēt", command=lambda: self.add_map(generate())).pack(
            side="left", fill="x", expand=True)
        ttk.Button(row, text="Saglabāt…", command=self.save_map).pack(side="left", fill="x", expand=True)

        section("Algoritms")
        for name, info in ALGORITHMS.items():
            ttk.Radiobutton(side, text=f"{name} — {info}", variable=self.algo, value=name).pack(anchor="w")
        ttk.Button(side, text="▶ Risināt", command=self.run).pack(fill="x", pady=(6, 1))
        tk.Scale(side, from_=1, to=10, orient="horizontal", variable=self.speed,
                 label="Animācijas ātrums").pack(fill="x")

        section("Rezultāti šai kartei")
        cols = ("algo", "steps", "seen", "ms")
        self.table = ttk.Treeview(side, columns=cols, show="headings", height=4)
        for col, title, width in zip(cols, ("Algoritms", "Soļi", "Apskatītas", "Laiks, ms"),
                                     (70, 60, 80, 70)):
            self.table.heading(col, text=title)
            self.table.column(col, width=width, anchor="e" if col != "algo" else "w")
        self.table.pack(fill="x")
        ttk.Button(side, text="Visi algoritmi šai kartei", command=self.run_all_here).pack(fill="x", pady=2)
        ttk.Button(side, text="Salīdzināt visas kartes", command=self.compare_all).pack(fill="x")

        section("Apzīmējumi")
        for color, text in ((START_COLOR, "sākums A"), (GOAL_COLOR, "mērķis B"),
                            (SEEN_COLOR, "algoritma apskatītās šūnas"), (DOT_COLOR, "atrastais ceļš")):
            r = ttk.Frame(side)
            r.pack(anchor="w")
            tk.Label(r, bg=color, width=2).pack(side="left", padx=(0, 6))
            ttk.Label(r, text=text).pack(side="left")
        ttk.Label(side, foreground="#666", justify="left", text=(
            "Soļi — atrastā ceļa garums.\nApskatītas — cik šūnas algoritms\n"
            "pārbaudīja, līdz atrada mērķi.")).pack(anchor="w", pady=(8, 0))

    # ------------------------------------------------------------ kartes
    def add_map(self, maze):
        self.maps.append(maze)
        self.map_box["values"] = [m.label for m in self.maps]
        self.select_map(len(self.maps) - 1)

    def select_map(self, index):
        self.maze = self.maps[index]
        self.map_box.current(index)
        self.table.delete(*self.table.get_children())
        self.draw_maze()
        m = self.maze
        self.status.set(f"{m.name}: {m.rows}×{m.cols}, sākums {m.start}, mērķis {m.goal}")

    def open_file(self):
        path = filedialog.askopenfilename(initialdir=MAZE_DIR, filetypes=[("Kartes", "*.txt"),
                                                                          ("Visi faili", "*.*")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                maze = Maze.parse(os.path.basename(path), f.read())
        except (OSError, ValueError) as err:
            messagebox.showerror("Karte", str(err))
            return
        self.add_map(maze)

    def save_map(self):
        path = filedialog.asksaveasfilename(initialdir=HERE, defaultextension=".txt",
                                            filetypes=[("Kartes", "*.txt")])
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.maze.to_text())

    # ------------------------------------------------------------ zīmēšana
    def draw_maze(self):
        self.stop_anim()
        m = self.maze
        self.cell = max(1, min(VIEW_W // m.cols, VIEW_H // m.rows))
        # Karti zīmē attēlā ar 1 pikseli šūnai, tad palielina — tā ātri darbojas arī 201×301 kartei
        self.small = tk.PhotoImage(width=m.cols, height=m.rows)
        self.small.put(" ".join("{" + " ".join(WALL_COLOR if w else FLOOR_COLOR for w in row) + "}"
                                for row in m.wall))
        self.paint(m.start, START_COLOR)
        self.paint(m.goal, GOAL_COLOR)
        self.ox = (VIEW_W - m.cols * self.cell) // 2
        self.oy = (VIEW_H - m.rows * self.cell) // 2
        self.canvas.delete("all")
        self.image_item = self.canvas.create_image(self.ox, self.oy, anchor="nw")
        self.refresh_image()

    def paint(self, cell, color):
        self.small.put(color, to=(cell[1], cell[0]))

    def refresh_image(self):
        self.big = self.small.zoom(self.cell)
        self.canvas.itemconfigure(self.image_item, image=self.big)

    def center(self, cell):
        return (self.ox + cell[1] * self.cell + self.cell / 2,
                self.oy + cell[0] * self.cell + self.cell / 2)

    # ------------------------------------------------------------ risināšana un animācija
    def record(self, algo, path, order, seconds):
        steps = len(path) - 1 if path else "nav ceļa"
        for item in self.table.get_children():
            if self.table.item(item, "values")[0] == algo:
                self.table.delete(item)
        self.table.insert("", "end", values=(algo, steps, len(order), f"{seconds * 1000:.2f}"))
        return steps

    def run(self):
        self.draw_maze()
        algo = self.algo.get()
        path, order, seconds = measure(self.maze, algo)
        steps = self.record(algo, path, order, seconds)
        self.status.set(f"{algo}: soļi {steps}, apskatītas {len(order)} šūnas, {seconds * 1000:.2f} ms")
        self.anim = {"phase": "search", "order": order, "path": path, "i": 0, "frame": 0}
        self.animate()

    def run_all_here(self):
        for algo in ALGORITHMS:
            path, order, seconds = measure(self.maze, algo)
            self.record(algo, path, order, seconds)

    def stop_anim(self):
        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        self.anim = None

    def animate(self):
        self.after_id = None
        a = self.anim
        if a is None:
            return
        speed = self.speed.get()
        m = self.maze

        if a["phase"] == "search":
            order = a["order"]
            n = max(1, len(order) * speed // 400)          # ~ 400/ātrums kadri neatkarīgi no kartes
            for cell in order[a["i"]:a["i"] + n]:
                if cell != m.start and cell != m.goal:
                    self.paint(cell, SEEN_COLOR)
            a["i"] += n
            self.refresh_image()
            if a["i"] >= len(order):
                if a["path"] is None:
                    self.status.set(self.status.get() + " — ceļš uz mērķi neeksistē")
                    return
                self.start_pacman()

        elif a["phase"] == "pacman":
            path = a["path"]
            n = max(1, len(path) * speed // 1500)
            new_j = min(a["j"] + n, len(path) - 1)
            for k in range(a["j"], new_j):                 # PacMan apēd punktus
                self.eat(k)
            a["j"] = new_j
            a["frame"] += 1
            self.move_pacman()
            if new_j == len(path) - 1:
                self.eat(new_j)
                return

        self.after_id = self.root.after(16, self.animate)

    def start_pacman(self):
        a = self.anim
        path = a["path"]
        a["phase"], a["j"] = "pacman", 0
        a["dots"] = []
        if self.cell >= 6:                                  # pietiek vietas punktiem
            r = max(1.5, self.cell / 7)
            for cell in path[1:-1]:
                x, y = self.center(cell)
                a["dots"].append(self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                                         fill=DOT_COLOR, width=0))
        else:                                               # liela karte: ceļu iekrāso
            for cell in path[1:-1]:
                self.paint(cell, DOT_COLOR)
            self.refresh_image()
        size = max(self.cell * 0.9, 8) / 2
        self.pac_size = size
        self.pac = self.canvas.create_arc(0, 0, 1, 1, fill=PAC_COLOR, width=0)
        self.move_pacman()

    def eat(self, k):
        a = self.anim
        path = a["path"]
        if 0 < k < len(path) - 1:
            if a["dots"]:
                self.canvas.delete(a["dots"][k - 1])
            else:
                self.paint(path[k], TRAIL_COLOR)
                if k % 20 == 0:
                    self.refresh_image()
        if k == len(path) - 1 and not a["dots"]:
            self.refresh_image()

    def move_pacman(self):
        a = self.anim
        path, j = a["path"], a["j"]
        cur = path[j]
        prev = path[j - 1] if j > 0 else (path[1] if len(path) > 1 else cur)
        dr, dc = cur[0] - prev[0], cur[1] - prev[1]
        if j == 0:
            dr, dc = -dr, -dc
        angle = {(0, 1): 0, (-1, 0): 90, (0, -1): 180, (1, 0): 270}.get((dr, dc), 0)
        mouth = 35 if a["frame"] % 8 < 4 else 5
        x, y = self.center(cur)
        s = self.pac_size
        self.canvas.coords(self.pac, x - s, y - s, x + s, y + s)
        self.canvas.itemconfigure(self.pac, start=angle + mouth, extent=360 - 2 * mouth)

    # ------------------------------------------------------------ salīdzinājums
    def compare_all(self):
        self.status.set("Salīdzina visus algoritmus uz visām kartēm…")
        self.root.config(cursor="watch")
        self.root.update()
        rows = []
        for m in self.maps:
            for algo in ALGORITHMS:
                path, order, seconds = measure(m, algo)
                rows.append((m.label, algo, len(path) - 1 if path else "nav ceļa", len(order),
                             seconds * 1000))
        self.root.config(cursor="")
        self.status.set(f"Salīdzinātas {len(self.maps)} kartes. Rezultāts saglabāts failā salidzinajums.md")

        lines = ["# Algoritmu salīdzinājums", "",
                 "Soļi — atrastā ceļa garums; apskatītas — cik šūnas algoritms pārbaudīja.", "",
                 "| Karte | Algoritms | Soļi | Apskatītas šūnas | Laiks, ms |", "|---|---|---:|---:|---:|"]
        lines += [f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]:.2f} |" for r in rows]
        with open(os.path.join(HERE, "salidzinajums.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

        win = tk.Toplevel(self.root)
        win.title("Algoritmu salīdzinājums")
        cols = ("map", "algo", "steps", "seen", "ms")
        tree = ttk.Treeview(win, columns=cols, show="headings", height=min(30, len(rows)))
        for col, title, width in zip(cols, ("Karte", "Algoritms", "Soļi", "Apskatītas šūnas", "Laiks, ms"),
                                     (330, 80, 80, 120, 90)):
            tree.heading(col, text=title)
            tree.column(col, width=width, anchor="w" if col in ("map", "algo") else "e")
        tree.tag_configure("odd", background="#f1f3f8")
        for i, r in enumerate(rows):
            tree.insert("", "end", values=(*r[:4], f"{r[4]:.2f}"),
                        tags=("odd",) if (i // len(ALGORITHMS)) % 2 else ())
        scroll = ttk.Scrollbar(win, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")


def main():
    root = tk.Tk()
    App(root)
    root.resizable(False, False)
    root.mainloop()


if __name__ == "__main__":
    main()
