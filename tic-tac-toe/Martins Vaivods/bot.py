"""
5-rindu Tic-Tac-Toe (brīvais Gomoku 15x15) bots ar Swap2 atklātni.

Arhitektūra
-----------
* Laukums ir 1D masīvs ar 4 rūtiņu "sienu" apmali (23x23), tāpēc nav jāpārbauda robežas.
* Katrai rūtiņai katrā no 4 virzieniem glabā 8 kaimiņu kodu (4^8 = 65536 variantu).
  Pie importa tiek uzbūvētas tabulas: kods -> figūra, ko X / O izveidotu, ieliekot
  akmeni šajā rūtiņā (piecinieks, atvērts četrinieks, četrinieks, atvērts trijnieks ...).
  Gājiens/atsaukšana atjauno tikai 4x8 skartās rūtiņas (inkrementāli).
* Novērtējums: esošās figūras katrā līnijā (atvērts trijnieks, četrinieks ...) + sods,
  ja pretiniekam ir rūtiņa, kas dod dubultu draudu (3-3 / 4-3).
* Meklēšana:
    1. tūlītēja uzvara / bloķēšana / atvērtā vai dubultā četrinieka izveide;
    2. VCF (uzvara ar nepārtrauktiem četriniekiem) sev;
    3. pretinieka VCF pārbaude — atstājam tikai gājienus, pēc kuriem tā vairs nav;
    4. alfa-beta (negamax, PVS) ar iteratīvo padziļināšanu, transpozīciju tabulu
       (Zobrist) un draudu paplašināšanu (piespiedu gājieni nesamazina dziļumu).
* Swap2: atklātnes, kas pārbaudītas simulācijās pret klases spēcīgāko botu.
* Visas funkcijas strādā ar laukuma kopiju, ieejas `board` netiek mainīts.
"""

import gc
import random
import time

BOT_NAME = "Mans Bots"

N = 15
PAD = 4
W = N + 2 * PAD                       # 23
WW = W * W
EMPTY, BX, BO, WALL = 0, 1, 2, 3       # iekšējās vērtības
SYM = {"_": EMPTY, "X": BX, "O": BO}
CH = {BX: "X", BO: "O"}
DIRS = (1, W, W + 1, W - 1)

TIME_LIMIT = 0.40                      # rezerve vērtēšanas kritērijam zem 0.5 s

# Figūru līmeņi (ko izveido akmens, ielikts šajā rūtiņā)
NONE, TWO_C, TWO_O, THREE_C, THREE_O, FOUR_C, FOUR_O, FIVE = range(8)
DOWN = (NONE, NONE, NONE, TWO_C, TWO_O, THREE_C, THREE_O, NONE)
VAL = (0, 2, 12, 15, 80, 70, 800, 6000)
DBL_PEN = 3000                          # sods, ja pretiniekam ir dubulta drauda rūtiņa
ORD_BONUS_ME = (0, 0, 0, 6000, 8000, 50000, 90000)
ORD_BONUS_OP = (0, 0, 0, 4000, 5000, 30000, 60000)

WIN = 10 ** 7
SURE = WIN - 1000
INF = 2 * WIN
LIKELY = 200_000                       # "gandrīz uzvara" (4-3 vai 3-3 bez pretinieka četriniekiem)


def _idx(r, c):
    return (r + PAD) * W + (c + PAD)


CENTER = [0] * WW
for _r in range(N):
    for _c in range(N):
        CENTER[(_r + PAD) * W + _c + PAD] = 14 - abs(_r - 7) - abs(_c - 7)
CENTER = tuple(CENTER)
INNER = tuple(_idx(r, c) for r in range(N) for c in range(N))
NEAR_OFF = tuple(dr * W + dc for dr in range(-2, 3) for dc in range(-2, 3) if dr or dc)

# Kaimiņa svars kodā: kaimiņš nobīdē -4..-1 -> poz. 0..3, +1..+4 -> poz. 4..7
W_FWD = (0,) + tuple(4 ** (4 - k) for k in range(1, 5))   # j = idx + k*d  => idx ir nobīdē -k
W_BWD = (0,) + tuple(4 ** (k + 3) for k in range(1, 5))   # j = idx - k*d  => idx ir nobīdē +k


