"""
5-rindu Tic-Tac-Toe (Gomoku 15 × 15) bots ar Swap2 atklātni.
Autors: Enrijs Sapunovs

Kā bots domā
------------
1. Līnijas un figūras. Laukumā ir 72 līnijas (rindas, kolonnas un diagonāles),
   kurās ietilpst 5 pēc kārtas. Katru līniju glabā kā virkni, piemēram
   "__XX_O____". Katrai virknei vienreiz aprēķina (un saglabā kešā), kāda figūra
   rastos, ja X vai O noliktu akmeni katrā brīvajā rūtiņā: pieci, atvērts
   četrinieks, četrinieks, atvērts trijnieks utt. Gājiens maina tikai 4 līnijas,
   tāpēc pēc gājiena jāpārrēķina ļoti maz.
2. Piespiedu uzvaras.
     VCF – uzvara tikai ar četriniekiem: pretiniekam katru reizi jāaizsedz.
     VCT – uzvara ar četriniekiem un atvērtiem trijniekiem.
   Bots meklē savas piespiedu uzvaras un neizvēlas gājienus, pēc kuriem
   piespiedu uzvara būtu pretiniekam.
3. Alfa-beta meklēšana (negamax) ar iteratīvo padziļināšanu, transpozīciju
   tabulu (Zobrista heši) un gājienu kārtošanu pēc draudiem.
4. Swap2: bots novērtē sākuma pozīciju ar to pašu meklēšanu un izvēlas krāsu,
   kura tajā ir stiprāka.

Noteikumi (../RULES.md): nav input(), importējot nekas nepalaižas, ieejas
`board` netiek mainīts, katrs izsaukums iekļaujas 1 sekundē.
"""

import gc
import random
import time

BOT_NAME = "Enrijs Sapunovs"

N = 15
NN = N * N
EMPTY, X, O = "_", "X", "O"
OTHER = {X: O, O: X}
PI = {X: 0, O: 1}           # spēlētāja indekss masīvos

TIME_BUDGET = 0.62          # sekundes vienam gājienam (limits 1.0 s)
WIN = 10 ** 7
INF = 10 ** 9

# Figūras, ko rada akmens vienā virzienā (no vājākās līdz stiprākajai)
NONE, ONE, TWO, OPEN2, THREE, OPEN3, FOUR, OPEN4, FIVE = range(9)

# Novērtējums: cik "vērta" ir brīva rūtiņa, kurā spēlētājs varētu izveidot figūru
CELL_EVAL = (0, 1, 4, 14, 12, 70, 60, 500, 3000)
# Gājienu kārtošana: uzbrukums un aizsardzība
MOVE_ATT = (0, 1, 6, 30, 28, 400, 450, 30000, 2000000)
MOVE_DEF = (0, 1, 5, 25, 22, 330, 380, 25000, 1000000)


# ------------------------------------------------------------------ ģeometrija
def _build_lines():
    lines = [tuple(r * N + c for c in range(N)) for r in range(N)]              # rindas
    lines += [tuple(r * N + c for r in range(N)) for c in range(N)]             # kolonnas
    for d in range(-(N - 5), N - 4):                                            # c - r = d
        lines.append(tuple(r * N + r + d for r in range(N) if 0 <= r + d < N))
    for s in range(4, 2 * N - 5):                                               # r + c = s
        lines.append(tuple(r * N + s - r for r in range(N) if 0 <= s - r < N))
    return tuple(lines)


LINES = _build_lines()
NLINES = len(LINES)
CELL_LINES = [[] for _ in range(NN)]          # katrai rūtiņai: (līnijas nr, vieta līnijā)
for _lid, _cells in enumerate(LINES):
    for _pos, _cell in enumerate(_cells):
        CELL_LINES[_cell].append((_lid, _pos))
CELL_LINES = tuple(tuple(v) for v in CELL_LINES)

