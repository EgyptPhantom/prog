"""Labirinta risinātājs: BFS, DFS un A* ar karšu automātisku atrašanu."""

from __future__ import annotations

import argparse
import heapq
import time
from collections import deque
from pathlib import Path


MAZE_DIR = Path(__file__).resolve().parent.parent
MOVES = ((-1, 0), (1, 0), (0, -1), (0, 1))


def load_maze(path: Path):
    rows = path.read_text(encoding="utf-8-sig").splitlines()
    if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows):
        raise ValueError("Kartei jābūt taisnstūrveida rindām.")
    starts, goals = [], []
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            if cell not in "# AB":
                raise ValueError(f"Nederīgs simbols kartē: {cell!r}")
            if cell == "A":
                starts.append((r, c))
            elif cell == "B":
                goals.append((r, c))
    if len(starts) != 1 or len(goals) != 1:
        raise ValueError("Kartei vajadzīgs tieši viens A un viens B.")
    return rows, starts[0], goals[0]


def neighbors(maze, cell):
    r, c = cell
    for dr, dc in MOVES:
        nr, nc = r + dr, c + dc
        if 0 <= nr < len(maze) and 0 <= nc < len(maze[0]) and maze[nr][nc] != "#":
            yield nr, nc


def restore_path(parent, goal):
    path = []
    while goal is not None:
        path.append(goal)
        goal = parent[goal]
    return path[::-1]


def search(maze, start, goal, algorithm):
    """Atgriež maršrutu, apmeklēto šūnu skaitu un laiku sekundēs."""
    began = time.perf_counter()
    parent = {start: None}
    visited = 0
    if algorithm == "BFS":
        frontier = deque([start])
        while frontier:
            current = frontier.popleft()
            visited += 1
            if current == goal:
                break
            for nxt in neighbors(maze, current):
                if nxt not in parent:
                    parent[nxt] = current
                    frontier.append(nxt)
    elif algorithm == "DFS":
        frontier = [start]
        while frontier:
            current = frontier.pop()
            visited += 1
            if current == goal:
                break
            for nxt in neighbors(maze, current):
                if nxt not in parent:
                    parent[nxt] = current
                    frontier.append(nxt)
    else:  # A*, ar Manhetena attālumu kā heuristiku
        distance = lambda p: abs(p[0] - goal[0]) + abs(p[1] - goal[1])
        frontier = [(distance(start), 0, start)]
        costs = {start: 0}
        while frontier:
            _, cost, current = heapq.heappop(frontier)
            if cost != costs[current]:
                continue
            visited += 1
            if current == goal:
                break
            for nxt in neighbors(maze, current):
                new_cost = cost + 1
                if new_cost < costs.get(nxt, float("inf")):
                    costs[nxt] = new_cost
                    parent[nxt] = current
                    heapq.heappush(frontier, (new_cost + distance(nxt), new_cost, nxt))
    elapsed = time.perf_counter() - began
    return (restore_path(parent, goal) if goal in parent else None, visited, elapsed)


def render(maze, path):
    marked = set(path or ())
    return "\n".join(
        "".join("*" if (r, c) in marked and maze[r][c] not in "AB" else cell
                for c, cell in enumerate(row))
        for r, row in enumerate(maze)
    )


def discover_maps():
    """Atrod visas teksta kartes kopīgajā maze mapē un apakšmapēs."""
    return sorted(p for p in MAZE_DIR.rglob("*.txt") if p.is_file())


def main():
    parser = argparse.ArgumentParser(description="Atrisini un salīdzini labirintus.")
    parser.add_argument("karte", nargs="?", help="kartes .txt fails; bez tā parāda atrastās kartes")
    parser.add_argument("--list", action="store_true", help="uzskaitīt automātiski atrastās kartes")
    parser.add_argument("--algorithm", choices=("BFS", "DFS", "A*"), default="BFS")
    args = parser.parse_args()
    maps = discover_maps()
    if args.list or not args.karte:
        print("Atrastas kartes:")
        for i, path in enumerate(maps, 1):
            print(f"{i:>3}. {path.relative_to(MAZE_DIR)}")
        if not args.karte:
            print("\nLieto: python maze/Enia/maze_solver.py <kartes-fails>")
            return
    path = Path(args.karte)
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    maze, start, goal = load_maze(path)
    print(f"Karte: {path.name} ({len(maze)} x {len(maze[0])})")
    results = {}
    for name in ("BFS", "DFS", "A*"):
        route, visited, elapsed = search(maze, start, goal, name)
        results[name] = route
        steps = len(route) - 1 if route else "nav ceļa"
        print(f"{name:>3}: soļi={steps}, pārbaudītas šūnas={visited}, laiks={elapsed:.6f} s")
    print(f"\nKartes attēlojums ({args.algorithm}; * apzīmē atrasto ceļu):")
    print(render(maze, results[args.algorithm]))


if __name__ == "__main__":
    main()
