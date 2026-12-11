"""5-rindu Tic-Tac-Toe (Gomoku 15x15, Swap2) bots — Valters Kudiņš.

Kā bots domā (get_move):
  1. Ja var uzvarēt ar vienu gājienu - uzvar.
  2. Ja pretiniekam ir četrinieks (draud ar 5) - bloķē.
  3. VCF meklēšana: vai man ir piespiedu uzvara ar nepārtrauktiem četriniekiem
     (katrs mans gājiens draud ar 5, pretiniekam vienmēr jābloķē).
  4. Alfa-beta meklēšana (negamax) ar iteratīvu padziļināšanu un transpozīciju tabulu:
     pārbauda labākos kandidātus vairākus gājienus uz priekšu. Ja pretiniekam ir atvērts
     trīnieks, apsver tikai tā aizsegšanu vai savus četriniekus.
  5. Drošības pārbaude: pēc izvēlētā gājiena pretiniekam nedrīkst būt VCF uzvara.

Laukums tiek glabāts kā 225 rūtiņas, un katram 5 rūtiņu "logam" (visas iespējamās 5 pēc kārtas vietas)
tiek skaitīts, cik tajā ir manu un pretinieka akmeņu. Logs ar 4 maniem un 0 pretinieka akmeņiem nozīmē,
ka tā tukšā rūtiņa ir mana uzvaras vieta.
"""
import random
import time

BOT_NAME = "Valters Kudiņš"

N = 15
SIZE = N * N
TIME_BUDGET = 0.45     # meklēšanai; turnīra limits ir 1.0 s (ieskaitot kopēšanu un pavedienu)
SAFETY_BUDGET = 0.65   # pēdējā drošības pārbaude beidzas līdz šim brīdim
DIRS = ((0, 1), (1, 0), (1, 1), (1, -1))

# --- Iepriekš aprēķinātas struktūras --------------------------------------
WINDOWS = []           # katrs logs: 5 rūtiņu indeksi
for _r in range(N):
    for _c in range(N):
        for _dr, _dc in DIRS:
            _er, _ec = _r + 4 * _dr, _c + 4 * _dc
            if 0 <= _er < N and 0 <= _ec < N:
                WINDOWS.append(tuple((_r + k * _dr) * N + _c + k * _dc for k in range(5)))
NW = len(WINDOWS)
CELL_WIN = [[] for _ in range(SIZE)]
for _wi, _w in enumerate(WINDOWS):
    for _i in _w:
        CELL_WIN[_i].append(_wi)
NEAR = []              # rūtiņas 2 soļu attālumā (kandidātu ģenerēšanai)
for _i in range(SIZE):
    _r, _c = divmod(_i, N)
    NEAR.append([(_r + a) * N + _c + b for a in range(-2, 3) for b in range(-2, 3)
                 if (a or b) and 0 <= _r + a < N and 0 <= _c + b < N])

_rng = random.Random(42)
ZOBRIST = [[0] * SIZE] + [[_rng.getrandbits(64) for _ in range(SIZE)] for _ in range(2)]

# Novērtējuma svari: cik vērts ir logs ar k akmeņiem (pēc gājiena)
ATTACK = (0, 1, 8, 60, 700, 1_000_000)
DEFEND = (0, 1, 6, 45, 600, 500_000)
# Pozīcijas novērtējums: logs ar k vienas puses akmeņiem (un 0 otras) ir vērts EVAL[k]
EVAL = (0, 1, 12, 110, 1100, 0)
WIN = 10 ** 9


def _contrib(a, b):
    """Loga ieguldījums novērtējumā (1. spēlētāja skatpunktā)."""
    if b == 0:
        return EVAL[a]
    if a == 0:
        return -EVAL[b]
    return 0


class Timeout(Exception):
    pass


