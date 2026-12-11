"""Labirinta risinātājs ar PacMan animāciju un algoritmu salīdzinājumu.

    python maze/Gundars/labirints.py               # grafiskā programma
    python maze/Gundars/labirints.py --salidzinat  # tabula konsolē: visas kartes × visi algoritmi
    python maze/Gundars/labirints.py --jauna-karte fails.txt [--seed 7]   # uzģenerē jaunu karti

Kartes programma atrod pati: visi .txt faili mapē maze/ un kursa biedru apakšmapēs.
Vienādas kartes (kopijas) rāda vienu reizi, nederīgus failus izlaiž un parāda, kāpēc.
Tikai Python standarta bibliotēka.
"""
import argparse
import heapq
import random
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAZE_ROOT = HERE.parent

WALLS, PATHS, STARTS, GOALS = "#X", " .", "AS", "BE"   # kopīgais formāts + biežākie citi apzīmējumi
MOVES = ((-1, 0), (0, 1), (1, 0), (0, -1))


# ---------------------------------------------------------------- kartes

@dataclass
class Maze:
    name: str
    path: Path
    grid: list            # True = siena
    start: tuple
    goal: tuple
    copies: list = field(default_factory=list)

    @property
    def height(self):
        return len(self.grid)

    @property
    def width(self):
        return len(self.grid[0])

    def free(self, cell):
        r, c = cell
        return 0 <= r < self.height and 0 <= c < self.width and not self.grid[r][c]

    def neighbours(self, cell):
        for dr, dc in MOVES:
            nxt = (cell[0] + dr, cell[1] + dc)
            if self.free(nxt):
                yield nxt


def parse_maze(path, name=None):
    """Nolasa karti. Ja tā neatbilst formātam, izmet ValueError ar iemeslu."""
    rows = path.read_text(encoding="utf-8", errors="replace").splitlines()
    while rows and not rows[-1].strip():
        rows.pop()
    if not rows:
        raise ValueError("tukšs fails")
    if len({len(row) for row in rows}) != 1:
        raise ValueError("rindas nav vienāda garuma (nav taisnstūris)")
    allowed = set(WALLS + PATHS + STARTS + GOALS)
    bad = sorted(set("".join(rows)) - allowed)
    if bad:
        raise ValueError(f"neatļauti simboli {''.join(bad)!r}")
    starts = [(r, c) for r, row in enumerate(rows) for c, ch in enumerate(row) if ch in STARTS]
    goals = [(r, c) for r, row in enumerate(rows) for c, ch in enumerate(row) if ch in GOALS]
    if len(starts) != 1 or len(goals) != 1:
        raise ValueError(f"jābūt tieši vienam sākumam un mērķim (ir {len(starts)} un {len(goals)})")
    grid = [[ch in WALLS for ch in row] for row in rows]
    return Maze(name or path.stem, path, grid, starts[0], goals[0])


def find_mazes(root=MAZE_ROOT):
    """Visas kartes mapē maze/ un apakšmapēs. Atgriež (kartes, izlaistie faili ar iemesliem)."""
    mazes, skipped, seen = [], [], {}
    files = sorted(p for p in root.rglob("*.txt") if "__pycache__" not in p.parts)
    # Savas kartes pirmās, tad kopīgās, tad kursa biedru
    files.sort(key=lambda p: (p.parent != HERE, p.parent != root, str(p).lower()))
    for path in files:
        rel = path.relative_to(root).as_posix()
        try:
            maze = parse_maze(path, rel)
        except (ValueError, OSError) as exc:
            skipped.append((rel, str(exc)))
            continue
        key = "\n".join("".join("#" if w else " " for w in row) for row in maze.grid) + f"{maze.start}{maze.goal}"
        if key in seen:
            seen[key].copies.append(rel)       # tā pati karte citā mapē
            continue
        seen[key] = maze
        mazes.append(maze)
    return mazes, skipped


# ---------------------------------------------------------------- algoritmi
# Katrs algoritms ir ģenerators: yield šūna, ko tas tikko apmeklēja (animācijai),
# return ceļš no sākuma līdz mērķim (saraksts) vai None.

def _path(parent, goal):
    path = [goal]
    while parent[path[-1]] is not None:
        path.append(parent[path[-1]])
    return path[::-1]


def bfs(maze):
    """Plašumā: rinda. Vienmēr atrod īsāko ceļu."""
    parent, queue = {maze.start: None}, deque([maze.start])
    while queue:
        cell = queue.popleft()
        yield cell
        if cell == maze.goal:
            return _path(parent, cell)
        for nxt in maze.neighbours(cell):
            if nxt not in parent:
                parent[nxt] = cell
                queue.append(nxt)
    return None