# ---------------------------------------------------------------------------
# Figūru tabulu uzbūve (vienreiz importējot)
# ---------------------------------------------------------------------------
def _build_tables():
    memo = {}

    def run_c(t):
        lo = 4
        while lo > 0 and t[lo - 1] == 1:
            lo -= 1
        hi = 4
        while hi < 8 and t[hi + 1] == 1:
            hi += 1
        return hi - lo + 1

    def level(t):
        res = memo.get(t)
        if res is not None:
            return res
        lt = list(t)
        if run_c(lt) >= 5:
            res = FIVE
        else:
            wins = 0
            for e in range(9):
                if lt[e] == 0:
                    lt[e] = 1
                    if run_c(lt) >= 5:
                        wins += 1
                    lt[e] = 0
            if wins >= 2:
                res = FOUR_O
            elif wins == 1:
                res = FOUR_C
            else:
                res = NONE
                for e in range(9):
                    if lt[e] == 0:
                        lt[e] = 1
                        d = DOWN[level(tuple(lt))]
                        lt[e] = 0
                        if d > res:
                            res = d
                            if res == THREE_O:
                                break
        memo[t] = res
        return res

    # 3^8 tabula no viena spēlētāja skatpunkta (0 tukšs, 1 savs, 2 bloķēts)
    lvl3 = [0] * 6561
    for key in range(6561):
        t = [0] * 9
        k = key
        for pos in range(8):
            t[pos if pos < 4 else pos + 1] = k % 3
            k //= 3
        t[4] = 1
        lvl3[key] = level(tuple(t))

    p3 = [3 ** i for i in range(8)]
    shx = [0] * 65536
    sho = [0] * 65536
    for code in range(65536):
        kx = ko = 0
        c = code
        for pos in range(8):
            v = c & 3
            c >>= 2
            if v == 1:
                kx += p3[pos]
                ko += 2 * p3[pos]
            elif v == 2:
                kx += 2 * p3[pos]
                ko += p3[pos]
            elif v == 3:
                kx += 2 * p3[pos]
                ko += 2 * p3[pos]
        shx[code] = lvl3[kx]
        sho[code] = lvl3[ko]
    return shx, sho


SHX, SHO = _build_tables()
SHP = (None, SHX, SHO)


def _empty_codes():
    b = [WALL] * WW
    for j in INNER:
        b[j] = EMPTY
    codes = []
    for d in DIRS:
        cd = [0] * WW
        for j in INNER:
            # kaimiņš j+k*d ir nobīdē +k (poz. k+3), j-k*d nobīdē -k (poz. 4-k)
            code = 0
            for k in range(1, 5):
                code += b[j + k * d] * 4 ** (k + 3)
                code += b[j - k * d] * 4 ** (4 - k)
            cd[j] = code
        codes.append(cd)
    return b, codes


_B0, _CODES0 = _empty_codes()

_rng = random.Random(20261127)
ZOB = (None, [_rng.getrandbits(64) for _ in range(WW)], [_rng.getrandbits(64) for _ in range(WW)])
ZSIDE = (0, _rng.getrandbits(64), _rng.getrandbits(64))


class _Timeout(Exception):
    pass


# ---------------------------------------------------------------------------
# Līniju (esošo figūru) novērtējums — rindas, kolonnas, diagonāles ar garumu >= 5
# ---------------------------------------------------------------------------
def _build_lines():
    lines = []
    for r in range(N):
        lines.append([_idx(r, c) for c in range(N)])
    for c in range(N):
        lines.append([_idx(r, c) for r in range(N)])
    for d in range(-(N - 5), N - 4):
        lines.append([_idx(r, r + d) for r in range(N) if 0 <= r + d < N])
    for sm in range(4, 2 * N - 5):
        lines.append([_idx(r, sm - r) for r in range(N) if 0 <= sm - r < N])
    cell = [[] for _ in range(WW)]
    for lid, cells in enumerate(lines):
        for pos, j in enumerate(cells):
            cell[j].append((lid, pos))
    return tuple(len(l) for l in lines), tuple(tuple(c) for c in cell)


