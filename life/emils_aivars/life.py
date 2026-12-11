import tkinter as tk
import random

ROWS = 25
COLS = 35
CELL = 18


def next_generation(board):
    rows, cols = len(board), len(board[0])
    new_board = [[0 for _ in range(cols)] for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            neighbours = 0
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < rows and 0 <= nc < cols:
                        neighbours += board[nr][nc]
            if neighbours == 3 or (board[r][c] and neighbours == 2):
                new_board[r][c] = 1
    return new_board


class GameOfLife:
    def __init__(self, root):
        self.root = root
        root.title('Game of Life - Emīls Aivars')
        root.configure(bg='#17212b')
        self.board = [[0] * COLS for _ in range(ROWS)]
        self.generation = 0
        self.running = False
        self.job = None
        self.canvas = tk.Canvas(root, width=COLS * CELL, height=ROWS * CELL,
                                bg='#243340', highlightthickness=0)
        self.canvas.pack(padx=12, pady=12)
        self.canvas.bind('<Button-1>', self.toggle_cell)
        self.canvas.bind('<B1-Motion>', self.paint_cell)
        self.canvas.bind('<Button-3>', self.erase_cell)
        controls = tk.Frame(root, bg='#17212b')
        controls.pack(pady=5)
        self.start_button = tk.Button(controls, text='Sākt', command=self.toggle_run)
        self.start_button.pack(side='left', padx=3)
        for label, action in [('Solis', self.single_step), ('Nejauši', self.randomize),
                              ('Notīrīt', self.clear), ('Glider', self.glider)]:
            tk.Button(controls, text=label, command=action).pack(side='left', padx=3)
        self.speed = tk.Scale(root, from_=1, to=10, orient='horizontal', label='Ātrums',
                              bg='#17212b', fg='white', highlightthickness=0)
        self.speed.set(5)
        self.speed.pack()
        self.info = tk.Label(root, bg='#17212b', fg='white')
        self.info.pack(pady=8)
        self.draw()

    def draw(self):
        self.canvas.delete('all')
        alive = 0
        for r in range(ROWS):
            for c in range(COLS):
                value = self.board[r][c]
                alive += value
                self.canvas.create_rectangle(c * CELL, r * CELL, (c + 1) * CELL,
                                             (r + 1) * CELL, outline='#354755',
                                             fill='#45c4a0' if value else '#243340')
        self.info.config(text=f'Paaudze: {self.generation}   |   Dzīvās šūnas: {alive}')

    def change_cell(self, event, value=None):
        if self.running:
            return
        r, c = event.y // CELL, event.x // CELL
        if 0 <= r < ROWS and 0 <= c < COLS:
            self.board[r][c] = 1 - self.board[r][c] if value is None else value
            self.draw()

    def toggle_cell(self, event):
        self.change_cell(event)

    def paint_cell(self, event):
        self.change_cell(event, 1)

    def erase_cell(self, event):
        self.change_cell(event, 0)

    def step(self):
        self.board = next_generation(self.board)
        self.generation += 1
        self.draw()

    def single_step(self):
        if not self.running:
            self.step()

    def tick(self):
        if self.running:
