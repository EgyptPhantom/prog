"""Eduarda Gomoku bots. Koordinātas vienmēr ir (rinda, kolonna)."""

from functools import lru_cache
from time import perf_counter
from typing import NamedTuple

BOT_NAME: str = "Eduards"
SIZE = 15
STRIDE = 16
DIRECTIONS = (1, 16, 15, 17)
# Katrai rindai atvēlēti 16 biti. Tukšā starpkolonna pārtrauc līniju pie malas.
FIELD = int("7fff" * SIZE, 16)
BUDGET = 0.68
WIN = 10_000_000
_count = getattr(int, "bit_count", lambda value: bin(value).count("1"))


def _boards(board):
    black = white = 0
    for r, row in enumerate(board):
        for c, stone in enumerate(row):
            if stone == "X":
                black |= 1 << (STRIDE * r + c)
            elif stone == "O":
                white |= 1 << (STRIDE * r + c)
    return black, white


def _bits(mask):
    while mask:
        bit = mask & -mask
        yield bit
        mask ^= bit


def _coord(bit):
    return divmod(bit.bit_length() - 1, STRIDE)


def _near(stones):
    for _ in range(2):
        band = (stones | stones << 1 | stones >> 1) & FIELD
        stones = (band | band << STRIDE | band >> STRIDE) & FIELD
    return stones


class Shapes(NamedTuple):
    wins: int
    open_four: int
    four_three: int
    double_three: int
    fours: int
    open_threes: int
    threes: int
    open_twos: int
    buildup: int
    score: int


@lru_cache(maxsize=16384)
def _shapes(stones, enemy):
    """Iegūst visu gājienu draudus paralēli, ar vienu bitu katrai rūtiņai."""
    empty = FIELD ^ (stones | enemy)
    allowed = FIELD ^ enemy
    wins = strong = mixed = forks = fours = open_threes = threes = score = 0
    open_twos = buildup = 0
    for d in DIRECTIONS:
        # Logs sākas katrā vietā, kur piecas rūtiņas pēc kārtas ir pieejamas.
        pairs = allowed & (allowed >> d)
        windows = pairs & (pairs >> (2*d)) & (allowed >> (4*d))
        a, b, c, e, f = stones, stones >> d, stones >> (2*d), stones >> (3*d), stones >> (4*d)

        # Saskaitām akmeņus katrā logā bināri. Piemēram, 3 = 011, 4 = 100.
        ab = a ^ b
        low3, high3 = ab ^ c, (a & b) | (ab & c)
        low2, high2 = e ^ f, e & f
        carry = low3 & low2
        ones = low3 ^ low2
        twos = high3 ^ high2 ^ carry
        four_bit = (high3 & high2) | (carry & (high3 | high2))
        n4 = windows & four_bit & ~ones
        n3 = windows & twos & ones
        n2 = windows & twos & ~ones

        def targets(starts):
            pair = starts | (starts << d)
            return empty & (pair | (pair << (2*d)) | (starts << (4*d)))

        winning = targets(n4)
        four = targets(n3)
        three = targets(n2)
        # Četrām iekšējām rūtiņām abos galos jābūt brīvai vietai.
        open_ends = pairs & (pairs >> (2*d)) & (empty << d) & (empty >> (4*d))
        odd4 = low3 ^ e
        two4 = high3 ^ (low3 & e)
        open4_starts = open_ends & two4 & odd4
        open3_starts = open_ends & two4 & ~odd4

        def inside(starts):
            pair = starts | (starts << d)
            return empty & (pair | (pair << (2*d)))

        open_four = inside(open4_starts)
        open_three = inside(open3_starts)
        open_two = inside(open_ends & odd4 & ~two4)
        buildup |= (threes & three) | (open_twos & open_two)
        open_twos |= open_two
        # Divu virzienu krustpunktā ar vienu gājienu rodas divi draudi.
        strong |= open_four | (fours & four)
        mixed |= (fours & open_three) | (open_threes & four)
        forks |= open_threes & open_three
        wins |= winning
        fours |= four
        open_threes |= open_three
        threes |= three
        score += (_count(n4) * 900 + _count(n3) * 100 + _count(n2) * 13
                  + _count(open4_starts) * 320 + _count(open3_starts) * 36)
    score += 650 * _count(mixed) + 240 * _count(forks)
    return Shapes(wins, strong, mixed, forks, fours, open_threes, threes, open_twos, buildup, score)


