"""Konveja dzīves spēle ar tkinter saskarni."""

import json
import random
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

ROWS, COLS = 50, 70
CELL = 10
CLASSIC, HIGHLIFE = "B3/S23", "B36/S23"
# Krāsas numurs atbilst vecumam. Vecākās šūnas saglabā pēdējo krāsu.
COLORS = ("#f8fafc", "#8eddd2", "#56c0b5", "#339b96", "#217674", "#144f56")

# Burts O apzīmē dzīvu šūnu. Katra teksta rinda ir viena figūras rinda.
PATTERNS = {
    "Glider": (".O.", "..O", "OOO"),
    "Blinker": ("OOO",),
    "Pulsar": (
        "..OOO...OOO..",
        ".............",
        "O....O.O....O",
        "O....O.O....O",
        "O....O.O....O",
        "..OOO...OOO..",
        ".............",
        "..OOO...OOO..",
        "O....O.O....O",
        "O....O.O....O",
        "O....O.O....O",
        ".............",
        "..OOO...OOO..",
    ),
    "Gosper Glider Gun": (
        "........................O",
        "......................O.O",
        "............OO......OO............OO",
        "...........O...O....OO............OO",
        "OO........O.....O...OO",
        "OO........O...O.OO....O.O",
        "..........O.....O.......O",
        "...........O...O",
        "............OO",
    ),
}


def empty_grid(rows=ROWS, cols=COLS):
    # Katrai rindai veidojam savu sarakstu, lai rindas var mainīt neatkarīgi.
    return [[0] * cols for _ in range(rows)]


def next_generation(grid, rule=CLASSIC, wrap=False):
    """Atgriež jaunu režģi. Nulle ir tukšums, pozitīvs skaitlis ir šūnas vecums."""
    rows, cols = len(grid), len(grid[0])
    result = empty_grid(rows, cols)
    for row in range(rows):
        for col in range(cols):
            neighbors = 0
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue  # Pašu šūnu kaimiņos neieskaitām.
                    y, x = row + dy, col + dx
                    if wrap:
                        y, x = y % rows, x % cols
                    if 0 <= y < rows and 0 <= x < cols and grid[y][x] > 0:
                        neighbors += 1

            # Visus kaimiņus skaitījām vecajā režģī. Rezultātu rakstām jaunajā.
            if grid[row][col] > 0:
                if neighbors in (2, 3):
                    result[row][col] = grid[row][col] + 1
            elif neighbors == 3 or (rule == HIGHLIFE and neighbors == 6):
                result[row][col] = 1
    return result


def read_state(path):
    """Pārbauda visu saglabāto stāvokli pirms tā parādīšanas logā."""
    with open(path, encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, dict):
        raise ValueError("Failā jābūt spēles datu objektam.")
    grid = data.get("grid")
    if not isinstance(grid, list) or len(grid) != ROWS:
        raise ValueError(f"Režģī jābūt {ROWS} rindām.")
    for row in grid:
        if not isinstance(row, list) or len(row) != COLS:
            raise ValueError(f"Katrā rindā jābūt {COLS} šūnām.")
        if any(type(age) is not int or age < 0 for age in row):
            raise ValueError("Šūnu vecumiem jābūt nenegatīviem veseliem skaitļiem.")
    if type(data.get("generation")) is not int or data["generation"] < 0:
        raise ValueError("Nederīgs paaudzes numurs.")
    if data.get("rule") not in (CLASSIC, HIGHLIFE) or type(data.get("wrap")) is not bool:
        raise ValueError("Nederīgi simulācijas noteikumi vai malu iestatījums.")
    return data


