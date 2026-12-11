"""Visual maze solver with BFS, DFS, A* and automatic .txt map discovery."""

from collections import deque
from heapq import heappop, heappush
from pathlib import Path
from time import perf_counter
import tkinter as tk
from tkinter import messagebox, ttk


ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
WALL = "#"
OPEN = " "
START = "A"
GOAL = "B"
NEIGHBORS = ((-1, 0), (0, 1), (1, 0), (0, -1))


def load_map(path):
    """Load and validate a rectangular map containing one A and one B."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines:
        raise ValueError("Karte ir tukša.")
    width = len(lines[0])
    if width == 0 or any(len(line) != width for line in lines):
        raise ValueError("Visām kartes rindām jābūt vienādā garumā.")
    allowed = {WALL, OPEN, START, GOAL}
    if any(char not in allowed for line in lines for char in line):
        raise ValueError("Atļautie kartes simboli ir #, atstarpe, A un B.")
    starts = [(r, c) for r, line in enumerate(lines) for c, char in enumerate(line) if char == START]
    goals = [(r, c) for r, line in enumerate(lines) for c, char in enumerate(line) if char == GOAL]
    if len(starts) != 1 or len(goals) != 1:
        raise ValueError("Kartei jāsatur tieši viens A (sākums) un viens B (mērķis).")
    return [list(line) for line in lines], starts[0], goals[0]


def neighbors(grid, point):
    rows, cols = len(grid), len(grid[0])
    row, col = point
    for dr, dc in NEIGHBORS:
        nr, nc = row + dr, col + dc
        if 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] != WALL:
            yield nr, nc


def make_result(parent, start, goal, visited):
    if goal not in parent:
        return {"path": [], "steps": None, "visited": visited}
    path = [goal]
    while path[-1] != start:
        path.append(parent[path[-1]])
    path.reverse()
    return {"path": path, "steps": len(path) - 1, "visited": visited}


def solve_bfs(grid, start, goal):
    queue = deque([start])
    parent = {start: None}
    visited = 0
    while queue:
        current = queue.popleft()
        visited += 1
        if current == goal:
            break
        for nxt in neighbors(grid, current):
            if nxt not in parent:
                parent[nxt] = current
                queue.append(nxt)
    return make_result(parent, start, goal, visited)


def solve_dfs(grid, start, goal):
    stack = [start]
    parent = {start: None}
    visited = 0
    while stack:
        current = stack.pop()
        visited += 1
        if current == goal:
            break
        for nxt in neighbors(grid, current):
            if nxt not in parent:
                parent[nxt] = current
                stack.append(nxt)
    return make_result(parent, start, goal, visited)


def solve_astar(grid, start, goal):
    def heuristic(point):
        return abs(point[0] - goal[0]) + abs(point[1] - goal[1])

    frontier = [(heuristic(start), 0, start)]
    parent = {start: None}
    distance = {start: 0}
    visited = 0
    while frontier:
        _, cost, current = heappop(frontier)
        if cost != distance.get(current):
            continue
        visited += 1
        if current == goal:
            break
        for nxt in neighbors(grid, current):
            new_cost = cost + 1
            if new_cost < distance.get(nxt, float("inf")):
                distance[nxt] = new_cost
                parent[nxt] = current
                heappush(frontier, (new_cost + heuristic(nxt), new_cost, nxt))
    return make_result(parent, start, goal, visited)


ALGORITHMS = {"BFS": solve_bfs, "DFS": solve_dfs, "A*": solve_astar}


class MazeApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Labirinta meklētājs — BFS, DFS un A*")
        self.root.configure(bg="#111a24")
        self.root.minsize(760, 560)
        self.maps = {}
        self.grid = None
        self.start = None
        self.goal = None
        self.path = []
        self.path_index = 0
        self.animation_id = None
        self.cell_size = 8

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#111a24")
        style.configure("TLabel", background="#111a24", foreground="#eaf2f8", font=("Segoe UI", 10))
        style.configure("TButton", padding=(9, 6), font=("Segoe UI", 9))
        style.configure("Treeview", rowheight=25, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

        top = ttk.Frame(root, padding=(12, 12, 12, 7))
        top.pack(fill="x")
        ttk.Label(top, text="Karte:").pack(side="left", padx=(0, 6))
        self.map_name = tk.StringVar()
        self.map_picker = ttk.Combobox(top, textvariable=self.map_name, width=38, state="readonly")
        self.map_picker.pack(side="left", padx=(0, 8))
        self.map_picker.bind("<<ComboboxSelected>>", self.select_map)
        ttk.Button(top, text="Atjaunot karšu sarakstu", command=self.discover_maps).pack(side="left")

        controls = ttk.Frame(root, padding=(12, 0, 12, 8))
        controls.pack(fill="x")
        ttk.Label(controls, text="Algoritms:").pack(side="left", padx=(0, 6))
        self.algorithm = tk.StringVar(value="BFS")
        ttk.Combobox(controls, textvariable=self.algorithm, values=list(ALGORITHMS), width=7, state="readonly").pack(side="left", padx=(0, 7))
        ttk.Button(controls, text="Rādīt ceļu", command=self.solve_selected).pack(side="left", padx=4)
        ttk.Button(controls, text="Salīdzināt visus", command=self.compare).pack(side="left", padx=4)
        ttk.Button(controls, text="Apturēt", command=self.stop_animation).pack(side="left", padx=4)
        ttk.Label(controls, text="Animācijas ātrums:").pack(side="left", padx=(15, 5))
        self.speed = tk.IntVar(value=35)
        ttk.Scale(controls, from_=5, to=180, variable=self.speed, length=125).pack(side="left")

        body = ttk.Frame(root, padding=(12, 0, 12, 8))
        body.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(body, bg="#0a1018", highlightthickness=1, highlightbackground="#354454")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _event: self.draw())

        side = ttk.Frame(body, padding=(12, 0, 0, 0))
        side.pack(side="right", fill="y")
        ttk.Label(side, text="Algoritmu salīdzinājums", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 6))
        self.table = ttk.Treeview(side, columns=("algorithm", "steps", "time", "visited"), show="headings", height=5)
        self.table.heading("algorithm", text="Algoritms")
        self.table.heading("steps", text="Soļi")
        self.table.heading("time", text="Laiks")
        self.table.heading("visited", text="Apskatīti")
        self.table.column("algorithm", width=68, anchor="center")
        self.table.column("steps", width=58, anchor="center")
        self.table.column("time", width=82, anchor="center")
        self.table.column("visited", width=72, anchor="center")
        self.table.pack(fill="x")
        self.info = tk.StringVar(value="Izvēlies karti un algoritmu.")
        ttk.Label(side, textvariable=self.info, wraplength=230, justify="left").pack(anchor="w", pady=(10, 0))
        ttk.Label(side, text="").pack(pady=5)
        for color, label in (("#293746", "Siena"), ("#e8c547", "Sākums A"), ("#ff6685", "Mērķis B"), ("#38c8a0", "Ceļš"), ("#ffe66d", "Pac-Man")):
            line = ttk.Frame(side)
            line.pack(anchor="w", pady=2)
            swatch = tk.Canvas(line, width=18, height=18, bg=color, highlightthickness=0)
            swatch.pack(side="left", padx=(0, 7))
            ttk.Label(line, text=label).pack(side="left")

        self.discover_maps()

    def discover_maps(self):
        previous = self.map_name.get()
        candidates = sorted(ROOT.rglob("*.txt"), key=lambda path: str(path).lower())
        found = {}
        for path in candidates:
            try:
                load_map(path)
            except (OSError, UnicodeError, ValueError):
                continue
            label = str(path.relative_to(ROOT))
            found[label] = path
        self.maps = found
        labels = list(found)
        self.map_picker.configure(values=labels)
        if not labels:
            self.map_name.set("")
            self.info.set("Netika atrasta neviena derīga .txt karte.")
            self.canvas.delete("all")
            return
        selected = previous if previous in found else next((name for name in labels if name.startswith("Daniels\\")), labels[0])
        self.map_name.set(selected)
        self.load_selected_map()

    def select_map(self, _event=None):
        self.stop_animation()
        self.load_selected_map()

    def load_selected_map(self):
        path = self.maps.get(self.map_name.get())
        if path is None:
            return
        try:
            self.grid, self.start, self.goal = load_map(path)
        except (OSError, UnicodeError, ValueError) as error:
            messagebox.showerror("Nevar ielādēt karti", str(error))
            return
        self.path = []
        self.path_index = 0
        for row in self.table.get_children():
            self.table.delete(row)
        self.info.set(f"{len(self.grid[0])} × {len(self.grid)} šūnas. Izvēlies algoritmu vai salīdzini visus.")
        self.draw()

    def draw(self):
        if self.grid is None or not hasattr(self, "canvas"):
            return
        self.canvas.delete("all")
        rows, cols = len(self.grid), len(self.grid[0])
        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        self.cell_size = max(2, min(24, (width - 10) // cols, (height - 10) // rows))
        cell = self.cell_size
        offset_x = max(4, (width - cols * cell) // 2)
        offset_y = max(4, (height - rows * cell) // 2)

        # Draw continuous wall runs as one rectangle to keep large maps responsive.
        for r, line in enumerate(self.grid):
            c = 0
            while c < cols:
                if line[c] != WALL:
                    c += 1
                    continue
                first = c
                while c < cols and line[c] == WALL:
                    c += 1
                self.canvas.create_rectangle(
                    offset_x + first * cell, offset_y + r * cell,
                    offset_x + c * cell, offset_y + (r + 1) * cell,
                    fill="#293746", outline="",
                )

        for r, c in self.path:
            if (r, c) not in (self.start, self.goal):
                self.canvas.create_rectangle(
                    offset_x + c * cell + max(1, cell // 4), offset_y + r * cell + max(1, cell // 4),
                    offset_x + (c + 1) * cell - max(1, cell // 4), offset_y + (r + 1) * cell - max(1, cell // 4),
                    fill="#38c8a0", outline="",
                )

        for point, color in ((self.start, "#e8c547"), (self.goal, "#ff6685")):
            r, c = point
            self.canvas.create_rectangle(offset_x + c * cell, offset_y + r * cell,
                                         offset_x + (c + 1) * cell, offset_y + (r + 1) * cell,
                                         fill=color, outline="")

        if self.path and self.path_index < len(self.path):
            r, c = self.path[self.path_index]
            inset = max(1, cell // 6)
            self.canvas.create_oval(offset_x + c * cell + inset, offset_y + r * cell + inset,
                                    offset_x + (c + 1) * cell - inset, offset_y + (r + 1) * cell - inset,
                                    fill="#ffe66d", outline="#fff6b8", width=1)

        self.canvas.create_text(offset_x, max(8, offset_y - 8), anchor="sw", text="A → B",
                                fill="#eaf2f8", font=("Segoe UI", 9, "bold"))

    def run_algorithm(self, name):
        start_time = perf_counter()
        result = ALGORITHMS[name](self.grid, self.start, self.goal)
        result["seconds"] = perf_counter() - start_time
        return result

    def show_results(self, results):
        for row in self.table.get_children():
            self.table.delete(row)
        for name, result in results.items():
            steps = "Nav ceļa" if result["steps"] is None else str(result["steps"])
            self.table.insert("", "end", values=(name, steps, f"{result['seconds'] * 1000:.2f} ms", result["visited"]))

    def compare(self):
        if self.grid is None:
            return
        self.stop_animation()
        results = {name: self.run_algorithm(name) for name in ALGORITHMS}
        self.show_results(results)
        shortest = [result["steps"] for result in results.values() if result["steps"] is not None]
        if not shortest:
            self.path = []
            self.info.set("Mērķi B no sākuma A sasniegt nevar.")
            self.draw()
            return
        self.info.set("Soļi = ceļa garums. Laiks = meklēšanas izpildes laiks. Apskatīti = izņemtie mezgli.")
        preferred = results[self.algorithm.get()]
        if preferred["path"]:
            self.animate(preferred["path"])

    def solve_selected(self):
        if self.grid is None:
            return
        self.stop_animation()
        name = self.algorithm.get()
        result = self.run_algorithm(name)
        self.show_results({name: result})
        if not result["path"]:
            self.path = []
            self.info.set(f"{name}: ceļš līdz mērķim nav atrasts.")
            self.draw()
            return
        self.info.set(f"{name}: {result['steps']} soļi; {result['visited']} apskatīti mezgli; {result['seconds'] * 1000:.2f} ms.")
        self.animate(result["path"])

    def animate(self, path):
        self.stop_animation()
        self.path = path
        self.path_index = 0
        self.draw()
        self.animation_id = self.root.after(500, self.advance_animation)

    def advance_animation(self):
        if self.path_index >= len(self.path) - 1:
            self.animation_id = None
            return
        self.path_index += 1
        self.draw()
        self.animation_id = self.root.after(max(5, 205 - int(self.speed.get())), self.advance_animation)

    def stop_animation(self):
        if self.animation_id is not None:
            self.root.after_cancel(self.animation_id)
            self.animation_id = None


if __name__ == "__main__":
    window = tk.Tk()
    MazeApp(window)
    window.mainloop()
