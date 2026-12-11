"""Konveja Game of Life Py5 grafiskajā vidē.

Palaišana: gameoflife_Enrijs.py
Vadība: Space — pauze/palaist, N — nākamā paaudze, R — nejaušs lauks,
C — notīrīt, 1–6 — izvēlēties sākuma figūru. Uz režģa klikšķini vai velc peli.
"""

import random

import py5


# Loga un režģa izmēri
WIDTH, HEIGHT = 1360, 850
COLS, ROWS = 80, 53
CELL = 12
BOARD_X, BOARD_Y = 28, 145
BOARD_W, BOARD_H = COLS * CELL, ROWS * CELL
PANEL_X, PANEL_W = 1018, 308

# Krāsu palete
BG = (7, 11, 24)
PANEL_BG = (13, 20, 38)
TEXT = (225, 237, 250)
MUTED = (120, 145, 174)
CYAN = (67, 225, 226)
PINK = (224, 126, 239)

grid = [[False for _ in range(COLS)] for _ in range(ROWS)]
ages = [[0 for _ in range(COLS)] for _ in range(ROWS)]
generation = 0
population = 0
births_last_step = 0
deaths_last_step = 0
running = True
steps_per_second = 7
last_tick = 0
paint_value = True
selected_pattern = None

BUTTONS = {
    "toggle": (PANEL_X, 159, PANEL_W, 48),
    "step": (PANEL_X, 217, 146, 42),
    "clear": (PANEL_X + 162, 217, 146, 42),
    "random": (PANEL_X, 270, PANEL_W, 42),
    "slower": (PANEL_X, 352, 72, 38),
    "faster": (PANEL_X + 236, 352, 72, 38),
    "glider": (PANEL_X, 451, 146, 36),
    "92p156": (PANEL_X + 162, 451, 146, 36),
    "gosper": (PANEL_X, 491, 146, 36),
    "rpentomino": (PANEL_X + 162, 491, 146, 36),
    "acorn": (PANEL_X, 531, 146, 36),
    "diehard": (PANEL_X + 162, 531, 146, 36),
}

def _decode_rle(rle, width, height):
    """Pārvērš vienkāršu Life RLE virkni dzīvo šūnu rindu sarakstā."""
    rows = []
    row = []
    count = ""

    for char in rle:
        if char.isspace():
            continue
        if char.isdigit():
            count += char
        elif char in ("b", "o"):
            row.extend(("O" if char == "o" else ".") * int(count or "1"))
            count = ""
        elif char == "$":
            skip_rows = int(count or "1")
            rows.append("".join(row))
            rows.extend("" for _ in range(skip_rows - 1))
            row = []
            count = ""
        elif char == "!":
            rows.append("".join(row))
            break

    rows = [line[:width].ljust(width, ".") for line in rows[:height]]
    rows.extend("." * width for _ in range(height - len(rows)))
    return tuple(rows)


PATTERNS = {
    "glider": (".O.", "..O", "OOO"),
    # Jason Summersa 92P156: 92 šūnas, 42 × 42, periods 156.
    "92p156": _decode_rle(
        "20b2o$20b2o4$8b2o22b2o$9bo12b2o8bo$9bobo10bo7bobo$"
        "5bo4b2o10bo7b2o4bo$5b3o15bo10b3o$8bo24bo$7b2o24b2o7$"
        "32bo2bo$33b3o$2o38b2o$2o38b2o$6b3o$6bo2bo7$"
        "7b2o24b2o$8bo24bo$5b3o10bo15b3o$5bo4b2o7bo10b2o4bo$"
        "9bobo7bo10bobo$9bo8b2o12bo$8b2o22b2o4$20b2o$20b2o!",
        42,
        42,
    ),
    # Gospera planieru lielgabals (36 × 9), kas atkārtojas ik pēc 30 paaudzēm.
    "gosper": (
        "........................O...........",
        "......................O.O...........",
        "............OO......OO............OO",
        "...........O...O....OO............OO",
        "OO........O.....O...OO..............",
        "OO........O...O.OO....O.O...........",
        "..........O.....O.......O...........",
        "...........O...O....................",
        "............OO......................",
    ),
    # R-pentomino — piecas šūnas, no kurām izaug haotisks raksts.
    "rpentomino": (".OO", "OO.", ".O."),
    # Ozolzīle: slavena ar 5206 paaudžu ilgo attīstību.
    "acorn": (".O.....", "...O...", "OO..OOO"),
    # Diehard nodzīvo 130 paaudzes un pēc tam pilnībā izzūd.
    "diehard": ("......O.", "OO......", ".O...OOO"),
}