def dfs(maze):
    """Dziļumā: steks. Ātri iet dziļi, bet ceļš var būt garš."""
    parent, stack = {maze.start: None}, [maze.start]
    visited = set()
    while stack:
        cell = stack.pop()
        if cell in visited:
            continue
        visited.add(cell)
        yield cell
        if cell == maze.goal:
            return _path(parent, cell)
        for nxt in reversed(list(maze.neighbours(cell))):
            if nxt not in visited:
                parent[nxt] = cell
                stack.append(nxt)
    return None


def _manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def astar(maze):
    """A*: g (noietais) + h (Manhetenas attālums līdz mērķim). Īsākais ceļš, mazāk pārbaudīto šūnu."""
    g = {maze.start: 0}
    parent = {maze.start: None}
    heap = [(_manhattan(maze.start, maze.goal), 0, maze.start)]
    done = set()
    while heap:
        _, cost, cell = heapq.heappop(heap)
        if cell in done:
            continue
        done.add(cell)
        yield cell
        if cell == maze.goal:
            return _path(parent, cell)
        for nxt in maze.neighbours(cell):
            if cost + 1 < g.get(nxt, float("inf")):
                g[nxt], parent[nxt] = cost + 1, cell
                heapq.heappush(heap, (cost + 1 + _manhattan(nxt, maze.goal), cost + 1, nxt))
    return None


def greedy(maze):
    """Alkatīgais: tikai h. Bieži ļoti ātrs, bet ceļš nav garantēti īsākais."""
    parent, heap, done = {maze.start: None}, [(_manhattan(maze.start, maze.goal), maze.start)], set()
    while heap:
        _, cell = heapq.heappop(heap)
        if cell in done:
            continue
        done.add(cell)
        yield cell
        if cell == maze.goal:
            return _path(parent, cell)
        for nxt in maze.neighbours(cell):
            if nxt not in done and nxt not in parent:
                parent[nxt] = cell
                heapq.heappush(heap, (_manhattan(nxt, maze.goal), nxt))
    return None


def right_hand(maze):
    """Labās rokas likums: iet gar sienu. Ceļā var būt strupceļi un cilpas (tās saīsina beigās)."""
    cell, heading = maze.start, 1
    walk, limit = [cell], 4 * maze.width * maze.height
    yield cell
    while cell != maze.goal and len(walk) < limit:
        for turn in (1, 0, 3, 2):                    # pa labi, taisni, pa kreisi, atpakaļ
            d = (heading + turn) % 4
            nxt = (cell[0] + MOVES[d][0], cell[1] + MOVES[d][1])
            if maze.free(nxt):
                cell, heading = nxt, d
                break
        else:
            return None                              # ieslēgts
        walk.append(cell)
        yield cell
    if cell != maze.goal:
        return None
    path, index = [], {}                             # izmet cilpas: atstāj vienkāršu ceļu
    for step in walk:
        if step in index:
            for removed in path[index[step] + 1:]:
                del index[removed]
            del path[index[step] + 1:]
        else:
            index[step] = len(path)
            path.append(step)
    return path


ALGORITHMS = {"BFS (plašumā)": bfs, "DFS (dziļumā)": dfs, "A*": astar, "Alkatīgais": greedy,
              "Labās rokas likums": right_hand}


@dataclass
class Result:
    algorithm: str
    path: list
    visited: list
    ms: float

    @property
    def steps(self):
        return len(self.path) - 1 if self.path else None


