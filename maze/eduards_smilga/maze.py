"""Labirinta risinātājs ar BFS, DFS un A*."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from heapq import heappop, heappush
from pathlib import Path
from time import perf_counter
import tkinter as tk
from tkinter import messagebox, ttk

MAP_ROOT = Path(__file__).resolve().parents[1]
OWN_MAP = Path(__file__).with_name("eduards_map.txt").resolve()
ALIASES = str.maketrans("X.SE", "# AB")
DIRECTIONS = ((0, 1), (1, 0), (0, -1), (-1, 0))


@dataclass
class Maze:
    rows: list
    start: tuple
    goal: tuple

    def neighbors(self, cell):
        y, x = cell
        for dy, dx in DIRECTIONS:
            r, c = y + dy, x + dx
            if 0 <= r < len(self.rows) and 0 <= c < len(self.rows[0]):
                if self.rows[r][c] != "#":
                    yield r, c


def parse_map(text):
    # Atstarpes rindas galā arī ir ejas, tāpēc nelietojam strip().
    rows = text.splitlines()
    width = max(map(len, rows), default=0)
    if not width:
        raise ValueError("Karte ir tukša.")
    markers = {"A": [], "B": []}
    for y, line in enumerate(rows):
        rows[y] = line.translate(ALIASES).ljust(width, "#")
        for x, symbol in enumerate(rows[y]):
            if symbol in markers:
                markers[symbol].append((y, x))
            elif symbol not in "# ":
                raise ValueError(f"{y+1}. rinda, {x+1}. kolonna: nezināma zīme {symbol!r}.")
    for symbol, cells in markers.items():
        if len(cells) != 1:
            raise ValueError(f"Vajadzīgs tieši viens {symbol}, atrasti {len(cells)}.")
    return Maze(rows, markers["A"][0], markers["B"][0])


def load_map(path):
    return parse_map(path.read_text(encoding="utf-8-sig"))


def discover_maps(root=MAP_ROOT):
    maps, errors = {}, {}
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() == ".txt" and path.is_file():
            name = path.relative_to(root).as_posix()
            try:
                maps[name] = load_map(path)
            except (OSError, ValueError) as error:
                errors[name] = str(error)
    return maps, errors


def restore_path(parent, goal):
    # No mērķa sekojam norādēm atpakaļ līdz sākumam.
    path = []
    cell = goal
    while cell is not None:
        path.append(cell)
        cell = parent[cell]
    return path[::-1]


def queue_search(maze, visited, depth_first):
    frontier = deque([maze.start])
    parent = {maze.start: None}
    while frontier:
        cell = frontier.pop() if depth_first else frontier.popleft()
        if visited is not None:
            visited.append(cell)
        if cell == maze.goal:
            return restore_path(parent, cell)
        for neighbor in maze.neighbors(cell):
            if neighbor not in parent:
                parent[neighbor] = cell
                frontier.append(neighbor)
    return None


def bfs(maze, visited=None):
    """Rinda ļauj pārbaudīt ejas augošā attālumā no sākuma."""
    return queue_search(maze, visited, depth_first=False)


def dfs(maze, visited=None):
    """Steks vispirms turpina meklēšanu no pēdējās pievienotās šūnas."""
    return queue_search(maze, visited, depth_first=True)


def astar(maze, visited=None):
    def distance(cell):
        return abs(cell[0] - maze.goal[0]) + abs(cell[1] - maze.goal[1])

    # Prioritāte ir noieto soļu skaits un atlikušā attāluma novērtējums kopā.
    h = distance(maze.start)
    frontier = [(h, h, maze.start)]
    parent = {maze.start: None}
    cost = {maze.start: 0}
    while frontier:
        total, remaining, cell = heappop(frontier)
        steps = total - remaining
        if steps != cost[cell]:
            continue  # Rindā vēl bija vecāks, garāks ceļš uz šo pašu vietu.
        if visited is not None:
            visited.append(cell)
        if cell == maze.goal:
            return restore_path(parent, cell)
        for neighbor in maze.neighbors(cell):
            new_cost = steps + 1
            if new_cost < cost.get(neighbor, float("inf")):
                parent[neighbor] = cell
                cost[neighbor] = new_cost
                h = distance(neighbor)
                heappush(frontier, (new_cost + h, h, neighbor))
    return None


ALGORITHMS = {"BFS": bfs, "DFS": dfs, "A*": astar}


@dataclass
class Result:
    path: list | None
    visited: list
    milliseconds: float

    @property
    def length(self):
        return len(self.path) - 1 if self.path else "Nav ceļa"


def measure(maze, algorithm):
    visited = []
    start = perf_counter()
    path = ALGORITHMS[algorithm](maze, visited)
    return Result(path, visited, (perf_counter() - start) * 1000)


# Režģa attēlā viena šūna aizņem vienu RGB pikseli pirms palielināšanas.
WALL = bytes.fromhex("263747")
FLOOR = bytes.fromhex("f7f4e9")
SEEN = bytes.fromhex("8fcadb")
ROUTE = bytes.fromhex("ed9c51")
START = bytes.fromhex("21815e")
GOAL = bytes.fromhex("a84261")


class Board(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, background="#ebeff0", highlightthickness=0)
        self.maze = None
        self.bind("<Configure>", lambda event: self.render())

    def reset(self, maze):
        self.maze = maze
        self.width = len(maze.rows[0])
        self.height = len(maze.rows)
        self.pixels = bytearray(b"".join(WALL if ch == "#" else FLOOR
                                         for row in maze.rows for ch in row))
        self.actor = None
        self.render()

    def paint(self, cell, color):
        offset = 3 * (cell[0] * self.width + cell[1])
        self.pixels[offset:offset+3] = color

    def paint_batch(self, cells, color):
        # Mazām izmaiņām pietiek pārkrāsot šūnu kvadrātus jau parādītajā attēlā.
        partial = self.cell >= 1 and len(cells) <= 64
        fill = "#" + color.hex()
        for cell in cells:
            if cell in (self.maze.start, self.maze.goal):
                continue
            self.paint(cell, color)
            if partial:
                y, x = (n * self.cell for n in cell)
                self.photo.put(fill, to=(x, y, x + self.cell, y + self.cell))
        if not partial:
            self.render()

    def render(self):
        if self.maze is None:
            return
        w, h = self.winfo_width(), self.winfo_height()
        if min(w, h) <= 1:
            return
        self.paint(self.maze.start, START)
        self.paint(self.maze.goal, GOAL)
        header = f"P6\n{self.width} {self.height}\n255\n".encode()
        raw = tk.PhotoImage(data=header + self.pixels, format="PPM")
        zoom = min(w // self.width, h // self.height)
        if zoom >= 1:
            self.cell = zoom
            self.photo = raw.zoom(zoom) if zoom > 1 else raw
        else:
            # Ja logs ir mazāks par karti, attēlo katru n-to pikseli.
            stride = max((self.width + w - 1) // w, (self.height + h - 1) // h)
            self.cell = 1 / stride
            self.photo = raw.subsample(stride)
        self.left = (w - self.photo.width()) // 2
        self.top = (h - self.photo.height()) // 2
        self.delete("all")
        self.create_image(self.left, self.top, anchor="nw", image=self.photo)
        if self.cell >= 12:
            for cell, label in ((self.maze.start, "A"), (self.maze.goal, "B")):
                x, y = self.center(cell)
                self.create_text(x, y, text=label, fill="white")
        if self.actor is not None:
            self.move_actor(self.actor)

    def center(self, cell):
        y, x = cell
        return self.left + (x + 0.5) * self.cell, self.top + (y + 0.5) * self.cell

    def move_actor(self, cell):
        self.actor = cell
        x, y = self.center(cell)
        radius = max(2, self.cell * 0.48)
        box = (x-radius, y-radius, x+radius, y+radius)
        if self.find_withtag("actor"):
            self.coords("actor", *box)
        else:
            self.create_arc(*box, start=30, extent=300, fill="#ffdb29",
                            outline="#654a15", tags="actor")


class App:
    def __init__(self, root):
        self.root = root
        root.title("Labirinta risinātājs")
        root.geometry("920x680")
        self.maps, errors = discover_maps()
        self.timer = None
        self.frames = None
        self.result = None

        options = ttk.Frame(root, padding=6)
        options.pack(fill="x")
        ttk.Label(options, text="Karte").pack(side="left")
        self.map_name = tk.StringVar()
        selector = ttk.Combobox(options, textvariable=self.map_name, width=34,
                                state="readonly", values=list(self.maps))
        selector.pack(side="left", padx=4)
        selector.bind("<<ComboboxSelected>>", self.select_map)
        ttk.Label(options, text="Algoritms").pack(side="left")
        self.algorithm = tk.StringVar(value="BFS")
        method = ttk.Combobox(options, textvariable=self.algorithm, state="readonly",
                              width=5, values=list(ALGORITHMS))
        method.pack(side="left", padx=4)
        method.bind("<<ComboboxSelected>>", self.select_map)
        self.speed = tk.IntVar(value=7)
        tk.Scale(options, label="Ātrums", from_=1, to=10, orient="horizontal",
                 variable=self.speed).pack(side="left")
        if errors:
            details = "\n\n".join(f"{name}\n{error}" for name, error in errors.items())
            ttk.Button(options, text=f"Karšu kļūdas ({len(errors)})",
                       command=lambda: messagebox.showwarning("Izlaistie faili", details)
                       ).pack(side="right")

        actions = ttk.Frame(root, padding=4)
        actions.pack(fill="x")
        buttons = (("Risināt", self.solve), ("Bez animācijas", self.instant),
                   ("Salīdzināt visus", lambda: self.compare([self.map_name.get()])),
                   ("Salīdzināt visas kartes", lambda: self.compare(list(self.maps))))
        for label, action in buttons:
            ttk.Button(actions, text=label, command=action,
                       state="normal" if self.maps else "disabled").pack(side="left", padx=2)
        self.board = Board(root)
        self.board.pack(fill="both", expand=True, padx=6)
        self.status = tk.StringVar()
        ttk.Label(root, textvariable=self.status, padding=6).pack(anchor="w")
        if self.maps:
            own = OWN_MAP.relative_to(MAP_ROOT).as_posix()
            self.map_name.set(own if own in self.maps else next(iter(self.maps)))
            self.select_map()
        else:
            self.status.set("Mapē maze/ nav atrasta neviena derīga karte.")
            messagebox.showerror("Nav karšu", self.status.get())

    def stop(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.timer = None
        self.frames = None

    def select_map(self, event=None):
        self.stop()
        self.result = None
        maze = self.maps[self.map_name.get()]
        self.board.reset(maze)
        self.status.set(f"{len(maze.rows)} rindas × {len(maze.rows[0])} kolonnas")

    def solve(self):
        self.select_map()
        self.result = measure(self.board.maze, self.algorithm.get())
        self.frames = self.animate()
        self.advance()

    def instant(self):
        self.stop()
        if self.result is None:
            self.result = measure(self.board.maze, self.algorithm.get())
        for cell in self.result.visited:
            self.board.paint(cell, SEEN)
        for cell in self.result.path or ():
            self.board.paint(cell, ROUTE)
        self.board.actor = self.board.maze.goal if self.result.path else None
        self.board.render()
        self.show_result()

    def show_result(self):
        r = self.result
        length = f"{r.length} soļi" if r.path else "Ceļš nav atrasts"
        self.status.set(f"{self.algorithm.get()}   ·   {length}   ·   "
                        f"Apmeklētās šūnas: {len(r.visited)}   ·   {r.milliseconds:.3f} ms")

    def animate(self):
        # Lielām kartēm vienā kadrā iekrāsojam vairākas šūnas.
        r = self.result
        for cells, color, label in ((r.visited, SEEN, "Meklēšana"),
                                    (r.path or [], ROUTE, "Atrastais ceļš")):
            self.status.set(label)
            index = 0
            while index < len(cells):
                batch = max(1, len(cells) * self.speed.get() // 650)
                self.board.paint_batch(cells[index:index + batch], color)
                index += batch
                yield
        if r.path:
            self.status.set("PacMan iet pa atrasto ceļu")
            for cell in r.path:
                self.board.move_actor(cell)
                yield

    def advance(self):
        self.timer = None
        try:
            next(self.frames)
        except StopIteration:
            self.frames = None
            self.show_result()
        else:
            self.timer = self.root.after(1 + (10 - self.speed.get()) * 8, self.advance)

    def compare(self, names):
        window = tk.Toplevel(self.root)
        window.title("Algoritmu salīdzinājums")
        frame = ttk.Frame(window, padding=6)
        frame.pack(fill="both", expand=True)
        columns = ("Karte", "Algoritms", "Ceļš (soļi)", "Apmeklētās šūnas", "Laiks (ms)")
        table = ttk.Treeview(frame, columns=columns, show="headings",
                             height=min(18, len(names) * len(ALGORITHMS)))
        for title, width in zip(columns, (270, 75, 100, 145, 105)):
            table.heading(title, text=title)
            table.column(title, width=width, anchor="w" if title == "Karte" else "center")
        scroll = ttk.Scrollbar(frame, command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        table.pack(fill="both", expand=True)
        # Starp mērījumiem ļaujam Tk apstrādāt loga pārzīmēšanu un aizvēršanu.
        jobs = iter((name, alg) for name in names for alg in ALGORITHMS)
        pending = None

        def next_row():
            nonlocal pending
            pending = None
            job = next(jobs, None)
            if job is not None:
                name, alg = job
                r = measure(self.maps[name], alg)
                table.insert("", "end", values=(name, alg, r.length, len(r.visited),
                                                f"{r.milliseconds:.3f}"))
                pending = window.after(1, next_row)

        def close():
            if pending is not None:
                window.after_cancel(pending)
            window.destroy()

        window.protocol("WM_DELETE_WINDOW", close)
        next_row()
        return table


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
