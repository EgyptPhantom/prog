"""Tkinter maze visualizer and headless maze search engine."""

from __future__ import annotations

import argparse
from collections import deque
import heapq
import importlib.util
import random
import sys
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from xml.sax.saxutils import escape


ALGORITHMS = ("BFS", "A*", "DFS")
DIRECTIONS = ((-1, 0), (0, -1), (0, 1), (1, 0))
MAZE_DIR = Path(__file__).resolve().parent.parent
BOT_MODULES = {}


def load_bot_module(name, relative_path):
    if name not in BOT_MODULES:
        path = MAZE_DIR / relative_path
        spec = importlib.util.spec_from_file_location(f"_maze_bot_{name}", path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load bot module: {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        BOT_MODULES[name] = module
    return BOT_MODULES[name]


def run_bot_comparisons(maze):
    start, goal = validate_maze(maze)
    bots = (
        ("Enrijs · BFS", "Enrijs/pacman_maze.py"),
        ("Gundars · BFS", "Gundars/solve_maze.py"),
        ("Martins · BFS", "Martins/pacman.py"),
        ("Nezinams · BFS", "Nezinams/solve_maze.py"),
        ("Pauls · BFS", "Pauls/Maze_visualizer.py"),
        ("Valters K · BFS", "Valters K/pacman.py"),
    )
    results = []
    for label, relative_path in bots:
        try:
            module = load_bot_module(label, relative_path)
            started = time.perf_counter()
            trace = []
            if label.startswith("Enrijs"):
                path, trace = module.shortest_path(list(maze), start, goal)
            elif label.startswith("Gundars"):
                trace, path = module.find_path(maze, start, goal)
            elif label.startswith("Martins"):
                path = module.find_path(list(maze))
                trace = []
            elif label.startswith("Nezinams"):
                path = module.solve_maze(list(maze))
                trace = []
            elif label.startswith("Pauls"):
                path = module.find_path(list(maze), start, goal)
                trace = []
                path = path or []
            else:
                solver_maze = module.Maze(
                    MAZE_DIR / relative_path,
                    tuple(maze),
                    start,
                    goal,
                )
                search = module.Search(solver_maze, "BFS")
                while not search.finished:
                    search.step()
                    if search.current is not None:
                        trace.append(search.current)
                path = search.path
            results.append({
                "name": label,
                "trace": tuple(trace),
                "path": tuple(path),
                "elapsed_ms": (time.perf_counter() - started) * 1000,
                "visited_count": len(set(trace)) if trace else None,
                "error": None,
            })
        except (ImportError, OSError, RuntimeError, TypeError, ValueError, AttributeError) as error:
            results.append({
                "name": label,
                "trace": (),
                "path": (),
                "elapsed_ms": 0.0,
                "visited_count": 0,
                "error": str(error),
            })
    return results


def advance_animation(position, credit, speed):
    credit += speed
    steps = int(credit)
    return position + steps, credit - steps


def validate_maze(maze):
    if not maze or not maze[0]:
        raise ValueError("The maze is empty.")
    width = len(maze[0])
    if any(len(row) != width for row in maze):
        raise ValueError("Maze rows must have equal length.")
    if any(cell not in "# AB" for row in maze for cell in row):
        raise ValueError("Allowed characters are #, spaces, A and B.")
    starts = [(r, c) for r, row in enumerate(maze) for c, cell in enumerate(row) if cell == "A"]
    goals = [(r, c) for r, row in enumerate(maze) for c, cell in enumerate(row) if cell == "B"]
    if len(starts) != 1 or len(goals) != 1:
        raise ValueError("The maze must contain exactly one A and one B.")
    return starts[0], goals[0]


def read_maze(path):
    path = Path(path)
    rows = path.read_text(encoding="utf-8-sig").splitlines()
    validate_maze(rows)
    return rows


def neighbors(maze, cell):
    r, c = cell
    for dr, dc in DIRECTIONS:
        nr, nc = r + dr, c + dc
        if 0 <= nr < len(maze) and 0 <= nc < len(maze[0]) and maze[nr][nc] != "#":
            yield nr, nc


def solve_maze(maze):
    start, goal = validate_maze(maze)
    queue = deque([start])
    parents = {start: None}
    while queue:
        cell = queue.popleft()
        if cell == goal:
            break
        for neighbor in neighbors(maze, cell):
            if neighbor not in parents:
                parents[neighbor] = cell
                queue.append(neighbor)
    if goal not in parents:
        raise ValueError("No path exists from A to B.")
    path = []
    cell = goal
    while cell is not None:
        path.append(cell)
        cell = parents[cell]
    path.reverse()
    return path


class Replay:
    def __init__(self, maze, algorithm="BFS", explore_all=False):
        if algorithm not in ALGORITHMS:
            raise ValueError("Unknown algorithm.")
        self.maze = maze
        self.start, self.goal = validate_maze(maze)
        self.algorithm = algorithm
        self.explore_all = explore_all
        self.events = []
        self.visited = set()
        self.frontier = set()
        self.parents = {}
        self.path = []
        self.visible_path = set()
        self._run()
        self.seek(self.length)

    def heuristic(self, cell):
        return abs(cell[0] - self.goal[0]) + abs(cell[1] - self.goal[1])

    def _run(self):
        start = self.start
        parents = {start: None}
        visited = set()
        reached_goal = False

        if self.algorithm == "DFS":
            stack = [start]
            frontier = {start}
            while stack:
                cell = stack.pop()
                if cell in visited:
                    frontier.discard(cell)
                    continue
                frontier.discard(cell)
                visited.add(cell)
                self.events.append(("visit", cell))
                if cell == self.goal:
                    reached_goal = True
                    if not self.explore_all:
                        break
                for neighbor in reversed(tuple(neighbors(self.maze, cell))):
                    if neighbor not in visited and neighbor not in parents:
                        parents[neighbor] = cell
                        stack.append(neighbor)
                        frontier.add(neighbor)
                frontier.difference_update(visited)
                self.events.append(("state", tuple(sorted(frontier))))
            final_parents = parents
        elif self.algorithm == "A*":
            serial = 0
            frontier = {start}
            queue = [(self.heuristic(start), 0, serial, start)]
            distance = {start: 0}
            while queue:
                _, cost, _, cell = heapq.heappop(queue)
                if cell in visited:
                    frontier.discard(cell)
                    continue
                frontier.discard(cell)
                visited.add(cell)
                self.events.append(("visit", cell))
                if cell == self.goal:
                    reached_goal = True
                    if not self.explore_all:
                        break
                for neighbor in neighbors(self.maze, cell):
                    new_cost = cost + 1
                    if neighbor not in distance or new_cost < distance[neighbor]:
                        distance[neighbor] = new_cost
                        parents[neighbor] = cell
                        serial += 1
                        heapq.heappush(queue, (new_cost + self.heuristic(neighbor), new_cost, serial, neighbor))
                        frontier.add(neighbor)
                frontier.difference_update(visited)
                self.events.append(("state", tuple(sorted(frontier))))
            final_parents = parents
        else:
            frontier = {start}
            queue = deque([start])
            while queue:
                cell = queue.popleft()
                if cell in visited:
                    frontier.discard(cell)
                    continue
                frontier.discard(cell)
                visited.add(cell)
                self.events.append(("visit", cell))
                if cell == self.goal:
                    reached_goal = True
                    if not self.explore_all:
                        break
                for neighbor in neighbors(self.maze, cell):
                    if neighbor not in parents:
                        parents[neighbor] = cell
                        queue.append(neighbor)
                        frontier.add(neighbor)
                frontier.difference_update(visited)
                self.events.append(("state", tuple(sorted(frontier))))
            final_parents = parents

        self._parents_result = final_parents
        self._reached_goal = reached_goal
        self.length = len(self.events)

    def seek(self, position):
        position = max(0, min(int(position), self.length))
        self.visited = set()
        self.frontier = {self.start}
        self.parents = {self.start: None}
        for kind, value in self.events[:position]:
            if kind == "visit":
                self.visited.add(value)
                self.frontier.discard(value)
            else:
                self.frontier = set(value)
        # Replay events do not need to replay parent changes: preserve the
        # complete discovered state and expose routes for every reachable cell.
        if position:
            discovered = set(self.visited) | set(self.frontier)
            for kind, value in self.events[:position]:
                if kind == "visit":
                    discovered.add(value)
            for kind, value in self.events[:position]:
                if kind == "visit":
                    for neighbor in neighbors(self.maze, value):
                        if neighbor in discovered and neighbor not in self.parents:
                            self.parents[neighbor] = value
        if position == 0:
            self.parents = {self.start: None}

        if self.goal in self.parents:
            path = self.route_to(self.goal)
        elif self.goal in self.visited:
            path = self.route_to(self.goal)
        else:
            path = []
        self.path = path
        self.visible_path = set(path)
        if position == self.length and not self.explore_all:
            self.frontier = set()
        return self

    def route_to(self, cell):
        if cell not in self.parents:
            return []
        route = []
        while cell is not None:
            route.append(cell)
            cell = self.parents[cell]
        route.reverse()
        return route


def generate_maze(rows=25, columns=41, loops=False, seed=None):
    if rows < 5 or columns < 5 or rows % 2 == 0 or columns % 2 == 0:
        raise ValueError("Maze dimensions must be odd numbers of at least 5.")
    rng = random.Random(seed)
    grid = [["#" for _ in range(columns)] for _ in range(rows)]
    start = (1, 1)
    grid[1][1] = " "
    stack = [start]
    visited = {start}
    while stack:
        r, c = stack[-1]
        choices = []
        for dr, dc in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            nr, nc = r + dr, c + dc
            if 1 <= nr < rows - 1 and 1 <= nc < columns - 1 and (nr, nc) not in visited:
                choices.append((nr, nc, dr, dc))
        if not choices:
            stack.pop()
            continue
        nr, nc, dr, dc = rng.choice(choices)
        grid[r + dr // 2][c + dc // 2] = " "
        grid[nr][nc] = " "
        visited.add((nr, nc))
        stack.append((nr, nc))

    if loops:
        for r in range(1, rows - 1):
            for c in range(1, columns - 1):
                if grid[r][c] == "#" and rng.random() < (loops if isinstance(loops, float) else 0.08):
                    vertical = r % 2 == 0 and c % 2 == 1
                    horizontal = r % 2 == 1 and c % 2 == 0
                    if vertical and grid[r - 1][c] == " " and grid[r + 1][c] == " ":
                        grid[r][c] = " "
                    elif horizontal and grid[r][c - 1] == " " and grid[r][c + 1] == " ":
                        grid[r][c] = " "
    goal = (rows - 2, columns - 2)
    grid[1][1] = "A"
    grid[goal[0]][goal[1]] = "B"
    return ["".join(row) for row in grid]


def export_solution(maze, path, suffix=".txt"):
    if not path:
        raise ValueError("There is no solution to export.")
    result = [list(row) for row in maze]
    for r, c in path[1:-1]:
        result[r][c] = "."
    suffix = suffix.lower()
    if suffix == ".txt":
        return "\n".join("".join(row) for row in result) + "\n"
    if suffix == ".svg":
        height = len(result)
        width = len(result[0])
        parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" shape-rendering="crispEdges">',
        ]
        for r, row in enumerate(result):
            for c, cell in enumerate(row):
                color = "#263247" if cell == "#" else "#fff"
                if cell == "A":
                    color = "#4a90e2"
                elif cell == "B":
                    color = "#e76f51"
                elif cell == ".":
                    color = "#91c8f6"
                parts.append(f'<rect x="{c}" y="{r}" width="1" height="1" fill="{color}"/>')
        points = " ".join(f"{c + 0.5},{r + 0.5}" for r, c in path)
        parts.append(f'<polyline fill="none" stroke="#22c55e" stroke-width="0.15" points="{escape(points)}"/>')
        parts.append("</svg>")
        return "".join(parts)
    raise ValueError("Export format must be .txt or .svg.")


class MazeApp:
    def __init__(self, root):
        self.root = root
        self.maze = []
        self.start = None
        self.goal = None
        self.replay = None
        self.editor = False
        self.edit_tool = "wall"
        self.cell_size = 20
        self.playing = False
        self.position = 0
        self.speed_credit = 0.0
        self.animation_id = None
        self.cell_items = {}
        self.draw_signature = None
        self.rendered_colors = {}
        self.draw_after_id = None

        root.title("Maze")
        root.geometry("1200x800")
        root.minsize(700, 500)
        menubar = tk.Menu(root)
        root.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=False)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Open maze...", command=self.open_maze)
        file_menu.add_command(label="Save maze", command=self.save_maze)
        file_menu.add_command(label="Export solution as TXT", command=lambda: self.export(".txt"))
        file_menu.add_command(label="Export solution as SVG", command=lambda: self.export(".svg"))

        search_menu = tk.Menu(menubar, tearoff=False)
        menubar.add_cascade(label="Search", menu=search_menu)
        search_menu.add_command(label="Explore all branches", command=lambda: self.search(True))
        search_menu.add_command(label="Compare folder bots", command=self.compare)
        search_menu.add_command(label="Show bots side by side", command=self.side_by_side)
        search_menu.add_command(label="Shade by distance", command=self.shade_distances)

        maze_menu = tk.Menu(menubar, tearoff=False)
        menubar.add_cascade(label="Maze", menu=maze_menu)
        maze_menu.add_command(label="Generate 15 x 25", command=lambda: self.generate(15, 25))
        maze_menu.add_command(label="Generate 25 x 41", command=lambda: self.generate(25, 41))
        maze_menu.add_command(label="Generate 201 x 301", command=lambda: self.generate(201, 301))
        maze_menu.add_command(label="Enable editor", command=self.enable_editor)

        controls = ttk.Frame(root)
        controls.pack(fill="x", padx=8, pady=8)
        ttk.Button(controls, text="Play", command=self.play).pack(side="left")
        ttk.Button(controls, text="Reset", command=self.reset).pack(side="left", padx=4)
        ttk.Label(controls, text="Algorithm").pack(side="left", padx=(12, 4))
        self.algorithm = tk.StringVar(value="BFS")
        ttk.Combobox(controls, textvariable=self.algorithm, values=ALGORITHMS, state="readonly", width=8).pack(side="left")
        ttk.Label(controls, text="Timeline").pack(side="left", padx=(12, 4))
        self.timeline = tk.Scale(controls, from_=0, to=0, orient="horizontal", length=300, command=self.timeline_changed)
        self.timeline.pack(side="left")
        ttk.Label(controls, text="Speed").pack(side="left", padx=(12, 4))
        self.speed = tk.DoubleVar(value=1.0)
        self.speed_selector = ttk.Scale(
            controls,
            variable=self.speed,
            from_=0.25,
            to=8.0,
            command=self.speed_changed,
            length=100,
        )
        self.speed_selector.pack(side="left")
        self.speed_label = ttk.Label(controls, text="1.0×", width=5)
        self.speed_label.pack(side="left")

        self.canvas = tk.Canvas(root, background="#263247", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.status = ttk.Label(root, anchor="w")
        self.status.pack(fill="x", padx=8, pady=(0, 8))
        root.bind("<space>", lambda event: self.toggle_play())
        root.bind("<Left>", lambda event: self.step(-1))
        root.bind("<Right>", lambda event: self.step(1))
        self.canvas.bind("<Button-1>", self.canvas_clicked)
        self.canvas.bind("<Configure>", self.schedule_draw)

        default = Path(__file__).with_name("maze_25x41.txt")
        if not default.exists():
            default = Path(__file__).resolve().parent.parent / "maze_25x41.txt"
        if default.exists():
            self.load_maze(default)
        else:
            self.generate(25, 41)

    def load_maze(self, path):
        try:
            self.maze = read_maze(path)
            validate_maze(self.maze)
            self.start, self.goal = validate_maze(self.maze)
            self.reset()
        except (OSError, UnicodeError, ValueError) as error:
            messagebox.showerror("Cannot open maze", str(error))

    def open_maze(self):
        path = filedialog.askopenfilename(filetypes=[("Maze files", "*.txt"), ("All files", "*.*")])
        if path:
            self.load_maze(path)

    def save_maze(self):
        if not self.maze:
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Maze files", "*.txt")])
        if path:
            try:
                validate_maze(self.maze)
                Path(path).write_text("\n".join(self.maze) + "\n", encoding="utf-8")
            except (OSError, UnicodeError, ValueError) as error:
                messagebox.showerror("Cannot save maze", str(error))

    def generate(self, rows, columns):
        try:
            self.maze = generate_maze(rows, columns, loops=True)
            self.start, self.goal = validate_maze(self.maze)
            self.reset()
        except ValueError as error:
            messagebox.showerror("Cannot generate maze", str(error))

    def enable_editor(self):
        if not self.maze:
            return
        self.editor = True
        self.cancel_animation()
        editor = tk.Toplevel(self.root)
        editor.title("Maze editor")
        ttk.Label(editor, text="Choose a tool").pack(padx=12, pady=(12, 6))
        tool = tk.StringVar(value="wall")
        for text, value in (("Wall", "wall"), ("Erase corridor", "erase"), ("Move A", "A"), ("Move B", "B")):
            ttk.Radiobutton(editor, text=text, variable=tool, value=value,
                            command=lambda v=value: setattr(self, "edit_tool", v)).pack(anchor="w", padx=12)
        ttk.Button(editor, text="Done", command=lambda: self.done_editing(editor)).pack(padx=12, pady=12)
        self.reset()

    def done_editing(self, window):
        try:
            validate_maze(self.maze)
            self.editor = False
            window.destroy()
            self.reset()
        except ValueError as error:
            messagebox.showerror("Invalid maze", str(error))

    def canvas_clicked(self, event):
        if not self.maze:
            return
        c = (event.x - self.offset_x) // self.cell_size
        r = (event.y - self.offset_y) // self.cell_size
        if not (0 <= r < len(self.maze) and 0 <= c < len(self.maze[0])):
            return
        if not self.editor:
            replay = self.replay
            if replay and (r, c) in replay.visited:
                route = replay.route_to((r, c))
                self.status.configure(text=" -> ".join(f"({x},{y})" for x, y in route))
            return
        rows = [list(row) for row in self.maze]
        old = rows[r][c]
        if self.edit_tool == "wall":
            rows[r][c] = "#" if old != "#" else " "
        elif self.edit_tool == "erase":
            if old not in "AB":
                rows[r][c] = " "
        else:
            marker = self.edit_tool
            for rr, row in enumerate(rows):
                for cc, cell in enumerate(row):
                    if cell == marker:
                        rows[rr][cc] = " "
            rows[r][c] = marker
        self.maze = ["".join(row) for row in rows]
        self.draw()

    def schedule_draw(self, _event=None):
        if self.draw_after_id is not None:
            self.root.after_cancel(self.draw_after_id)
        self.draw_after_id = self.root.after_idle(self.draw)

    def draw(self):
        self.draw_after_id = None
        if not self.maze:
            return
        self.canvas.update_idletasks()
        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        self.cell_size = max(2, min(width // len(self.maze[0]), height // len(self.maze)))
        board_width = len(self.maze[0]) * self.cell_size
        board_height = len(self.maze) * self.cell_size
        self.offset_x = max(0, (width - board_width) // 2)
        self.offset_y = max(0, (height - board_height) // 2)
        signature = (tuple(self.maze), width, height, self.cell_size, self.offset_x, self.offset_y)
        if signature == self.draw_signature:
            return
        self.canvas.delete("all")
        self.cell_items = {}
        self.rendered_colors = {}
        for r, row in enumerate(self.maze):
            for c, cell in enumerate(row):
                color = "#263247" if cell == "#" else "#f4f6fb"
                if cell == "A":
                    color = "#4a90e2"
                elif cell == "B":
                    color = "#e76f51"
                item = self.canvas.create_rectangle(
                    self.offset_x + c * self.cell_size,
                    self.offset_y + r * self.cell_size,
                    self.offset_x + (c + 1) * self.cell_size,
                    self.offset_y + (r + 1) * self.cell_size,
                    fill=color, outline="#263247",
                )
                self.cell_items[(r, c)] = item
                self.rendered_colors[(r, c)] = color
                if cell in "AB" and self.cell_size >= 10:
                    self.canvas.create_text(
                        self.offset_x + (c + 0.5) * self.cell_size,
                        self.offset_y + (r + 0.5) * self.cell_size,
                        text=cell, fill="white", font=("Arial", max(8, self.cell_size // 2), "bold"),
                    )
        self.draw_signature = signature

    def reset(self):
        self.cancel_animation()
        self.position = 0
        self.speed_credit = 0.0
        self.replay = None
        self.timeline.config(to=0)
        self.timeline.set(0)
        self.status.configure(text="")
        self.draw()

    def search(self, explore_all=False):
        try:
            self.cancel_animation()
            self.replay = Replay(self.maze, self.algorithm.get(), explore_all)
            self.position = 0
            self.speed_credit = 0.0
            self.timeline.config(to=self.replay.length)
            self.timeline.set(0)
            self.status.configure(text=f"{self.replay.length} search events")
            self.apply_replay()
        except ValueError as error:
            messagebox.showerror("Search error", str(error))

    def compare(self):
        try:
            results = run_bot_comparisons(self.maze)
        except ValueError as error:
            messagebox.showerror("Bot comparison", str(error))
            return
        summary = []
        for result in results:
            if result["error"]:
                summary.append(f"{result['name']}: unavailable ({result['error']})")
            elif not result["path"]:
                summary.append(f"{result['name']}: no path")
            else:
                steps = len(result["path"]) - 1
                visited = (
                    f"{result['visited_count']} visited"
                    if result["visited_count"] is not None
                    else "visit count unavailable"
                )
                summary.append(
                    f"{result['name']}: {steps} steps, {visited}, "
                    f"{result['elapsed_ms']:.3f} ms"
                )
        messagebox.showinfo("Folder bot comparison", "\n".join(summary))

    def side_by_side(self):
        if not self.maze:
            return

        try:
            results = run_bot_comparisons(self.maze)
        except ValueError as error:
            messagebox.showerror("Bot comparison", str(error))
            return

        window = tk.Toplevel(self.root)
        window.title("Side-by-side bot comparison")
        window.geometry("1440x880")

        header = ttk.Frame(window)
        header.pack(fill="x", padx=10, pady=8)
        ttk.Label(header, text="Actual solver bots from the other maze folders").pack(side="left")
        speed = tk.DoubleVar(value=1.0)
        ttk.Label(header, text="Speed").pack(side="left", padx=(16, 4))
        speed_selector = ttk.Scale(
            header,
            variable=speed,
            from_=0.25,
            to=8.0,
            length=140,
        )
        speed_selector.pack(side="left")
        speed_label = ttk.Label(header, text="1.0×", width=5)
        speed_label.pack(side="left")

        board_area = ttk.Frame(window)
        board_area.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        canvases = {}
        labels = {}
        board_items = {}
        board_colors = {}
        board_signatures = {}
        for column in range(3):
            board_area.grid_columnconfigure(column, weight=1)
        for row in range(2):
            board_area.grid_rowconfigure(row, weight=1)

        for index, result in enumerate(results):
            panel = ttk.LabelFrame(board_area, text=result["name"], padding=5)
            panel.grid(row=index // 3, column=index % 3, sticky="nsew", padx=4, pady=4)
            canvas = tk.Canvas(panel, background="#263247", highlightthickness=1)
            canvas.pack(fill="both", expand=True)
            label = ttk.Label(panel, text="", justify="left", wraplength=420)
            label.pack(fill="x", pady=4)
            canvases[result["name"]] = canvas
            labels[result["name"]] = label
            board_items[result["name"]] = {}
            board_colors[result["name"]] = {}

        controls = ttk.Frame(window)
        controls.pack(fill="x", padx=10, pady=(0, 10))
        max_events = max(
            (len(result["trace"]) + len(result["path"]) for result in results),
            default=0,
        )
        timeline = tk.Scale(controls, from_=0, to=max_events,
                            orient="horizontal", length=700)
        timeline.pack(side="left", fill="x", expand=True)
        position = {"value": 0, "running": False, "id": None, "credit": 0.0}

        def draw_board(result):
            name = result["name"]
            canvas = canvases[name]
            canvas.update_idletasks()
            width = max(1, canvas.winfo_width())
            height = max(1, canvas.winfo_height())
            cell = max(2, min(width // len(self.maze[0]), height // len(self.maze)))
            board_width = len(self.maze[0]) * cell
            board_height = len(self.maze) * cell
            offset_x = max(0, (width - board_width) // 2)
            offset_y = max(0, (height - board_height) // 2)
            signature = (
                tuple(self.maze), width, height, cell, offset_x, offset_y
            )
            if board_signatures.get(name) != signature:
                canvas.delete("all")
                board_items[name] = {}
                board_colors[name] = {}
                for r, row in enumerate(self.maze):
                    for c, value in enumerate(row):
                        cell_position = (r, c)
                        color = "#263247" if value == "#" else "#f4f6fb"
                        if cell_position == self.start:
                            color = "#4a90e2"
                        elif cell_position == self.goal:
                            color = "#e76f51"
                        item = canvas.create_rectangle(
                            offset_x + c * cell,
                            offset_y + r * cell,
                            offset_x + (c + 1) * cell,
                            offset_y + (r + 1) * cell,
                            fill=color,
                            outline="#263247",
                        )
                        board_items[name][cell_position] = item
                        board_colors[name][cell_position] = color
                board_signatures[name] = signature
            search_progress = min(position["value"], len(result["trace"]))
            route_progress = max(0, position["value"] - len(result["trace"]))
            visited = set(result["trace"][:search_progress])
            visible_path = set(result["path"][:route_progress])
            desired_colors = {}
            for r, row in enumerate(self.maze):
                for c, value in enumerate(row):
                    cell_position = (r, c)
                    color = "#263247" if value == "#" else "#f4f6fb"
                    if cell_position == self.start:
                        color = "#4a90e2"
                    elif cell_position == self.goal:
                        color = "#e76f51"
                    elif cell_position in visited:
                        color = "#91c8f6"
                    if cell_position in visible_path and cell_position not in (self.start, self.goal):
                        color = "#22c55e"
                    desired_colors[cell_position] = color
            for cell_position, color in desired_colors.items():
                if board_colors[name].get(cell_position) != color:
                    canvas.itemconfigure(board_items[name][cell_position], fill=color)
                    board_colors[name][cell_position] = color

            path_steps = max(0, len(result["path"]) - 1)
            visited_label = (
                f"visited {len(visited)}"
                if result["visited_count"] is not None
                else "search count not exposed by this bot"
            )
            if result["error"]:
                summary = f"Could not run: {result['error']}"
            elif not result["path"]:
                summary = "No path found"
            else:
                summary = (
                    f"{visited_label}  | path {path_steps} steps  "
                    f"| compute {result['elapsed_ms']:.3f} ms"
                )
            labels[name].configure(text=summary)

        def render(value=None):
            if value is not None:
                position["value"] = int(float(value))
            for result in results:
                draw_board(result)

        def stop():
            position["running"] = False
            if position["id"] is not None:
                window.after_cancel(position["id"])
                position["id"] = None
            play_button.configure(text="Play")

        def animate():
            position["id"] = None
            if not position["running"]:
                return
            maximum = int(timeline["to"])
            if position["value"] >= maximum:
                stop()
                return
            position["value"], position["credit"] = advance_animation(
                position["value"], position["credit"], float(speed.get())
            )
            position["value"] = min(position["value"], maximum)
            speed_label.configure(text=f"{float(speed.get()):.1f}×")
            timeline.set(position["value"])
            render()
            position["id"] = window.after(40, animate)

        def toggle():
            position["running"] = not position["running"]
            play_button.configure(text="Pause" if position["running"] else "Play")
            if position["running"]:
                if position["value"] >= int(timeline["to"]):
                    position["value"] = 0
                    position["credit"] = 0.0
                    timeline.set(0)
                animate()
            elif position["id"] is not None:
                window.after_cancel(position["id"])
                position["id"] = None

        play_button = ttk.Button(controls, text="Play", command=toggle)
        play_button.pack(side="left", padx=(8, 0))
        def reset_comparison():
            stop()
            position["value"] = 0
            position["credit"] = 0.0
            timeline.set(0)
            render()

        ttk.Button(controls, text="Reset", command=reset_comparison).pack(side="left", padx=4)
        speed_selector.configure(command=lambda value: speed_label.configure(text=f"{float(value):.1f}×"))
        timeline.configure(command=render)
        window.protocol("WM_DELETE_WINDOW", lambda: (stop(), window.destroy()))
        render()

    def shade_distances(self):
        try:
            start, _ = validate_maze(self.maze)
        except ValueError as error:
            messagebox.showerror("Distance shading", str(error))
            return
        replay = Replay(self.maze, "BFS")
        replay.seek(replay.length)
        distances = {}
        queue = deque([start])
        distances[start] = 0
        while queue:
            cell = queue.popleft()
            for neighbor in neighbors(self.maze, cell):
                if neighbor not in distances:
                    distances[neighbor] = distances[cell] + 1
                    queue.append(neighbor)
        if not distances:
            return
        maximum = max(distances.values())
        for cell, distance in distances.items():
            ratio = distance / maximum if maximum else 0
            red = round(255 * ratio)
            blue = round(255 * (1 - ratio))
            item = self.cell_items.get(cell)
            if item:
                self.canvas.itemconfigure(item, fill=f"#{red:02x}{120:02x}{blue:02x}")

    def apply_replay(self):
        if not self.replay:
            return
        self.replay.seek(self.position)
        self.draw()
        colors = {}
        for r, row in enumerate(self.maze):
            for c, value in enumerate(row):
                cell = (r, c)
                colors[cell] = "#263247" if value == "#" else "#f4f6fb"
                if cell == self.start:
                    colors[cell] = "#4a90e2"
                elif cell == self.goal:
                    colors[cell] = "#e76f51"
        for cell in self.replay.visited:
            if cell not in (self.start, self.goal):
                colors[cell] = "#91c8f6"
        for cell in self.replay.frontier:
            if cell not in (self.start, self.goal):
                colors[cell] = "#7dd3fc"
        for cell in self.replay.visible_path:
            if cell not in (self.start, self.goal):
                colors[cell] = "#22c55e"
        for cell, color in colors.items():
            if self.rendered_colors.get(cell) != color:
                self.canvas.itemconfigure(self.cell_items[cell], fill=color)
                self.rendered_colors[cell] = color
        self.status.configure(text=f"Event {self.position}/{self.replay.length}; visited {len(self.replay.visited)}")

    def timeline_changed(self, value):
        if self.replay:
            self.position = int(float(value))
            self.apply_replay()

    def step(self, amount):
        if not self.replay:
            self.search(False)
        if self.replay:
            self.position = max(0, min(self.replay.length, self.position + amount))
            self.timeline.set(self.position)
            self.apply_replay()

    def play(self):
        if not self.replay:
            self.search(False)
        self.toggle_play()

    def toggle_play(self):
        if not self.replay:
            self.search(False)
        if not self.replay:
            return
        if self.position >= self.replay.length:
            self.position = 0
            self.speed_credit = 0.0
            self.timeline.set(0)
            self.apply_replay()
        self.playing = not self.playing
        if self.playing:
            self.animate()
        elif self.animation_id is not None:
            self.root.after_cancel(self.animation_id)
            self.animation_id = None

    def animate(self):
        self.animation_id = None
        if not self.playing:
            return
        if self.position >= self.replay.length:
            self.playing = False
            return
        previous_position = self.position
        self.position, self.speed_credit = advance_animation(
            self.position,
            self.speed_credit,
            float(self.speed.get()),
        )
        self.position = min(self.position, self.replay.length)
        if self.position != previous_position:
            self.timeline.set(self.position)
            self.apply_replay()
        self.speed_label.configure(text=f"{float(self.speed.get()):.1f}×")
        if self.position < self.replay.length:
            self.animation_id = self.root.after(40, self.animate)
        else:
            self.playing = False

    def speed_changed(self, value):
        self.speed_label.configure(text=f"{float(value):.1f}×")

    def cancel_animation(self):
        self.playing = False
        if self.animation_id is not None:
            self.root.after_cancel(self.animation_id)
            self.animation_id = None

    def export(self, suffix):
        if not self.replay or not self.replay.path:
            messagebox.showwarning("Export solution", "Run a search first.")
            return
        path = filedialog.asksaveasfilename(defaultextension=suffix,
                                            filetypes=[("TXT", "*.txt")] if suffix == ".txt" else [("SVG", "*.svg")])
        if not path:
            return
        try:
            text = export_solution(self.maze, self.replay.path, suffix)
            Path(path).write_text(text, encoding="utf-8")
        except (OSError, ValueError) as error:
            messagebox.showerror("Export error", str(error))


def main():
    parser = argparse.ArgumentParser(description="Maze visualizer")
    parser.add_argument("file", nargs="?", type=Path)
    args = parser.parse_args()
    root = tk.Tk()
    root.state("zoomed")
    app = MazeApp(root)
    if args.file:
        app.load_maze(args.file)
    root.mainloop()


if __name__ == "__main__":
    main()