LINE_LEN, CELL_LID = _build_lines()
L_NONE, L_ONE, L_TWO, L_OPEN2, L_THREE, L_OPEN3, L_FOUR, L_OPEN4, L_FIVE = range(9)
L_DOWN = {L_OPEN4: L_OPEN3, L_FOUR: L_THREE, L_OPEN3: L_OPEN2, L_THREE: L_TWO, L_OPEN2: L_ONE, L_TWO: L_ONE}
LSCORE = [0, 10, 60, 400, 700, 5000, 6000, 100000, 10000000]
_SEG = {}
_LSC = {}


def _seg_level(seg):
    """Stiprākā esošā figūra segmentā (tikai 'x' un '_', gali bloķēti)."""
    res = _SEG.get(seg)
    if res is not None:
        return res
    n = len(seg)
    if n < 5 or "x" not in seg:
        res = L_NONE
    elif "xxxxx" in seg:
        res = L_FIVE
    else:
        wins = 0
        for i in range(n):
            if seg[i] == "_" and "xxxxx" in seg[max(0, i - 4):i] + "x" + seg[i + 1:i + 5]:
                wins += 1
        if wins >= 2:
            res = L_OPEN4
        elif wins == 1:
            res = L_FOUR
        else:
            res = L_NONE
            for i in range(n):
                if seg[i] == "_" and "x" in seg[max(0, i - 4):i + 5]:
                    t = seg[:i] + "x" + seg[i + 1:]
                    a = t.find("x")
                    bb = t.rfind("x")
                    t = t[max(0, a - 5):bb + 6]
                    d = L_DOWN.get(_seg_level(t), L_NONE)
                    if d > res:
                        res = d
                        if res == L_OPEN3:
                            break
    _SEG[seg] = res
    return res


def _line_score(s):
    v = _LSC.get(s)
    if v is not None:
        return v
    out = [0, 0, 0]
    for p, me, op in ((1, "X", "O"), (2, "O", "X")):
        t = s.replace(me, "x").replace(op, "o")
        sc = 0
        for seg in t.split("o"):
            if len(seg) >= 5 and "x" in seg:
                a = seg.find("x")
                bb = seg.rfind("x")
                sc += LSCORE[_seg_level(seg[max(0, a - 5):bb + 6])]
        out[p] = sc
    v = (out[1], out[2])
    _LSC[s] = v
    return v


# ---------------------------------------------------------------------------
# Spēles stāvoklis
# ---------------------------------------------------------------------------
ADD = (0, 0, 0, 0, 1, 8, 64, 512)          # atv.3 / 4 / atv.4 / 5 skaitītāji vienā int


def _kind_of(c):
    n3 = c & 7
    n4 = (c >> 3) & 7
    n4o = (c >> 6) & 7
    if c >= 512:
        return 6
    if n4o or n4 >= 2:
        return 5
    if n4:
        return 4 if n3 else 2
    if n3 >= 2:
        return 3
    return 1 if n3 else 0


KIND = tuple(_kind_of(c) for c in range(4096))
FOURMASK = (7 << 3) | (7 << 6)
RAYS = tuple((tuple((k * d, W_FWD[k]) for k in (1, 2, 3, 4)),
              tuple((-k * d, W_BWD[k]) for k in (1, 2, 3, 4))) for d in DIRS)
VX = VO = AX = AO = None


def _rebuild_val_tables():
    """VAL/ADD tabulas pēc koda (jāizsauc, ja maina VAL)."""
    global VX, VO, AX, AO
    VX = [VAL[x] for x in SHX]
    VO = [VAL[x] for x in SHO]
    AX = [ADD[x] for x in SHX]
    AO = [ADD[x] for x in SHO]


_rebuild_val_tables()


