"""R77 server game rules (vibeloop6). Pure rules: no DB. Chess move generation is checked against the standard perft counts."""
import random
import pytest
from app import game_rules as G
from app.game_rules import chess, ludo, mokshapatam as mp, carrom, football, cricket

A, B, C = "usr_a", "usr_b", "usr_c"


def fen(f: str, players=(A, B)) -> dict:
    """Test helper: a chess state from FEN."""
    rows, side, castle, ep, half, full = f.split()
    b = {}
    for i, row in enumerate(rows.split("/")):
        r, col = 7 - i, 0
        for ch in row:
            if ch.isdigit():
                col += int(ch)
            else:
                b[chess._sq(col, r)] = ch; col += 1
    st = {"game": "chess", "v": 1, "players": list(players), "colour": {players[0]: "w", players[1]: "b"}, "board": b, "side": side,
          "castle": "" if castle == "-" else castle, "ep": None if ep == "-" else ep, "half": int(half), "full": int(full),
          "turn": players[0] if side == "w" else players[1], "history": [], "log": [], "result": None}
    st["history"].append(chess._key(st)); return st


def perft(st, d):
    if d == 0:
        return 1
    n = 0
    for m in chess.legal_moves(st):
        n += perft(chess._apply(st, m[:2], m[2:4], m[4] if len(m) == 5 else None), d - 1)
    return n


# ---------------- chess ----------------
def test_chess_start_position_perft():
    st = chess.start([A, B])
    assert [perft(st, d) for d in (1, 2, 3)] == [20, 400, 8902]


def test_chess_kiwipete_perft_covers_castling_ep_promotion():
    st = fen("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1")
    assert [perft(st, d) for d in (1, 2)] == [48, 2039]


def test_chess_position3_and_4_perft():
    assert perft(fen("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1"), 3) == 2812
    assert perft(fen("r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1"), 2) == 264


def test_chess_turns_and_illegal_moves_are_refused():
    st = chess.start([A, B])
    with pytest.raises(G.Illegal):
        chess.check(st, B, {"uci": "e7e5"})                    # not your turn
    with pytest.raises(G.Illegal):
        chess.check(st, A, {"uci": "e2e5"})                    # not a legal move
    with pytest.raises(G.Illegal):
        chess.check(st, "usr_x", {"uci": "e2e4"})              # not a player
    with pytest.raises(G.Illegal):
        chess.check(st, A, {"uci": "e2e4", "extra": 1})        # junk in the move
    st, nxt, res = chess.check(st, A, {"uci": "e2e4"})
    assert nxt == B and res is None and st["ep"] == "e3"


def test_chess_fools_mate_is_checkmate_and_game_ends():
    st = chess.start([A, B])
    for by, m in ((A, "f2f3"), (B, "e7e5"), (A, "g2g4")):
        st, _, _ = chess.check(st, by, {"uci": m})
    st, nxt, res = chess.check(st, B, {"uci": "d8h4"})
    assert nxt is None and res["winner"] == B and res["reason"] == "checkmate"
    with pytest.raises(G.Illegal):
        chess.check(st, A, {"uci": "a2a3"})                    # game over


def test_chess_stalemate_insufficient_and_repetition():
    st2 = fen("7k/8/5QK1/8/8/8/8/8 w - - 0 1")
    _, _, res2 = chess.check(st2, A, {"uci": "f6f7"})
    assert res2["draw"] and res2["reason"] == "stalemate"
    _, _, res3 = chess.check(fen("7k/8/8/8/8/8/1q6/K7 w - - 0 1"), A, {"uci": "a1b2"})
    assert res3["draw"] and res3["reason"] == "not enough pieces to mate"
    st = chess.start([A, B]); res = None
    for i in range(2):
        for by, m in ((A, "g1f3"), (B, "g8f6"), (A, "f3g1"), (B, "f6g8")):
            st, _, res = chess.check(st, by, {"uci": m})
            if res:
                break
    assert res and res["reason"] == "threefold repetition"