PATTERN_COPY = {
    "glider": ("PLANIERIS", "ceļojoša figūra"),
    "92p156": ("92P156", "156 g. · 8 stobri"),
    "gosper": ("GOSPERA GUN", "izšauj planierus"),
    "rpentomino": ("R-PENTOMINO", "haotisks sākums"),
    "acorn": ("OZOLZĪLE", "5206 g. brīvā laukā"),
    "diehard": ("DIEHARD", "130 g. brīvā laukā"),
}

# Nekustīgas, blāvas fona zvaigznes
random.seed(14)
stars = [
    (random.uniform(0, WIDTH), random.uniform(0, HEIGHT), random.uniform(0.7, 1.8), random.randint(18, 55))
    for _ in range(70)
]


def settings():
    py5.size(WIDTH, HEIGHT)
    py5.pixel_density(py5.display_density())


def setup():
    global last_tick
    py5.frame_rate(60)
    py5.window_title("Dzīvības observatorija · Game of Life")
    seed_pattern("92p156")
    last_tick = py5.millis()


def draw():
    global last_tick
    py5.background(*BG)
    draw_stars()

    if running and py5.millis() - last_tick >= 1000 / steps_per_second:
        advance_generation()
        last_tick = py5.millis()

    draw_header()
    draw_board()
    draw_panel()
    draw_footer()


def draw_stars():
    py5.no_stroke()
    for x, y, radius, alpha in stars:
        py5.fill(110, 155, 210, alpha)
        py5.circle(x, y, radius)


def draw_header():
    py5.no_stroke()
    py5.fill(*CYAN)
    py5.text_size(11)
    py5.text_align(py5.LEFT, py5.CENTER)
    py5.text("ŠŪNU AUTOMĀTS     /     DZĪVĀ SIMULĀCIJA", 30, 22)

    py5.fill(*TEXT)
    py5.text_size(32)
    py5.text("Dzīvības observatorija", 28, 58)

    py5.fill(*MUTED)
    py5.text_size(13)
    py5.text("Vienkārši noteikumi. Dzīvas, mainīgas pasaules.", 30, 91)

    _stat_card(884, 24, 190, "PAAUDZE", f"{generation:,}".replace(",", " "), CYAN)
    _stat_card(1090, 24, 242, "DZĪVĀS ŠŪNAS", f"{population:,}".replace(",", " "), PINK)

    py5.stroke(42, 65, 91, 150)
    py5.line(28, 116, WIDTH - 28, 116)
    py5.no_stroke()
    py5.fill(*MUTED)
    py5.text_align(py5.LEFT, py5.CENTER)
    py5.text_size(10)
    py5.text("SPĒLES LAUKS", BOARD_X, 133)
    py5.text_align(py5.RIGHT, py5.CENTER)
    py5.text(f"{COLS} × {ROWS}   ·   MALAS ATSTARO", BOARD_X + BOARD_W, 133)


def _stat_card(x, y, w, label, value, accent):
    py5.no_stroke()
    py5.fill(15, 25, 45, 245)
    py5.rect(x, y, w, 68, 12)
    py5.fill(*accent)
    py5.rect(x, y + 12, 4, 44, 2)
    py5.text_align(py5.LEFT, py5.CENTER)
    py5.text_size(10)
    py5.fill(*MUTED)
    py5.text(label, x + 18, y + 20)
    py5.text_size(24)
    py5.fill(*TEXT)
    py5.text(value, x + 18, y + 48)


