"""Computer opponent for chess (server side, our own code, no downloads). Levels 1–5:
1 = depth 1 with wide random choice (beginner) … 5 = depth 4 alpha-beta with move ordering (strong for a casual app).
Evaluation: material + piece-square tables + mobility hint. Deterministic for a given rng, so tests can pin it."""
import random
from . import chess

VAL = {"P": 100, "N": 320, "B": 330, "R": 500, "Q": 900, "K": 0}
# piece-square tables from White's view, rank 8 first (classic simplified tables)
PST = {
 "P": [0,0,0,0,0,0,0,0, 50,50,50,50,50,50,50,50, 10,10,20,30,30,20,10,10, 5,5,10,25,25,10,5,5, 0,0,0,20,20,0,0,0, 5,-5,-10,0,0,-10,-5,5, 5,10,10,-20,-20,10,10,5, 0,0,0,0,0,0,0,0],
 "N": [-50,-40,-30,-30,-30,-30,-40,-50, -40,-20,0,0,0,0,-20,-40, -30,0,10,15,15,10,0,-30, -30,5,15,20,20,15,5,-30, -30,0,15,20,20,15,0,-30, -30,5,10,15,15,10,5,-30, -40,-20,0,5,5,0,-20,-40, -50,-40,-30,-30,-30,-30,-40,-50],
 "B": [-20,-10,-10,-10,-10,-10,-10,-20, -10,0,0,0,0,0,0,-10, -10,0,5,10,10,5,0,-10, -10,5,5,10,10,5,5,-10, -10,0,10,10,10,10,0,-10, -10,10,10,10,10,10,10,-10, -10,5,0,0,0,0,5,-10, -20,-10,-10,-10,-10,-10,-10,-20],
 "R": [0,0,0,0,0,0,0,0, 5,10,10,10,10,10,10,5, -5,0,0,0,0,0,0,-5, -5,0,0,0,0,0,0,-5, -5,0,0,0,0,0,0,-5, -5,0,0,0,0,0,0,-5, -5,0,0,0,0,0,0,-5, 0,0,0,5,5,0,0,0],
 "Q": [-20,-10,-10,-5,-5,-10,-10,-20, -10,0,0,0,0,0,0,-10, -10,0,5,5,5,5,0,-10, -5,0,5,5,5,5,0,-5, 0,0,5,5,5,5,0,-5, -10,5,5,5,5,5,0,-10, -10,0,5,0,0,0,0,-10, -20,-10,-10,-5,-5,-10,-10,-20],
 "K": [-30,-40,-40,-50,-50,-40,-40,-30, -30,-40,-40,-50,-50,-40,-40,-30, -30,-40,-40,-50,-50,-40,-40,-30, -30,-40,-40,-50,-50,-40,-40,-30, -20,-30,-30,-40,-40,-30,-30,-20, -10,-20,-20,-20,-20,-20,-20,-10, 20,20,0,0,0,0,20,20, 20,30,10,0,0,10,30,20],
}
DEPTH = {1: 1, 2: 2, 3: 2, 4: 3, 5: 4}
NOISE = {1: 120, 2: 60, 3: 20, 4: 5, 5: 0}
MATE = 100000


def _pst(p: str, sq: str) -> int:
    f, r = chess._fr(sq)
    idx = (7 - r) * 8 + f if p.isupper() else r * 8 + f
    return PST[p.upper()][idx]


def evaluate(st: dict) -> int:
    """Score from the side to move's view."""
    s = 0
    for sq, p in st["board"].items():
        v = VAL[p.upper()] + _pst(p, sq)
        s += v if p.isupper() else -v
    return s if st["side"] == "w" else -s


def _child(st, m):
    return chess._apply(st, m[:2], m[2:4], m[4] if len(m) == 5 else None)


def _order(st, moves):
    b = st["board"]
    def key(m):
        cap = b.get(m[2:4]); att = b.get(m[:2])
        return -(VAL[cap.upper()] * 10 - VAL[att.upper()] if cap else 0) - (900 if len(m) == 5 else 0)
    return sorted(moves, key=key)


def _search(st, depth, alpha, beta, ply):
    moves = chess.legal_moves(st)
    if not moves:
        white = st["side"] == "w"
        if chess._attacked(st["board"], chess._king(st["board"], white), not white):
            return -MATE + ply
        return 0
    if depth == 0:
        return evaluate(st)
    for m in _order(st, moves):
        sc = -_search(_child(st, m), depth - 1, -beta, -alpha, ply + 1)
        if sc >= beta:
            return sc
        if sc > alpha:
            alpha = sc
    return alpha


def best_move(st: dict, level: int = 3, rng=None) -> str:
    """Pick a move for the side to move. Higher level = deeper search, less randomness."""
    level = max(1, min(5, int(level)))
    rng = rng or random.Random()
    moves = chess.legal_moves(st)
    if not moves:
        raise chess.Illegal("No moves left")
    depth = DEPTH[level]; scored = []
    alpha = -MATE - 1
    for m in _order(st, moves):
        sc = -_search(_child(st, m), depth - 1, -MATE - 1, -alpha if NOISE[level] == 0 else MATE + 1, 1)
        if NOISE[level] == 0 and sc > alpha:
            alpha = sc
        scored.append((sc + (rng.randint(-NOISE[level], NOISE[level]) if NOISE[level] else 0), m))
    scored.sort(key=lambda x: -x[0])
    return scored[0][1]