def _weights(shapes, cell):
    return (14000 * bool(cell & shapes.open_four) + 6000 * bool(cell & shapes.four_three)
            + 2600 * bool(cell & shapes.double_three) + 660 * bool(cell & shapes.fours)
            + 220 * bool(cell & shapes.open_threes) + 35 * bool(cell & shapes.threes)
            + 13 * bool(cell & shapes.buildup) + 5 * bool(cell & shapes.open_twos))


def _rank(pool, own, other, limit):
    def priority(cell):
        r, c = _coord(cell)
        return (10 * _weights(own, cell) + 9 * _weights(other, cell)
                - abs(r - 7) - abs(c - 7))
    return sorted(_bits(pool), key=priority, reverse=True)[:limit]


def _options(mine, theirs, own, other, limit):
    if own.wins:
        return [own.wins & -own.wins]
    if other.wins:
        return _rank(other.wins, own, other, 1)
    if own.open_four:
        return _rank(own.open_four, own, other, 1)
    pool = _near(mine | theirs) & ~(mine | theirs)
    if other.open_four:
        # Pret atvērtu trijnieku der arī pretuzbrukums ar tūlītēju četrinieku.
        pool &= other.open_four | other.fours | own.fours
    return _rank(pool, own, other, limit)


@lru_cache(maxsize=16384)
def _negamax(mine, theirs, depth, alpha, beta, ply, deadline, tactics):
    if perf_counter() >= deadline:
        raise TimeoutError
    own, other = _shapes(mine, theirs), _shapes(theirs, mine)
    if own.wins:
        return WIN - ply
    if other.wins & (other.wins - 1):
        return -WIN + ply + 1
    if not other.wins and own.open_four:
        return WIN - ply - 2
    if not other.wins and not other.fours and (own.four_three or own.double_three):
        return WIN - ply - 4
    if mine | theirs == FIELD:
        return 0
    forced = bool(other.wins)
    best = -WIN
    if ply >= 24:
        return own.score - other.score
    if depth > 0 or forced or (tactics > 0 and other.open_four):
        moves = _options(mine, theirs, own, other, 10)
    else:
        # Aiz trešā pusgājiena sekojam tikai piespiedu draudiem. Klusu
        # pozīciju var vērtēt uzreiz, bet četrinieku virkne jāizspēlē līdz galam.
        best = own.score - other.score
        if tactics <= 0 or best >= beta:
            return best
        pool = own.fours
        if tactics >= 3:
            pool |= own.open_threes
        if not pool:
            return best
        moves = _rank(pool, own, other, 7)
        alpha = max(alpha, best)
    for move in moves:
        next_depth = depth if forced else depth - 1
        next_tactics = tactics - int(depth <= 0 and not forced)
        score = -_negamax(theirs, mine | move, next_depth,
                          -beta, -alpha, ply + 1, deadline, next_tactics)
        best = max(best, score)
        alpha = max(alpha, score)
        if alpha >= beta:
            break
    return best


def _forcing_win(mine, theirs, deadline, pairs_left, threes=0):
    """Pierāda uzvaru: katrai iespējamai aizsardzībai jāatrod turpinājums."""
    if perf_counter() >= deadline:
        raise TimeoutError
    own, other = _shapes(mine, theirs), _shapes(theirs, mine)
    if own.wins:
        return own.wins & -own.wins
    attacks = own.fours
    if threes:
        attacks |= own.open_threes
    if other.wins:
        if other.wins & (other.wins - 1):
            return 0
        attacks &= other.wins
    elif own.open_four:
        return own.open_four & -own.open_four
    if not attacks or not pairs_left:
        return 0
    for move in _rank(attacks, own, other, 15):
        stones = mine | move
        future = _shapes(stones, theirs)
        if future.wins:
            if future.wins & (future.wins - 1):
                return move
            if _forcing_win(stones, theirs | future.wins, deadline, pairs_left - 1, threes):
                return move
        elif threes and future.open_four:
            # Atvērtu trijnieku var izjaukt, nosedzot četrinieka vietu
            # vai galu, vai arī piespiežot mūs atbildēt uz pretčetrinieku.
            defense = _shapes(theirs, stones)
            replies = future.fours | defense.fours
            for reply in _bits(replies):
                if not _forcing_win(stones, theirs | reply, deadline, pairs_left - 1, threes - 1):
                    break
            else:
                return move
    return 0