def draw_board():
    py5.no_stroke()
    py5.fill(10, 17, 32, 248)
    py5.rect(BOARD_X - 2, BOARD_Y - 2, BOARD_W + 4, BOARD_H + 4, 12)

    # Režģa smalkās līnijas
    py5.stroke(31, 47, 70, 78)
    py5.stroke_weight(1)
    for col in range(COLS + 1):
        x = BOARD_X + col * CELL
        py5.line(x, BOARD_Y, x, BOARD_Y + BOARD_H)
    for row in range(ROWS + 1):
        y = BOARD_Y + row * CELL
        py5.line(BOARD_X, y, BOARD_X + BOARD_W, y)

    # Šūnu vecums maina toni no ledus zila uz violetu.
    py5.no_stroke()
    for row in range(ROWS):
        for col in range(COLS):
            if not grid[row][col]:
                continue
            age_t = min(ages[row][col] / 38, 1)
            red = int(48 + 158 * age_t)
            green = int(224 - 104 * age_t)
            blue = int(239 - 5 * age_t)
            x = BOARD_X + col * CELL
            y = BOARD_Y + row * CELL

            # Maigs oreols pie dzīvajām šūnām
            py5.fill(red, green, blue, 30)
            py5.rect(x - 1, y - 1, CELL + 2, CELL + 2, 4)
            py5.fill(red, green, blue, 245)
            py5.rect(x + 1.5, y + 1.5, CELL - 3, CELL - 3, 3)
            if ages[row][col] == 1:
                py5.fill(245, 255, 255, 230)
                py5.circle(x + CELL / 2, y + CELL / 2, 2.2)

    py5.no_fill()
    py5.stroke(61, 108, 137, 170)
    py5.stroke_weight(1)
    py5.rect(BOARD_X - 2, BOARD_Y - 2, BOARD_W + 4, BOARD_H + 4, 12)