class _Game:
    __slots__ = ("b", "codes", "tot", "cs", "cnt", "hot", "fives", "near", "cand",
                 "hash", "stones", "nodes", "deadline", "tt", "vfail", "proof", "ls", "lsc")

    def __init__(self, board):
        self.b = _B0[:]
        self.codes = [cd[:] for cd in _CODES0]
        self.tot = [0, 0, 0]
        self.cs = (None, [0] * WW, [0] * WW)
        self.cnt = (None, [0] * WW, [0] * WW)
        self.hot = (None, set(), set())
        self.fives = (None, set(), set())
        self.near = [0] * WW
        self.cand = set()
        self.hash = 0
        self.stones = 0
        self.nodes = 0
        self.deadline = 1e18
        self.tt = _TT
        self.vfail = {}
        self.proof = set()
        self.ls = ["_" * n for n in LINE_LEN]
        self.lsc = [0, 0, 0]
        for r in range(N):
            row = board[r]
            for c in range(N):
                v = SYM.get(row[c], EMPTY)
                if v:
                    self.place(_idx(r, c), v)

    # --- gājiens / atsaukšana (karstais cikls, viss inline) ---
    def _update(self, idx, v, sign):
        b = self.b
        codes = self.codes
        cs1 = self.cs[1]
        cs2 = self.cs[2]
        cn1 = self.cnt[1]
        cn2 = self.cnt[2]
        hot1 = self.hot[1]
        hot2 = self.hot[2]
        fv1 = self.fives[1]
        fv2 = self.fives[2]
        t1 = t2 = 0
        sv = v * sign
        for di in (0, 1, 2, 3):
            cd = codes[di]
            for ray in RAYS[di]:
                for off, w in ray:
                    j = idx + off
                    bj = b[j]
                    if bj == WALL:
                        break
                    oc = cd[j]
                    nc = oc + sv * w
                    cd[j] = nc
                    if bj:
                        continue
                    x0 = VX[oc]
                    x1 = VX[nc]
                    if x0 != x1:
                        t1 += x1 - x0
                        cs1[j] += x1 - x0
                        da = AX[nc] - AX[oc]
                        if da:
                            c0 = cn1[j]
                            c1 = c0 + da
                            cn1[j] = c1
                            if not c0:
                                hot1.add(j)
                            elif not c1:
                                hot1.discard(j)
                            if c0 >= 512:
                                if c1 < 512:
                                    fv1.discard(j)
                            elif c1 >= 512:
                                fv1.add(j)
                    x0 = VO[oc]
                    x1 = VO[nc]
                    if x0 != x1:
                        t2 += x1 - x0
                        cs2[j] += x1 - x0
                        da = AO[nc] - AO[oc]
                        if da:
                            c0 = cn2[j]
                            c1 = c0 + da
                            cn2[j] = c1
                            if not c0:
                                hot2.add(j)
                            elif not c1:
                                hot2.discard(j)
                            if c0 >= 512:
                                if c1 < 512:
                                    fv2.discard(j)
                            elif c1 >= 512:
                                fv2.add(j)
        tot = self.tot
        tot[1] += t1
        tot[2] += t2
        # līniju novērtējums
        ls = self.ls
        lsc = self.lsc
        ch = "_" if sign < 0 else ("X" if v == 1 else "O")
        lget = _LSC.get
        for lid, pos in CELL_LID[idx]:
            old = ls[lid]
            new = old[:pos] + ch + old[pos + 1:]
            ls[lid] = new
            a = lget(old) or _line_score(old)
            z = lget(new) or _line_score(new)
            lsc[1] += z[0] - a[0]
            lsc[2] += z[1] - a[1]

    def place(self, idx, v):
        b = self.b
        # rūtiņa vairs nav tukša: noņemam tās ieguldījumu
        tot = self.tot
        for p in (1, 2):
            tot[p] -= self.cs[p][idx]
            self.cs[p][idx] = 0
            if self.cnt[p][idx]:
                self.cnt[p][idx] = 0
                self.hot[p].discard(idx)
                self.fives[p].discard(idx)
        b[idx] = v
        self.hash ^= ZOB[v][idx]
        self.stones += 1
        self._update(idx, v, 1)
        near = self.near
        cand = self.cand
        for o in NEAR_OFF:
            j = idx + o
            near[j] += 1
            if near[j] == 1 and b[j] == EMPTY:
                cand.add(j)
        cand.discard(idx)

    def undo(self, idx):
        b = self.b
        v = b[idx]
        b[idx] = EMPTY
        self.hash ^= ZOB[v][idx]
        self.stones -= 1
        self._update(idx, v, -1)
        codes = self.codes
        tot = self.tot
        for p in (1, 2):
            sh = SHP[p]
            s = 0
            c = 0
            for di in (0, 1, 2, 3):
                lv = sh[codes[di][idx]]
                s += VAL[lv]
                c += ADD[lv]
            tot[p] += s
            self.cs[p][idx] = s
            self.cnt[p][idx] = c
            if c:
                self.hot[p].add(idx)
                if c >= 512:
                    self.fives[p].add(idx)
        near = self.near
        cand = self.cand
        for o in NEAR_OFF:
            j = idx + o
            near[j] -= 1
            if near[j] == 0:
                cand.discard(j)
        if near[idx] > 0:
            cand.add(idx)

    # --- rūtiņas klasifikācija ---
    def kind(self, p, j):
        """0 nekas, 1 atv.3, 2 četrinieks, 3 dubultais 3, 4 4-3, 5 atv.4/dubultais 4, 6 piecinieks"""
        return KIND[self.cnt[p][j]]

    def has_four(self, p, j):
        return bool(self.cnt[p][j] & FOURMASK)

    def four_moves(self, p):
        cn = self.cnt[p]
        return [j for j in self.hot[p] if cn[j] & FOURMASK]

    def win_maker(self, p):
        """Rūtiņa, kas p dod atvērtu vai dubultu četrinieku (ja pretiniekam nav piecinieka draudu = uzvara)."""
        cn = self.cnt[p]
        for j in self.hot[p]:
            if KIND[cn[j]] >= 5:
                return j
        return -1

    def ordered(self, p, cells, limit=0):
        csp = self.cs[p]
        cso = self.cs[3 - p]
        o = 3 - p
        bonus = {}
        cn = self.cnt[p]
        for j in self.hot[p]:
            k = KIND[cn[j]]
            if k >= 3:
                bonus[j] = ORD_BONUS_ME[k]
        cn = self.cnt[o]
        for j in self.hot[o]:
            k = KIND[cn[j]]
            if k >= 3:
                bonus[j] = bonus.get(j, 0) + ORD_BONUS_OP[k]
        near = self.near
        if bonus:
            bg = bonus.get
            lst = sorted(cells, key=lambda j: csp[j] * 6 + cso[j] * 5 + bg(j, 0) + near[j] * 3 + CENTER[j],
                         reverse=True)
        else:
            lst = sorted(cells, key=lambda j: csp[j] * 6 + cso[j] * 5 + near[j] * 3 + CENTER[j], reverse=True)
        if limit:
            return lst[:limit]
        return lst

    def evaluate(self, p):
        """Esošo figūru novērtējums no p skatpunkta."""
        l = self.lsc
        return l[p] - l[3 - p]

    def check_time(self):
        if time.perf_counter() > self.deadline:
            raise _Timeout

    # -----------------------------------------------------------------------
    # VCF: uzvara ar nepārtrauktiem četriniekiem. Atgriež gājienu virkni vai None.
    # -----------------------------------------------------------------------
    def vcf(self, p, depth):
        self.nodes += 1
        if not self.nodes & 127:
            self.check_time()
        f = self.fives[p]
        if f:
            return [next(iter(f))]
        o = 3 - p
        fo = self.fives[o]
        if fo:
            if len(fo) >= 2:
                return None
            moves = list(fo)
        else:
            moves = []
            for j in self.hot[p]:
                k = self.kind(p, j)
                if k >= 5:
                    return [j]
                if k >= 2 and k != 3:
                    moves.append(j)
            if not moves:
                return None
            if len(moves) > 1:
                cs = self.cs[p]
                moves.sort(key=lambda j: cs[j], reverse=True)
        if depth <= 0:
            return None
        key = self.hash ^ ZSIDE[p]
        fd = self.vfail.get(key)
        if fd is not None and fd >= depth:
            return None
        for m in moves:
            self.place(m, p)
            try:
                fm = self.fives[p]
                if fm:
                    if len(fm) >= 2:
                        return [m]
                    blk = next(iter(fm))
                    self.place(blk, o)
                    try:
                        sub = self.vcf(p, depth - 1)
                    finally:
                        self.undo(blk)
                    if sub is not None:
                        return [m, blk] + sub
            finally:
                self.undo(m)
        self.vfail[key] = depth
        return None

    def defenses(self, p):
        """Gājieni spēlētājam p pret pretinieka atvērto trijnieku (draudu atvērt četrinieku)."""
        o = 3 - p
        pool = set()
        for j in self.hot[o]:
            if self.has_four(o, j) or self.kind(o, j) >= 5:
                pool.add(j)
        for j in self.hot[p]:
            if self.has_four(p, j):
                pool.add(j)
        return pool

    # -----------------------------------------------------------------------
    # Alfa-beta
    # -----------------------------------------------------------------------
    def search(self, p, depth, alpha, beta, ply):
        self.nodes += 1
        if not self.nodes & 31:
            self.check_time()
        o = 3 - p
        if self.fives[p]:
            return WIN - ply
        fo = self.fives[o]
        if fo:
            if len(fo) >= 2:
                return -(WIN - ply - 1)
            moves = [next(iter(fo))]
            ndepth = depth if ply < 40 else depth - 1
        else:
            if self.win_maker(p) >= 0:
                return WIN - ply - 2
            opf = False
            for j in self.hot[o]:
                if self.kind(o, j) >= 5:
                    opf = True
                    break
            if opf:
                if depth <= 0 or ply >= 40:
                    return self.evaluate(p)
                moves = self.ordered(p, self.defenses(p))
                if not moves:
                    return -(WIN - ply - 3)
                ndepth = depth - 1
            else:
                if depth <= 0 or ply >= 40:
                    return self.leaf(p)
                ndepth = depth - 1
                moves = None

        key = self.hash ^ ZSIDE[p]
        ent = self.tt.get(key)
        ttm = -1
        if ent is not None:
            edepth, eflag, ev, ttm = ent
            if edepth >= depth:
                if ev > SURE:
                    ev -= ply
                elif ev < -SURE:
                    ev += ply
                if eflag == 0:
                    return ev
                if eflag == 1 and ev >= beta:
                    return ev
                if eflag == 2 and ev <= alpha:
                    return ev

        quiet = moves is None
        if quiet:
            moves = self.ordered(p, self.cand, BEAM)
            if not moves:
                return 0
        if ttm >= 0 and moves[0] != ttm and (ttm in moves or (quiet and self.b[ttm] == EMPTY)):
            if ttm in moves:
                moves.remove(ttm)
            moves.insert(0, ttm)

        a0 = alpha
        best = -INF
        bestm = moves[0]
        first = True
        for m in moves:
            self.place(m, p)
            try:
                if first:
                    v = -self.search(o, ndepth, -beta, -alpha, ply + 1)
                else:
                    v = -self.search(o, ndepth, -alpha - 1, -alpha, ply + 1)
                    if alpha < v < beta:
                        v = -self.search(o, ndepth, -beta, -alpha, ply + 1)
            finally:
                self.undo(m)
            first = False
            if v > best:
                best = v
                bestm = m
                if v > alpha:
                    alpha = v
                    if alpha >= beta:
                        break
        flag = 0 if a0 < best < beta else (1 if best >= beta else 2)
        sv = best
        if sv > SURE:
            sv += ply
        elif sv < -SURE:
            sv -= ply
        self.tt[key] = (depth, flag, sv, bestm)
        return best

    def leaf(self, p):
        o = 3 - p
        ev = self.evaluate(p)
        if DBL_PEN:
            cn = self.cnt[o]
            for j in self.hot[o]:
                if KIND[cn[j]] >= 3:
                    ev -= DBL_PEN
                    break
        dbl = False
        for j in self.hot[p]:
            if self.kind(p, j) >= 3:
                dbl = True
                break
        if dbl:
            opp4 = False
            for j in self.hot[o]:
                if self.has_four(o, j):
                    opp4 = True
                    break
            if not opp4:
                return LIKELY + ev
        return ev


