"""Conway's Game of Life with a small Tkinter interface (standard library only)."""

import json
import random
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


CELL = 18
ROWS = 32
COLS = 48
CELL_COLORS = ("#55d6a5", "#62b6ff", "#ffca5c", "#ff7b9c", "#bd8cff", "#57d6d0")
BACKGROUND = "#101820"
GRID = "#26343d"


def next_generation(board):
    """Return the next board using Conway's rules and dead cells beyond edges."""
    rows, cols = len(board), len(board[0])
    result = [[False] * cols for _ in range(rows)]
    for row in range(rows):
        for col in range(cols):
            neighbors = sum(
                board[nr][nc]
                for nr in range(max(0, row - 1), min(rows, row + 2))
                for nc in range(max(0, col - 1), min(cols, col + 2))
                if (nr, nc) != (row, col)
            )
            result[row][col] = neighbors == 3 or (board[row][col] and neighbors == 2)
    return result


PATTERNS = {
    "Glider": [(1, 0), (2, 1), (0, 2), (1, 2), (2, 2)],
    "Small exploder": [(1, 0), (0, 1), (1, 1), (2, 1), (0, 2), (2, 2), (1, 3)],
    "Blinker": [(0, 0), (0, 1), (0, 2)],
    "Toad": [(0, 1), (0, 2), (0, 3), (1, 0), (1, 1), (1, 2)],
    "Pulsar": [
        (r, c)
        for r, c in [
            (2, 4), (2, 5), (2, 6), (2, 10), (2, 11), (2, 12),
            (4, 2), (4, 7), (4, 9), (4, 14), (5, 2), (5, 7), (5, 9), (5, 14),
            (6, 2), (6, 7), (6, 9), (6, 14), (7, 4), (7, 5), (7, 6), (7, 10), (7, 11), (7, 12),
        ]
        + [
            (r, 16 - c)
            for r, c in [
                (2, 4), (2, 5), (2, 6), (2, 10), (2, 11), (2, 12),
                (4, 2), (4, 7), (4, 9), (4, 14), (5, 2), (5, 7), (5, 9), (5, 14),
                (6, 2), (6, 7), (6, 9), (6, 14), (7, 4), (7, 5), (7, 6), (7, 10), (7, 11), (7, 12),
            ]
        ]
        + [(16 - r, c) for r, c in [(2, 4), (2, 5), (2, 6), (4, 2), (4, 7), (5, 2), (5, 7), (6, 2), (6, 7)]]
        + [(16 - r, 16 - c) for r, c in [(2, 4), (2, 5), (2, 6), (4, 2), (4, 7), (5, 2), (5, 7), (6, 2), (6, 7)]]
    ],
}