def draw_panel():
    py5.no_stroke()
    py5.fill(*PANEL_BG)
    py5.rect(PANEL_X - 14, 126, PANEL_W + 28, 630, 18)
    py5.stroke(43, 64, 91, 125)
    py5.no_fill()
    py5.rect(PANEL_X - 14, 126, PANEL_W + 28, 630, 18)

    py5.no_stroke()
    py5.fill(*MUTED)
    py5.text_size(11)
    py5.text_align(py5.LEFT, py5.CENTER)
    py5.text("SIMULĀCIJAS VADĪBA", PANEL_X, 143)

    _button("toggle", "PAUZĒT SIMULĀCIJU" if running else "SĀKT SIMULĀCIJU", accent=True)
    _button("step", "SOLIS")
    _button("clear", "NOTĪRĪT")
    _button("random", "JAUNS NEJAUŠS LAUKS", accent=True)

    py5.stroke(42, 61, 84, 150)
    py5.line(PANEL_X, 329, PANEL_X + PANEL_W, 329)
    py5.no_stroke()
    py5.fill(*MUTED)
    py5.text_align(py5.LEFT, py5.CENTER)
    py5.text_size(11)
    py5.text("SIMULĀCIJAS ĀTRUMS", PANEL_X, 341)
    _button("slower", "−")
    py5.fill(22, 34, 56)
    py5.no_stroke()
    py5.rect(PANEL_X + 80, 352, 156, 38, 10)
    py5.fill(*TEXT)
    py5.text_align(py5.CENTER, py5.CENTER)
    py5.text_size(16)
    py5.text(str(steps_per_second), PANEL_X + 158, 371)
    _button("faster", "+")
    py5.fill(*MUTED)
    py5.text_align(py5.LEFT, py5.CENTER)
    py5.text_size(10)
    py5.text("PAAUDZES SEKUNDĒ", PANEL_X, 405)

    py5.stroke(42, 61, 84, 150)
    py5.line(PANEL_X, 425, PANEL_X + PANEL_W, 425)
    py5.no_stroke()
    py5.fill(*MUTED)
    py5.text_align(py5.LEFT, py5.CENTER)
    py5.text_size(11)
    py5.text("SĀKUMA FIGŪRU BIBLIOTĒKA", PANEL_X, 439)
    py5.text_align(py5.RIGHT, py5.CENTER)
    py5.fill(*CYAN)
    py5.text("06", PANEL_X + PANEL_W, 439)
    for name in PATTERNS:
        _pattern_button(name)

    py5.stroke(42, 61, 84, 150)
    py5.line(PANEL_X, 580, PANEL_X + PANEL_W, 580)
    py5.no_stroke()
    py5.fill(*MUTED)
    py5.text_align(py5.LEFT, py5.CENTER)
    py5.text_size(10)
    py5.text("ŠŪNU VECUMS", PANEL_X, 598)

    py5.fill(63, 224, 237)
    py5.circle(PANEL_X + 5, 620, 8)
    py5.fill(*TEXT)
    py5.text_size(10)
    py5.text("jauna šūna", PANEL_X + 14, 620)
    py5.fill(202, 126, 237)
    py5.circle(PANEL_X + 168, 620, 8)
    py5.fill(*TEXT)
    py5.text("vecāka šūna", PANEL_X + 177, 620)

    py5.stroke(42, 61, 84, 150)
    py5.line(PANEL_X, 641, PANEL_X + PANEL_W, 641)
    py5.no_stroke()
    py5.fill(*MUTED)
    py5.text_align(py5.LEFT, py5.CENTER)
    py5.text_size(10)
    py5.text("TAUSTIŅI", PANEL_X, 657)
    _key_hint("SPACE", "pauze", PANEL_X, 674, 54)
    _key_hint("N", "solis", PANEL_X + 166, 674, 28)
    _key_hint("R", "nejauši", PANEL_X, 700, 28)
    _key_hint("C", "notīrīt", PANEL_X + 166, 700, 28)
    _key_hint("1–6", "izvēlēties figūru", PANEL_X, 726, 44)


def _pattern_button(name):
    x, y, w, h = BUTTONS[name]
    hovered = x <= py5.mouse_x <= x + w and y <= py5.mouse_y <= y + h
    selected = selected_pattern == name
    py5.no_stroke()
    if selected:
        py5.fill(21, 58, 72)
    elif hovered:
        py5.fill(29, 44, 68)
    else:
        py5.fill(20, 31, 51)
    py5.rect(x, y, w, h, 9)
    if selected:
        py5.stroke(67, 214, 210, 190)
    else:
        py5.stroke(58, 83, 112, 120)
    py5.no_fill()
    py5.rect(x, y, w, h, 9)

    rows = PATTERNS[name]
    pattern_w = max(len(line) for line in rows)
    pattern_h = len(rows)
    unit = min(2.4, 38 / pattern_w, 26 / pattern_h)
    icon_x = x + 4 + (38 - pattern_w * unit) / 2
    icon_y = y + (h - pattern_h * unit) / 2
    py5.no_stroke()
    if name in ("glider", "gosper"):
        py5.fill(86, 233, 232)
    else:
        py5.fill(211, 137, 241)
    for row, line in enumerate(rows):
        for col, cell in enumerate(line):
            if cell == "O":
                py5.rect(icon_x + col * unit, icon_y + row * unit, unit - 0.3, unit - 0.3, 0.8)

    title, subtitle = PATTERN_COPY[name]
    py5.fill(*TEXT)
    py5.text_align(py5.LEFT, py5.CENTER)
    py5.text_size(10 if len(title) > 11 else 11)
    py5.text(title, x + 46, y + 14)
    py5.fill(*MUTED)
    py5.text_size(7 if len(subtitle) > 19 else 8)
    py5.text(subtitle, x + 46, y + 27)