def solve(maze, name, record=True):
    """Izpilda algoritmu. Laiku mēra bez animācijas (vidēji vairākās palaišanās)."""
    gen = ALGORITHMS[name](maze)
    visited = []
    try:
        while True:
            visited.append(next(gen))
    except StopIteration as stop:
        path = stop.value
    repeats = max(1, min(20, 20000 // max(1, len(visited))))
    started = time.perf_counter()
    for _ in range(repeats):
        for _ in ALGORITHMS[name](maze):
            pass
    ms = (time.perf_counter() - started) * 1000 / repeats
    return Result(name, path or [], visited if record else [], ms)


# ---------------------------------------------------------------- jauna karte

def generate(height, width, seed, loops=0.06, room=True):
    """Nejauša karte: dziļuma meklēšanas labirints + izjauktas sienas cilpām + istaba vidū.

    Cilpas nozīmē, ka ceļu ir vairāki un algoritmi atrod dažāda garuma ceļus.
    """
    rng = random.Random(seed)
    height, width = height | 1, width | 1
    grid = [["#"] * width for _ in range(height)]
    stack = [(1, 1)]
    grid[1][1] = " "
    while stack:
        r, c = stack[-1]
        options = [(r + dr * 2, c + dc * 2, dr, dc) for dr, dc in MOVES
                   if 0 < r + dr * 2 < height - 1 and 0 < c + dc * 2 < width - 1 and grid[r + dr * 2][c + dc * 2] == "#"]
        if not options:
            stack.pop()
            continue
        nr, nc, dr, dc = rng.choice(options)
        grid[r + dr][c + dc] = grid[nr][nc] = " "
        stack.append((nr, nc))
    inner = [(r, c) for r in range(1, height - 1) for c in range(1, width - 1) if grid[r][c] == "#"
             and ((grid[r - 1][c] == grid[r + 1][c] == " ") != (grid[r][c - 1] == grid[r][c + 1] == " "))]
    for r, c in rng.sample(inner, int(len(inner) * loops)):
        grid[r][c] = " "
    if room:                                                    # atvērta istaba vidū ar kolonnām
        r0, c0 = height // 2 - 3, width // 2 - 6
        for r in range(r0, r0 + 7):
            for c in range(c0, c0 + 13):
                grid[r][c] = "#" if (r - r0) % 3 == 0 and (c - c0) % 4 == 0 and 0 < r - r0 < 6 else " "
    grid[height // 2 | 1][1] = "A"                              # sākums kreisajā malā
    grid[1][width - 2] = "B"                                    # mērķis augšējā labajā stūrī
    return "\n".join("".join(row) for row in grid) + "\n"


# ---------------------------------------------------------------- konsole

def compare_all(mazes):
    """Visas kartes × visi algoritmi: soļi, pārbaudītās šūnas un laiks."""
    rows = []
    for maze in mazes:
        for name in ALGORITHMS:
            r = solve(maze, name)
            rows.append((maze, r))
    return rows


def print_table(mazes, skipped):
    print(f"Atrastas {len(mazes)} dažādas kartes.")
    for rel, why in skipped:
        print(f"  izlaists {rel}: {why}")
    print()
    print(f"{'Karte':<36}{'Izmērs':>9}  {'Algoritms':<20}{'Soļi':>6}{'Pārbaudītas':>13}{'Laiks, ms':>11}")
    for maze, r in compare_all(mazes):
        size = f"{maze.height}×{maze.width}"
        steps = r.steps if r.steps is not None else "—"
        print(f"{maze.name[:35]:<36}{size:>9}  {r.algorithm:<20}{steps:>6}{len(r.visited):>13}{r.ms:>11.2f}")


# ---------------------------------------------------------------- grafiskā programma

def run_gui():
    import tkinter as tk
    from tkinter import ttk

    WALL, FLOOR, SEEN, PATH_C, DOT = "#1d2340", "#05060f", "#23407a", "#d9601a", "#ffe9a8"
    mazes, skipped = find_mazes()
    if not mazes:
        raise SystemExit("Nav atrasta neviena karte")

    root = tk.Tk()
    root.title("Labirints — Gundars")
    root.configure(bg="#0b0d1a")
    canvas = tk.Canvas(root, width=900, height=620, bg=FLOOR, highlightthickness=0)
    canvas.grid(row=0, column=0, rowspan=2, padx=8, pady=8)
    side = ttk.Frame(root, padding=8)
    side.grid(row=0, column=1, sticky="n")

    labels = [f"{m.name}  ({m.height}×{m.width})" + (f"  +{len(m.copies)} kopijas" if m.copies else "") for m in mazes]
    maze_var = tk.StringVar(value=labels[0])
    alg_var = tk.StringVar(value="A*")
    speed_var = tk.IntVar(value=3)
    status = tk.StringVar()

    ttk.Label(side, text="Karte").pack(anchor="w")
    ttk.Combobox(side, textvariable=maze_var, values=labels, state="readonly", width=46).pack(anchor="w")
    ttk.Label(side, text="Algoritms").pack(anchor="w", pady=(8, 0))
    ttk.Combobox(side, textvariable=alg_var, values=list(ALGORITHMS), state="readonly", width=24).pack(anchor="w")
    ttk.Label(side, text="Ātrums").pack(anchor="w", pady=(8, 0))
    ttk.Scale(side, from_=1, to=5, variable=speed_var, orient="horizontal", length=200).pack(anchor="w")
    buttons = ttk.Frame(side)
    buttons.pack(anchor="w", pady=8)

    from tkinter import font as tkfont
    line = tkfont.nametofont("TkDefaultFont").metrics("linespace")
    ttk.Style(root).configure("Treeview", rowheight=int(line * 1.35))
    em = tkfont.nametofont("TkDefaultFont").measure("0")
    table = ttk.Treeview(side, columns=("alg", "steps", "seen", "ms"), show="headings", height=14)
    for col, text, width in (("alg", "Algoritms / karte", 30 * em), ("steps", "Soļi", 7 * em),
                             ("seen", "Pārbaudītas", 12 * em), ("ms", "Laiks, ms", 10 * em)):
        table.heading(col, text=text)
        table.column(col, width=width, anchor="w" if col == "alg" else "e")
    table.pack(anchor="w")
    ttk.Label(side, textvariable=status, wraplength=430, justify="left").pack(anchor="w", pady=6)
    skipped_text = "\n".join(f"izlaists {rel}: {why}" for rel, why in skipped)
    ttk.Label(side, text=skipped_text, foreground="#a33", wraplength=430, justify="left").pack(anchor="w")
    ttk.Label(side, text="Zils — pārbaudītās šūnas, punkti — atrastais ceļš, PacMan tos apēd (oranžs — noietais).",
              wraplength=430).pack(anchor="w", pady=4)

    state = {"job": None, "cell": 1, "ox": 0, "oy": 0, "anim": 0}

    def current():
        return mazes[labels.index(maze_var.get())]

    def stop():
        if state["job"]:
            root.after_cancel(state["job"])
            state["job"] = None
        state["anim"] += 1

    def rect(cell, color, tag):
        s, (r, c) = state["cell"], cell
        x, y = state["ox"] + c * s, state["oy"] + r * s
        return canvas.create_rectangle(x, y, x + s, y + s, fill=color, outline="", tags=tag)

    def draw_maze(*_):
        stop()
        maze = current()
        canvas.delete("all")
        s = max(1, min(32, 900 // maze.width, 620 // maze.height))
        state.update(cell=s, ox=(900 - s * maze.width) // 2, oy=(620 - s * maze.height) // 2)
        for r, row in enumerate(maze.grid):
            c = 0
            while c < len(row):                                  # sienas zīmē pa joslām — ātrāk lielām kartēm
                if row[c]:
                    end = c
                    while end < len(row) and row[end]:
                        end += 1
                    x, y = state["ox"] + c * s, state["oy"] + r * s
                    canvas.create_rectangle(x, y, x + (end - c) * s, y + s, fill=WALL, outline="")
                    c = end
                else:
                    c += 1
        rect(maze.start, "#3fa9ff", "fixed")
        rect(maze.goal, "#ff5a5a", "fixed")
        status.set(f"{maze.name}: {maze.height}×{maze.width}, sākums {maze.start}, mērķis {maze.goal}"
                   + (f"\nTā pati karte arī: {', '.join(maze.copies)}" if maze.copies else ""))

    def pacman(cell, heading, mouth):
        canvas.delete("pac")
        s, (r, c) = state["cell"], cell
        x, y = state["ox"] + c * s, state["oy"] + r * s
        angle = {(0, 1): 0, (-1, 0): 90, (0, -1): 180, (1, 0): 270}.get(heading, 0)
        opening = 50 if mouth else 8
        pad = max(0, s // 10)
        canvas.create_arc(x + pad, y + pad, x + s - pad, y + s - pad, start=angle + opening / 2,
                          extent=360 - opening, fill="#ffe600", outline="", tags="pac")

    def animate(maze, result, then=None):
        """1) pārbaudītās šūnas zilā krāsā, 2) punkti uz ceļa, 3) PacMan tos apēd."""
        draw_maze()
        token = state["anim"]
        speed = int(round(speed_var.get()))
        explore_ms = {1: 15000, 2: 7000, 3: 3000, 4: 1200, 5: 400}[speed]   # cik ilgi rāda izpēti
        per_frame = max(1, -(-len(result.visited) // max(1, explore_ms // 15)))
        visited = [c for c in result.visited if c not in (maze.start, maze.goal)]
        s = state["cell"]

        def explore(i=0):
            if token != state["anim"]:
                return
            for cell in visited[i:i + per_frame]:
                rect(cell, SEEN, "seen")
            if i + per_frame < len(visited):
                state["job"] = root.after(15, explore, i + per_frame)
            else:
                place_dots()

        def place_dots():
            for cell in result.path[1:-1]:
                r, c = cell
                x, y = state["ox"] + c * s + s / 2, state["oy"] + r * s + s / 2
                d = max(1, s / 6)
                canvas.create_oval(x - d, y - d, x + d, y + d, fill=DOT, outline="", tags=f"dot{r}_{c}")
            eat(0)

        delay = {1: 120, 2: 60, 3: 25, 4: 8, 5: 1}[speed]
        step_by = max(1, len(result.path) // 400) if speed >= 4 else 1

        def eat(i):
            if token != state["anim"]:
                return
            if i >= len(result.path):
                canvas.delete("pac")
                if then:
                    then()
                return
            cell = result.path[i]
            prev = result.path[i - 1] if i else cell
            for j in range(max(0, i - step_by + 1), i + 1):
                r, c = result.path[j]
                canvas.delete(f"dot{r}_{c}")
                if 0 < j < len(result.path) - 1:
                    rect(result.path[j], PATH_C, "trail")
            canvas.tag_raise("fixed")
            pacman(cell, (cell[0] - prev[0], cell[1] - prev[1]), i % 2 == 0)
            state["job"] = root.after(delay, eat, i + step_by)

        explore()

    def solve_one():
        maze = current()
        result = solve(maze, alg_var.get())
        table.delete(*table.get_children())
        add_row(result)
        if not result.path:
            status.set(f"{result.algorithm}: ceļš nav atrasts")
            return
        status.set(f"{result.algorithm}: ceļā {result.steps} soļi, pārbaudītas {len(result.visited)} šūnas, "
                   f"{result.ms:.2f} ms")
        animate(maze, result)

    def add_row(r, prefix=""):
        table.insert("", "end", values=(prefix + r.algorithm, r.steps if r.path else "—", len(r.visited),
                                        f"{r.ms:.2f}"))

    def compare_algorithms():
        maze = current()
        results = [solve(maze, name) for name in ALGORITHMS]
        table.delete(*table.get_children())
        for r in results:
            add_row(r)
        found = [r for r in results if r.path]
        shortest = min(found, key=lambda r: r.steps)
        fastest = min(found, key=lambda r: r.ms)
        fewest = min(found, key=lambda r: len(r.visited))
        status.set(f"Īsākais ceļš: {shortest.algorithm} ({shortest.steps} soļi). Ātrākais: {fastest.algorithm} "
                   f"({fastest.ms:.2f} ms). Mazāk pārbaudīto šūnu: {fewest.algorithm} ({len(fewest.visited)}).\n"
                   "Animācija rāda visus pēc kārtas.")
        queue = list(found)

        def next_one():
            if queue:
                r = queue.pop(0)
                status.set(status.get().split("\n▶")[0] + f"\n▶ {r.algorithm}")
                animate(maze, r, then=lambda: root.after(600, next_one))
        next_one()

    def compare_maps():
        stop()
        table.delete(*table.get_children())
        status.set("Salīdzina visas kartes ...")
        root.update()
        for maze in mazes:
            parent = table.insert("", "end", values=(f"{maze.name} ({maze.height}×{maze.width})", "", "", ""),
                                  open=True)
            del parent
            for name in ALGORITHMS:
                add_row(solve(maze, name, record=True), prefix="    ")
        status.set("Soļi = atrastā ceļa garums. Pārbaudītas = cik šūnas algoritms apskatīja. "
                   "Laiks — vidēji vairākās palaišanās, bez animācijas.")

    ttk.Button(buttons, text="Risināt", command=solve_one).grid(row=0, column=0, padx=2)
    ttk.Button(buttons, text="Salīdzināt algoritmus", command=compare_algorithms).grid(row=0, column=1, padx=2)
    ttk.Button(buttons, text="Visas kartes", command=compare_maps).grid(row=0, column=2, padx=2)
    maze_var.trace_add("write", draw_maze)
    draw_maze()
    root.after(300, solve_one)
    root.mainloop()


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Labirinta risinātājs")
    parser.add_argument("--salidzinat", action="store_true", help="tabula konsolē bez grafikas")
    parser.add_argument("--jauna-karte", metavar="FAILS", help="uzģenerēt jaunu karti")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--izmers", type=int, nargs=2, default=(31, 61), metavar=("RINDAS", "KOLONNAS"))
    args = parser.parse_args()
    if args.jauna_karte:
        target = Path(args.jauna_karte)
        target.write_text(generate(*args.izmers, seed=args.seed), encoding="utf-8")
        print(f"Saglabāts {target}")
    elif args.salidzinat:
        print_table(*find_mazes())
    else:
        run_gui()


if __name__ == "__main__":
    main()
