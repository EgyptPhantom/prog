"""Čūsku sacensības: visu kursa aģentu čūskas spēlē vienlaicīgi vienu un to pašu spēli.

Katram aģentam ir savs laukums, visi sāk vienā kartē ar vienu seed, tāpēc arī āboli parādās vienās vietās,
kamēr čūskas iet pa vienādu ceļu. Labajā pusē tabula ar ābolu skaitu pārkārtojas spēles laikā.

Režīmi:
  * Viena spēle — izvēlētā karte un seed;
  * Turnīrs — tieši tās pašas spēles kā tournament.py: kartes no maps/ (bez karte_4, karte_5), katrā seed 42–61.
    Beigās tabula ar vidējo ābolu skaitu katrā kartē, tāpat kā tournament.py izdrukā.

Taustiņi: atstarpe — sākt/pauze, → — uzreiz līdz spēles beigām, ↑/↓ — ātrums.

Palaišana: python race.py
"""
import math
import time
import tkinter as tk
from tkinter import ttk

from tournament import tournament_maps
from singleplayer import (APPLE, BG, FLOOR, FRAME_MS, GAMES_PER_MAP, GOLD, GOOD, MUTED, PANEL, SEED, TEXT,
                          Game, apply_style, draw_floor, draw_snake, find_agents, map_names, map_options, mix, reason_color)

SPEEDS = (2, 5, 10, 20, 40, 80, 150, 300, 600, 1200, 5000)   # soļi sekundē
FRAME_BUDGET = 0.030       # cik sekunžu kadrā drīkst tērēt soļiem
PAUSE_BETWEEN = 1.6        # sekundes starp turnīra spēlēm
BOARD_PANEL = 400          # tabulas platums
COLORS = ("#3fb6a8", "#f5b942", "#e5484d", "#8e7cf0", "#46a758", "#f76b15", "#3e9bf0", "#e05bb0",
          "#a3d65c", "#c9a27e", "#5fd4f4", "#ff8f8f")
MEDALS = (GOLD, "#c0c7cf", "#cd8a50")
MODE_SINGLE, MODE_TOURNAMENT = "Viena spēle", f"Turnīrs: visas kartes × {GAMES_PER_MAP} spēles"


class Racer:
    def __init__(self, info, color):
        self.info = info
        self.name = info.name
        self.act = None                 # viena kopija uz visu turnīru, kā tournament.py (ielādē reset)
        self.color = color
        self.game = None
        self.per_map = {}               # karte -> [āboli katrā spēlē]
        self.y = None                   # tabulas rindas attēlotā vieta (animācijai)
        self.bar = 0.0                  # attēlotais stabiņa garums
        self.flash = 0

    @property
    def finished_total(self):
        return sum(sum(scores) for scores in self.per_map.values())

    @property
    def finished_games(self):
        return sum(len(scores) for scores in self.per_map.values())

    @property
    def total(self):
        """Kopējie āboli: pabeigtās spēles un tekošā."""
        return self.finished_total + (self.game.score if self.game and not getattr(self.game, "counted", False) else 0)

    def map_mean(self, map_name):
        scores = self.per_map.get(map_name, [])
        return sum(scores) / len(scores) if scores else None