def _search(mine, theirs, deadline):
    own, other = _shapes(mine, theirs), _shapes(theirs, mine)
    moves = _options(mine, theirs, own, other, 14)
    best = moves[0]
    if len(moves) == 1:
        return best
    try:
        # Vispirms pārbaudām pierādāmas uzvaras un pretinieka piespiedu virknes.
        try:
            winning = _forcing_win(mine, theirs, min(deadline, perf_counter() + 0.12), 7, 2)
        except TimeoutError:
            winning = 0
        if winning:
            return winning
        safe = []
        defense_deadline = min(deadline, perf_counter() + 0.08)
        for index, move in enumerate(moves):
            try:
                losing = _forcing_win(theirs, mine | move, defense_deadline, 5, 1)
            except TimeoutError:
                safe.extend(moves[index:])
                break
            if not losing:
                safe.append(move)
        if safe:
            moves = safe
            best = moves[0]
        # Iepriekšējā dziļuma labāko gājienu pārbaudām pirmo.
        for depth, tactics in ((1, 1), (2, 2), (3, 3), (3, 5), (3, 8)):
            alpha = -WIN - 1
            for move in moves:
                score = -_negamax(theirs, mine | move, depth - 1, -WIN - 1,
                                  -alpha, 1, deadline, tactics)
                if score > alpha:
                    alpha, best = score, move
                if score >= WIN - 20:
                    return best
            moves.remove(best)
            moves.insert(0, best)
    except TimeoutError:
        pass
    return best


def get_move(board, player) -> tuple[int, int]:
    deadline = perf_counter() + BUDGET
    try:
        black, white = _boards(board)
        if not (black | white):
            return 7, 7
        mine, theirs = (black, white) if player == "X" else (white, black)
        return _coord(_search(mine, theirs, deadline))
    except Exception:
        # Turnīrs šo funkciju izsauc tikai tad, ja ir vismaz viena brīva rūtiņa.
        return next((r, c) for r, row in enumerate(board) for c, stone in enumerate(row)
                    if stone == "_")


def swap2_propose(board) -> list[tuple[int, int, str]]:
    # O ieņem centru, bet abi X atrodas divās dažādās līnijās ar O.
    return [(6, 6, "X"), (7, 7, "O"), (8, 9, "X")]


def _balance(black, white, deadline, deep=False):
    # Vienmēr nākamais iet O. Divu dziļumu vidējais samazina gājiena
    # priekšrocības pārspīlēšanu, ja novērtējumu noslēdz tikai viena krāsa.
    depths = (2, 3) if deep else (1, 2)
    values = [_negamax(white, black, d, -WIN, WIN, 0, deadline, 1) for d in depths]
    return sum(values) // 2


def swap2_respond(board) -> dict:
    deadline = perf_counter() + BUDGET
    try:
        black, white = _boards(board)
        margin = _balance(black, white, deadline, deep=True)
        if abs(margin) > 65:
            return {"action": "TAKE_O" if margin > 0 else "TAKE_X"}
        central = ((r, c) for r in range(5, 10) for c in range(5, 10) if board[r][c] == "_")
        cells = sorted(central, key=lambda rc: abs(rc[0]-7) + abs(rc[1]-7))[:7]
        best_pair = [(*cells[0], "X"), (*cells[1], "O")]
        shortlist = []
        best_gap = float("inf")
        try:
            for r, c in cells:
                x = black | (1 << (r*STRIDE + c))
                for y, z in cells:
                    if (r, c) == (y, z):
                        continue
                    o = white | (1 << (y*STRIDE + z))
                    gap = abs(_balance(x, o, deadline))
                    pair = [(r, c, "X"), (y, z, "O")]
                    shortlist.append((gap, pair, x, o))
                    if gap < best_gap:
                        best_gap, best_pair = gap, pair
            # Līdzīgākos pārus pārbaudām vēlreiz ar abu spēlētāju turpinājumiem.
            best_gap = float("inf")
            for gap, pair, x, o in sorted(shortlist)[:8]:
                refined = abs(_balance(x, o, deadline, deep=True)) + gap // 4
                if refined < best_gap:
                    best_gap, best_pair = refined, pair
        except TimeoutError:
            pass
        return {"action": "PLACE_TWO", "moves": best_pair}
    except Exception:
        return {"action": "TAKE_O"}


def swap2_final_choice(board) -> str:
    try:
        return "O" if _balance(*_boards(board), perf_counter() + BUDGET, deep=True) >= 0 else "X"
    except Exception:
        return "O"