class GameOfLife:
    def __init__(self, root):
        self.root = root
        self.root.title("Dzīvības spēle | Conway's Game of Life")
        self.root.configure(bg=BACKGROUND)
        self.root.resizable(False, False)
        self.board = [[False] * COLS for _ in range(ROWS)]
        self.generation = 0
        self.running = False
        self.after_id = None
        self.last_painted = None

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TButton", padding=(9, 6), font=("Segoe UI", 9))
        style.configure("TLabel", background=BACKGROUND, foreground="#eaf2f5", font=("Segoe UI", 10))
        style.configure("TCombobox", padding=4)

        toolbar = tk.Frame(root, bg=BACKGROUND, padx=10, pady=10)
        toolbar.pack(fill="x")
        self.play_button = ttk.Button(toolbar, text="▶ Sākt", command=self.toggle)
        self.play_button.pack(side="left", padx=(0, 5))
        ttk.Button(toolbar, text="⏭ Solis", command=self.step).pack(side="left", padx=5)
        ttk.Button(toolbar, text="Notīrīt", command=self.clear).pack(side="left", padx=5)
        ttk.Button(toolbar, text="🎲 Nejauši", command=self.randomize).pack(side="left", padx=5)
        ttk.Label(toolbar, text="Figūra:").pack(side="left", padx=(12, 4))
        self.pattern = tk.StringVar(value="Glider")
        chooser = ttk.Combobox(toolbar, textvariable=self.pattern, values=list(PATTERNS), width=15, state="readonly")
        chooser.pack(side="left", padx=4)
        ttk.Button(toolbar, text="Ievietot", command=self.place_pattern).pack(side="left", padx=5)

        toolbar2 = tk.Frame(root, bg=BACKGROUND, padx=10, pady=0)
        toolbar2.pack(fill="x")
        ttk.Label(toolbar2, text="Ātrums:").pack(side="left", padx=(0, 4))
        self.speed = tk.IntVar(value=140)
        ttk.Scale(toolbar2, from_=40, to=500, variable=self.speed, length=150).pack(side="left", padx=4)
        ttk.Button(toolbar2, text="Saglabāt…", command=self.save).pack(side="right", padx=5)
        ttk.Button(toolbar2, text="Atvērt…", command=self.load).pack(side="right", padx=5)

        self.canvas = tk.Canvas(
            root, width=COLS * CELL, height=ROWS * CELL,
            bg=BACKGROUND, highlightthickness=1, highlightbackground="#41515a",
        )
        self.canvas.pack(padx=10, pady=(0, 8))
        self.canvas.bind("<Button-1>", self.paint)
        self.canvas.bind("<B1-Motion>", self.paint)
        self.canvas.bind("<ButtonRelease-1>", self.finish_paint)
        self.canvas.bind("<Button-3>", self.erase)
        self.canvas.bind("<B3-Motion>", self.erase)
        self.canvas.bind("<ButtonRelease-3>", self.finish_paint)

        footer = tk.Frame(root, bg=BACKGROUND, padx=12, pady=0)
        footer.pack(fill="x")
        self.status = ttk.Label(footer, text="0. paaudze  •  0 dzīvas šūnas")
        self.status.pack(side="left")
        ttk.Label(footer, text="Kreisais klikšķis: zīmēt   •   Labais klikšķis: dzēst").pack(side="right")
        self.draw()

    def draw(self):
        self.canvas.delete("all")
        for row in range(ROWS):
            for col in range(COLS):
                x, y = col * CELL, row * CELL
                if self.board[row][col]:
                    color = CELL_COLORS[(row // 6 + col // 8) % len(CELL_COLORS)]
                    self.canvas.create_rectangle(x + 1, y + 1, x + CELL - 1, y + CELL - 1, fill=color, outline="")
                else:
                    self.canvas.create_rectangle(x, y, x + CELL, y + CELL, outline=GRID, width=1)
        count = sum(sum(row) for row in self.board)
        self.status.configure(text=f"{self.generation}. paaudze  •  {count} dzīvas šūnas")

    def cell_at(self, event):
        col, row = event.x // CELL, event.y // CELL
        return (row, col) if 0 <= row < ROWS and 0 <= col < COLS else None

    def paint(self, event):
        cell = self.cell_at(event)
        if cell and cell != self.last_painted:
            row, col = cell
            self.board[row][col] = True
            self.last_painted = cell
            self.draw()

    def erase(self, event):
        cell = self.cell_at(event)
        if cell and cell != self.last_painted:
            row, col = cell
            self.board[row][col] = False
            self.last_painted = cell
            self.draw()

    def finish_paint(self, _event):
        self.last_painted = None

    def step(self):
        self.stop()
        self.board = next_generation(self.board)
        self.generation += 1
        self.draw()

    def toggle(self):
        if self.running:
            self.stop()
        else:
            self.running = True
            self.play_button.configure(text="⏸ Pauze")
            self.advance()

    def advance(self):
        if self.running:
            self.board = next_generation(self.board)
            self.generation += 1
            self.draw()
            delay = max(40, 540 - int(self.speed.get()))
            self.after_id = self.root.after(delay, self.advance)

    def stop(self):
        self.running = False
        self.play_button.configure(text="▶ Sākt")
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None

    def clear(self):
        self.stop()
        self.board = [[False] * COLS for _ in range(ROWS)]
        self.generation = 0
        self.draw()

    def randomize(self):
        self.stop()
        self.board = [[random.random() < 0.28 for _ in range(COLS)] for _ in range(ROWS)]
        self.generation = 0
        self.draw()

    def place_pattern(self):
        cells = PATTERNS[self.pattern.get()]
        height = max(row for row, _ in cells) + 1
        width = max(col for _, col in cells) + 1
        start_row, start_col = (ROWS - height) // 2, (COLS - width) // 2
        for row, col in cells:
            self.board[start_row + row][start_col + col] = True
        self.draw()

    def save(self):
        path = filedialog.asksaveasfilename(
            title="Saglabāt spēles stāvokli", defaultextension=".json",
            filetypes=[("Game of Life dati", "*.json"), ("Visi faili", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as file:
                json.dump({"board": self.board, "generation": self.generation}, file)
        except (OSError, TypeError) as error:
            messagebox.showerror("Neizdevās saglabāt", str(error))

    def load(self):
        path = filedialog.askopenfilename(
            title="Atvērt spēles stāvokli", filetypes=[("Game of Life dati", "*.json"), ("Visi faili", "*.*")]
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as file:
                data = json.load(file)
            board = data["board"]
            if len(board) != ROWS or any(len(row) != COLS for row in board):
                raise ValueError(f"Laukumam jābūt {ROWS} × {COLS} šūnām.")
            if any(not isinstance(cell, bool) for row in board for cell in row):
                raise ValueError("Failā ir nederīgas šūnu vērtības.")
            generation = int(data.get("generation", 0))
            if generation < 0:
                raise ValueError("Paaudzes numurs nevar būt negatīvs.")
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
            messagebox.showerror("Neizdevās atvērt", str(error))
            return
        self.stop()
        self.board, self.generation = board, generation
        self.draw()


if __name__ == "__main__":
    window = tk.Tk()
    GameOfLife(window)
    window.mainloop()
