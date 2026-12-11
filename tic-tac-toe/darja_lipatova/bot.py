import copy
import random

# Obligātā bota identifikācijas konstante turnīra tabulai un žurnālam
BOT_NAME: str = "DarjaSwapBot"

BOARD_SIZE = 15
# Četri neatkarīgie virzieni: horizontāli, vertikāli un abas diagonāles
DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))


def _copy_board(board: list[list[str]]) -> list[list[str]]:
    """Izveido laukuma kopiju, lai netiktu modificēts ieejas saraksts pa tiešo."""
    return [row[:] for row in board]


def _opponent(player: str) -> str:
    """Atgriež pretinieka simbolu ('X' vai 'O')."""
    return "O" if player == "X" else "X"


def _empty_cells(board: list[list[str]]) -> list[tuple[int, int]]:
    """Atgriež visu brīvo rūtiņu ('_') koordinātas."""
    return [
        (r, c)
        for r in range(BOARD_SIZE)
        for c in range(BOARD_SIZE)
        if board[r][c] == "_"
    ]


def _occupied_cells(board: list[list[str]]) -> list[tuple[int, int]]:
    """Atgriež visu aizņemto rūtiņu koordinātas."""
    return [
        (r, c)
        for r in range(BOARD_SIZE)
        for c in range(BOARD_SIZE)
        if board[r][c] != "_"
    ]


def _candidate_cells(board: list[list[str]], radius: int = 2) -> list[tuple[int, int]]:
    """
    Pamatojums: 15x15 laukumā pārbaudīt visas 225 rūtiņas katrā gājienā ir lieki,
    jo jaunas nozīmīgas kombinācijas parasti veidojas netālu no jau esošajām figūrām.
    Rādiuss ap aizņemtajām šūnām ļauj saglabāt augstu kvalitāti un iekļauties 1.0 s limitā.
    """
    occ = _occupied_cells(board)
    if not occ:
        return [(7, 7)]

    candidates = set()
    for r0, c0 in occ:
        for dr in range(-radius, radius + 1):
            for dc in range(-radius, radius + 1):
                nr, nc = r0 + dr, c0 + dc
                if 0 <= nr < BOARD_SIZE and 0 <= nc < BOARD_SIZE and board[nr][nc] == "_":
                    candidates.add((nr, nc))

    return list(candidates) if candidates else _empty_cells(board)


def _check_winner(board: list[list[str]]) -> str | None:
    """Pārbauda, vai kādai no pusēm ir vismaz 5 vienādi simboli pēc kārtas."""
    for r in range(BOARD_SIZE):
        for c in range(BOARD_SIZE):
            sym = board[r][c]
            if sym == "_":
                continue
            for dr, dc in DIRECTIONS:
                end_r = r + 4 * dr
                end_c = c + 4 * dc
                if 0 <= end_r < BOARD_SIZE and 0 <= end_c < BOARD_SIZE:
                    if all(board[r + k * dr][c + k * dc] == sym for k in range(5)):
                        return sym
    return None


def _line_score(board: list[list[str]], r: int, c: int, dr: int, dc: int, player: str) -> int:
    """
    Novērtē vienu 5 rūtiņu logu dotajā virzienā priekš `player`.
    Pamatojums: ja logā jau ir pretinieka simbols, 5 rindā šajā logā vairs nav
    iespējamas (atgriežam 0). Atvērtas rindas (ar brīviem galiem) ir bīstamākas
    un vērtīgākas par bloķētām, jo tās ir grūtāk pilnībā aizsargāt.
    """
    opp = _opponent(player)
    end_r = r + 4 * dr
    end_c = c + 4 * dc
    if not (0 <= end_r < BOARD_SIZE and 0 <= end_c < BOARD_SIZE):
        return 0

    own_cnt = 0
    for k in range(5):
        cell = board[r + k * dr][c + k * dc]
        if cell == opp:
            return 0
        if cell == player:
            own_cnt += 1

    if own_cnt == 0:
        return 0

    open_ends = 0
    prev_r, prev_c = r - dr, c - dc
    if 0 <= prev_r < BOARD_SIZE and 0 <= prev_c < BOARD_SIZE and board[prev_r][prev_c] == "_":
        open_ends += 1
    next_r, next_c = r + 5 * dr, c + 5 * dc
    if 0 <= next_r < BOARD_SIZE and 0 <= next_c < BOARD_SIZE and board[next_r][next_c] == "_":
        open_ends += 1

    if own_cnt == 5:
        return 100_000_000
    if own_cnt == 4:
        return 5_000_000 if open_ends >= 1 else 250_000
    if own_cnt == 3:
        if open_ends == 2:
            return 80_000
        if open_ends == 1:
            return 6_000
        return 0
    if own_cnt == 2:
        if open_ends == 2:
            return 1_200
        if open_ends == 1:
            return 150
        return 0
    return 15 * (open_ends + 1)


def _evaluate_board(board: list[list[str]], player: str) -> int:
    """
    Kopējais pozīcijas novērtējums priekš `player`.
    Pamatojums: pretinieka draudi tiek reizināti ar 1.15, lai bots prioritāri
    novērstu bīstamas pretinieka kombinācijas, vienlaikus saglabājot savu uzbrukumu
    un nelielu priekšrocību par pozīcijām tuvāk centra rūtiņai (7, 7).
    """
    winner = _check_winner(board)
    opp = _opponent(player)
    if winner == player:
        return 100_000_000
    if winner == opp:
        return -100_000_000

    my_score = 0
    opp_score = 0
    for r in range(BOARD_SIZE):
        for c in range(BOARD_SIZE):
            for dr, dc in DIRECTIONS:
                my_score += _line_score(board, r, c, dr, dc, player)
                opp_score += _line_score(board, r, c, dr, dc, opp)

    center_bonus = 0
    for r in range(BOARD_SIZE):
        for c in range(BOARD_SIZE):
            sym = board[r][c]
            if sym != "_":
                dist = abs(r - 7) + abs(c - 7)
                bonus = max(0, 8 - dist) * 10
                if sym == player:
                    center_bonus += bonus
                elif sym == opp:
                    center_bonus -= bonus

    return my_score - int(opp_score * 1.15) + center_bonus


