"""Konveja Game of Life ar tkinter.  Palaišana: python3 life.py"""
import random
import tkinter as tk
from tkinter import ttk

ROWS, COLS, SIZE = 50, 70, 12
DEAD = "#101820"
AGE_COLORS = ["#7CFC8A", "#4ADEDE", "#4C8DFF", "#A56CFF", "#FF5FA2"]  # jauna -> veca

RULES = {
    "Conway B3/S23": "B3/S23",
    "HighLife B36/S23": "B36/S23",
    "Day & Night B3678/S34678": "B3678/S34678",
    "Seeds B2/S": "B2/S",
}


def pattern(drawing):
    """Zīmējumu ar 'O' pārvērš dzīvo šūnu (rinda, kolonna) sarakstā."""
    return [(r, c) for r, line in enumerate(drawing.split()) for c, ch in enumerate(line) if ch == "O"]


PULSAR_BAR = "..OOO...OOO.."
PULSAR_SIDE = "O....O.O....O"
PULSAR_GAP = "............."

PATTERNS = {
    "Glider": pattern(".O. ..O OOO"),
    "Blinker": pattern("OOO"),
    "Pulsar": pattern(" ".join([PULSAR_BAR, PULSAR_GAP, PULSAR_SIDE, PULSAR_SIDE, PULSAR_SIDE, PULSAR_BAR,
                                PULSAR_GAP, PULSAR_BAR, PULSAR_SIDE, PULSAR_SIDE, PULSAR_SIDE, PULSAR_GAP,
                                PULSAR_BAR])),
    "Glider gun": pattern("""
        ........................O...........
        ......................O.O...........
        ............OO......OO............OO
        ...........O...O....OO............OO
        OO........O.....O...OO..............
        OO........O...O.OO....O.O...........
        ..........O.....O.......O...........
        ...........O...O....................
        ............OO......................
    """),
}


# ---------------------------------------------------------------- noteikumi

def parse_rule(text):
    """'B3/S23' -> ({3}, {2, 3}): pie cik kaimiņiem šūna dzimst un izdzīvo."""
    birth, survive = text.upper().split("/")
    return {int(d) for d in birth.lstrip("B")}, {int(d) for d in survive.lstrip("S")}


def count_neighbors(grid, r, c, wrap):
    rows, cols = len(grid), len(grid[0])
    total = 0
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr == dc == 0:
                continue
            y, x = r + dr, c + dc
            if wrap:  # laukuma malas savienotas
                y, x = y % rows, x % cols
            if 0 <= y < rows and 0 <= x < cols and grid[y][x]:
                total += 1
    return total


def next_generation(grid, birth, survive, wrap):
    """Šūnas vērtība ir tās vecums (0 = mirusi).

    Veido JAUNU laukumu, lai visas šūnas mainītos vienlaikus.
    """
    new = []
    for r, row in enumerate(grid):
        new_row = []
        for c, age in enumerate(row):
            n = count_neighbors(grid, r, c, wrap)
            alive = n in survive if age else n in birth
            new_row.append(age + 1 if alive else 0)
        new.append(new_row)
    return new


def empty(rows=ROWS, cols=COLS):
    return [[0] * cols for _ in range(rows)]


def place(grid, cells):
    """Ieliek figūru laukuma vidū."""
    top = (len(grid) - max(r for r, _ in cells)) // 2
    left = (len(grid[0]) - max(c for _, c in cells)) // 2
    for r, c in cells:
        grid[top + r][left + c] = 1


# ---------------------------------------------------------------- logs