# Rūtiņas 5 × 5 kvadrātā ap katru rūtiņu – no tām ņem kandidātus gājieniem
NEAR = tuple(
    tuple(rr * N + cc
          for rr in range(max(0, i // N - 2), min(N, i // N + 3))
          for cc in range(max(0, i % N - 2), min(N, i % N + 3))
          if rr * N + cc != i)
    for i in range(NN))
CENTER_BONUS = tuple(7 - max(abs(i // N - 7), abs(i % N - 7)) for i in range(NN))

_rng = random.Random(20261204)
ZOBRIST = tuple((_rng.getrandbits(64), _rng.getrandbits(64)) for _ in range(NN))


# -------------------------------------------------------- figūras 9 rūtiņu logā
# Logs ir 9 simbolu virkne ap rūtiņu: '1' – savs akmens, '0' – brīvs,
# '2' – bloķēts (pretinieks vai laukuma mala). Vidū (indekss 4) ir jaunais akmens.
_SHAPE_CACHE = {}


def _five_points(w):
    """Brīvās rūtiņas, kuras aizpildot rodas 5 pēc kārtas caur centru."""
    pts = set()
    for start in range(5):
        seg = w[start:start + 5]
        if "2" in seg:
            continue
        empties = [start + k for k in range(5) if seg[k] == "0"]
        if len(empties) == 1:
            pts.add(empties[0])
    return pts


def window_shape(w):
    shape = _SHAPE_CACHE.get(w)
    if shape is not None:
        return shape
    shape = NONE
    for start in range(5):
        if w[start:start + 5] == "11111":
            shape = FIVE
            break
    else:
        pts = _five_points(w)
        if len(pts) >= 2:
            shape = OPEN4
        elif len(pts) == 1:
            shape = FOUR
        else:
            best = NONE
            for e in range(9):
                if w[e] != "0":
                    continue
                s2 = window_shape(w[:e] + "1" + w[e + 1:])
                if s2 == OPEN4:
                    best = OPEN3
                    break
                if s2 == FOUR and best < THREE:
                    best = THREE
                elif s2 == OPEN3 and best < OPEN2:
                    best = OPEN2
                elif s2 == THREE and best < TWO:
                    best = TWO
            if best == NONE:
                for start in range(5):
                    if "2" not in w[start:start + 5]:
                        best = ONE
                        break
            shape = best
    _SHAPE_CACHE[w] = shape
    return shape


# ------------------------------------------------------------- līnijas analīze
_LINE_CACHE = {}


def analyze_line(s):
    """Atgriež līnijas informāciju abiem spēlētājiem.

    (shapes, score, fives, open4s, fours)
      shapes[p][j]  – figūra, ko p radītu, noliekot akmeni vietā j (0, ja aizņemts)
      score[p]      – novērtējuma daļa no šīs līnijas
      fives[p]      – vietas, kur p uzreiz iegūst 5 pēc kārtas
      open4s[p]     – vietas, kur p iegūst atvērtu četrinieku
      fours[p]      – vietas, kur p iegūst jebkādu četrinieku (arī atvērtu)
    """
    info = _LINE_CACHE.get(s)
    if info is not None:
        return info
    L = len(s)
    shapes, score, fives, open4s, fours = [], [], [], [], []
    for me in (X, O):
        sh = [0] * L
        sc = 0
        f5, f4o, f4 = [], [], []
        if me in s or EMPTY in s:
            for j in range(L):
                if s[j] != EMPTY:
                    continue
                chars = []
                for k in range(j - 4, j + 5):
                    if k == j:
                        chars.append("1")
                    elif k < 0 or k >= L:
                        chars.append("2")
                    else:
                        ch = s[k]
                        chars.append("1" if ch == me else ("0" if ch == EMPTY else "2"))
                shape = window_shape("".join(chars))
                sh[j] = shape
                sc += CELL_EVAL[shape]
                if shape == FIVE:
                    f5.append(j)
                elif shape == OPEN4:
                    f4o.append(j)
                    f4.append(j)
                elif shape == FOUR:
                    f4.append(j)
        shapes.append(tuple(sh))
        score.append(sc)
        fives.append(tuple(f5))
        open4s.append(tuple(f4o))
        fours.append(tuple(f4))
    info = (tuple(shapes), tuple(score), tuple(fives), tuple(open4s), tuple(fours))
    _LINE_CACHE[s] = info
    return info


class Timeout(Exception):
    pass


# ---------------------------------------------------------------- stāvoklis
class State:
    """Laukums ar līniju virknēm, kuras atjauno pēc katra gājiena."""

    def __init__(self, board):
        self.cells = [EMPTY] * NN
        for r in range(N):
            for c in range(N):
                if board[r][c] in (X, O):
                    self.cells[r * N + c] = board[r][c]
        self.lines = ["".join(self.cells[i] for i in cells) for cells in LINES]
        self.info = [analyze_line(s) for s in self.lines]
        self.score = [sum(inf[1][0] for inf in self.info), sum(inf[1][1] for inf in self.info)]
        self.hash = 0
        self.near = [0] * NN                   # cik akmeņu ir 5 × 5 kvadrātā ap rūtiņu
        self.stones = 0
        for i in range(NN):
            if self.cells[i] != EMPTY:
                self.hash ^= ZOBRIST[i][PI[self.cells[i]]]
                self.stones += 1
                for j in NEAR[i]:
                    self.near[j] += 1
        self.hot = {i for i in range(NN) if self.cells[i] == EMPTY and self.near[i] > 0}

    # -- gājieni
    def _set(self, i, ch):
        cells = self.cells
        cells[i] = ch
        lines, info, score = self.lines, self.info, self.score
        for lid, pos in CELL_LINES[i]:
            old = info[lid]
            s = lines[lid]
            s = s[:pos] + ch + s[pos + 1:]
            lines[lid] = s
            new = _LINE_CACHE.get(s) or analyze_line(s)
            info[lid] = new
            score[0] += new[1][0] - old[1][0]
            score[1] += new[1][1] - old[1][1]

    def place(self, i, p):
        self._set(i, p)
        self.hash ^= ZOBRIST[i][PI[p]]
        self.stones += 1
        near, hot, cells = self.near, self.hot, self.cells
        hot.discard(i)
        for j in NEAR[i]:
            near[j] += 1
            if cells[j] == EMPTY:
                hot.add(j)

    def undo(self, i, p):
        self._set(i, EMPTY)
        self.hash ^= ZOBRIST[i][PI[p]]
        self.stones -= 1
        near, hot, cells = self.near, self.hot, self.cells
        for j in NEAR[i]:
            near[j] -= 1
            if near[j] == 0:
                hot.discard(j)
        if near[i] > 0:
            hot.add(i)

    # -- vaicājumi
    def cells_of(self, kind, pi):
        """Visas rūtiņas, kur spēlētājs pi iegūtu figūru: kind 2=pieci, 3=atv.4, 4=četrinieks."""
        out = set()
        for lid, inf in enumerate(self.info):
            ps = inf[kind][pi]
            if ps:
                line = LINES[lid]
                for pos in ps:
                    out.add(line[pos])
        return out

    def fives_on(self, i, pi):
        """Rūtiņas uz 4 līnijām caur i, kurās pi iegūst piecus."""
        out = []
        for lid, _ in CELL_LINES[i]:
            ps = self.info[lid][2][pi]
            if ps:
                line = LINES[lid]
                for pos in ps:
                    c = line[pos]
                    if c not in out:
                        out.append(c)
        return out

    def has_five(self, pi):
        for inf in self.info:
            if inf[2][pi]:
                return True
        return False

    def has_open4(self, pi):
        for inf in self.info:
            if inf[3][pi]:
                return True
        return False

    def cell_shapes(self, i, pi):
        info = self.info
        return [info[lid][0][pi][pos] for lid, pos in CELL_LINES[i]]


def move_value(shapes, table):
    v = 0
    n4 = n3 = 0
    for s in shapes:
        v += table[s]
        if s >= FOUR:
            if s >= OPEN4:
                n4 += 2
            else:
                n4 += 1
        elif s == OPEN3:
            n3 += 1
    if n4 >= 2:
        v += table[OPEN4]
    elif n4 == 1 and n3:
        v += table[OPEN4] // 2
    elif n3 >= 2:
        v += table[OPEN3] * 8
    return v


def is_winning_shape(shapes):
    """Gājiens, pēc kura pretinieks vairs nevar aizsargāties (ja tam nav četrinieka)."""
    n4 = 0
    for s in shapes:
        if s == FIVE or s == OPEN4:
            return True
        if s == FOUR:
            n4 += 1
    return n4 >= 2


# ------------------------------------------------------------------ meklēšana
class Engine:
    def __init__(self, st, deadline, board=None):
        self.st = st
        self.board = board
        self.deadline = deadline
        self.nodes = 0
        self.tt = {}
        self.vcf_fail = {}
        self.killers = {}

    def check_time(self):
        self.nodes += 1
        if self.nodes & 127 == 0 and time.perf_counter() > self.deadline:
            raise Timeout

    # ---- VCF: uzvara ar četrinieku virkni
    def vcf(self, p, depth, deadline=None):
        """Ja p (kuram gājiens) var uzvarēt tikai ar četriniekiem, atgriež pirmo gājienu."""
        st = self.st
        pi = PI[p]
        qi = 1 - pi
        q = OTHER[p]
        fives = st.cells_of(2, pi)
        if fives:
            return next(iter(fives))
        if st.has_five(qi):
            return None                      # vispirms jāaizsedz pretinieka četrinieks
        key = (st.hash, pi)
        fail_depth = self.vcf_fail.get(key)
        if fail_depth is not None and fail_depth >= depth:
            return None
        if depth <= 0:
            return None
        self.nodes += 1
        if self.nodes & 63 == 0:
            now = time.perf_counter()
            if now > self.deadline or (deadline is not None and now > deadline):
                raise Timeout
        fours = st.cells_of(4, pi)
        if not fours:
            self.vcf_fail[key] = depth
            return None
        # vispirms gājieni, kas rada vairāk draudu
        order = sorted(fours, key=lambda c: -move_value(st.cell_shapes(c, pi), MOVE_ATT))
        for c in order:
            shapes = st.cell_shapes(c, pi)
            if is_winning_shape(shapes):
                return c
        for c in order:
            st.place(c, p)
            reply = st.fives_on(c, pi)
            if len(reply) != 1:
                st.undo(c, p)
                if len(reply) >= 2:
                    return c
                continue
            b = reply[0]
            st.place(b, q)
            ok = False
            if not st.has_five(qi):
                ok = self.vcf(p, depth - 1, deadline) is not None
            st.undo(b, q)
            st.undo(c, p)
            if ok:
                return c
        self.vcf_fail[key] = depth
        return None

    # ---- VCT: uzvara ar četriniekiem un atvērtiem trijniekiem
    def vct(self, p, depth, deadline):
        st = self.st
        pi, qi, q = PI[p], 1 - PI[p], OTHER[p]
        if st.cells_of(2, pi):
            return next(iter(st.cells_of(2, pi)))
        if st.has_five(qi) or depth <= 0:
            return None
        if time.perf_counter() > deadline:
            raise Timeout
        win = self.vcf(p, 12, deadline)
        if win is not None:
            return win
        if st.has_open4(qi) or st.has_five(qi):
            return None
        # draudu gājieni: četrinieki un atvērti trijnieki
        cand = []
        for c in st.hot:
            shapes = st.cell_shapes(c, pi)
            if FOUR in shapes or OPEN3 in shapes or OPEN4 in shapes:
                cand.append((move_value(shapes, MOVE_ATT), c))
        cand.sort(reverse=True)
        for _, c in cand[:10]:
            st.place(c, p)
            defenses = self._defenses(p, c)
            won = True
            for d in defenses:
                st.place(d, q)
                res = None
                if not st.has_five(qi) and not st.has_open4(qi):
                    res = self.vct(p, depth - 1, deadline)
                st.undo(d, q)
                if res is None:
                    won = False
                    break
            st.undo(c, p)
            if won and defenses:
                return c
        return None

    def _defenses(self, p, last):
        """Pretinieka atbildes uz draudu: aizsegšanas rūtiņas un savi četrinieki."""
        st = self.st
        pi, qi = PI[p], 1 - PI[p]
        fives = st.cells_of(2, pi)
        if fives:
            return list(fives)
        res = set()
        for lid, _ in CELL_LINES[last]:
            inf = st.info[lid]
            line = LINES[lid]
            for pos in inf[4][pi]:
                res.add(line[pos])
            for pos in inf[3][pi]:
                res.add(line[pos])
        res |= st.cells_of(4, qi)
        return list(res)

    # ---- gājienu ģenerēšana
    def gen_moves(self, p, limit):
        st = self.st
        pi, qi = PI[p], 1 - PI[p]
        opp_fives = st.cells_of(2, qi)
        if opp_fives:
            return list(opp_fives)                  # jāaizsedz
        must = None
        if st.has_open4(qi):
            # pretiniekam ir atvērts trijnieks: aizsedzam vai uzbrūkam ar četrinieku
            must = st.cells_of(4, qi) | st.cells_of(4, pi)
        scored = []
        info = st.info
        for c in (must if must is not None else st.hot):
            a = d = 0
            na4 = na3 = nd4 = nd3 = 0
            for lid, pos in CELL_LINES[c]:
                shp = info[lid][0]
                sa = shp[pi][pos]
                sd = shp[qi][pos]
                a += MOVE_ATT[sa]
                d += MOVE_DEF[sd]
                if sa >= FOUR:
                    na4 += 1
                elif sa == OPEN3:
                    na3 += 1
                if sd >= FOUR:
                    nd4 += 1
                elif sd == OPEN3:
                    nd3 += 1
            if na4 >= 2:
                a += MOVE_ATT[OPEN4]
            elif na4 and na3:
                a += MOVE_ATT[OPEN4] // 2
            elif na3 >= 2:
                a += MOVE_ATT[OPEN3] * 8
            if nd4 >= 2:
                d += MOVE_DEF[OPEN4]
            elif nd4 and nd3:
                d += MOVE_DEF[OPEN4] // 2
            elif nd3 >= 2:
                d += MOVE_DEF[OPEN3] * 8
            scored.append((a + d + CENTER_BONUS[c], c))
        scored.sort(reverse=True)
        return [c for _, c in scored[:limit]]

    def evaluate(self, p):
        st = self.st
        pi = PI[p]
        mine, theirs = st.score[pi], st.score[1 - pi]
        return mine * 6 // 5 - theirs

    # ---- negamax
    def negamax(self, p, depth, alpha, beta, ply):
        self.check_time()
        st = self.st
        pi, qi = PI[p], 1 - PI[p]
        if st.has_five(pi):
            return WIN - ply
        opp_fives = st.cells_of(2, qi)
        if len(opp_fives) >= 2:
            return -(WIN - ply - 1)
        if not opp_fives and st.has_open4(pi):
            return WIN - ply - 2
        if depth <= 0:
            if not opp_fives and not st.has_open4(qi) and ply <= 12:
                # īsa VCF pārbaude lapā
                if self.vcf(p, 4) is not None:
                    return WIN - ply - 6
            return self.evaluate(p)

        key = (st.hash, pi)
        entry = self.tt.get(key)
        best_move = None
        if entry is not None:
            e_depth, e_val, e_flag, e_move = entry
            best_move = e_move
            if e_depth >= depth:
                if e_flag == 0:
                    return e_val
                if e_flag == 1 and e_val >= beta:
                    return e_val
                if e_flag == -1 and e_val <= alpha:
                    return e_val

        limit = 12 if depth >= 3 else 9
        moves = self.gen_moves(p, limit)
        if not moves:
            return self.evaluate(p)
        if best_move in moves:
            moves.remove(best_move)
            moves.insert(0, best_move)
        killer = self.killers.get(ply)
        if killer in moves and moves[0] != killer:
            moves.remove(killer)
            moves.insert(1, killer)

        q = OTHER[p]
        orig_alpha = alpha
        best = -INF
        first = True
        for m in moves:
            st.place(m, p)
            if first:
                val = -self.negamax(q, depth - 1, -beta, -alpha, ply + 1)
            else:
                val = -self.negamax(q, depth - 1, -alpha - 1, -alpha, ply + 1)
                if alpha < val < beta:
                    val = -self.negamax(q, depth - 1, -beta, -alpha, ply + 1)
            st.undo(m, p)
            first = False
            if val > best:
                best = val
                best_move = m
            if val > alpha:
                alpha = val
            if alpha >= beta:
                self.killers[ply] = m
                break
        flag = 0 if orig_alpha < best < beta else (1 if best >= beta else -1)
        self.tt[key] = (depth, best, flag, best_move)
        return best

    # ---- sakne
    def think(self, p):
        st = self.st
        pi, qi, q = PI[p], 1 - PI[p], OTHER[p]
        start = time.perf_counter()
        total = self.deadline - start

        # 1) uzvara ar vienu gājienu
        mine = st.cells_of(2, pi)
        if mine:
            return next(iter(mine)), "pieci"
        # 2) jāaizsedz pretinieka četrinieks
        theirs = st.cells_of(2, qi)
        if theirs:
            return self._best_of(p, list(theirs)), "aizsardzība"
        # 3) atvērts četrinieks vai dubults četrinieks
        for c in st.hot:
            if is_winning_shape(st.cell_shapes(c, pi)):
                return c, "atvērts četrinieks"
        # 4) sava VCF
        try:
            m = self.vcf(p, 24, start + total * 0.15)
            if m is not None:
                return m, "VCF"
        except Timeout:
            st = self.reset()
        self.vcf_fail.clear()
        # 5) sava VCT (ja pretiniekam nav tūlītēju draudu)
        if not st.has_open4(qi):
            try:
                m = self.vct(p, 4, start + total * 0.30)
                if m is not None:
                    return m, "VCT"
            except Timeout:
                st = self.reset()
            self.vcf_fail.clear()

        # 6) kandidāti, izmetot tos, pēc kuriem pretiniekam ir VCF (un tad VCT)
        cands = self.gen_moves(p, 16)
        safe = self._filter(p, cands, lambda: self.vcf(q, 16, start + total * 0.42),
                            start + total * 0.42)
        if len(safe) > 1:
            st = self.st
            safe2 = self._filter(p, safe, lambda: self.vct(q, 3, start + total * 0.58),
                                 start + total * 0.58)
            if safe2:
                safe = safe2
        st = self.st
        if not safe:
            safe = cands
        if len(safe) == 1:
            return safe[0], "vienīgais drošais"

        # 7) alfa-beta ar iteratīvo padziļināšanu
        best = safe[0]
        order = list(safe)
        reached = 0
        try:
            for depth in range(1, 12):
                scores = {}
                alpha = -INF
                cur_best = None
                for m in order:
                    st.place(m, p)
                    if cur_best is None:
                        val = -self.negamax(q, depth - 1, -INF, INF, 1)
                    else:
                        val = -self.negamax(q, depth - 1, -alpha - 1, -alpha, 1)
                        if val > alpha:
                            val = -self.negamax(q, depth - 1, -INF, -alpha, 1)
                    st.undo(m, p)
                    scores[m] = val
                    if cur_best is None or val > alpha:
                        alpha = val
                        cur_best = m
                best = cur_best
                reached = depth
                order.sort(key=lambda m: -scores[m])
                if alpha >= WIN - 100 or alpha <= -(WIN - 100):
                    break
        except Timeout:
            pass
        return best, f"alfa-beta dziļums {reached}"

    def _filter(self, p, cands, opp_wins, deadline):
        """Atstāj gājienus, pēc kuriem pretiniekam nav piespiedu uzvaras."""
        safe = []
        checked = 0
        try:
            for c in cands:
                if time.perf_counter() > deadline:
                    raise Timeout
                st = self.st
                st.place(c, p)
                lost = opp_wins() is not None
                st.undo(c, p)
                checked += 1
                if not lost:
                    safe.append(c)
        except Timeout:
            # nepaspējām pārbaudīt visus – nepārbaudītos uzskatām par drošiem
            self.reset()
            safe += cands[checked + 1:] if checked < len(cands) else []
        self.vcf_fail.clear()
        return safe

    def reset(self):
        """Pēc pārtrauktas meklēšanas laukums var būt pusē – uzbūvējam no jauna."""
        self.st = State(self.board)
        return self.st

    def _best_of(self, p, moves):
        if len(moves) == 1:
            return moves[0]
        pi = PI[p]
        return max(moves, key=lambda c: move_value(self.st.cell_shapes(c, pi), MOVE_ATT))

    def position_value(self, p, max_depth=6):
        """Pozīcijas vērtība spēlētājam p, kuram ir gājiens (Swap2 lēmumiem)."""
        st = self.st
        pi = PI[p]
        try:
            if self.vcf(p, 16) is not None:
                return WIN
        except Timeout:
            return self.evaluate(p)
        self.vcf_fail.clear()
        st = self.st
        val = self.evaluate(p)
        try:
            for depth in range(1, max_depth + 1):
                val = self.negamax(p, depth, -INF, INF, 0)
                if abs(val) >= WIN - 100:
                    break
        except Timeout:
            pass
        return val


# --------------------------------------------------------------- palīgfunkcijas
def _think(fn):
    """Izslēdz atkritumu savācēju domāšanas laikā (lai nebūtu negaidītu pauzu)."""
    was = gc.isenabled()
    gc.disable()
    try:
        return fn()
    finally:
        if was:
            gc.enable()


def _empty_board(board):
    return all(cell == EMPTY for row in board for cell in row)


def _first_free_near_center(board):
    order = sorted(range(NN), key=lambda i: (max(abs(i // N - 7), abs(i % N - 7)), i))
    for i in order:
        if board[i // N][i % N] == EMPTY:
            return i // N, i % N
    return 0, 0


# --------------------------------------------------------------- spēles API
def get_move(board, player):
    """Atgriež (rinda, kolonna) – rūtiņu, kurā bots liek savu simbolu."""
    deadline = time.perf_counter() + TIME_BUDGET
    if _empty_board(board):
        return 7, 7
    st = State(board)
    if not st.hot:
        return _first_free_near_center(board)

    def run():
        eng = Engine(st, deadline, board)
        move, _why = eng.think(player)
        return move

    move = _think(run)
    if move is None or board[move // N][move % N] != EMPTY:
        return _first_free_near_center(board)
    return move // N, move % N


# Atklātne relatīvi pret centru (rinda, kolonna, simbols). Tā ir "slazds":
# O izskatās labi, tāpēc pretinieki bieži ņem O, bet patiesībā X ir stiprāks.
# Testos pret 4 stiprākajiem botiem šī atklātne deva 3 uzvaras no 4.
OPENINGS = (
    ((-1, -1, X), (0, 0, O), (1, 1, X)),
)


def swap2_propose(board):
    """1. spēlētājs: noliek 2 × X un 1 × O."""
    opening = random.choice(OPENINGS)
    # nejauša pagriešana / atspoguļošana, lai atklātni nevar iepriekš sagatavot
    flip_r, flip_c, swap = random.choice((1, -1)), random.choice((1, -1)), random.random() < 0.5
    result = []
    for dr, dc, sym in opening:
        if swap:
            dr, dc = dc, dr
        r, c = 7 + dr * flip_r, 7 + dc * flip_c
        result.append((r, c, sym))
    return result


def _color_values(board, budget):
    """Novērtē pozīciju abām krāsām. Gājiens ir O. Atgriež vērtību no O viedokļa."""
    deadline = time.perf_counter() + budget

    def run():
        st = State(board)
        eng = Engine(st, deadline, board)
        return eng.position_value(O, max_depth=8)

    return _think(run)


# Robeža, virs kuras ņemam O. X parasti ir stiprāks (tam ir papildu akmens),
# tāpēc O izvēlamies tikai tad, ja meklēšana rāda skaidru O priekšrocību.
O_THRESHOLD = 1500


def swap2_respond(board):
    """2. spēlētājs: TAKE_X, TAKE_O vai PLACE_TWO."""
    value_o = _color_values(board, TIME_BUDGET)
    if value_o > O_THRESHOLD:
        return {"action": "TAKE_O"}
    return {"action": "TAKE_X"}


def swap2_final_choice(board):
    """1. spēlētājs pēc PLACE_TWO: izvēlas X vai O."""
    value_o = _color_values(board, TIME_BUDGET)
    return O if value_o > O_THRESHOLD else X


if __name__ == "__main__":
    # Īsa pašpārbaude: bots spēlē pats pret sevi
    b = [[EMPTY] * N for _ in range(N)]
    for r, c, s in swap2_propose(b):
        b[r][c] = s
    print("Atklātne:", swap2_respond(b))
    turn = O
    for move_no in range(60):
        t = time.perf_counter()
        r, c = get_move(b, turn)
        dt = time.perf_counter() - t
        b[r][c] = turn
        print(f"{move_no + 4:3d}. {turn} -> ({r:2d},{c:2d})  {dt:.2f}s")
        row = "".join(b[r])
        if any("".join(line).find(turn * 5) >= 0 for line in
               [b[r], [b[i][c] for i in range(N)]]):
            break
        turn = OTHER[turn]
    print("\n".join(" ".join(row) for row in b))