class LifeApp:
    def __init__(self, root):
        self.root = root
        root.title("Konveja dzīves spēle")
        self.grid = empty_grid()
        self.generation = 0
        self.timer = None
        self.last_cell = None
        self.rule = tk.StringVar(value=CLASSIC)
        self.wrap = tk.BooleanVar(value=False)
        self.speed = tk.IntVar(value=6)
        self.pattern = tk.StringVar(value="Zīmulis")
        self.status = tk.StringVar()

        toolbar = ttk.Frame(root, padding=4)
        toolbar.pack(fill="x")
        self.start_button = ttk.Button(toolbar, text="Start", command=self.toggle)
        self.start_button.pack(side="left")
        for label, action in (("Viens solis", self.single_step), ("Notīrīt", self.clear),
                              ("Nejauši aizpildīt", self.randomize), ("Saglabāt", self.save),
                              ("Ielādēt", self.load)):
            ttk.Button(toolbar, text=label, command=action).pack(side="left", padx=2)

        settings = ttk.Frame(root, padding=4)
        settings.pack(fill="x")
        ttk.Label(settings, text="Rīks").pack(side="left")
        ttk.Combobox(settings, textvariable=self.pattern, width=17, state="readonly",
                     values=("Zīmulis", *PATTERNS)).pack(side="left", padx=4)
        ttk.Label(settings, text="Noteikumi").pack(side="left")
        ttk.Combobox(settings, textvariable=self.rule, width=9, state="readonly",
                     values=(CLASSIC, HIGHLIFE)).pack(side="left", padx=4)
        ttk.Checkbutton(settings, text="Aptīt malas", variable=self.wrap).pack(side="left")
        tk.Scale(settings, label="Ātrums (soļi/s)", from_=1, to=20, orient="horizontal",
                 variable=self.speed, length=125).pack(side="right")

        self.canvas = tk.Canvas(root, width=COLS * CELL, height=ROWS * CELL,
                                highlightthickness=0, background=COLORS[0])
        self.canvas.pack()
        self.tiles = []
        self.shades = empty_grid()
        for row in range(ROWS):
            tiles = []
            for col in range(COLS):
                x, y = col * CELL, row * CELL
                tiles.append(self.canvas.create_rectangle(
                    x, y, x + CELL, y + CELL, fill=COLORS[0], outline="#cbd5da"))
            self.tiles.append(tiles)
        self.canvas.bind("<Button-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.drag)
        # Button-2 nodrošina arī vecāku macOS Tk versiju labās pogas atbalstu.
        for button in (2, 3):
            self.canvas.bind(f"<Button-{button}>", lambda e: self.press(e, erase=True))
            self.canvas.bind(f"<B{button}-Motion>", lambda e: self.drag(e, erase=True))
        ttk.Label(root, textvariable=self.status, padding=5).pack(anchor="w")
        self.redraw()

    def redraw(self):
        alive = 0
        for row, ages in enumerate(self.grid):
            for col, age in enumerate(ages):
                if age:
                    alive += 1
                shade = min(age, len(COLORS) - 1)
                # Canvas jāpārkrāso tikai tās šūnas, kurām mainījies tonis.
                if shade != self.shades[row][col]:
                    self.canvas.itemconfigure(self.tiles[row][col], fill=COLORS[shade])
                    self.shades[row][col] = shade
        self.status.set(f"Paaudze: {self.generation}      Dzīvās šūnas: {alive}")

    def step(self):
        self.grid = next_generation(self.grid, self.rule.get(), self.wrap.get())
        self.generation += 1
        self.redraw()

    def tick(self):
        self.step()
        # Tk izsauks nākamo soli vēlāk, pa to laiku var lietot pogas un peli.
        self.timer = self.root.after(round(1000 / self.speed.get()), self.tick)

    def pause(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.start_button.configure(text="Start")

    def toggle(self):
        if self.timer is None:
            self.start_button.configure(text="Pauze")
            self.tick()
        else:
            self.pause()

    def single_step(self):
        self.pause()
        self.step()

    def clear(self):
        self.pause()
        self.grid = empty_grid()
        self.generation = 0
        self.redraw()

    def randomize(self):
        self.pause()
        self.grid = [[int(random.random() < 0.25) for _ in range(COLS)] for _ in range(ROWS)]
        self.generation = 0
        self.redraw()

    def press(self, event, erase=False):
        self.last_cell = None
        pattern = PATTERNS.get(self.pattern.get())
        if erase or pattern is None:
            self.drag(event, erase)
            return
        # Klikšķis norāda figūras augšējo kreiso stūri.
        for dy, line in enumerate(pattern):
            for dx, symbol in enumerate(line):
                y, x = event.y // CELL + dy, event.x // CELL + dx
                if self.wrap.get():
                    y, x = y % ROWS, x % COLS
                if symbol == "O" and 0 <= y < ROWS and 0 <= x < COLS:
                    self.grid[y][x] = max(1, self.grid[y][x])
        self.redraw()

    def drag(self, event, erase=False):
        if not erase and self.pattern.get() != "Zīmulis":
            return
        row, col = event.y // CELL, event.x // CELL
        if not (0 <= row < ROWS and 0 <= col < COLS):
            self.last_cell = None
            return
        # Ātrā vilcienā pele var izlaist šūnas. Aizpildām arī ceļu starp punktiem.
        y0, x0 = self.last_cell or (row, col)
        steps = max(abs(row - y0), abs(col - x0), 1)
        for i in range(1, steps + 1):
            y = y0 + round((row - y0) * i / steps)
            x = x0 + round((col - x0) * i / steps)
            self.grid[y][x] = 0 if erase else max(1, self.grid[y][x])
        self.last_cell = row, col
        self.redraw()

    def save(self):
        self.pause()
        path = filedialog.asksaveasfilename(defaultextension=".json",
                                            filetypes=[("JSON faili", "*.json")])
        if path:
            data = dict(grid=self.grid, generation=self.generation,
                        rule=self.rule.get(), wrap=self.wrap.get())
            try:
                with open(path, "w", encoding="utf-8") as file:
                    json.dump(data, file)
            except OSError as error:
                messagebox.showerror("Neizdevās saglabāt", str(error))

    def load(self):
        self.pause()
        path = filedialog.askopenfilename(filetypes=[("JSON faili", "*.json")])
        if path:
            try:
                data = read_state(path)
            except (OSError, ValueError, RecursionError) as error:
                messagebox.showerror("Neizdevās ielādēt", str(error))
                return
            self.grid = data["grid"]
            self.generation = data["generation"]
            self.rule.set(data["rule"])
            self.wrap.set(data["wrap"])
            self.redraw()


if __name__ == "__main__":
    window = tk.Tk()
    LifeApp(window)
    window.mainloop()