BEAM = 10
ROOT_BEAM = 18

_TT = {}
_LAST = {"stones": -1}


def _tt_maintain(stones):
    if stones < _LAST["stones"] or len(_TT) > 300_000:
        _TT.clear()
    _LAST["stones"] = stones


def _to_rc(j):
    return j // W - PAD, j % W - PAD


def _first_empty(board):
    for r in range(N):
        for c in range(N):
            if board[r][c] == "_":
                return (r, c)
    return (7, 7)


def _threat(g, q):
    """Vai q (ja tam būtu gājiens) ir VCF? Atgriež iesaistītās rūtiņas vai None."""
    g.vfail = {}
    seq = g.vcf(q, 40)
    if seq:
        return set(seq)
    return None


# ---------------------------------------------------------------------------
# Galvenā domāšana
# ---------------------------------------------------------------------------
def _think(board, player, time_limit=TIME_LIMIT, t0=None):
    """Atgriež (gājiens_idx, vērtība no player skatpunkta)."""
    if t0 is None:
        t0 = time.perf_counter()
    hard = t0 + time_limit
    g = _Game(board)
    _tt_maintain(g.stones)
    p = SYM[player]
    o = 3 - p
    if g.stones == 0:
        return _idx(7, 7), 0
    if not g.cand:
        e = _first_empty(board)
        return _idx(*e), 0

    # 1. tūlītēja uzvara
    if g.fives[p]:
        return next(iter(g.fives[p])), WIN
    # 2. bloķē pretinieka piecinieku
    if g.fives[o]:
        fo = g.fives[o]
        if len(fo) >= 2:
            return next(iter(fo)), -WIN
        return next(iter(fo)), 0
    # 3. atvērts / dubults četrinieks
    w = g.win_maker(p)
    if w >= 0:
        return w, WIN - 3

    tl = time_limit

    def budget(frac):
        g.deadline = min(hard, time.perf_counter() + tl * frac)

    # 4. VCF sev
    try:
        budget(0.10)
        g.vfail = {}
        seq = g.vcf(p, 40)
        if seq:
            return seq[0], WIN - 10
    except _Timeout:
        pass

    # 6. pretinieka draudi (ja mēs "izlaistu" gājienu)
    opf = any(g.kind(o, j) >= 5 for j in g.hot[o])
    threat = None
    try:
        budget(0.10)
        threat = _threat(g, o)
    except _Timeout:
        threat = None

    if opf:
        moves = g.ordered(p, g.defenses(p))
    else:
        moves = g.ordered(p, g.cand, ROOT_BEAM)
    if not moves:
        moves = g.ordered(p, g.cand, ROOT_BEAM)

    if threat:
        pool = set(moves) | set(j for j in threat if g.b[j] == EMPTY) | set(g.four_moves(p))
        pool |= set(j for j in g.hot[p] if g.kind(p, j) >= 1)
        if not opf:
            pool |= set(g.ordered(p, g.cand, 24))
        safe = []
        try:
            budget(0.35)
            for m in g.ordered(p, pool):
                g.place(m, p)
                try:
                    bad = _threat(g, o)
                finally:
                    g.undo(m)
                if not bad:
                    safe.append(m)
        except _Timeout:
            pass
        if safe:
            moves = safe[:ROOT_BEAM]

    if len(moves) == 1:
        return moves[0], 0

    # 7. iteratīvā padziļināšana
    g.deadline = hard
    best_m, best_v = moves[0], -INF
    depth = 1
    while depth <= 30:
        alpha = -INF
        cur_m, cur_v = None, -INF
        try:
            for m in moves:
                g.place(m, p)
                try:
                    v = -g.search(o, depth - 1, -INF, -alpha, 1)
                finally:
                    g.undo(m)
                if v > cur_v:
                    cur_v, cur_m = v, m
                if v > alpha:
                    alpha = v
        except _Timeout:
            if cur_m is not None:          # iepriekšējais labākais jau pārmeklēts
                best_m, best_v = cur_m, max(cur_v, best_v) if cur_m == best_m else cur_v
            break
        best_m, best_v = cur_m, cur_v
        moves.remove(cur_m)
        moves.insert(0, cur_m)
        if best_v > SURE or best_v < -SURE:
            break
        depth += 1
    return best_m, best_v


