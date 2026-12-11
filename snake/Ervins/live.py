"""Live Snake viewer, tournament bot browser, and warm-start Q trainer."""

import time
import tkinter as tk
from contextlib import redirect_stdout
from io import StringIO
from tkinter import ttk

from agent import (
    QAgent,
    save_map_checkpoint,
    save_map_checkpoint_if_improved,
)
from snake_env import ACTIONS, DIRECTIONS, SEED
from tournament import load_agents
from train import (
    ALL_MAPS,
    MAP_CHECKPOINT_SEEDS,
    MAX_STEPS,
    TRAIN_SEED_START,
    VALIDATION_SEEDS,
    cause_of_end,
    evaluate,
    make_env,
    mean_score,
)

MODE_WATCH = "Skatīties botu"
MODE_TRAIN = "Turpināt Ervins apmācību"
ALL_COMMON_MAPS = "Visas kopīgās"
CELL = 30
FRAME_MS = 20
MAX_MOVES_PER_FRAME = 80
BOT_MOVE_LIMIT = 0.05
VALIDATION_INTERVAL = 20


class LiveTrainer:
    def __init__(self, root):
        self.root = root
        root.title("Snake — botu skatītājs un Ervins apmācība")
        root.geometry("1320x850")
        root.minsize(1050, 700)

        self.mode_var = tk.StringVar(value=MODE_WATCH)
        self.bot_var = tk.StringVar()
        self.map_var = tk.StringVar(value=ALL_COMMON_MAPS)
        self.speed_var = tk.IntVar(value=1)
        self.running = True
        self.episode = 0
        self.steps = 0
        self.scores_by_map = {name: [] for name in ALL_MAPS}
        self.best_by_map = {name: 0 for name in ALL_MAPS}
        self.agent = None
        self.map_agents = {}
        self.best_validation_scores = {}
        self.episodes_since_validation = {name: 0 for name in ALL_MAPS}
        self.training_episode_counts = {name: 0 for name in ALL_MAPS}
        self.game_over = False
        self.restart_at = 0.0
        self.envs = {name: make_env(name, TRAIN_SEED_START) for name in ALL_MAPS}

        output = StringIO()
        with redirect_stdout(output):
            discovered = load_agents()
        self.bots = {name: act for name, act in discovered}
        self.load_warnings = output.getvalue().strip()
        if not self.bots:
            raise RuntimeError("No compatible Snake tournament bots were discovered.")
        default_bot = "Ervins Q-learning" if "Ervins Q-learning" in self.bots else next(iter(self.bots))
        self.bot_var.set(default_bot)

        self.build_ui()
        self.on_settings_changed()
        self.tick()

    def build_ui(self):
        header = ttk.Frame(self.root, padding=(16, 12, 16, 4))
        header.pack(fill="x")
        ttk.Label(
            header,
            text="Snake botu skatītājs",
            font=("Segoe UI", 20, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            header,
            text="Vēro jebkuru snake/ botu vai turpini Ervins Q-learning no trenētās tabulas.",
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(2, 0))

        controls = ttk.Frame(self.root, padding=(16, 8))
        controls.pack(fill="x")
        ttk.Label(controls, text="Režīms").grid(row=0, column=0, sticky="w")
        self.mode_combo = ttk.Combobox(
            controls,
            textvariable=self.mode_var,
            values=(MODE_WATCH, MODE_TRAIN),
            state="readonly",
            width=27,
        )
        self.mode_combo.grid(row=1, column=0, padx=(0, 10), sticky="w")
        self.mode_combo.bind("<<ComboboxSelected>>", self.on_settings_changed)

        ttk.Label(controls, text="Bots").grid(row=0, column=1, sticky="w")
        self.bot_combo = ttk.Combobox(
            controls,
            textvariable=self.bot_var,
            values=tuple(self.bots),
            state="readonly",
            width=28,
        )
        self.bot_combo.grid(row=1, column=1, padx=(0, 10), sticky="w")
        self.bot_combo.bind("<<ComboboxSelected>>", self.on_settings_changed)

        ttk.Label(controls, text="Karte").grid(row=0, column=2, sticky="w")
        self.map_combo = ttk.Combobox(
            controls,
            textvariable=self.map_var,
            values=(*ALL_MAPS, ALL_COMMON_MAPS),
            state="readonly",
            width=20,
        )
        self.map_combo.grid(row=1, column=2, padx=(0, 10), sticky="w")
        self.map_combo.bind("<<ComboboxSelected>>", self.on_settings_changed)

        self.new_game_button = ttk.Button(
            controls, text="Jauna spēle", command=self.new_game
        )
        self.new_game_button.grid(row=1, column=3, padx=(0, 6), sticky="w")
        self.pause_button = ttk.Button(controls, text="Pauze", command=self.toggle)
        self.pause_button.grid(row=1, column=4, padx=(0, 6), sticky="w")
        speed_row = ttk.Frame(self.root, padding=(16, 0, 16, 10))
        speed_row.pack(fill="x")
        ttk.Label(speed_row, text="Ātrums (soļi vienā ekrāna kadrā)").pack(side="left")
        self.speed_scale = tk.Scale(
            speed_row,
            from_=1,
            to=MAX_MOVES_PER_FRAME,
            orient="horizontal",
            resolution=1,
            showvalue=True,
            variable=self.speed_var,
            length=340,
            command=self.update_speed_label,
        )
        self.speed_scale.pack(side="left", padx=10)
        self.speed_label = ttk.Label(speed_row)
        self.speed_label.pack(side="left")
        self.update_speed_label(self.speed_var.get())

        body = ttk.Frame(self.root, padding=(16, 4, 16, 16))
        body.pack(fill="both", expand=True)
        board_panel = ttk.Frame(body)
        board_panel.pack(side="left", anchor="n", padx=(0, 18))
        self.board = tk.Canvas(
            board_panel,
            width=19 * CELL,
            height=13 * CELL,
            bg="#e2e8f0",
            highlightthickness=1,
            highlightbackground="#94a3b8",
        )
        self.board.pack(anchor="nw")
        legend = ttk.Frame(board_panel, padding=(0, 9))
        legend.pack(fill="x")
        self.add_legend_item(legend, "#166534", "Galva")
        self.add_legend_item(legend, "#4ade80", "Čūska")
        self.add_legend_item(legend, "#ef4444", "Ābols")
        self.add_legend_item(legend, "#334155", "Siena")

        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True)
        cards = ttk.Frame(right)
        cards.pack(fill="x")
        self.score_value = self.add_stat_card(cards, "ĀBOLI")
        self.best_value = self.add_stat_card(cards, "REKORDS")
        self.average_value = self.add_stat_card(cards, "PĒDĒJO 50 VID.")
        self.status_var = tk.StringVar()
        ttk.Label(
            right,
            textvariable=self.status_var,
            font=("Segoe UI", 10, "bold"),
            wraplength=620,
        ).pack(anchor="w", fill="x", pady=(10, 4))
        self.autosave_var = tk.StringVar(
            value="Katrai kartei ir sava Q tabula; saglabā tikai labāku validācijas rezultātu."
        )
        ttk.Label(
            right,
            textvariable=self.autosave_var,
            foreground="#475569",
            wraplength=620,
        ).pack(anchor="w", fill="x", pady=(0, 4))
        self.warning_var = tk.StringVar(value=self.load_warnings)
        ttk.Label(
            right,
            textvariable=self.warning_var,
            foreground="#a16207",
            wraplength=620,
        ).pack(anchor="w", fill="x")
        self.detail_var = tk.StringVar()
        ttk.Label(right, textvariable=self.detail_var, font=("Consolas", 10)).pack(
            anchor="w", fill="x", pady=(4, 2)
        )
        self.chart = tk.Canvas(
            right,
            bg="white",
            highlightthickness=1,
            highlightbackground="#cbd5e1",
        )
        self.chart.pack(fill="both", expand=True, pady=(8, 0))
        self.chart.bind("<Configure>", lambda _event: self.draw_chart())

    @staticmethod
    def add_stat_card(parent, title):
        card = ttk.LabelFrame(parent, text=title, padding=(12, 7))
        card.pack(side="left", fill="x", expand=True, padx=(0, 8))
        value = ttk.Label(card, text="0", font=("Segoe UI", 20, "bold"))
        value.pack(anchor="w")
        return value

    @staticmethod
    def add_legend_item(parent, color, label):
        swatch = tk.Canvas(parent, width=14, height=14, highlightthickness=0)
        swatch.create_rectangle(1, 1, 13, 13, fill=color, outline=color)
        swatch.pack(side="left", padx=(0, 4))
        ttk.Label(parent, text=label).pack(side="left", padx=(0, 12))

    def is_training(self):
        return self.mode_var.get() == MODE_TRAIN

    def selected_maps(self):
        choice = self.map_var.get()
        if choice == ALL_COMMON_MAPS:
            return ALL_MAPS[:3]
        return (choice,)

    def prepare_map_agents(self):
        if self.map_agents:
            return

        map_agents = {}
        best_scores = {}
        for index, map_name in enumerate(ALL_MAPS):
            agent, best_score = QAgent.from_map_checkpoint(
                map_name,
                epsilon=0.1,
                epsilon_min=0.02,
                epsilon_decay=0.999,
                seed=SEED + index,
            )
            if best_score is None:
                best_score = mean_score(evaluate(agent, map_name, MAP_CHECKPOINT_SEEDS))
                save_map_checkpoint(agent, map_name, best_score)
            map_agents[map_name] = agent
            best_scores[map_name] = best_score

        self.map_agents = map_agents
        self.best_validation_scores = best_scores
        self.autosave_var.set(
            "Ik pēc 20 spēlēm katrai kartei pārbauda 20 atsevišķās sēklās; saglabā tikai jaunu labāko rezultātu."
        )

    def on_settings_changed(self, _event=None):
        if self.is_training():
            try:
                self.prepare_map_agents()
            except (OSError, RuntimeError, ValueError) as error:
                self.mode_var.set(MODE_WATCH)
                self.status_var.set(f"Nevar ielādēt/sagatavot karšu Q tabulas: {error}")
                return

        training_state = "disabled" if self.is_training() else "readonly"
        self.bot_combo.configure(state=training_state)
        self.running = True
        self.pause_button.configure(text="Pauze")
        self.episode = 0
        self.steps = 0
        self.scores_by_map = {name: [] for name in ALL_MAPS}
        self.best_by_map = {name: 0 for name in ALL_MAPS}
        self.maps = self.selected_maps()
        self.start_episode()
        self.draw_chart()
        self.update_info()

    def new_game(self):
        self.running = True
        self.pause_button.configure(text="Pauze")
        self.episode = 0
        self.steps = 0
        self.scores_by_map = {name: [] for name in ALL_MAPS}
        self.best_by_map = {name: 0 for name in ALL_MAPS}
        self.start_episode()
        self.draw_chart()
        self.update_info()

    def start_episode(self):
        self.game_over = False
        self.map_name = self.maps[self.episode % len(self.maps)]
        self.env = self.envs[self.map_name]
        if self.is_training():
            self.agent = self.map_agents[self.map_name]
            seed = TRAIN_SEED_START + self.training_episode_counts[self.map_name]
        else:
            seed = SEED + self.episode
        self.env.rng.seed(seed)
        self.view = self.env.reset()
        self.state = self.agent.state(self.view) if self.is_training() else None
        self.steps = 0
        if self.is_training():
            self.status_var.set(f"Apmāca {self.map_name} Q tabulu.")
        else:
            self.status_var.set(f"Skatās bots: {self.bot_var.get()}")
        self.draw_board()
        self.draw_chart()
        self.update_info()

    def finish_episode(self, cause):
        self.scores_by_map[self.map_name].append(self.env.score)
        self.best_by_map[self.map_name] = max(
            self.best_by_map[self.map_name], self.env.score
        )
        if self.is_training():
            self.training_episode_counts[self.map_name] += 1
            self.episodes_since_validation[self.map_name] += 1
        self.episode += 1
        self.game_over = True
        self.restart_at = time.monotonic() + 0.8
        self.status_var.set(
            f"Spēle beigusies: {cause} · {self.env.score} āboli. Nākamā spēle pēc brīža."
        )
        if (
            self.is_training()
            and self.episodes_since_validation[self.map_name] >= VALIDATION_INTERVAL
        ):
            self.validate_and_save_map()
        self.draw_board()
        self.draw_chart()
        self.update_info()

    def validate_and_save_map(self):
        map_name = self.map_name
        self.episodes_since_validation[map_name] = 0
        self.status_var.set(f"Validē {map_name} Q tabulu uz 20 fiksētām sēklām...")
        self.root.update_idletasks()
        score = mean_score(evaluate(self.agent, map_name, MAP_CHECKPOINT_SEEDS))
        previous_best = self.best_validation_scores[map_name]
        try:
            new_best, saved = save_map_checkpoint_if_improved(
                self.agent, map_name, score, previous_best
            )
        except OSError as error:
            self.status_var.set(f"{map_name}: automātiskā saglabāšana neizdevās: {error}")
            return

        self.best_validation_scores[map_name] = new_best
        if saved:
            self.status_var.set(
                f"{map_name}: validācija {score:.2f} > {previous_best:.2f}; Q tabula automātiski saglabāta."
            )
        else:
            self.status_var.set(
                f"{map_name}: validācija {score:.2f}, labākais {previous_best:.2f}; netika saglabāts."
            )

    def training_step(self):
        previous_view = self.view
        action = self.agent.choose(self.state)
        next_view, reward, done = self.env.step(action)
        next_state = self.agent.state(next_view)
        self.agent.update(self.state, action, reward, next_state, done)
        self.view, self.state = next_view, next_state
        self.steps += 1
        if done:
            cause, _death_cell = cause_of_end(self.env, previous_view, action, reward)
            self.agent.end_episode()
            self.finish_episode(cause)
        elif self.steps >= MAX_STEPS:
            self.agent.end_episode()
            self.finish_episode("soļu limits")

    def watch_step(self):
        bot_name = self.bot_var.get()
        started = time.perf_counter()
        try:
            action = self.bots[bot_name](self.view)
        except Exception as error:
            self.stop_with_error(f"{bot_name} kļūda: {type(error).__name__}: {error}")
            return
        elapsed = time.perf_counter() - started
        if elapsed > BOT_MOVE_LIMIT:
            self.stop_with_error(
                f"{bot_name} pārsniedza 50 ms gājiena limitu ({elapsed * 1000:.1f} ms)."
            )
            return
        if action not in ACTIONS:
            self.stop_with_error(f"{bot_name} atgrieza nederīgu darbību: {action!r}")
            return
        previous_view = self.view
        self.view, reward, done = self.env.step(action)
        self.steps += 1
        if done:
            cause, _death_cell = cause_of_end(self.env, previous_view, action, reward)
            self.finish_episode(cause)
        elif self.steps >= MAX_STEPS:
            self.finish_episode("soļu limits")

    def stop_with_error(self, message):
        self.running = False
        self.pause_button.configure(text="Turpināt")
        self.status_var.set(message)
        self.update_info()

    def toggle(self):
        self.running = not self.running
        self.pause_button.configure(text="Pauze" if self.running else "Turpināt")
        if not self.running:
            self.status_var.set("Pauze.")
        elif not self.game_over:
            self.status_var.set(f"Skatās bots: {self.bot_var.get()}" if not self.is_training()
                                else "Apmācība turpinās no saglabātās Q tabulas.")

    def update_speed_label(self, value):
        moves = int(float(value))
        self.speed_label.configure(text=f"{moves} soļi/kadrā · līdz {moves * 50} soļiem/s")

    def tick(self):
        if self.running:
            if self.game_over:
                if time.monotonic() >= self.restart_at:
                    self.start_episode()
            else:
                for _ in range(self.speed_var.get()):
                    if self.game_over or not self.running:
                        break
                    if self.is_training():
                        self.training_step()
                    else:
                        self.watch_step()
                self.draw_board()
                self.update_info()
        self.root.after(FRAME_MS, self.tick)

    def draw_board(self):
        view = self.view
        self.board.configure(width=view.width * CELL, height=view.height * CELL)
        self.board.delete("all")
        body = set(view.snake[1:])
        for r in range(view.height):
            for c in range(view.width):
                position = (r, c)
                x1, y1 = c * CELL, r * CELL
                x2, y2 = x1 + CELL, y1 + CELL
                color = "#334155" if position in view.walls else (
                    "#f1f5f9" if (r + c) % 2 == 0 else "#e2e8f0"
                )
                self.board.create_rectangle(
                    x1, y1, x2, y2, fill=color, outline="#cbd5e1", width=1
                )
                if position in body:
                    self.board.create_rectangle(
                        x1 + 3, y1 + 3, x2 - 3, y2 - 3,
                        fill="#4ade80", outline="#15803d", width=2,
                    )

        if view.food is not None:
            r, c = view.food
            x, y = c * CELL + CELL / 2, r * CELL + CELL / 2
            self.board.create_oval(x - 10, y - 10, x + 10, y + 10,
                                   fill="#ef4444", outline="#b91c1c", width=2)
            self.board.create_oval(x + 2, y - 13, x + 9, y - 8,
                                   fill="#22c55e", outline="#15803d")

        head_r, head_c = view.snake[0]
        x, y = head_c * CELL + CELL / 2, head_r * CELL + CELL / 2
        self.board.create_oval(x - 12, y - 12, x + 12, y + 12,
                               fill="#166534", outline="#14532d", width=2)
        dr, dc = DIRECTIONS[view.direction]
        if dr:
            eyes = ((x - 5, y + dr * 5), (x + 5, y + dr * 5))
        else:
            eyes = ((x + dc * 5, y - 5), (x + dc * 5, y + 5))
        for eye_x, eye_y in eyes:
            self.board.create_oval(eye_x - 2, eye_y - 2, eye_x + 2, eye_y + 2,
                                   fill="white", outline="white")

    def update_info(self):
        map_scores = self.scores_by_map[self.map_name]
        recent = map_scores[-50:]
        average = sum(recent) / len(recent) if recent else 0
        self.score_value.configure(text=str(self.env.score))
        self.best_value.configure(text=str(self.best_by_map[self.map_name]))
        self.average_value.configure(text=f"{average:.1f}")
        mode = "Apmācība" if self.is_training() else self.bot_var.get()
        detail = f"{mode}  ·  karte: {self.map_name}  ·  spēle: {self.episode + 1}  ·  soļi: {self.steps}"
        if self.is_training():
            detail += (
                f"  ·  epsilon: {self.agent.epsilon:.3f}"
                f"  ·  Q stāvokļi: {len(self.agent.q)}"
                f"  ·  validācijas labākais: {self.best_validation_scores[self.map_name]:.2f}"
                f"  ·  līdz pārbaudei: {self.episodes_since_validation[self.map_name]}/{VALIDATION_INTERVAL}"
            )
        self.detail_var.set(detail)

    def draw_chart(self):
        canvas = self.chart
        canvas.delete("all")
        width = max(320, canvas.winfo_width())
        height = max(220, canvas.winfo_height())
        left, top, right, bottom = 48, 34, width - 18, height - 34
        map_scores = self.scores_by_map[self.map_name]
        title = "Apmācības rezultāti" if self.is_training() else "Bota spēļu rezultāti"
        canvas.create_text(width / 2, 16, text=f"{title}: {self.map_name} · spēļu vidējais",
                           font=("Segoe UI", 10, "bold"))
        canvas.create_line(left, top, left, bottom, fill="#64748b")
        canvas.create_line(left, bottom, right, bottom, fill="#64748b")
        if not map_scores:
            canvas.create_text(width / 2, height / 2, text="Pabeigtās spēles parādīsies šeit.",
                               fill="#64748b")
            return
        maximum = max(1, max(map_scores))
        stride = max(1, len(map_scores) // 500)
        raw_points, average_points = [], []
        for index in range(0, len(map_scores), stride):
            x = left + (right - left) * index / max(1, len(map_scores) - 1)
            score = map_scores[index]
            y = bottom - (bottom - top) * score / maximum
            raw_points.extend((x, y))
            window = map_scores[max(0, index - 49):index + 1]
            average = sum(window) / len(window)
            average_points.extend((x, bottom - (bottom - top) * average / maximum))
        if len(raw_points) >= 4:
            canvas.create_line(*raw_points, fill="#cbd5e1", width=1)
            canvas.create_line(*average_points, fill="#2563eb", width=3)
        canvas.create_text(left - 8, top, text=str(maximum), anchor="e", fill="#475569")
        canvas.create_text(left - 8, bottom, text="0", anchor="e", fill="#475569")


if __name__ == "__main__":
    root = tk.Tk()
    LiveTrainer(root)
    root.mainloop()