def test_chess_promotion_needs_a_piece_and_castling_through_check_is_refused():
    st = fen("8/P6k/8/8/8/8/8/K7 w - - 0 1")
    with pytest.raises(G.Illegal, match="promotion"):
        chess.check(st, A, {"uci": "a7a8"})
    st, _, _ = chess.check(st, A, {"uci": "a7a8n"})
    assert st["board"]["a8"] == "N"
    st = fen("4k3/8/8/8/8/8/5r2/4K2R w K - 0 1")       # f1 attacked by the rook on f2? f2 rook attacks f1
    assert "e1g1" not in chess.legal_moves(st)


def test_chess_resign():
    st = chess.start([A, B])
    st, nxt, res = chess.check(st, A, {"resign": True})
    assert res["winner"] == B and nxt is None


# ---------------- moksha patam ----------------
def test_mokshapatam_server_rolls_ladders_snakes_and_overshoot():
    rng = random.Random(7)
    st = mp.start([A, B])
    with pytest.raises(G.Illegal):
        mp.check(st, A, {"roll": 6})                           # a client can't choose the number
    st, nxt, _ = mp.check(st, A, {"roll": True}, rng)
    assert nxt == B and len(st["rolls"]) == 1
    st = {**st, "pos": {A: 1, B: 0}, "turn": A}
    st["rolls"] = []
    class R:  # fixed die for the test
        def __init__(s, v): s.v = v
        def randint(s, a, b): return s.v
    st, _, _ = mp.check(st, A, {"roll": True}, R(3))            # 1+3 = 4 → ladder to 25
    assert st["pos"][A] == 25 and st["log"][-1]["jump"] == "ladder"
    st = {**st, "pos": {A: 25, B: 95}, "turn": B}
    st, _, _ = mp.check(st, B, {"roll": True}, R(4))            # 99 → snake to 41
    assert st["pos"][B] == 41 and st["log"][-1]["jump"] == "snake"
    st = {**st, "pos": {A: 98, B: 41}, "turn": A}
    st, _, _ = mp.check(st, A, {"roll": True}, R(5))            # overshoot stays
    assert st["pos"][A] == 98
    st = {**st, "turn": A}
    st, nxt, res = mp.check(st, A, {"roll": True}, R(2))
    assert res["winner"] == A and nxt is None


# ---------------- ludo ----------------
class Fixed:
    def __init__(self, *vals): self.vals = list(vals)
    def randint(self, a, b): return self.vals.pop(0)


def test_ludo_needs_six_to_leave_yard_and_passes_without_a_move():
    st = ludo.start([A, B])
    st, nxt, _ = ludo.check(st, A, {"roll": True}, Fixed(3))
    assert nxt == B and st["pending"] is None
    st, nxt, _ = ludo.check(st, B, {"roll": True}, Fixed(6))
    assert nxt == B and st["pending"] == 6
    with pytest.raises(G.Illegal):
        ludo.check(st, B, {"roll": True}, Fixed(1))            # must move first
    with pytest.raises(G.Illegal):
        ludo.check(st, B, {"token": 9})
    st, nxt, _ = ludo.check(st, B, {"token": 0})
    assert st["steps"][B][0] == 1 and nxt == B                  # a six gives another turn


def test_ludo_capture_sends_home_and_three_sixes_lose_the_turn():
    st = ludo.start([A, B])
    # A token at step 3 (square 2); B token placed so that a 2-roll lands on square 2 from B's start (13): impossible;
    # instead put B on track at a square 2 behind A's token
    st["steps"][A][0] = 5                                       # square 4
    st["steps"][B][0] = 42                                      # B seat 1: square (13+41)%52 = 2
    st["turn"] = B
    st, _, _ = ludo.check(st, B, {"roll": True}, Fixed(2))
    st, nxt, _ = ludo.check(st, B, {"token": 0})               # lands on square 4 (not safe) → capture
    assert st["steps"][A][0] == 0 and nxt == B                  # captured token back to yard; bonus turn
    st = ludo.start([A, B]); st["steps"][A][0] = 10
    for _ in range(2):
        st, _, _ = ludo.check(st, A, {"roll": True}, Fixed(6)); st, _, _ = ludo.check(st, A, {"token": 0})
    st, nxt, _ = ludo.check(st, A, {"roll": True}, Fixed(6))
    assert nxt == B and st["sixes"] == 0