class Race:
    def __init__(self, root):
        self.root = root
        root.title("Čūsku sacensības")
        root.configure(bg=BG)
        self.maps = map_options()
        self.tournament_maps = tournament_maps()
        agents = find_agents()
        if not agents:
            raise SystemExit("Nav atrasts neviens aģents (snake/<mape>/agent.py)")
        self.racers = [Racer(a, COLORS[i % len(COLORS)]) for i, a in enumerate(agents)]

        self.running = False
        self.fast_forward = False
        self.step_budget = 0.0
        self.wait = 0.0             # pauze pēc spēles beigām
        self.last_frame = time.perf_counter()
        self.schedule = []          # [(etiķete, karte, seed)] spēles pēc kārtas
        self.index = 0
        self.steps = 0
        self.finished = False       # viss nospēlēts
        self.popups = []            # [x, y, vecums] "+1" virs apēstiem āboliem

        self._build_ui()
        self.reset()
        self.root.after(FRAME_MS, self.tick)

    # --- saskarne -----------------------------------------------------------
    def _build_ui(self):
        apply_style(self.root)

        bar = ttk.Frame(self.root, padding=(12, 8))
        bar.pack(side="top", fill="x")
        ttk.Label(bar, text="Režīms", style="Muted.TLabel").pack(side="left")
        self.mode_var = tk.StringVar(value=MODE_TOURNAMENT)
        box = ttk.Combobox(bar, textvariable=self.mode_var, state="readonly", width=30,
                           values=(MODE_TOURNAMENT, MODE_SINGLE))
        box.pack(side="left", padx=(6, 14))
        box.bind("<<ComboboxSelected>>", lambda e: self.reset())
        ttk.Label(bar, text="Karte", style="Muted.TLabel").pack(side="left")
        self.map_var = tk.StringVar(value=next(iter(self.maps)))
        self.map_box = ttk.Combobox(bar, textvariable=self.map_var, state="readonly", width=24,
                                    values=list(self.maps))
        self.map_box.pack(side="left", padx=(6, 14))
        self.map_box.bind("<<ComboboxSelected>>", lambda e: self.reset())
        ttk.Label(bar, text="Seed", style="Muted.TLabel").pack(side="left")
        self.seed_var = tk.IntVar(value=SEED)
        self.seed_box = ttk.Spinbox(bar, from_=0, to=99999, textvariable=self.seed_var, width=7, command=self.reset)
        self.seed_box.pack(side="left", padx=(6, 14))
        self.seed_box.bind("<Return>", lambda e: self.reset())
        ttk.Label(bar, text="Ātrums", style="Muted.TLabel").pack(side="left")
        self.speed_var = tk.IntVar(value=4)
        ttk.Scale(bar, from_=0, to=len(SPEEDS) - 1, variable=self.speed_var, orient="horizontal", length=140,
                  command=lambda v: self.speed_var.set(round(float(v)))).pack(side="left", padx=6)
        self.speed_label = ttk.Label(bar, text="", style="Muted.TLabel", width=11)
        self.speed_label.pack(side="left")
        self.play_btn = ttk.Button(bar, text="▶ Sākt", command=self.toggle, width=10)
        self.play_btn.pack(side="left", padx=(10, 4))
        ttk.Button(bar, text="⏭ Līdz spēles beigām", command=self.skip).pack(side="left", padx=4)
        ttk.Button(bar, text="No sākuma", command=self.reset).pack(side="left", padx=4)

        self.status = ttk.Label(self.root, text="", style="Muted.TLabel", padding=(12, 0, 12, 6))
        self.status.pack(side="top", fill="x")

        self.canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0)
        self.canvas.pack(side="top", fill="both", expand=True)

        self.root.bind("<space>", lambda e: self.toggle())
        self.root.bind("<Right>", lambda e: self.skip())
        self.root.bind("<Up>", lambda e: self.speed_var.set(min(len(SPEEDS) - 1, self.speed_var.get() + 1)))
        self.root.bind("<Down>", lambda e: self.speed_var.set(max(0, self.speed_var.get() - 1)))

    # --- sacensību gaita ---------------------------------------------------
    @property
    def tournament(self):
        return self.mode_var.get() == MODE_TOURNAMENT

    def reset(self):
        state = "disabled" if self.tournament else "normal"
        self.map_box.config(state="disabled" if self.tournament else "readonly")
        self.seed_box.config(state=state)
        if self.tournament:
            self.schedule = [(m, m, SEED + g) for m in self.tournament_maps for g in range(GAMES_PER_MAP)]
        else:
            try:
                seed = int(self.seed_var.get())
            except (tk.TclError, ValueError):
                seed = SEED
            label = self.map_var.get()
            self.schedule = [(label, self.maps[label], seed)]
        for racer in self.racers:
            racer.act = racer.info.load()    # tīra aģenta kopija, kā jaunā tournament.py palaišanā
            racer.per_map = {}
            racer.bar = 0.0
            racer.y = None
        self.index = 0
        self.finished = False
        self.popups.clear()
        if self.running:
            self.toggle()
        self.start_game()

    def start_game(self):
        _, key, seed = self.schedule[self.index]
        for racer in self.racers:
            racer.game = Game(racer.act, key, seed)
            racer.flash = 0
        self.steps = 0
        self.wait = 0.0
        self.fast_forward = False
        self.layout()

    def all_done(self):
        return all(r.game.done for r in self.racers)

    def advance(self, steps, deadline):
        for _ in range(steps):
            if self.all_done() or time.perf_counter() > deadline:
                return
            self.steps += 1
            for racer in self.racers:
                game = racer.game
                if game.done:
                    continue
                game.step()
                if game.ate:
                    racer.flash = 10
                    if not self.fast_forward and SPEEDS[self.speed_var.get()] <= 300:
                        self.add_popup(racer)
            if self.all_done():
                self.finish_game()

    def finish_game(self):
        label = self.schedule[self.index][0]
        for racer in self.racers:
            racer.per_map.setdefault(label, []).append(racer.game.score)
            racer.game.counted = True
        self.fast_forward = False
        if self.index + 1 >= len(self.schedule):
            self.finished = True
            if self.running:
                self.toggle()

    def toggle(self):
        if self.finished and not self.running:
            self.reset()
        self.running = not self.running
        self.play_btn.config(text="❚❚ Pauze" if self.running else "▶ Sākt")
        self.last_frame = time.perf_counter()
        self.step_budget = 0.0

    def skip(self):
        """Bez ātruma ierobežojuma līdz tekošās spēles beigām."""
        if self.finished:
            return
        if self.all_done():
            self.wait = PAUSE_BETWEEN
        self.fast_forward = True
        if not self.running:
            self.toggle()

    def tick(self):
        now = time.perf_counter()
        dt, self.last_frame = now - self.last_frame, now
        rate = SPEEDS[self.speed_var.get()]
        self.speed_label.config(text=f"{rate} soļi/s")
        if self.running and not self.finished:
            deadline = now + FRAME_BUDGET
            if self.all_done():
                self.wait += dt
                if self.wait >= PAUSE_BETWEEN:
                    self.index += 1
                    self.start_game()
            elif self.fast_forward:
                self.advance(10 ** 9, deadline)
            else:
                self.step_budget = min(self.step_budget + dt * rate, rate * 0.1 + 1)
                steps = int(self.step_budget)
                self.step_budget -= steps
                self.advance(steps, deadline)
        self.draw()
        self.root.after(FRAME_MS, self.tick)

    # --- izkārtojums -------------------------------------------------------
    def layout(self):
        """Izvēlas kolonnu skaitu, lai laukumi būtu pēc iespējas lielāki, un uzzīmē grīdas."""
        cv = self.canvas
        self.root.update_idletasks()
        width = max(cv.winfo_width(), 1000)
        height = max(cv.winfo_height(), 560)
        env = self.racers[0].game.env
        area_w, area_h = width - BOARD_PANEL - 24, height - 16
        n, best = len(self.racers), None
        for cols in range(1, n + 1):
            rows = math.ceil(n / cols)
            cell = min((area_w / cols - 16) / env.width, (area_h / rows - 44) / env.height)
            if best is None or cell > best[0]:
                best = (cell, cols)
        self.cell = max(5, min(30, int(best[0])))
        self.cols = best[1]
        self.board_w = env.width * self.cell + 16
        self.board_h = env.height * self.cell + 44
        cv.delete("all")
        self.origins = []
        for i, racer in enumerate(self.racers):
            bx = 12 + (i % self.cols) * self.board_w
            by = 8 + (i // self.cols) * self.board_h
            ox, oy = bx + 4, by + 34
            self.origins.append((ox, oy))
            draw_floor(cv, ox, oy, self.cell, racer.game.env, "floor")
            cv.create_rectangle(ox - 3, oy - 3, ox + env.width * self.cell + 3, oy + env.height * self.cell + 3,
                                outline=racer.color, width=2, tags="floor")
        self.panel_x = 12 + self.cols * self.board_w + 12
        self._size = (cv.winfo_width(), cv.winfo_height())

    def add_popup(self, racer):
        if len(self.popups) > 60:
            return
        i = self.racers.index(racer)
        ox, oy = self.origins[i]
        r, c = racer.game.env.snake[0]
        self.popups.append([ox + (c + 0.5) * self.cell, oy + r * self.cell, 0])

    # --- zīmēšana ----------------------------------------------------------
    def draw(self):
        cv = self.canvas
        if (cv.winfo_width(), cv.winfo_height()) != self._size and cv.winfo_width() > 1:
            self.layout()
        cv.delete("dyn")
        cell = self.cell
        for i, racer in enumerate(self.racers):
            game, (ox, oy) = racer.game, self.origins[i]
            env = game.env
            w, h = env.width * cell, env.height * cell
            dead = game.done and game.reason != "uzvara"
            draw_snake(cv, ox, oy, cell, env, racer.color, "dyn", dead=dead)
            if racer.flash:
                cv.create_rectangle(ox - 3, oy - 3, ox + w + 3, oy + h + 3, width=4,
                                    outline=mix(racer.color, "#ffffff", racer.flash / 10), tags="dyn")
                racer.flash -= 1
            cv.create_text(ox, oy - 18, anchor="w", text=racer.name[:26], fill=racer.color,
                           font=("Segoe UI", 11, "bold"), tags="dyn")
            cv.create_text(ox + w, oy - 18, anchor="e", text=str(game.score), fill=TEXT,
                           font=("Segoe UI", 13, "bold"), tags="dyn")
            ax = ox + w - 14 - 9 * len(str(game.score))
            cv.create_oval(ax - 6, oy - 23, ax + 4, oy - 13, fill=APPLE, outline="", tags="dyn")
            if game.done:
                color = reason_color(game.reason)
                cv.create_rectangle(ox, oy + h - 26, ox + w, oy + h, fill=BG, outline=color, tags="dyn")
                cv.create_text(ox + w / 2, oy + h - 13, text=f"{game.reason} · {game.steps} soļi", fill=color,
                               font=("Segoe UI", max(9, min(14, cell // 2 + 4)), "bold"), tags="dyn")
        for popup in self.popups:
            x, y, age = popup
            cv.create_text(x, y - age * 1.2, text="+1", fill=mix(GOOD, BG, age / 30),
                           font=("Segoe UI", max(9, cell // 2 + 4), "bold"), tags="dyn")
            popup[2] += 1
        self.popups = [p for p in self.popups if p[2] < 30]
        self.draw_leaderboard()
        if self.finished and self.tournament:
            self.draw_final_table()
        self.update_status()

    def draw_leaderboard(self):
        cv, x0 = self.canvas, self.panel_x
        width = BOARD_PANEL - 20
        cv.create_rectangle(x0, 8, x0 + width, 8 + 56 + len(self.racers) * 44, fill=PANEL, outline="", tags="dyn")
        title = "Kopā āboli turnīrā" if self.tournament else "Āboli šajā spēlē"
        cv.create_text(x0 + 14, 30, anchor="w", text=title, fill=TEXT, font=("Segoe UI", 14, "bold"), tags="dyn")
        value = (lambda r: r.total) if self.tournament else (lambda r: r.game.score)
        ranked = sorted(self.racers, key=lambda r: (-value(r), r.name))
        top = max([value(r) for r in self.racers] + [1])
        bar_x, bar_w = x0 + 150, width - 150 - 70
        for rank, racer in enumerate(ranked):
            target = 56 + rank * 44
            racer.y = target if racer.y is None else racer.y + (target - racer.y) * 0.18
            racer.bar += (value(racer) - racer.bar) * 0.25
            y = racer.y
            place = rank
            if rank > 0 and value(racer) == value(ranked[rank - 1]):   # vienāds rezultāts: vienāda vieta
                place = next(i for i, r in enumerate(ranked) if value(r) == value(racer))
            medal = MEDALS[place] if place < 3 and value(racer) > 0 else MUTED
            cv.create_text(x0 + 22, y + 14, text=str(place + 1), fill=medal, font=("Segoe UI", 13, "bold"),
                           tags="dyn")
            cv.create_rectangle(x0 + 38, y + 8, x0 + 50, y + 20, fill=racer.color, outline="", tags="dyn")
            name_color = MUTED if racer.game.done and not self.finished and not self.all_done() else TEXT
            cv.create_text(x0 + 58, y + 14, anchor="w", text=racer.name[:15], fill=name_color,
                           font=("Segoe UI", 10, "bold"), tags="dyn")
            length = bar_w * racer.bar / top
            cv.create_rectangle(bar_x, y + 5, bar_x + bar_w, y + 23, fill=FLOOR, outline="", tags="dyn")
            cv.create_rectangle(bar_x, y + 5, bar_x + length, y + 23, fill=racer.color, outline="", tags="dyn")
            cv.create_text(x0 + width - 12, y + 14, anchor="e", text=str(value(racer)), fill=TEXT,
                           font=("Segoe UI", 12, "bold"), tags="dyn")
            if self.tournament:
                games = racer.finished_games
                mean = f"vidēji {racer.finished_total / games:.1f} no {games} sp." if games else "vidēji –"
                cv.create_text(bar_x, y + 32, anchor="w", text=mean, fill=MUTED, font=("Segoe UI", 8), tags="dyn")
        if self.finished and not self.tournament:
            winner = ranked[0]
            y = 8 + 56 + len(self.racers) * 44 + 16
            cv.create_text(x0 + width / 2, y + 10, text=f"Uzvar {winner.name}: {winner.game.score} āboli",
                           fill=GOLD, font=("Segoe UI", 13, "bold"), tags="dyn")

    def draw_final_table(self):
        """Turnīra rezultāti kā tournament.py: vidējie āboli katrā kartē un kopā."""
        cv = self.canvas
        maps = self.tournament_maps
        rows = sorted(self.racers, key=lambda r: (-r.finished_total, r.name))
        col_w, name_w, row_h = 92, 230, 30
        w = name_w + col_w * (len(maps) + 1) + 30
        h = 80 + row_h * len(rows) + 20
        x0 = max(12, (self.panel_x - w) / 2)
        y0 = 40
        cv.create_rectangle(x0, y0, x0 + w, y0 + h, fill=PANEL, outline=GOLD, width=2, tags="dyn")
        cv.create_text(x0 + w / 2, y0 + 26, text=f"Turnīra rezultāti · {GAMES_PER_MAP} spēles katrā kartē",
                       fill=GOLD, font=("Segoe UI", 15, "bold"), tags="dyn")
        heads = list(maps) + ["Vidēji"]
        for j, head in enumerate(heads):
            cv.create_text(x0 + name_w + col_w * (j + 0.5), y0 + 60, text=head, fill=MUTED,
                           font=("Segoe UI", 9, "bold"), tags="dyn")
        for i, racer in enumerate(rows):
            y = y0 + 80 + i * row_h + row_h / 2
            if i % 2 == 0:
                cv.create_rectangle(x0 + 8, y - row_h / 2, x0 + w - 8, y + row_h / 2, fill=mix(PANEL, BG, 0.5),
                                    outline="", tags="dyn")
            color = MEDALS[i] if i < 3 else TEXT
            cv.create_text(x0 + 18, y, anchor="w", text=f"{i + 1}.", fill=color, font=("Segoe UI", 11, "bold"),
                           tags="dyn")
            cv.create_rectangle(x0 + 44, y - 6, x0 + 56, y + 6, fill=racer.color, outline="", tags="dyn")
            cv.create_text(x0 + 64, y, anchor="w", text=racer.name[:24], fill=color, font=("Segoe UI", 11, "bold"),
                           tags="dyn")
            means = [racer.map_mean(m) or 0.0 for m in maps]
            for j, value in enumerate(means + [sum(means) / len(means)]):
                bold = j == len(means)
                cv.create_text(x0 + name_w + col_w * (j + 0.5), y, text=f"{value:.1f}",
                               fill=color if bold else TEXT, font=("Segoe UI", 11, "bold" if bold else "normal"),
                               tags="dyn")

    def update_status(self):
        label, _, seed = self.schedule[self.index]
        alive = sum(not r.game.done for r in self.racers)
        if self.tournament:
            part = self.index % GAMES_PER_MAP + 1
            text = (f"Turnīrs · spēle {self.index + 1}/{len(self.schedule)} · {label}, spēle {part}/{GAMES_PER_MAP} "
                    f"(seed {seed})")
        else:
            text = f"Viena spēle · {label} · seed {seed}"
        text += f" · solis {self.steps} · dzīvas čūskas: {alive}/{len(self.racers)}"
        if self.finished:
            text += " · BEIGAS (▶ sāk no jauna)"
        self.status.config(text=text)


def main():
    root = tk.Tk()
    root.geometry(f"{min(1600, root.winfo_screenwidth() - 60)}x{min(940, root.winfo_screenheight() - 100)}")
    Race(root)
    root.mainloop()


if __name__ == "__main__":
    main()