class App:
    def __init__(self, root):
        self.root = root
        root.title("Game of Life")
        root.resizable(False, False)
        self.grid = empty()
        self.generation = 0
        self.job = None
        self.paint = 1

        top = ttk.Frame(root, padding=6)
        top.pack(fill="x")
        self.start_btn = ttk.Button(top, text="Start", command=self.toggle)
        self.start_btn.pack(side="left")
        for text, command in (("Step", self.step), ("Random", self.randomize), ("Clear", self.clear)):
            ttk.Button(top, text=text, command=command).pack(side="left", padx=2)
        ttk.Label(top, text="Speed").pack(side="left", padx=(10, 2))
        self.speed = tk.IntVar(value=10)
        ttk.Scale(top, from_=1, to=30, variable=self.speed, length=120).pack(side="left")
        self.wrap = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="Wrap edges", variable=self.wrap).pack(side="left", padx=10)

        second = ttk.Frame(root, padding=(6, 0, 6, 6))
        second.pack(fill="x")
        ttk.Label(second, text="Figure").pack(side="left")
        self.figure = ttk.Combobox(second, values=list(PATTERNS), state="readonly", width=12)
        self.figure.pack(side="left", padx=4)
        self.figure.bind("<<ComboboxSelected>>", lambda _e: self.load(self.figure.get()))
        ttk.Label(second, text="Rule").pack(side="left", padx=(10, 0))
        self.rule = ttk.Combobox(second, values=list(RULES), state="readonly", width=24)
        self.rule.current(0)
        self.rule.pack(side="left", padx=4)
        self.info = ttk.Label(second)
        self.info.pack(side="right")

        self.canvas = tk.Canvas(root, width=COLS * SIZE, height=ROWS * SIZE, bg=DEAD, highlightthickness=0)
        self.canvas.pack()
        # taisnstūrus izveido vienreiz, pēc tam maina tikai krāsu
        self.rects = [[self.canvas.create_rectangle(c * SIZE, r * SIZE, (c + 1) * SIZE, (r + 1) * SIZE,
                                                    fill=DEAD, outline="#223040")
                       for c in range(COLS)] for r in range(ROWS)]
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<B1-Motion>", self.drag)
        root.bind("<space>", lambda _e: self.toggle())
        self.draw()

    def draw(self):
        for row, rects in zip(self.grid, self.rects):
            for age, rect in zip(row, rects):
                color = AGE_COLORS[min((age - 1) // 3, len(AGE_COLORS) - 1)] if age else DEAD
                self.canvas.itemconfig(rect, fill=color)
        alive = sum(1 for row in self.grid for age in row if age)
        self.info.config(text=f"Generation: {self.generation}   Alive: {alive}")

    def step(self):
        birth, survive = parse_rule(RULES[self.rule.get()])
        self.grid = next_generation(self.grid, birth, survive, self.wrap.get())
        self.generation += 1
        self.draw()

    def run(self):
        self.step()
        self.job = self.root.after(int(1000 / self.speed.get()), self.run)

    def stop(self):
        if self.job:
            self.root.after_cancel(self.job)
            self.job = None
        self.start_btn.config(text="Start")

    def toggle(self):
        if self.job:
            self.stop()
        else:
            self.start_btn.config(text="Pause")
            self.run()

    def clear(self):
        self.stop()
        self.grid, self.generation = empty(), 0
        self.draw()

    def randomize(self):
        self.clear()
        self.grid = [[int(random.random() < 0.25) for _ in range(COLS)] for _ in range(ROWS)]
        self.draw()

    def load(self, name):
        self.clear()
        place(self.grid, PATTERNS[name])
        self.draw()

    def cell(self, event):
        r, c = event.y // SIZE, event.x // SIZE
        return (r, c) if 0 <= r < ROWS and 0 <= c < COLS else None

    def click(self, event):
        spot = self.cell(event)
        if spot:
            r, c = spot
            self.paint = 0 if self.grid[r][c] else 1  # uz dzīvas šūnas = dzēš
            self.drag(event)

    def drag(self, event):
        spot = self.cell(event)
        if spot:
            r, c = spot
            self.grid[r][c] = self.paint
            self.draw()


if __name__ == "__main__":
    window = tk.Tk()
    app = App(window)
    app.load("Glider gun")
    window.mainloop()