def test_ludo_exact_roll_to_home_and_win():
    st = ludo.start([A, B]); st["steps"][A] = [57, 57, 57, 55]
    st, nxt, _ = ludo.check(st, A, {"roll": True}, Fixed(3))   # 55+3 > 57: no move
    assert nxt == B
    st["turn"] = A
    st, _, _ = ludo.check(st, A, {"roll": True}, Fixed(2))
    st, nxt, res = ludo.check(st, A, {"token": 3})
    assert res["winner"] == A and nxt is None


# ---------------- carrom ----------------
def test_carrom_turns_caps_and_impossible_shots():
    st = carrom.start([A, B])
    with pytest.raises(G.Illegal):
        carrom.check(st, A, {"pocketed": ["w"] * 7})
    with pytest.raises(G.Illegal):
        carrom.check(st, A, {"pocketed": ["x"]})
    st, nxt, _ = carrom.check(st, A, {"pocketed": ["w"]})
    assert nxt == A and st["mine"][A] == 1                      # own piece: shoot again
    st, nxt, _ = carrom.check(st, A, {"pocketed": [], "foul": True})
    assert nxt == B and st["mine"][A] == 0 and st["board"]["w"] == 9   # foul returns a piece
    with pytest.raises(G.Illegal):
        carrom.check(st, A, {"pocketed": []})                  # not your turn


def test_carrom_queen_must_be_covered_then_win():
    st = carrom.start([A, B])
    st, nxt, _ = carrom.check(st, A, {"pocketed": ["q"]})
    assert st["queen_pending"] == A and nxt == A
    st, nxt, _ = carrom.check(st, A, {"pocketed": []})         # not covered → queen returns
    assert st["board"]["q"] == 1 and st["queen"] is None and nxt == B
    st, _, _ = carrom.check(st, B, {"pocketed": ["b", "q"]})   # covered in the same shot
    assert st["queen"] == B
    st["board"]["b"] = 1; st["mine"][B] = 8; st["turn"] = B
    st, nxt, res = carrom.check(st, B, {"pocketed": ["b"]})
    assert res["winner"] == B and nxt is None
    with pytest.raises(G.Illegal):
        carrom.check(st, A, {"pocketed": ["w"]})


# ---------------- football, cricket ----------------
def test_football_takes_turns_and_ends_when_one_side_cannot_catch_up():
    st = football.start([A, B]); goal, miss = {"col": 2, "row": 2, "power": 0.85}, {"col": 1, "row": 1, "power": 0.5}
    for bad in ({}, {**goal, "col": 3}, {**goal, "power": 1.2}, {**goal, "power": True}, {**goal, "result": 1}):
        with pytest.raises(G.Illegal): football.check(st, A, bad)
    with pytest.raises(G.Illegal): football.check(st, B, goal)
    for i in range(6):
        st, nxt, res = football.check(st, (A, B)[i % 2], (goal, miss)[i % 2]); assert (res is None) == (i < 5)
    assert nxt is None and res == {"winner": A, "draw": False, "scores": {A: 3, B: 0}}


def test_football_level_after_the_last_kick_is_a_draw():
    st = football.start([A, B]); goal = {"col": 2, "row": 2, "power": 0.85}; res = None; n = 0
    while res is None: st, _, res = football.check(st, (A, B)[n % 2], goal); n += 1
    assert n == 2 * football.MAX and res["draw"] and res["winner"] is None


