"""5-rindu Tic-Tac-Toe (Gomoku 15x15) bots ar Swap2 atklātni.

Kā bots domā
------------
1. Figūras. Katrai brīvai rūtiņai katrā no 4 virzieniem paņem 9 rūtiņu logu (4 katrā pusē)
   un nosaka, kādu figūru tur radītu X vai O akmens: piecinieks, atvērts četrinieks,
   četrinieks, atvērts trijnieks, trijnieks, atvērts divnieks, divnieks. Logu klasifikācija
   tiek kešota, tāpēc pēc pirmajiem gājieniem tā ir tikai vārdnīcas uzmeklēšana.
2. Gājiena vērtība. No 4 virzienu figūrām: piecinieks > atvērts četrinieks vai divi četrinieki
   (uzvara nākamajā gājienā) > četrinieks + atvērts trijnieks > divi atvērti trijnieki > ...
   Gājienus kārto pēc "uzbrukums + aizsardzība".
3. Piespiedu gājieni. Ja pretiniekam ir piecinieka rūtiņa, to aizsedz. Ja pretiniekam ir
   atvērts trijnieks, apskata tikai aizsardzības rūtiņas un savus četriniekus.
4. VCF. Pirms meklēšanas bots meklē piespiedu uzvaru tikai ar četriniekiem
   (pretiniekam katru reizi jāaizsedz).
5. Meklēšana. Negamax ar alfa-beta nogriešanu un iteratīvu padziļināšanu, kamēr ir laiks
   (~0,55 s no 1,0 s limita). Pozīcijas novērtējums: visas 5 rūtiņu "rindas" laukumā, kurās
   ir tikai viena spēlētāja akmeņi (jo vairāk akmeņu, jo vairāk punktu). Tas tiek atjaunots
   inkrementāli: gājiens maina tikai 4 līnijas.
6. Swap2. Ar to pašu meklēšanu novērtē, vai labāk spēlēt ar X vai O.

Vajadzīga tikai Python standarta bibliotēka.
"""

import time
from functools import lru_cache
from operator import itemgetter

BOT_NAME = "Arturs"