def get_move(board: list[list[str]], player: str) -> tuple[int, int]:
    """
    Izvēlas nākamo gājienu `(rinda, kolonna)`.
    Pamatojums:
    1) Ja var uzvarēt uzreiz — ejam tur.
    2) Ja pretiniekam nākamajā gājienā ir uzvara — obligāti bloķējam.
    3) Citādi vērtējam kandidātgājienus, ņemot vērā gan savu pozīciju,
       gan iespējamo pretinieka spēcīgāko atbildi.
    """
    grid = _copy_board(board)
    opp = _opponent(player)
    candidates = _candidate_cells(grid, radius=2)

    if not candidates:
        empties = _empty_cells(grid)
        return empties[0]

    for r, c in candidates:
        grid[r][c] = player
        if _check_winner(grid) == player:
            return (r, c)
        grid[r][c] = "_"

    for r, c in candidates:
        grid[r][c] = opp
        if _check_winner(grid) == opp:
            return (r, c)
        grid[r][c] = "_"

    best_move = candidates[0]
    best_val = -10**18

    for r, c in candidates:
        grid[r][c] = player
        score = _evaluate_board(grid, player)

        opp_candidates = _candidate_cells(grid, radius=2)
        worst_reply = score
        for nr, nc in opp_candidates[:24]:
            grid[nr][nc] = opp
            reply_score = _evaluate_board(grid, player)
            if reply_score < worst_reply:
                worst_reply = reply_score
            grid[nr][nc] = "_"

        grid[r][c] = "_"
        total_val = int(score * 0.4 + worst_reply * 0.6) + random.randint(0, 5)
        if total_val > best_val:
            best_val = total_val
            best_move = (r, c)

    return best_move


def swap2_propose(board: list[list[str]]) -> list[tuple[int, int, str]]:
    """
    Swap2 1. solis: novieto divus 'X' un vienu 'O' tuvu centram (7, 7).
    Pamatojums: centrs dod visvairāk virzienu 5 rindā, bet asimetrisks
    izkārtojums rada interesantu atklātnes izvēli otrajam spēlētājam.
    """
    _ = _copy_board(board)
    return [
        (7, 7, "X"),
        (7, 8, "O"),
        (6, 8, "X"),
    ]


def swap2_respond(board: list[list[str]]) -> dict:
    """
    Swap2 2. solis: izlemj starp 'TAKE_X', 'TAKE_O' un 'PLACE_TWO'.
    Pamatojums: ja vienai pusei jau ir skaidrs novērtējuma pārsvars, izdevīgāk
    uzreiz pārņemt šo krāsu; ja pozīcija ir līdzsvarota, pievienojam vēl divas
    figūras ('X' un 'O') tuvu centram, lai sarežģītu pretinieka izvēli.
    """
    grid = _copy_board(board)
    empties = _empty_cells(grid)

    x_score = _evaluate_board(grid, "X")
    o_score = _evaluate_board(grid, "O")

    if x_score - o_score > 1500:
        return {"action": "TAKE_X"}
    if o_score - x_score > 1500:
        return {"action": "TAKE_O"}

    preferred = [(6, 7), (8, 7), (7, 6), (8, 8), (6, 6), (5, 7), (9, 7), (7, 9)]
    chosen: list[tuple[int, int]] = []
    for pos in preferred:
        if pos in empties and pos not in chosen:
            chosen.append(pos)
            if len(chosen) == 2:
                break

    for pos in empties:
        if len(chosen) == 2:
            break
        if pos not in chosen:
            chosen.append(pos)

    if len(chosen) < 2:
        return {"action": "TAKE_O"} if o_score >= x_score else {"action": "TAKE_X"}

    return {
        "action": "PLACE_TWO",
        "moves": [
            (chosen[0][0], chosen[0][1], "X"),
            (chosen[1][0], chosen[1][1], "O"),
        ],
    }


def swap2_final_choice(board: list[list[str]]) -> str:
    """
    Swap2 3. solis (tikai pēc PLACE_TWO): izvēlas 'X' vai 'O' pēc 5 figūru laukuma.
    Pamatojums: izvēlamies to simbolu, kuram pašreizējā 5 figūru konfigurācijā
    ir augstāks pozīcijas novērtējums.
    """
    grid = copy.deepcopy(board)
    x_score = _evaluate_board(grid, "X")
    o_score = _evaluate_board(grid, "O")
    return "X" if x_score >= o_score else "O"


if __name__ == "__main__":
    # Lokāla pārbaude tikai tieši palaižot failu (nevis importējot turnīrā)
    demo_board = [["_" for _ in range(BOARD_SIZE)] for _ in range(BOARD_SIZE)]
    proposed = swap2_propose(demo_board)
    for r, c, sym in proposed:
        demo_board[r][c] = sym
    resp = swap2_respond(demo_board)
    print("BOT_NAME:", BOT_NAME)
    print("Swap2 propose:", proposed)
    print("Swap2 respond:", resp)
    if resp["action"] == "PLACE_TWO":
        for r, c, sym in resp["moves"]:
            demo_board[r][c] = sym
        print("Swap2 final choice:", swap2_final_choice(demo_board))
    print("Next move for X:", get_move(demo_board, "X"))
