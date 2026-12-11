"""Tactical Gomoku bot for the 15x15 Swap2 tournament interface."""

from time import perf_counter


BOT_NAME = "Daniels Tactical"
SIZE = 15
EMPTY = "_"
PLAYERS = ("X", "O")
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))
WINDOW_SCORES = (0, 2, 18, 320, 90000, 100000000)


def _copy_board(board):
    """Copy the incoming board so none of the public functions mutate it."""
    return [list(row) for row in board]


def _inside(row, col):
    return 0 <= row < SIZE and 0 <= col < SIZE


def _other(player):
    return "O" if player == "X" else "X"


def _has_five(board, row, col, player):
    for dr, dc in DIRECTIONS:
        length = 1
        for sign in (-1, 1):
            nr, nc = row + sign * dr, col + sign * dc
            while _inside(nr, nc) and board[nr][nc] == player:
                length += 1
                nr += sign * dr
                nc += sign * dc
        if length >= 5:
            return True
    return False


def _would_win(board, move, player):
    row, col = move
    if board[row][col] != EMPTY:
        return False
    board[row][col] = player
    won = _has_five(board, row, col, player)
    board[row][col] = EMPTY
    return won


def _nearby_moves(board, radius=2):
    occupied = [(r, c) for r in range(SIZE) for c in range(SIZE) if board[r][c] != EMPTY]
    if not occupied:
        return [(SIZE // 2, SIZE // 2)]
    moves = set()
    for row, col in occupied:
        for dr in range(-radius, radius + 1):
            for dc in range(-radius, radius + 1):
                nr, nc = row + dr, col + dc
                if _inside(nr, nc) and board[nr][nc] == EMPTY:
                    moves.add((nr, nc))
    if not moves:
        moves = {(r, c) for r in range(SIZE) for c in range(SIZE) if board[r][c] == EMPTY}
    return sorted(moves)


def _move_score(board, move, player):
    """Score the five-cell patterns that would include this move."""
    row, col = move
    if board[row][col] != EMPTY:
        return -1
    enemy = _other(player)
    total = 0
    board[row][col] = player
    try:
        for dr, dc in DIRECTIONS:
            for offset in range(-4, 1):
                start_r, start_c = row + offset * dr, col + offset * dc
                end_r, end_c = start_r + 4 * dr, start_c + 4 * dc
                if not (_inside(start_r, start_c) and _inside(end_r, end_c)):
                    continue
                own = 0
                blocked = False
                for step in range(5):
                    value = board[start_r + step * dr][start_c + step * dc]
                    if value == enemy:
                        blocked = True
                        break
                    if value == player:
                        own += 1
                if blocked or own == 0:
                    continue
                before_r, before_c = start_r - dr, start_c - dc
                after_r, after_c = end_r + dr, end_c + dc
                open_ends = int(_inside(before_r, before_c) and board[before_r][before_c] == EMPTY)
                open_ends += int(_inside(after_r, after_c) and board[after_r][after_c] == EMPTY)
                factor = 1.0 + 0.45 * open_ends if own >= 4 else 1.0 + 0.18 * open_ends
                total += WINDOW_SCORES[own] * factor
    finally:
        board[row][col] = EMPTY
    center_bonus = SIZE - abs(row - SIZE // 2) - abs(col - SIZE // 2)
    return total + center_bonus


def _winning_moves(board, player, candidates=None):
    if candidates is None:
        candidates = _nearby_moves(board)
    return [move for move in candidates if _would_win(board, move, player)]


def _position_strength(board, player):
    """Small opening evaluator used by Swap2, based on each stone's local lines."""
    stones = [(r, c) for r in range(SIZE) for c in range(SIZE) if board[r][c] == player]
    strength = 0
    for row, col in stones:
        board[row][col] = EMPTY
        strength += _move_score(board, (row, col), player)
        board[row][col] = player
    return strength


def _pick_swap_two(board):
    """Place one stone of each color in a compact, roughly balanced opening."""
    candidates = [move for move in _nearby_moves(board, radius=2)
                  if abs(move[0] - 7) <= 3 and abs(move[1] - 7) <= 3]
    if len(candidates) < 2:
        candidates = _nearby_moves(board, radius=4)
    best_pair = None
    best_value = None
    for x_move in candidates:
        # Score the new X, then keep it on the board while evaluating the O reply.
        x_gain = _move_score(board, x_move, "X")
        board[x_move[0]][x_move[1]] = "X"
        for o_move in candidates:
            if o_move == x_move:
                continue
            board[o_move[0]][o_move[1]] = EMPTY
            o_gain = _move_score(board, o_move, "O")
            board[o_move[0]][o_move[1]] = "O"
            # Keep the new X and O contributions close while preferring useful nearby lines.
            value = (abs(x_gain - o_gain), -(min(x_gain, o_gain)),
                     abs(x_move[0] - o_move[0]) + abs(x_move[1] - o_move[1]))
            if best_value is None or value < best_value:
                best_value = value
                best_pair = (x_move, o_move)
            board[o_move[0]][o_move[1]] = EMPTY
        board[x_move[0]][x_move[1]] = EMPTY
    if best_pair is None:
        empty = [(r, c) for r in range(SIZE) for c in range(SIZE) if board[r][c] == EMPTY]
        return [(empty[0][0], empty[0][1], "X"), (empty[1][0], empty[1][1], "O")]
    return [(best_pair[0][0], best_pair[0][1], "X"), (best_pair[1][0], best_pair[1][1], "O")]


def get_move(board, player):
    """Choose a legal move, first taking wins and blocking immediate losses."""
    if player not in PLAYERS:
        raise ValueError("player must be 'X' or 'O'")
    work = _copy_board(board)
    candidates = _nearby_moves(work)
    if not candidates:
        return (SIZE // 2, SIZE // 2)

    wins = _winning_moves(work, player, candidates)
    if wins:
        return max(wins, key=lambda move: _move_score(work, move, player))

    opponent = _other(player)
    threats = _winning_moves(work, opponent, candidates)
    if len(threats) == 1:
        return threats[0]

    started = perf_counter()
    ranked = []
    for move in candidates:
        attack = _move_score(work, move, player)
        defense = _move_score(work, move, opponent)
        ranked.append((attack + 0.92 * defense, move))
    ranked.sort(reverse=True)
    shortlist = [move for _, move in ranked[:10]]

    best_move = shortlist[0]
    best_value = float("-inf")
    for move in shortlist:
        if perf_counter() - started > 0.72:
            break
        attack = _move_score(work, move, player)
        work[move[0]][move[1]] = player
        enemy_wins = _winning_moves(work, opponent)
        if enemy_wins:
            value = -1000000000 + attack
        else:
            replies = _nearby_moves(work)
            danger = max((_move_score(work, reply, opponent) for reply in replies), default=0)
            value = attack - 0.72 * danger
        work[move[0]][move[1]] = EMPTY
        if value > best_value:
            best_value, best_move = value, move
    return best_move


def swap2_propose(board):
    """Offer a compact central opening with two X stones and one O stone."""
    work = _copy_board(board)
    opening = [(7, 7, "X"), (7, 8, "O"), (8, 7, "X")]
    result = []
    for row, col, player in opening:
        if work[row][col] == EMPTY:
            result.append((row, col, player))
    if len(result) != 3:
        available = [(r, c) for r, c in _nearby_moves(work, radius=4)]
        for row, col in available:
            if len(result) == 3:
                break
            result.append((row, col, "X" if sum(move[2] == "X" for move in result) < 2 else "O"))
    return result


def swap2_respond(board):
    """Take the clearly stronger opening color, otherwise add a balanced pair."""
    work = _copy_board(board)
    x_strength = _position_strength(work, "X")
    o_strength = _position_strength(work, "O")
    difference = x_strength - o_strength
    if difference > 500:
        return {"action": "TAKE_X"}
    if difference < -500:
        return {"action": "TAKE_O"}
    return {"action": "PLACE_TWO", "moves": _pick_swap_two(work)}


def swap2_final_choice(board):
    """Choose the color with the stronger current pattern position."""
    work = _copy_board(board)
    x_strength = _position_strength(work, "X")
    o_strength = _position_strength(work, "O")
    return "X" if x_strength >= o_strength else "O"