N = 15
SIZE = N * N
OUT = SIZE                      # virtuālā "siena" ārpus laukuma
EMPTY, X, O, WALL = 0, 1, 2, 3
SYM = {"_": EMPTY, "X": X, "O": O}
CHAR = {X: "X", O: "O"}
DIRS = ((0, 1), (1, 0), (1, 1), (1, -1))
CENTER = (N // 2) * N + N // 2

TIME_LIMIT = 0.7                # sekundes; turnīra limits ir 1,0 s
SEARCH_SHARE = 0.65             # daļa laika meklēšanai; pārējais — pretinieka VCF pārbaudei
SAFETY_MOVES = 6
WIN = 10 ** 9

# Figūru līmeņi (akmeni ieliekot rūtiņā)
L_TWO, L_OPEN2, L_THREE, L_OPEN3, L_FOUR, L_OPEN4, L_FIVE = 1, 2, 3, 4, 5, 6, 7
PTS = (0, 20, 120, 300, 1500, 10_000, 0, 0)

V_FIVE = 10 ** 8                # uzvar ar šo gājienu
V_OPEN4 = 10 ** 6               # atvērts četrinieks / divi četrinieki: uzvar nākamajā gājienā
V_43 = 2 * 10 ** 5              # četrinieks + atvērts trijnieks
V_33 = 5 * 10 ** 4              # divi atvērti trijnieki
V_THREAT = 10_000               # rada vismaz četrinieku (vai labāk)

BEAM = (14, 10, 8, 7, 6, 6, 5, 5, 5, 5, 5, 5)
VCF_DEPTH = 10
VCF_NODES = 400
# Atklātnē X (pirmais spēlētājs) parasti ir pārākumā, un sākuma novērtējumi ir mazi un trokšņaini,
# tāpēc O ņem tikai tad, ja tas ir skaidri labāks.
O_MARGIN = 100


def _idx(r, c):
    return r * N + c if 0 <= r < N and 0 <= c < N else OUT


# 9 rūtiņu logi katrai rūtiņai un virzienam
WIN_CELLS = [[tuple(_idx(r + k * dr, c + k * dc) for k in range(-4, 5)) for dr, dc in DIRS]
             for r in range(N) for c in range(N)]
WIN_GET = [[itemgetter(*cells) for cells in per_cell] for per_cell in WIN_CELLS]

# Līnijas (rindas, kolonnas, diagonāles), kurās ietilpst 5 pēc kārtas
LINES = []
for dr, dc in DIRS:
    for r0 in range(N):
        for c0 in range(N):
            if 0 <= r0 - dr < N and 0 <= c0 - dc < N:
                continue                      # nav līnijas sākums
            cells, r, c = [], r0, c0
            while 0 <= r < N and 0 <= c < N:
                cells.append(r * N + c)
                r, c = r + dr, c + dc
            if len(cells) >= 5:
                LINES.append(tuple(cells))
LINE_GET = [itemgetter(*cells) for cells in LINES]
LINES_OF = [[] for _ in range(SIZE)]
for _l, _cells in enumerate(LINES):
    for _i in _cells:
        LINES_OF[_i].append(_l)

# Kaimiņi kandidātu gājieniem: 8 blakus + 8 divu rūtiņu attālumā taisnā līnijā
NEAR = []
for _i in range(SIZE):
    _r, _c = divmod(_i, N)
    NEAR.append(tuple(_idx(_r + k * dr, _c + k * dc)
                      for dr, dc in DIRS for k in (-2, -1, 1, 2)
                      if _idx(_r + k * dr, _c + k * dc) != OUT))


# ================================================================ figūras
def _run(o):
    """Cik savu akmeņu pēc kārtas iet caur loga centru."""
    left = 4
    while left > 0 and o[left - 1] == 1:
        left -= 1
    right = 4
    while right < 8 and o[right + 1] == 1:
        right += 1
    return right - left + 1


@lru_cache(maxsize=None)
def _level(o):
    """Figūras līmenis logā `o` (1 = savs, 0 = tukšs, 2 = bloķēts; centrā savs)."""
    if _run(o) >= 5:
        return L_FIVE
    fives = 0
    for e in range(9):
        if o[e] == 0 and _run(o[:e] + (1,) + o[e + 1:]) >= 5:
            fives += 1
    if fives >= 2:
        return L_OPEN4
    if fives == 1:
        return L_FOUR
    best = 0
    for e in range(9):
        if o[e] == 0:
            sub = _level(o[:e] + (1,) + o[e + 1:])
            if sub > best:
                best = sub
    return {L_OPEN4: L_OPEN3, L_FOUR: L_THREE, L_OPEN3: L_OPEN2, L_THREE: L_TWO}.get(best, 0)


@lru_cache(maxsize=None)
def _cls(key):
    """(X līmenis, O līmenis), ja tukšajā loga centrā ieliek X vai O."""
    res = []
    for p in (X, O):
        o = tuple(1 if v == p or k == 4 else (0 if v == EMPTY else 2) for k, v in enumerate(key))
        res.append(_level(o))
    return tuple(res)


@lru_cache(maxsize=None)
def _val(levels):
    """Gājiena vērtība no 4 virzienu figūrām."""
    s = sorted(levels, reverse=True)
    a, b = s[0], s[1]
    if a == L_FIVE:
        return V_FIVE
    if a == L_OPEN4 or (a == L_FOUR and b == L_FOUR):
        return V_OPEN4
    if a == L_FOUR and b == L_OPEN3:
        return V_43
    if a == L_OPEN3 and b == L_OPEN3:
        return V_33
    return sum(PTS[x] for x in s)


@lru_cache(maxsize=None)
def _line_eval(key):
    """Līnijas vērtība X un O: katrs 5 rūtiņu logs tikai ar viena spēlētāja akmeņiem."""
    weights = (0, 1, 12, 120, 1500, 0)
    sx = so = 0
    for s in range(len(key) - 4):
        w = key[s:s + 5]
        cx, co = w.count(X), w.count(O)
        if co == 0:
            sx += weights[cx]
        elif cx == 0:
            so += weights[co]
    return sx, so


class _Timeout(Exception):
    pass


# ================================================================ spēles stāvoklis
class Game:
    def __init__(self, board):
        self.b = [EMPTY] * SIZE + [WALL]
        self.near = [0] * SIZE
        self.stones = 0
        self.line_sc = [(0, 0)] * len(LINES)
        self.tot = [0, 0, 0]
        for r in range(N):
            for c in range(N):
                v = SYM.get(board[r][c], EMPTY)
                if v:
                    self.make(r * N + c, v)
        self.deadline = float("inf")
        self.nodes = 0
        self.depth_done = 0

    def make(self, i, p):
        b = self.b
        b[i] = p
        self.stones += 1
        tot, line_sc = self.tot, self.line_sc
        for l in LINES_OF[i]:
            old = line_sc[l]
            new = _line_eval(LINE_GET[l](b))
            line_sc[l] = new
            tot[1] += new[0] - old[0]
            tot[2] += new[1] - old[1]
        near = self.near
        for j in NEAR[i]:
            near[j] += 1

    def unmake(self, i):
        b = self.b
        b[i] = EMPTY
        self.stones -= 1
        tot, line_sc = self.tot, self.line_sc
        for l in LINES_OF[i]:
            old = line_sc[l]
            new = _line_eval(LINE_GET[l](b))
            line_sc[l] = new
            tot[1] += new[0] - old[0]
            tot[2] += new[1] - old[1]
        near = self.near
        for j in NEAR[i]:
            near[j] -= 1

    def evaluate(self, me):
        return int(self.tot[me] * 1.2 - self.tot[3 - me])

    def gen(self, me):
        """Kandidātu gājieni: (kārtošanas vērtība, mana vērtība, pretinieka vērtība, mans maks. līmenis, rūtiņa)."""
        b, near, out = self.b, self.near, []
        cls, val = _cls, _val
        mi, oi = me - 1, 2 - me
        for i in range(SIZE):
            if b[i] or not near[i]:
                continue
            g0, g1, g2, g3 = WIN_GET[i]
            a0, a1, a2, a3 = cls(g0(b)), cls(g1(b)), cls(g2(b)), cls(g3(b))
            lm = (a0[mi], a1[mi], a2[mi], a3[mi])
            lo = (a0[oi], a1[oi], a2[oi], a3[oi])
            vm, vo = val(lm), val(lo)
            out.append((vm + vo * 0.9, vm, vo, max(lm), i))
        out.sort(reverse=True)
        return out

    def _tick(self):
        self.nodes += 1
        if time.perf_counter() > self.deadline:
            raise _Timeout

    # ------------------------------------------------------------ piespiedu gājieni
    @staticmethod
    def _forced(moves):
        """Atgriež (rezultāts, gājienu saraksts). Rezultāts: 'win', 'win2', 'lose' vai None."""
        if moves[0][1] >= V_FIVE or any(m[1] >= V_FIVE for m in moves):
            return "win", [m for m in moves if m[1] >= V_FIVE][:1]
        opp_fives = [m for m in moves if m[2] >= V_FIVE]
        if len(opp_fives) >= 2:
            return "lose", opp_fives[:1]
        if opp_fives:
            return None, opp_fives
        mine = [m for m in moves if m[1] >= V_OPEN4]
        if mine:
            return "win2", mine[:1]
        if any(m[2] >= V_OPEN4 for m in moves):
            defence = [m for m in moves if m[3] >= L_FOUR or m[2] >= V_THREAT]
            return None, defence or moves
        if any(m[2] >= V_33 for m in moves):
            # pretinieks draud ar 4-3 vai 3-3: aizsargājas vai uzbrūk ar četrinieku / atvērtu četrinieku
            defence = [m for m in moves if m[3] >= L_FOUR or m[1] >= V_33 or m[2] >= PTS[L_OPEN3]]
            return None, defence or moves
        return None, None

    # ------------------------------------------------------------ VCF
    def _five_points(self, i, me):
        """Rūtiņas, kur `me` uzreiz radītu piecinieku, uz līnijām caur `i`."""
        b, res = self.b, set()
        mi = me - 1
        for d in range(4):
            for j in WIN_CELLS[i][d]:
                if j != OUT and b[j] == EMPTY and _cls(WIN_GET[j][d](b))[mi] == L_FIVE:
                    res.add(j)
        return res

    def vcf(self, me, depth):
        self._tick()
        if self.nodes > VCF_NODES:
            return None
        moves = self.gen(me)
        for m in moves:
            if m[1] >= V_FIVE:
                return m[4]
        if depth <= 0 or any(m[2] >= V_FIVE for m in moves):
            return None
        for m in moves:
            if m[3] < L_FOUR:
                continue
            i = m[4]
            if m[1] >= V_OPEN4:
                return i
            self.make(i, me)
            blocks = self._five_points(i, me)
            found = None
            if len(blocks) >= 2:
                found = i
            elif len(blocks) == 1:
                block = blocks.pop()
                self.make(block, 3 - me)
                try:
                    if self.vcf(me, depth - 1) is not None:
                        found = i
                finally:
                    self.unmake(block)
            self.unmake(i)
            if found is not None:
                return found
        return None

    # ------------------------------------------------------------ meklēšana
    def negamax(self, me, depth, alpha, beta, ply):
        self._tick()
        moves = self.gen(me)
        if not moves:
            return 0
        result, forced = self._forced(moves)
        if result == "win":
            return WIN - ply
        if result == "lose":
            return -(WIN - ply - 1)
        if result == "win2":
            return WIN - ply - 2
        if depth <= 0 and (forced is None or depth < -4 or len(forced) > 3):
            return self.evaluate(me)
        candidates = forced if forced is not None else moves
        candidates = candidates[:BEAM[min(ply, len(BEAM) - 1)]]
        best = -WIN - 1
        for m in candidates:
            i = m[4]
            self.make(i, me)
            try:
                v = -self.negamax(3 - me, depth - 1, -beta, -alpha, ply + 1)
            finally:
                self.unmake(i)
            if v > best:
                best = v
                if v > alpha:
                    alpha = v
                    if alpha >= beta:
                        break
        return best

    def best_move(self, me, time_limit=TIME_LIMIT):
        start = time.perf_counter()
        self.deadline = start + time_limit
        moves = self.gen(me)
        if not moves:
            free = [i for i in range(SIZE) if self.b[i] == EMPTY]
            return (CENTER if self.b[CENTER] == EMPTY else free[0]), 0
        result, forced = self._forced(moves)
        if forced is not None and (result is not None or len(forced) == 1):
            return forced[0][4], (WIN if result in ("win", "win2") else 0)

        # piespiedu uzvara ar četriniekiem
        if forced is None:
            self.nodes = 0
            self.deadline = start + time_limit * 0.15
            try:
                win = self.vcf(me, VCF_DEPTH)
            except _Timeout:
                win = None
            if win is not None:
                return win, WIN

        root = (forced if forced is not None else moves)[:BEAM[0]]
        ranking = [(0, m[4]) for m in root]       # pēdējā pabeigtā dziļuma vērtības
        search_end = start + time_limit * SEARCH_SHARE
        self.deadline = search_end
        depth = 1
        while depth <= 12:
            scores, alpha = [], -WIN - 1
            try:
                for m in root:
                    i = m[4]
                    self.make(i, me)
                    try:
                        v = -self.negamax(3 - me, depth - 1, -WIN - 1, -alpha, 1)
                    finally:
                        self.unmake(i)
                    scores.append((v, i))
                    alpha = max(alpha, v)
            except _Timeout:
                break
            # stabila kārtošana: vienādām vērtībām saglabā iepriekšējo secību
            ranking = sorted(scores, key=lambda s: -s[0])
            if ranking[0][0] >= WIN - 100 or ranking[0][0] <= -(WIN - 100):
                break                 # uzvara atrasta vai zaudē visi gājieni
            order = {i: k for k, (_, i) in enumerate(ranking)}
            root.sort(key=lambda m: order[m[4]])
            self.depth_done = depth
            depth += 1
            if time.perf_counter() - start > (search_end - start) * 0.45:
                break                 # nākamais dziļums noteikti neiekļausies

        # Drošība: neizvēlas gājienu, pēc kura pretiniekam ir piespiedu uzvara ar četriniekiem.
        self.deadline = start + time_limit
        best_v, best_i = ranking[0]
        if best_v < WIN - 100:
            for v, i in ranking[:SAFETY_MOVES]:
                if v <= -(WIN - 100):
                    break
                self.make(i, me)
                self.nodes = 0
                try:
                    threat = self.vcf(3 - me, VCF_DEPTH)
                except _Timeout:
                    threat = None
                    self.unmake(i)
                    break
                self.unmake(i)
                if threat is None:
                    return i, v
        return best_i, best_v


def _rc(i):
    return divmod(i, N)


def _fallback(board):
    """Jebkura legāla rūtiņa (tuvāk centram), ja kaut kas noiet greizi."""
    free = [(abs(r - 7) + abs(c - 7), r, c) for r in range(N) for c in range(N) if board[r][c] == "_"]
    _, r, c = min(free)
    return r, c


# ================================================================ turnīra funkcijas
def get_move(board, player):
    try:
        game = Game(board)
        i, _ = game.best_move(SYM[player])
        r, c = _rc(i)
        if board[r][c] == "_":
            return r, c
    except Exception:
        pass
    return _fallback(board)


def swap2_propose(board):
    # Līdzsvarota sākuma pozīcija: lai pretiniekam nav viegli izvēlēties labāko krāsu.
    return [(7, 7, "X"), (8, 8, "O"), (6, 9, "X")]


def _value_for_o(board, time_limit):
    """Pozīcijas vērtība no O skatpunkta (O gājiens)."""
    game = Game(board)
    _, v = game.best_move(O, time_limit)
    return v


def swap2_respond(board):
    try:
        v = _value_for_o(board, 0.4)
        return {"action": "TAKE_O"} if v > O_MARGIN else {"action": "TAKE_X"}
    except Exception:
        return {"action": "TAKE_O"}


def swap2_final_choice(board):
    try:
        v = _value_for_o(board, 0.4)
        return "O" if v > O_MARGIN else "X"
    except Exception:
        return "O"


if __name__ == "__main__":
    empty = [["_"] * N for _ in range(N)]
    opening = swap2_propose(empty)
    for r, c, s in opening:
        empty[r][c] = s
    t0 = time.perf_counter()
    print("swap2_respond:", swap2_respond(empty), f"{time.perf_counter() - t0:.2f}s")
    t0 = time.perf_counter()
    print("get_move (O):", get_move(empty, "O"), f"{time.perf_counter() - t0:.2f}s")
