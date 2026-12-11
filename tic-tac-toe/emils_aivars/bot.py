# Emils Aivars - Tic-Tac-Toe
BOT_NAME = "Emils Aivars"
SIZE = 15
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def inside(r, c):
    return 0 <= r < SIZE and 0 <= c < SIZE


def other(player):
    return "O" if player == "X" else "X"


def line_score(board, r, c, player):
    # Novērtē līnijas, kas veidotos, ieliekot figūru šajā rūtiņā.
    score = 0
    for dr, dc in DIRECTIONS:
        length = 1
        ends = 0
        for sign in (-1, 1):
            rr, cc = r + sign * dr, c + sign * dc
            while inside(rr, cc) and board[rr][cc] == player:
                length += 1
                rr += sign * dr
                cc += sign * dc
            if inside(rr, cc) and board[rr][cc] == "_":
                ends += 1
        if length >= 5:
            return 1000000
        if ends:
            weights = (0, 2, 20, 180, 4000)
            score += weights[length] * ends * ends
    return score


def window_score(board, r, c, player):
    # Arī piecu rūtiņu posmi ar atstarpēm var radīt draudus.
    score = 0
    enemy = other(player)
    weights = (0, 1, 5, 35, 350, 100000)
    for dr, dc in DIRECTIONS:
        for start in range(-4, 1):
            er, ec = r + start * dr, c + start * dc
            if not inside(er, ec) or not inside(er + 4 * dr, ec + 4 * dc):
                continue
            count = 1
            for i in range(5):
                rr, cc = er + i * dr, ec + i * dc
                if (rr, cc) == (r, c):
                    continue
                if board[rr][cc] == enemy:
                    break
                if board[rr][cc] == player:
                    count += 1
            else:
                score += weights[count]
    return score


def get_move(board, player):
    enemy = other(player)
    best = None
    best_score = -1
    block = None
    for r in range(SIZE):
        for c in range(SIZE):
            if board[r][c] != "_":
                continue
            attack = line_score(board, r, c, player)
            defense = line_score(board, r, c, enemy)
            if attack == 1000000:
                return (r, c)
            if defense == 1000000:
                block = (r, c)
            score = (attack + 1.1 * defense
                     + window_score(board, r, c, player)
                     + 1.1 * window_score(board, r, c, enemy)
                     + 14 - abs(r - 7) - abs(c - 7))
            if score > best_score:
                best_score = score
                best = (r, c)
    # Vispirms uzvara, pēc tam tūlītēju draudu bloķēšana.
    if block is not None:
        return block
    return best


def swap2_propose(board):
    return [(7, 7, "X"), (7, 8, "O"), (8, 6, "X")]


def position_strength(board, player):
    best = 0
    for r in range(SIZE):
        for c in range(SIZE):
            if board[r][c] == "_":
                score = line_score(board, r, c, player)
                score += window_score(board, r, c, player)
                best = max(best, score)
    return best


def swap2_final_choice(board):
    # O veic nākamo gājienu, tāpēc neliela priekšroka O.
    x = position_strength(board, "X")
    o = position_strength(board, "O")
    return "X" if x > o * 1.5 else "O"


def swap2_respond(board):
    return {"action": "TAKE_" + swap2_final_choice(board)}