# ---------------------------------------------------------------------------
# Obligātās funkcijas
# ---------------------------------------------------------------------------
def _guarded(fn, *args):
    """Izsauc fn ar izslēgtu atkritumu savācēju (lai GC pauze neiztērē laiku)."""
    was = gc.isenabled()
    gc.disable()
    try:
        return fn(*args)
    finally:
        if was:
            gc.enable()


def get_move(board, player):
    """Atgriež (rinda, kolonna) brīvai rūtiņai."""
    t0 = time.perf_counter()
    try:
        j, _ = _guarded(_think, board, player, TIME_LIMIT, t0)
        r, c = _to_rc(j)
        if 0 <= r < N and 0 <= c < N and board[r][c] == "_":
            return (r, c)
    except Exception:
        pass
    return _first_empty(board)


def _value_for_o(board, time_limit):
    """Pozīcijas vērtība no O skatpunkta (pēc atklātnes gājiens ir O)."""
    try:
        _, v = _guarded(_think, board, "O", time_limit)
        if v <= -INF:
            return 0
        return v
    except Exception:
        return 0


def _stones(board):
    return frozenset((r, c, board[r][c]) for r in range(N) for c in range(N) if board[r][c] != "_")


# Atklātnes grāmata (pārbaudīta ar simulācijām)
OUR_OPENING = [(7, 7, "X"), (9, 8, "X"), (11, 4, "O")]
BOOK_P2 = {"action": "TAKE_X"}
RESPOND_BOOK = {
    # pretinieka (P. Punina bota) fiksētā sākuma pozīcija
    frozenset({(7, 7, "X"), (8, 8, "O"), (6, 9, "X")}): BOOK_P2,
}
COLOR_BIAS = 1000         # O ņemam tikai tad, ja meklēšana rāda skaidru O priekšrocību
                          # (simulācijās X ar akmeņu pārsvaru bija stabili spēcīgāks)