def _key_hint(key, label, x, y, key_width):
    py5.no_stroke()
    py5.fill(25, 39, 63)
    py5.rect(x, y, key_width, 22, 6)
    py5.fill(146, 174, 202)
    py5.text_align(py5.CENTER, py5.CENTER)
    py5.text_size(10)
    py5.text(key, x + key_width / 2, y + 11)
    py5.fill(205, 218, 234)
    py5.text_align(py5.LEFT, py5.CENTER)
    py5.text_size(11)
    py5.text(label, x + key_width + 8, y + 11)


def _button(name, label, accent=False):
    x, y, w, h = BUTTONS[name]
    hovered = x <= py5.mouse_x <= x + w and y <= py5.mouse_y <= y + h
    py5.no_stroke()
    if accent:
        color = (22, 75, 86) if hovered else (17, 53, 68)
        text_color = (145, 250, 239)
    else:
        color = (35, 49, 70) if hovered else (22, 32, 51)
        text_color = (202, 216, 233)
    py5.fill(*color)
    py5.rect(x, y, w, h, 7)
    if accent:
        py5.stroke(56, 167, 169, 95)
        py5.no_fill()
        py5.rect(x, y, w, h, 7)
    py5.no_stroke()
    py5.fill(*text_color)
    py5.text_size(14)
    py5.text_align(py5.CENTER, py5.CENTER)
    py5.text(label, x + w / 2, y + h / 2 + 0.5)


def draw_footer():
    py5.stroke(42, 65, 91, 150)
    py5.line(28, 814, WIDTH - 28, 814)
    py5.text_align(py5.LEFT, py5.CENTER)
    py5.text_size(11)
    py5.fill(*MUTED)
    py5.text("CONWAY  B3/S23", 29, 833)
    py5.fill(197, 213, 231)
    py5.text("dzimst pie 3   ·   izdzīvo pie 2–3   ·   citādi nomirst", 164, 833)
    py5.fill(129, 158, 184)
    py5.text("KLIKŠĶINI / VELC, LAI ZĪMĒTU", 535, 833)
    py5.fill(133, 158, 184)
    py5.text_align(py5.RIGHT, py5.CENTER)
    py5.text(f"+{births_last_step} dzimušas     −{deaths_last_step} mirušas", WIDTH - 28, 833)


def advance_generation():
    global grid, ages, generation, population, births_last_step, deaths_last_step
    next_grid = [[False for _ in range(COLS)] for _ in range(ROWS)]
    next_ages = [[0 for _ in range(COLS)] for _ in range(ROWS)]
    births = 0
    deaths = 0
    alive_count = 0

    for row in range(ROWS):
        for col in range(COLS):
            neighbors = 0
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    y = _mirror_index(row + dy, ROWS)
                    x = _mirror_index(col + dx, COLS)
                    if grid[y][x]:
                        neighbors += 1

            alive = grid[row][col]
            # Klasiskie Konveja noteikumi: B3/S23
            will_live = neighbors == 3 or (alive and neighbors == 2)
            if will_live:
                next_grid[row][col] = True
                next_ages[row][col] = ages[row][col] + 1 if alive else 1
                alive_count += 1
                if not alive:
                    births += 1
            elif alive:
                deaths += 1

    grid = next_grid
    ages = next_ages
    generation += 1
    population = alive_count
    births_last_step = births
    deaths_last_step = deaths


def _mirror_index(index, length):
    """Spoguļo ārpus režģa esošu kaimiņu atpakaļ pāri malai."""
    if index < 0:
        return -index
    if index >= length:
        return 2 * length - 2 - index
    return index


