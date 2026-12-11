"""Spēle cilvēkam pret Eduarda botu ar pilnu Swap2 atklātni."""

import tkinter as tk
from time import perf_counter
from tkinter import ttk

from bot import get_move, swap2_propose, swap2_respond, swap2_final_choice

SIZE = 15
CELL = 33
OFFSET = 21


def cell_center(row, col):
    return OFFSET + (col + 0.5) * CELL, OFFSET + (row + 0.5) * CELL


class Game:
    """Partijas noteikumi. Šī klase darbojas arī bez tkinter loga."""

    def __init__(self, human_first):
        self.board = [["_"] * SIZE for _ in range(SIZE)]
        self.human_first = human_first
        self.phase = "opening"
        self.remaining = list("XOX")
        self.turn = "O"
        self.human_color = None
        self.result = ""
        self.last = None
        self.winning_lines = []

    def human_turn(self):
        if self.phase in ("opening", "choice"):
            return self.human_first
        if self.phase in ("response", "extra"):
            return not self.human_first
        return self.phase == "play" and self.turn == self.human_color

    def choose(self, action):
        if self.phase == "response" and action == "PLACE_TWO":
            self.phase = "extra"
            self.remaining = list("XO")
        elif self.phase in ("response", "choice"):
            color = action[-1]
            self.human_color = color if self.human_turn() else ("X" if color == "O" else "O")
            self.phase = "play"

    def place(self, r, c, symbol=None):
        if not (0 <= r < SIZE and 0 <= c < SIZE) or self.board[r][c] != "_":
            return
        if self.phase in ("opening", "extra"):
            symbol = symbol or self.remaining[0]
            self.remaining.remove(symbol)
            self.board[r][c] = symbol
            if not self.remaining:
                self.phase = "response" if self.phase == "opening" else "choice"
        elif self.phase == "play":
            self.board[r][c] = self.turn
            self.winning_lines = self.find_winning_lines(r, c)
            if self.winning_lines:
                self.result = "Tu uzvarēji!" if self.turn == self.human_color else "Uzvarēja Eduards."
            elif all("_" not in row for row in self.board):
                self.result = "Neizšķirts."
            if self.result:
                self.phase = "finished"
            else:
                self.turn = "X" if self.turn == "O" else "O"
        self.last = (r, c)

    def find_winning_lines(self, r, c):
        # Viens akmens var pabeigt divas rindas. Saglabājam abu rindu galus.
        lines = []
        for dr, dc in ((1, 0), (0, 1), (1, 1), (1, -1)):
            length = 1
            ends = []
            for sign in (-1, 1):
                y, x = r + sign*dr, c + sign*dc
                while 0 <= y < SIZE and 0 <= x < SIZE and self.board[y][x] == self.board[r][c]:
                    length += 1
                    y, x = y + sign*dr, x + sign*dc
                ends.append((y - sign*dr, x - sign*dc))
            if length >= 5:
                lines.append(tuple(ends))
        return lines

    def bot_turn(self):
        if self.phase == "opening":
            for move in swap2_propose(self.board):
                self.place(*move)
        elif self.phase == "response":
            reply = swap2_respond(self.board)
            self.choose(reply["action"])
            for move in reply.get("moves", []):
                self.place(*move)
        elif self.phase == "choice":
            self.choose(swap2_final_choice(self.board))
        elif self.phase == "play":
            self.place(*get_move(self.board, self.turn))


class Window:
    def __init__(self, root):
        self.root = root
        root.title("Gomoku · Eduards")
        self.timer = None
        self.starter = tk.StringVar(value="Cilvēks")
        top = ttk.Frame(root, padding=6)
        top.pack(fill="x")
        ttk.Label(top, text="Atklātni sāk").pack(side="left")
        ttk.Combobox(top, state="readonly", values=("Cilvēks", "Eduards"),
                     width=9, textvariable=self.starter).pack(side="left", padx=5)
        ttk.Button(top, text="Jauna partija", command=self.new_game).pack(side="right")
        side = 2*OFFSET + SIZE*CELL
        self.canvas = tk.Canvas(root, width=side, height=side, bg="#e8c794", highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self.click)
        self.status = tk.StringVar()
        ttk.Label(root, textvariable=self.status, padding=6).pack(anchor="w")
        actions = ttk.Frame(root, padding=5)
        actions.pack(fill="x")
        self.buttons = {}
        for label, action in (("Izvēlēties X", "TAKE_X"), ("Izvēlēties O", "TAKE_O"),
                              ("Pievienot X un O", "PLACE_TWO")):
            button = ttk.Button(actions, text=label, command=lambda a=action: self.choice(a))
            button.pack(side="left", padx=2)
            self.buttons[action] = button
        self.new_game()

    def new_game(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.game = Game(self.starter.get() == "Cilvēks")
        self.refresh()

    def click(self, event):
        if self.game.human_turn() and self.game.phase in ("opening", "extra", "play"):
            self.game.place((event.y - OFFSET) // CELL, (event.x - OFFSET) // CELL)
            self.refresh()

    def choice(self, action):
        self.game.choose(action)
        self.refresh()

    def bot_step(self):
        self.timer = None
        self.game.bot_turn()
        self.refresh()

    def animate_win(self):
        strokes = []
        for start, end in self.game.winning_lines:
            x1, y1 = cell_center(*start)
            x2, y2 = cell_center(*end)
            line = self.canvas.create_line(x1, y1, x1, y1, fill="#c33d28",
                                           width=5, capstyle="round", tags="win")
            strokes.append((line, x1, y1, x2, y2))
        started = perf_counter()

        def frame():
            progress = min(1.0, (perf_counter() - started) / 0.5)
            for line, x1, y1, x2, y2 in strokes:
                self.canvas.coords(line, x1, y1, x1 + progress * (x2 - x1),
                                   y1 + progress * (y2 - y1))
            self.timer = self.root.after(16, frame) if progress < 1 else None

        frame()

    def refresh(self):
        game = self.game
        self.canvas.delete("all")
        end = OFFSET + SIZE*CELL
        for i in range(SIZE + 1):
            pos = OFFSET + i*CELL
            self.canvas.create_line(OFFSET, pos, end, pos, fill="#876d4f")
            self.canvas.create_line(pos, OFFSET, pos, end, fill="#876d4f")
        for r, row in enumerate(game.board):
            for c, stone in enumerate(row):
                if stone == "_":
                    continue
                x, y = cell_center(r, c)
                self.canvas.create_oval(x-13, y-13, x+13, y+13,
                                        fill="#25272b" if stone == "X" else "#fffaf0",
                                        outline="#a84136" if (r,c) == game.last else "#514d43",
                                        width=2)
        for action, button in self.buttons.items():
            enabled = game.phase in ("response", "choice") and game.human_turn()
            if action == "PLACE_TWO" and game.phase != "response":
                enabled = False
            button.configure(state="normal" if enabled else "disabled")
        if game.result:
            message = game.result
            if game.winning_lines:
                self.animate_win()
        elif not game.human_turn():
            message = "Eduards domā…"
            self.timer = self.root.after(70, self.bot_step)
        elif game.phase in ("opening", "extra"):
            message = f"Swap2 · Novieto {game.remaining[0]} brīvā rūtiņā."
        elif game.phase in ("response", "choice"):
            message = "Swap2 · Izvēlies krāsu vai izmanto pieejamo atklātnes pogu."
        else:
            message = f"Tavs gājiens · {game.human_color}"
        self.status.set(message)


if __name__ == "__main__":
    window = tk.Tk()
    Window(window)
    window.mainloop()