class State:
    """Laukums no bota skatpunkta: 1 = es, 2 = pretinieks."""

    def __init__(self, board, me):
        self.cells = [0] * SIZE
        self.wc = [None, [0] * NW, [0] * NW]
        self.h = 0
        self.stones = 0
        self.score = 0          # novērtējums 1. spēlētāja (mans) skatpunktā
        self.occ = set()        # aizņemtās rūtiņas
        for r in range(N):
            for c in range(N):
                v = board[r][c]
                if v != "_":
                    self.play(r * N + c, 1 if v == me else 2)

    def play(self, i, p):
        self.cells[i] = p
        w1, w2 = self.wc[1], self.wc[2]
        wc = w1 if p == 1 else w2
        s = self.score
        for w in CELL_WIN[i]:
            a, b = w1[w], w2[w]
            s -= _contrib(a, b)
            wc[w] += 1
            s += _contrib(w1[w], w2[w])
        self.score = s
        self.h ^= ZOBRIST[p][i]
        self.stones += 1
        self.occ.add(i)

    def undo(self, i, p):
        self.cells[i] = 0
        w1, w2 = self.wc[1], self.wc[2]
        wc = w1 if p == 1 else w2
        s = self.score
        for w in CELL_WIN[i]:
            s -= _contrib(w1[w], w2[w])
            wc[w] -= 1
            s += _contrib(w1[w], w2[w])
        self.score = s
        self.h ^= ZOBRIST[p][i]
        self.stones -= 1
        self.occ.discard(i)

    # -- draudi ------------------------------------------------------------
    def makes_five(self, i, p):
        mine, theirs = self.wc[p], self.wc[3 - p]
        return any(mine[w] == 4 and theirs[w] == 0 for w in CELL_WIN[i])

    def win_squares(self, p):
        """Tukšās rūtiņas, kur p uzreiz uzvar."""
        mine, theirs, cells = self.wc[p], self.wc[3 - p], self.cells
        out = set()
        for w in range(NW):
            if mine[w] == 4 and theirs[w] == 0:
                for e in WINDOWS[w]:
                    if cells[e] == 0:
                        out.add(e)
        return out

    def fours_after(self, i, p):
        """Ja p spēlē i: rūtiņas, kur p pēc tam uzvarētu (logi caur i ar 3 maniem -> 4)."""
        mine, theirs, cells = self.wc[p], self.wc[3 - p], self.cells
        out = set()
        for w in CELL_WIN[i]:
            if mine[w] == 3 and theirs[w] == 0:
                for e in WINDOWS[w]:
                    if e != i and cells[e] == 0:
                        out.add(e)
        return out

    def four_moves(self, p):
        """Visas rūtiņas, kas p izveido četrinieku (draudus ar 5)."""
        mine, theirs, cells = self.wc[p], self.wc[3 - p], self.cells
        out = set()
        for w in range(NW):
            if mine[w] == 3 and theirs[w] == 0:
                for e in WINDOWS[w]:
                    if cells[e] == 0:
                        out.add(e)
        return out

    def value(self, i, p):
        """Heiristisks gājiena i vērtējums spēlētājam p: uzbrukums + aizsardzība."""
        mine, theirs = self.wc[p], self.wc[3 - p]
        a = d = 0
        for w in CELL_WIN[i]:
            m, t = mine[w], theirs[w]
            if t == 0:
                a += ATTACK[m + 1]
            if m == 0:
                d += DEFEND[t]
        return a + d

    def attack(self, i, p):
        mine, theirs = self.wc[p], self.wc[3 - p]
        return sum(ATTACK[mine[w] + 1] for w in CELL_WIN[i] if theirs[w] == 0)

    def candidates(self):
        cells = self.cells
        if self.stones == 0:
            return [7 * N + 7]
        seen = set()
        for i in self.occ:
            for j in NEAR[i]:
                if cells[j] == 0:
                    seen.add(j)
        return list(seen)