def clear_grid():
    global grid, ages, generation, population, births_last_step, deaths_last_step, running, selected_pattern
    grid = [[False for _ in range(COLS)] for _ in range(ROWS)]
    ages = [[0 for _ in range(COLS)] for _ in range(ROWS)]
    generation = 0
    population = 0
    births_last_step = 0
    deaths_last_step = 0
    running = False
    selected_pattern = None


def seed_random(density=0.22):
    global grid, ages, generation, population, births_last_step, deaths_last_step, running, selected_pattern
    grid = [[random.random() < density for _ in range(COLS)] for _ in range(ROWS)]
    ages = [[1 if grid[row][col] else 0 for col in range(COLS)] for row in range(ROWS)]
    generation = 0
    population = sum(sum(row) for row in grid)
    births_last_step = 0
    deaths_last_step = 0
    running = True
    selected_pattern = None


def seed_pattern(name):
    global grid, ages, generation, population, births_last_step, deaths_last_step, running, last_tick, selected_pattern
    clear_grid()
    pattern = PATTERNS[name]
    _stamp_pattern(pattern, (COLS - max(map(len, pattern))) // 2, (ROWS - len(pattern)) // 2)
    generation = 0
    population = sum(sum(row) for row in grid)
    births_last_step = 0
    deaths_last_step = 0
    running = True
    last_tick = py5.millis()
    selected_pattern = name


def seed_glider():
    seed_pattern("glider")


def _stamp_pattern(pattern, start_x, start_y):
    for dy, line in enumerate(pattern):
        for dx, char in enumerate(line):
            if char == "O":
                _set_cell(start_x + dx, start_y + dy, True)


def _set_cell(col, row, alive):
    if 0 <= col < COLS and 0 <= row < ROWS:
        grid[row][col] = alive
        ages[row][col] = 1 if alive else 0


def mouse_pressed():
    global paint_value, running, steps_per_second, last_tick, population
    x, y = py5.mouse_x, py5.mouse_y

    for name, bounds in BUTTONS.items():
        bx, by, bw, bh = bounds
        if bx <= x <= bx + bw and by <= y <= by + bh:
            if name == "toggle":
                running = not running
                last_tick = py5.millis()
            elif name == "step":
                running = False
                advance_generation()
            elif name == "clear":
                clear_grid()
            elif name == "random":
                seed_random(0.24)
                last_tick = py5.millis()
            elif name == "slower":
                steps_per_second = max(1, steps_per_second - 1)
            elif name == "faster":
                steps_per_second = min(20, steps_per_second + 1)
            elif name in PATTERNS:
                seed_pattern(name)
            return

    if BOARD_X <= x < BOARD_X + BOARD_W and BOARD_Y <= y < BOARD_Y + BOARD_H:
        col = int((x - BOARD_X) // CELL)
        row = int((y - BOARD_Y) // CELL)
        paint_value = not grid[row][col]
        _set_cell(col, row, paint_value)
        population = sum(sum(line) for line in grid)


def mouse_dragged():
    global population
    x, y = py5.mouse_x, py5.mouse_y
    if BOARD_X <= x < BOARD_X + BOARD_W and BOARD_Y <= y < BOARD_Y + BOARD_H:
        col = int((x - BOARD_X) // CELL)
        row = int((y - BOARD_Y) // CELL)
        _set_cell(col, row, paint_value)
        population = sum(sum(line) for line in grid)


def key_pressed():
    global running, last_tick, steps_per_second
    key = py5.key
    if key == " ":
        running = not running
        last_tick = py5.millis()
    elif key in ("n", "N"):
        running = False
        advance_generation()
    elif key in ("r", "R"):
        seed_random(0.24)
        last_tick = py5.millis()
    elif key in ("c", "C"):
        clear_grid()
    elif key in ("1", "2", "3", "4", "5", "6"):
        seed_pattern(tuple(PATTERNS)[int(key) - 1])
    elif key in ("+", "="):
        steps_per_second = min(20, steps_per_second + 1)
    elif key in ("-", "_"):
        steps_per_second = max(1, steps_per_second - 1)


py5.run_sketch()