def swap2_propose(board):
    """Swap2 1. solis: divi X un viens O uz tukša laukuma."""
    moves = [m for m in OUR_OPENING if board[m[0]][m[1]] == "_"]
    if len(moves) == 3:
        return list(OUR_OPENING)
    return [(7, 7, "X"), (7, 8, "O"), (8, 9, "X")]


def swap2_respond(board):
    """Swap2 2. solis: TAKE_X / TAKE_O / PLACE_TWO."""
    try:
        book = RESPOND_BOOK.get(_stones(board))
        if book is not None:
            if book["action"] != "PLACE_TWO" or all(board[r][c] == "_" for r, c, _ in book["moves"]):
                return {"action": book["action"], "moves": list(book["moves"])} if book["action"] == "PLACE_TWO" \
                    else {"action": book["action"]}
    except Exception:
        pass
    v = _value_for_o(board, TIME_LIMIT)
    return {"action": "TAKE_O"} if v >= COLOR_BIAS else {"action": "TAKE_X"}


def swap2_final_choice(board):
    """Swap2 3. solis (pēc PLACE_TWO): izvēlamies simbolu."""
    v = _value_for_o(board, TIME_LIMIT)
    return "O" if v >= COLOR_BIAS else "X"


if __name__ == "__main__":
    demo = [["_"] * N for _ in range(N)]
    for r, c, s in swap2_propose(demo):
        demo[r][c] = s
    t = time.perf_counter()
    print(BOT_NAME, get_move(demo, "O"), f"{time.perf_counter() - t:.2f}s")
