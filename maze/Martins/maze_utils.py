"""Kopīga labirintu ielāde un karšu atrašana."""
from pathlib import Path

MAZE_ROOT = Path(__file__).resolve().parents[1]


def load_maze_file(path):
    rows = Path(path).read_text(encoding="utf-8").splitlines()
    if not rows or any(len(row) != len(rows[0]) for row in rows):
        raise ValueError("Labirintam jābūt taisnstūrveida.")
    if any(cell not in "# AB" for row in rows for cell in row):
        raise ValueError("Atļauti tikai simboli #, atstarpe, A un B.")
    if sum(row.count("A") for row in rows) != 1:
        raise ValueError("Labirintā jābūt tieši vienam sākumam A.")
    if sum(row.count("B") for row in rows) != 1:
        raise ValueError("Labirintā jābūt tieši vienām beigām B.")
    return [list(row) for row in rows]


def discover_maze_files():
    maze_files = {}
    for path in sorted(MAZE_ROOT.rglob("*.txt")):
        try:
            load_maze_file(path)
        except ValueError:
            continue
        maze_files[path.relative_to(MAZE_ROOT).as_posix()] = path
    return maze_files


def add_maze_file(maze_files, path):
    path = Path(path).resolve()
    for label, candidate in maze_files.items():
        if candidate.resolve() == path:
            return label

    try:
        label = path.relative_to(MAZE_ROOT).as_posix()
    except ValueError:
        label = path.name
        if label in maze_files:
            label = f"{path.parent.name}/{label}"
        while label in maze_files:
            label = f"{path.parent.name}/{label}"
    maze_files[label] = path
    return label


def default_maze_label(maze_files, preferred="maze_15x25.txt"):
    if preferred in maze_files:
        return preferred
    return next(iter(maze_files), None)
