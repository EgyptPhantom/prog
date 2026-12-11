import os
import time
import heapq
from collections import deque
import tkinter as tk
from tkinter import ttk


def find_maze_files(start_dir):
    """Automātiski atrod visus .txt kartes failus maze mapē un apakšmapēs."""
    found = []
    # Meklē tuvāko 'maze' mapi uz augšu vai uz leju
    current = os.path.abspath(start_dir)
    maze_root = None

    # Ja esam iekšā .../maze/darja_lipatova, tad parent ir .../maze
    if os.path.basename(current).lower() != "maze":
        parent = os.path.dirname(current)
        if os.path.basename(parent).lower() == "maze":
            maze_root = parent

    if maze_root is None:
        candidate = os.path.join(current, "maze")
        if os.path.isdir(candidate):
            maze_root = candidate
        else:
            maze_root = current

    for root, _, files in os.walk(maze_root):
        for fname in sorted(files):
            if fname.lower().endswith(".txt") and "requirement" not in fname.lower():
                full_path = os.path.join(root, fname)
                rel_name = os.path.relpath(full_path, maze_root)
                found.append((rel_name, full_path))

    return found


def load_maze(filepath):
    """Nolasa karti no .txt faila un atgriež režģi, sākumu A un mērķi B."""
    with open(filepath, "r", encoding="utf-8") as f:
        raw_lines = [line.rstrip("\r\n") for line in f if line.rstrip("\r\n") != ""]

    if not raw_lines:
        raise ValueError("Tukšs kartes fails.")

    width = max(len(line) for line in raw_lines)
    grid = []
    start = None
    goal = None

    for r, line in enumerate(raw_lines):
        padded = line.ljust(width, "#")
        row = []
        for c, ch in enumerate(padded):
            if ch in ("A", "S"):
                start = (r, c)
                row.append(" ")
            elif ch in ("B", "E"):
                goal = (r, c)
                row.append(" ")
            elif ch in ("#", "X"):
                row.append("#")
            elif ch in (" ", "."):
                row.append(" ")
            else:
                row.append(" ")
        grid.append(row)

    if start is None or goal is None:
        raise ValueError("Kartē jābūt gan sākumam (A), gan mērķim (B).")

    return grid, start, goal


def neighbors(grid, pos):
    r, c = pos
    h = len(grid)
    w = len(grid[0])
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = r + dr, c + dc
        if 0 <= nr < h and 0 <= nc < w and grid[nr][nc] != "#":
            yield (nr, nc)


def reconstruct_path(parent, start, goal):
    if goal not in parent and start != goal:
        return []
    path = []
    curr = goal
    while curr != start:
        path.append(curr)
        curr = parent[curr]
    path.append(start)
    path.reverse()
    return path


def solve_bfs(grid, start, goal):
    t0 = time.perf_counter()
    queue = deque([start])
    parent = {start: None}
    visited_order = []

    while queue:
        curr = queue.popleft()
        visited_order.append(curr)
        if curr == goal:
            break
        for nxt in neighbors(grid, curr):
            if nxt not in parent:
                parent[nxt] = curr
                queue.append(nxt)

    elapsed_ms = (time.perf_counter() - t0) * 1000
    path = reconstruct_path(parent, start, goal)
    steps = max(0, len(path) - 1)
    return {
        "name": "BFS (Platuma meklēšana)",
        "path": path,
        "steps": steps,
        "visited": len(visited_order),
        "visited_order": visited_order,
        "time_ms": elapsed_ms,
    }


def solve_dfs(grid, start, goal):
    t0 = time.perf_counter()
    stack = [start]
    parent = {start: None}
    visited_order = []
    seen = {start}

    while stack:
        curr = stack.pop()
        visited_order.append(curr)
        if curr == goal:
            break
        for nxt in reversed(list(neighbors(grid, curr))):
            if nxt not in seen:
                seen.add(nxt)
                parent[nxt] = curr
                stack.append(nxt)

    elapsed_ms = (time.perf_counter() - t0) * 1000
    path = reconstruct_path(parent, start, goal)
    steps = max(0, len(path) - 1)
    return {
        "name": "DFS (Dziļuma meklēšana)",
        "path": path,
        "steps": steps,
        "visited": len(visited_order),
        "visited_order": visited_order,
        "time_ms": elapsed_ms,
    }


def manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def solve_astar(grid, start, goal):
    t0 = time.perf_counter()
    heap = [(manhattan(start, goal), 0, start)]
    parent = {start: None}
    g_score = {start: 0}
    visited_order = []
    closed = set()

    while heap:
        _, g, curr = heapq.heappop(heap)
        if curr in closed:
            continue
        closed.add(curr)
        visited_order.append(curr)
        if curr == goal:
            break

        for nxt in neighbors(grid, curr):
            tentative_g = g + 1
            if tentative_g < g_score.get(nxt, float("inf")):
                g_score[nxt] = tentative_g
                parent[nxt] = curr
                f = tentative_g + manhattan(nxt, goal)
                heapq.heappush(heap, (f, tentative_g, nxt))

    elapsed_ms = (time.perf_counter() - t0) * 1000
    path = reconstruct_path(parent, start, goal)
    steps = max(0, len(path) - 1)
    return {
        "name": "A* (Eiristiskā meklēšana)",
        "path": path,
        "steps": steps,
        "visited": len(visited_order),
        "visited_order": visited_order,
        "time_ms": elapsed_ms,
    }


ALGORITHMS = {
    "BFS": solve_bfs,
    "DFS": solve_dfs,
    "A*": solve_astar,
}


class MazeApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Labirinta atrisinātājs (Pac-Man & Algoritmu salīdzinājums)")

        script_dir = os.path.dirname(os.path.abspath(__file__))
        self.maps = find_maze_files(script_dir)
        if not self.maps:
            raise FileNotFoundError("Nav atrasts neviens .txt kartes fails.")

        self.selected_map = tk.StringVar(value=self.maps[0][0])
        self.selected_algo = tk.StringVar(value="BFS")
        self.anim_index = 0
        self.anim_running = False
        self.after_id = None

        self.grid = []
        self.start = (0, 0)
        self.goal = (0, 0)
        self.result = None

        self._build_ui()
        self.load_and_solve()

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=8)
        top.pack(fill=tk.X)

        ttk.Label(top, text="Karte:").pack(side=tk.LEFT)
        map_names = [m[0] for m in self.maps]
        self.map_combo = ttk.Combobox(top, textvariable=self.selected_map, values=map_names, state="readonly", width=34)
        self.map_combo.pack(side=tk.LEFT, padx=(4, 12))
        self.map_combo.bind("<<ComboboxSelected>>", lambda e: self.load_and_solve())

        ttk.Label(top, text="Algoritms:").pack(side=tk.LEFT)
        self.algo_combo = ttk.Combobox(top, textvariable=self.selected_algo, values=list(ALGORITHMS.keys()), state="readonly", width=10)
        self.algo_combo.pack(side=tk.LEFT, padx=(4, 12))
        self.algo_combo.bind("<<ComboboxSelected>>", lambda e: self.load_and_solve())

        ttk.Button(top, text="▶ Animēt", command=self.toggle_animation).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="⟳ Atkārtot", command=self.reset_animation).pack(side=tk.LEFT, padx=2)

        body = ttk.Frame(self.root, padding=(8, 0, 8, 8))
        body.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(body, width=660, height=450, bg="#111111", highlightthickness=1, highlightbackground="#333333")
        self.canvas.pack(side=tk.LEFT, padx=(0, 10))

        side = ttk.Frame(body, width=290)
        side.pack(side=tk.RIGHT, fill=tk.Y)

        info_box = ttk.LabelFrame(side, text="Pašreizējais algoritms", padding=8)
        info_box.pack(fill=tk.X, pady=(0, 8))
        self.lbl_status = ttk.Label(info_box, text="", justify=tk.LEFT, wraplength=265)
        self.lbl_status.pack(anchor=tk.W)

        comp_box = ttk.LabelFrame(side, text="Salīdzinājums (soļi un laiks)", padding=8)
        comp_box.pack(fill=tk.BOTH, expand=True)

        self.tree = ttk.Treeview(comp_box, columns=("algo", "steps", "time"), show="headings", height=6)
        self.tree.heading("algo", text="Alg.")
        self.tree.heading("steps", text="Soļi")
        self.tree.heading("time", text="Laiks (ms)")
        self.tree.column("algo", width=65, anchor=tk.W)
        self.tree.column("steps", width=65, anchor=tk.E)
        self.tree.column("time", width=95, anchor=tk.E)
        self.tree.pack(fill=tk.X)

        self.lbl_summary = ttk.Label(comp_box, text="", justify=tk.LEFT, wraplength=265)
        self.lbl_summary.pack(anchor=tk.W, pady=(8, 0))

    def _get_selected_path(self):
        name = self.selected_map.get()
        for rel_name, full_path in self.maps:
            if rel_name == name:
                return full_path
        return self.maps[0][1]

    def load_and_solve(self):
        self.stop_animation()
        path = self._get_selected_path()
        self.grid, self.start, self.goal = load_maze(path)

        # Izpilda visus algoritmus salīdzinājumam
        all_results = {}
        for algo_key, solver_fn in ALGORITHMS.items():
            all_results[algo_key] = solver_fn(self.grid, self.start, self.goal)

        self.result = all_results[self.selected_algo.get()]
        self.anim_index = 0

        # Atjauno tabulu
        for item in self.tree.get_children():
            self.tree.delete(item)

        for algo_key, res in all_results.items():
            steps_str = str(res["steps"]) if res["path"] else "Nav ceļa"
            self.tree.insert("", tk.END, values=(algo_key, steps_str, f"{res['time_ms']:.3f}"))

        reachable = [r for r in all_results.values() if r["path"]]
        if reachable:
            best_steps = min(r["steps"] for r in reachable)
            fastest = min(reachable, key=lambda r: r["time_ms"])
            self.lbl_summary.config(
                text=f"Īsākais ceļš: {best_steps} soļi\nĀtrākais izpildē: {fastest['name'].split()[0]} ({fastest['time_ms']:.3f} ms)"
            )
        else:
            self.lbl_summary.config(text="Ceļš no A līdz B nav atrasts.")

        self.update_status_label()
        self.draw_scene()
        self.start_animation()

    def update_status_label(self):
        res = self.result
        found_text = f"{res['steps']} soļi" if res["path"] else "Ceļš nav atrasts"
        self.lbl_status.config(
            text=(
                f"{res['name']}\n"
                f"Ceļa garums: {found_text}\n"
                f"Pārbaudītas šūnas: {res['visited']}\n"
                f"Izpildes laiks: {res['time_ms']:.3f} ms"
            )
        )

    def toggle_animation(self):
        if self.anim_running:
            self.stop_animation()
        else:
            if self.anim_index >= len(self.result["path"]):
                self.anim_index = 0
            self.start_animation()

    def reset_animation(self):
        self.stop_animation()
        self.anim_index = 0
        self.draw_scene()

    def start_animation(self):
        self.stop_animation()
        if not self.result or not self.result["path"]:
            return
        self.anim_running = True
        self._tick()

    def stop_animation(self):
        self.anim_running = False
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None

    def _tick(self):
        if not self.anim_running:
            return
        self.draw_scene()
        if self.anim_index < len(self.result["path"]) - 1:
            self.anim_index += 1
            self.after_id = self.root.after(70, self._tick)
        else:
            self.anim_running = False

    def draw_scene(self):
        self.canvas.delete("all")
        rows = len(self.grid)
        cols = len(self.grid[0])

        cell = max(8, min(28, int(640 / max(1, cols)), int(430 / max(1, rows))))
        offset_x = (660 - cols * cell) // 2
        offset_y = (450 - rows * cell) // 2

        visited_set = set(self.result["visited_order"]) if self.result else set()
        path = self.result["path"] if self.result else []
        drawn_path = set(path[: self.anim_index + 1])

        for r in range(rows):
            for c in range(cols):
                x1 = offset_x + c * cell
                y1 = offset_y + r * cell
                x2 = x1 + cell
                y2 = y1 + cell

                if self.grid[r][c] == "#":
                    fill = "#1E3A8A"
                elif (r, c) in drawn_path:
                    fill = "#FDE047"
                elif (r, c) in visited_set:
                    fill = "#1F2937"
                else:
                    fill = "#090D16"

                self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline="#111827")

                # Punktiņi uz neizietā ceļa kā Pac-Man ēdiens
                if self.grid[r][c] == " " and (r, c) not in drawn_path and cell >= 10:
                    dot_r = max(1.5, cell * 0.12)
                    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
                    self.canvas.create_oval(cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r, fill="#FBBF24", outline="")

        # Sākums A un mērķis B
        sr, sc = self.start
        gr, gc = self.goal
        self.canvas.create_rectangle(
            offset_x + sc * cell, offset_y + sr * cell,
            offset_x + (sc + 1) * cell, offset_y + (sr + 1) * cell,
            fill="#22C55E", outline="#111827"
        )
        self.canvas.create_rectangle(
            offset_x + gc * cell, offset_y + gr * cell,
            offset_x + (gc + 1) * cell, offset_y + (gr + 1) * cell,
            fill="#EF4444", outline="#111827"
        )

        # Pac-Man pozīcija
        if path:
            pr, pc = path[min(self.anim_index, len(path) - 1)]
            px1 = offset_x + pc * cell + 1
            py1 = offset_y + pr * cell + 1
            px2 = offset_x + (pc + 1) * cell - 1
            py2 = offset_y + (pr + 1) * cell - 1
            self.canvas.create_oval(px1, py1, px2, py2, fill="#FACC15", outline="#000000")


if __name__ == "__main__":
    root = tk.Tk()
    app = MazeApp(root)
    root.mainloop()