# ---------------------------------------------------------------------------
# VCF: uzvara ar nepārtrauktiem četriniekiem
# ---------------------------------------------------------------------------
def vcf(st, p, depth, deadline, failed):
    """Atgriež pirmo gājienu, ja p var uzvarēt ar četrinieku virkni, citādi None.

    Priekšnoteikums: pretiniekam (3 - p) nav tūlītējas uzvaras.
    """
    if time.perf_counter() > deadline:
        raise Timeout
    if st.h in failed:
        return None
    q = 3 - p
    moves = st.four_moves(p)
    # vispirms gājieni, kas veido vairāk draudu
    order = sorted(moves, key=lambda m: -st.attack(m, p))
    for m in order:
        wins = st.fours_after(m, p)
        if len(wins) >= 2:
            return m              # atvērts vai dubults četrinieks: pretinieks nevar aizsegt abus
        if depth <= 1 or not wins:
            continue
        b = next(iter(wins))
        st.play(m, p)
        st.play(b, q)            # pretiniekam jābloķē
        ok = None
        try:
            # ja pretinieks ar bloķējošo gājienu pats izveido četrinieku, virkne pārtrūkst
            opp_four = any(st.wc[q][w] == 4 and st.wc[p][w] == 0 for w in CELL_WIN[b])
            if not opp_four:
                ok = vcf(st, p, depth - 1, deadline, failed)
        finally:                 # atsauc gājienus arī tad, ja laiks beidzās (Timeout)
            st.undo(b, q)
            st.undo(m, p)
        if ok is not None:
            return m
    failed.add(st.h)
    return None


def find_vcf(st, p, depth, deadline):
    try:
        return vcf(st, p, depth, deadline, set())
    except Timeout:
        return None


def open_four_makers(st, p, cands):
    """Rūtiņas, kur p ar vienu gājienu izveido atvērtu/dubultu četrinieku."""
    return [i for i in cands if st.cells[i] == 0 and len(st.fours_after(i, p)) >= 2]


# ---------------------------------------------------------------------------
# Galvenais gājiens
# ---------------------------------------------------------------------------
ROOT_WIDTH = 14       # cik kandidātus pārbauda saknē
WIDTH = 9             # cik kandidātus pārbauda dziļāk


def open_three_squares(st, p):
    """Rūtiņas, kur p ar vienu gājienu izveido atvērtu četrinieku (t.i. p ir atvērts trīnieks)."""
    return [i for i in st.four_moves(p) if len(st.fours_after(i, p)) >= 2]


def ordered_moves(st, side, width):
    """Kandidāti, sakārtoti pēc heiristikas.

    - ja pretiniekam ir četrinieks: tikai bloķēšana;
    - ja pretiniekam ir atvērts trīnieks: tikai tā aizsegšana vai mani četrinieki;
    - citādi labākie `width` gājieni.
    """
    other = 3 - side
    blocks = st.win_squares(other)
    if blocks:
        return list(blocks)
    if open_three_squares(st, other):
        cands = list(st.four_moves(other) | st.four_moves(side))
        cands.sort(key=lambda i: -st.value(i, side))
        return cands[:width + 3]
    cands = st.candidates()
    cands.sort(key=lambda i: -st.value(i, side))
    return cands[:width]


TEMPO = 4000   # bonuss pusei, kas var pārvērst trīnieku atvērtā četriniekā


def negamax(st, side, depth, alpha, beta, deadline, ply, tt):
    """Alfa-beta meklēšana; atgriež vērtību spēlētāja `side` skatpunktā."""
    if time.perf_counter() > deadline:
        raise Timeout
    other = 3 - side
    if st.win_squares(side):
        return WIN - ply                       # varu uzvarēt ar nākamo gājienu
    opp_wins = st.win_squares(other)
    if len(opp_wins) >= 2:
        return -(WIN - ply - 1)                # pretiniekam divas uzvaras vietas: nevar aizsegt abas
    if depth == 0:
        v = st.score if side == 1 else -st.score
        if not opp_wins and open_three_squares(st, side):
            v += TEMPO                         # mans gājiens: trīnieks kļūs par atvērtu četrinieku
        return v
    key = (st.h, side)
    hit = tt.get(key)
    if hit and hit[0] >= depth:
        flag, val = hit[1], hit[2]
        if flag == 0:
            return val
        if flag == 1 and val >= beta:          # apakšējā robeža
            return val
        if flag == -1 and val <= alpha:        # augšējā robeža
            return val
    alpha0 = alpha
    best = -WIN * 2
    for m in ordered_moves(st, side, WIDTH):
        st.play(m, side)
        try:
            v = -negamax(st, other, depth - 1, -beta, -alpha, deadline, ply + 1, tt)
        finally:
            st.undo(m, side)               # arī tad, ja laiks beidzās (Timeout)
        if v > best:
            best = v
        if v > alpha:
            alpha = v
        if alpha >= beta:
            break
    flag = 1 if best >= beta else -1 if best <= alpha0 else 0
    tt[key] = (depth, flag, best)
    return best