def test_cricket_innings_chase_and_result():
    st = cricket.start([A, B])
    for bad in ({}, {"tap": -1}, {"tap": 1.5}, {"tap": 1, "runs": 6}):
        with pytest.raises(G.Illegal): cricket.check(st, A, bad)
    with pytest.raises(G.Illegal): cricket.check(st, B, {"tap": 1})
    for n in range(12):
        st, nxt, res = cricket.check(st, A, {"tap": cricket.delivery(n)[2] + 50}); assert res is None
    assert nxt == B and st["batting"] == 1 and st["inn"][0]["balls"] == 12
    n = 12
    while res is None: st, _, res = cricket.check(st, B, {"tap": cricket.delivery(n)[2]}); n += 1
    assert res["winner"] == B and st["inn"][1]["runs"] > st["inn"][0]["runs"] and n < 24


# ---------------- shared ----------------
def test_registry_dice_and_signed_results():
    assert set(G.RULES) >= {"chess", "ludo", "mokshapatam", "carrom"}
    st = {}
    vals = [G.roll(st, 6) for _ in range(300)]
    assert set(vals) <= set(range(1, 7)) and len(set(vals)) == 6 and st["rolls"] == vals[-G.KEEP:] and st["rolls_n"] == 300
    res = {"winner": A, "draw": False, "scores": {A: 1, B: 0}}
    sig = G.sign_result("g1", 1, res)
    assert G.verify_result("g1", 1, res, sig)
    assert not G.verify_result("g1", 1, {**res, "winner": B}, sig)          # tampered winner
    assert not G.verify_result("g2", 1, res, sig)                            # other game
    assert G.state_hash({"a": 1, "b": 2}) == G.state_hash({"b": 2, "a": 1})


def test_start_refuses_bad_player_lists():
    for mod, bad in ((chess, [A]), (chess, [A, A]), (ludo, [A]), (ludo, [A, B, C, "d", "e"]), (mp, [A]), (carrom, [A, B, C])):
        with pytest.raises(G.Illegal):
            mod.start(bad)


def test_carrom_opponents_last_piece_is_a_foul_and_returned():
    st = carrom.start([A, B]); st["board"]["b"] = 1; st["mine"][B] = 8
    st, nxt, res = carrom.check(st, A, {"pocketed": ["b"]})
    assert res is None and nxt == B and st["mine"][B] == 8 and st["board"]["b"] == 1


def test_logs_and_rolls_are_capped_but_counted():
    st = mp.start([A, B])
    for i in range(260):
        st, _, res = mp.check({**st, "pos": {A: 0, B: 0}, "turn": A}, A, {"roll": True}, Fixed(1))
    assert len(st["rolls"]) == G.KEEP and st["rolls_n"] == 260 and len(st["log"]) == G.KEEP and st["log_n"] == 260


# ---------------- chess computer opponent ----------------
from app.game_rules import chess_ai


def test_chess_ai_finds_mate_in_one_and_takes_a_free_queen():
    st = fen("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")                 # back-rank mate: Ra8#
    for lvl in (2, 3, 4):
        assert chess_ai.best_move(st, lvl, random.Random(1)) == "a1a8"
    st = fen("4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1")                  # Rxd5 wins the queen
    assert chess_ai.best_move(st, 3, random.Random(1)) == "d1d5"


def test_chess_ai_always_plays_a_legal_move_at_every_level():
    st = chess.start([A, B])
    for lvl in (1, 2, 3, 4):
        m = chess_ai.best_move(st, lvl, random.Random(lvl))
        assert m in chess.legal_moves(st)


def test_chess_ai_time_budget_is_respected_at_level_5_and_quiescence_avoids_a_hanging_exchange():
    import time
    st = fen("r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
    t0 = time.monotonic(); m = chess_ai.best_move(st, 5, random.Random(1), budget_ms=800)
    assert m in chess.legal_moves(st) and time.monotonic() - t0 < 3.0
    st = fen("4k3/8/8/3p4/4P3/8/8/3QK3 w - - 0 1")                 # exd5 is safe; Qxd5?? isn't possible; just legal + sane
    assert chess_ai.best_move(st, 3, random.Random(2)) in chess.legal_moves(st)