def choose(st, start):
    deadline = start + TIME_BUDGET
    p, q = 1, 2
    cands = st.candidates()
    if len(cands) == 1:
        return cands[0]

    # 1. uzvara uzreiz
    for i in cands:
        if st.makes_five(i, p):
            return i
    # 2. pretinieka četrinieks jābloķē
    threats = st.win_squares(q)
    if threats:
        return max(threats, key=lambda i: st.value(i, p))
    # 3. mana piespiedu uzvara ar četriniekiem
    m = find_vcf(st, p, 12, start + 0.15)
    if m is not None:
        return m

    # 4. meklēšana uz priekšu (iteratīvi padziļinot)
    root = ordered_moves(st, p, ROOT_WIDTH)
    opp_vcf = find_vcf(st, q, 10, start + 0.22)
    if opp_vcf is not None and opp_vcf not in root:
        root.insert(0, opp_vcf)               # pretinieka uzvaras gājiens jāapsver kā aizsardzība
    best = root[0]
    tt = {}
    scores = {}
    for depth in (1, 2, 3, 4, 5, 6):
        try:
            alpha = -WIN * 2
            cur_best, cur_scores = None, {}
            for m in root:
                st.play(m, p)
                try:
                    v = -negamax(st, q, depth - 1, -WIN * 2, -alpha, deadline, 1, tt)
                finally:
                    st.undo(m, p)
                cur_scores[m] = v
                if cur_best is None or v > alpha:
                    alpha, cur_best = v, m
            best, scores = cur_best, cur_scores
            root.sort(key=lambda i: -scores[i])  # nākamajā dziļumā labākie pirmie
            if abs(scores[best]) > WIN // 2:
                break                            # uzvara vai zaudējums jau atrasts
        except Timeout:
            break                                # nepabeigts dziļums: paturam iepriekšējo rezultātu
    SAFE_END = start + SAFETY_BUDGET
    # 5. drošība: pēc mana gājiena pretiniekam nedrīkst būt piespiedu uzvaras (VCF)
    for m in [best] + [i for i in root if i != best][:4]:
        if time.perf_counter() > SAFE_END:
            break
        if st.fours_after(m, p):
            return m                             # mans četrinieks: pretiniekam jābloķē
        st.play(m, p)
        danger = find_vcf(st, q, 8, min(SAFE_END, time.perf_counter() + 0.05)) is not None
        st.undo(m, p)
        if not danger:
            return m
    return best


def get_move(board, player):
    start = time.perf_counter()
    st = State(board, player)
    try:
        i = choose(st, start)
    except Exception:
        i = None
    # drošības pēc pārbauda pret oriģinālo laukumu: nekad neatgriezt aizņemtu rūtiņu
    if i is None or board[i // N][i % N] != "_":
        free = [r * N + c for r in range(N) for c in range(N) if board[r][c] == "_"]
        i = min(free, key=lambda j: abs(j // N - 7) + abs(j % N - 7))
    return divmod(i, N)


# ---------------------------------------------------------------------------
# Swap2
# ---------------------------------------------------------------------------
def swap2_propose(board):
    # līdzsvarota atklātne centrā: neviena krāsa nav acīmredzami stiprāka
    return [(7, 7, "X"), (8, 9, "X"), (8, 8, "O")]


def swap2_respond(board):
    # testos pret citiem botiem šis bots ar "X" uzvarēja biežāk nekā ar "O"
    return {"action": "TAKE_X"}


def swap2_final_choice(board):
    return "X"


if __name__ == "__main__":
    empty = [["_"] * N for _ in range(N)]
    print(BOT_NAME, swap2_propose(empty))
    b = [row[:] for row in empty]
    for r, c, s in swap2_propose(b):
        b[r][c] = s
    print(swap2_respond(b), get_move(b, "O"))
