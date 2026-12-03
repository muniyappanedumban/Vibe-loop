"""Badminton in a competition: the referee passes a whole honest match and refuses what can't happen."""
import json, pathlib
import pytest
from app.game_rules import Illegal, badminton_ref as R

RALLIES = json.loads((pathlib.Path(__file__).parent / "badminton_rallies.json").read_text())     # written by mobile/test/badminton.test.ts
P = ["a", "b"]


def _until(stop=lambda st, v: False):
    st = R.start(P, 0)
    for n, (t, seat, v) in enumerate(RALLIES, 1):
        if stop(st, v): return st, n, t, seat, v
        st = R.check(st, P[seat], n, v, t)
    return st, None, None, None, None


def test_an_honest_match_is_passed_to_the_end():
    st, *_ = _until(); res = st["result"]; s = res["scores"]
    assert max(s.values()) >= 21 and s[res["winner"]] == max(s.values()) and min(s.values()) > 2 and len(RALLIES) > 100


def _no(st, seat, n, v, t):
    with pytest.raises(Illegal): R.check(st, P[seat], n, v, t)


def test_what_cannot_happen_is_refused():
    st, n, t, seat, v = _until(lambda s, v: s["ref"]["sh"] and len(v) == 12)                         # a return
    R.check(st, P[seat], n, v, t)                                                                    # as it was: fine
    ch = lambda i, x: [x if k == i else q for k, q in enumerate(v)]   # noqa: E731
    _no(st, 1 - seat, n, v, t); _no(st, seat, n + 1, v, t); _no(st, seat, n - 1, v, t)
    _no(st, seat, n, ch(0, v[0] + 5), t)                                                             # points of my own making
    _no(st, seat, n, ch(9, 100), t)                                                                  # a shuttle faster than any shot
    _no(st, seat, n, ch(5, 30 if v[5] > 500 else 970), t)                                            # hit from where the shuttle wasn't
    _no(st, seat, n, ch(8, 480), t)                                                                  # just over the net: no such shot
    _no(st, seat, n, v, st["ref"]["sh"]["at"] + 10); _no(st, seat, n, v, t + 60_000)                  # before it came; long after
    _no(st, seat, n, [v[0] + 1, v[1], v[2], v[3]], t)                                                # I can only give a point away
    lost = R.check(st, P[seat], n, [v[0], v[1] + 1, 1, -1], t); assert lost["ref"]["srv"] == 1 - seat and lost["ref"]["sh"] is None
    _no(lost, seat, n + 1, [v[0], v[1] + 2, 1, -1], t + 10)                                          # no rally, no point


def test_nobody_crosses_the_court_in_an_instant():
    st = R.start(P, 0); ev = RALLIES[0][2]; far = [*ev]; far[5], far[6] = 970, 970
    _no(st, 0, 1, far, 50); R.check(st, P[0], 1, far, 3000)


def test_silence_loses_the_rally_but_only_in_a_match_both_have_begun():
    st = R.start(P, 0); n, (t, seat, v) = 1, RALLIES[0]; st = R.check(st, P[seat], 1, v, t)
    _no(st, 0, 2, [1, 0, 0, -1, 1], t + 60_000)                                                      # the other side never came: staff decide
    st, n, t, seat, v = _until(lambda s, v: all(s["ref"]["begun"]) and s["ref"]["sh"] and len(v) == 12)
    me = 1 - seat; sc = st["ref"]["score"]; claim = [sc[me] + 1, sc[seat], 0, -1, 1]; at = st["ref"]["sh"]["at"]
    _no(st, me, n, claim, at + 3000); _no(st, seat, n, [sc[seat] + 1, sc[me], 0, -1, 1], at + 60_000)   # they still have time; not mine to claim
    won = R.check(st, P[me], n, claim, at + 9000); assert won["ref"]["score"][me] == sc[me] + 1 and won["ref"]["srv"] == me
    st, n, t, seat, v = _until(lambda s, v: all(s["ref"]["begun"]) and not s["ref"]["sh"])            # they have to serve
    sc = st["ref"]["score"]; me = 1 - seat; claim = [sc[me] + 1, sc[seat], 0, -1, 1]; at = st["ref"]["at"][seat]
    _no(st, me, n, claim, at + 10_000); assert R.check(st, P[me], n, claim, at + 16_000)["ref"]["srv"] == me


def test_who_never_came_is_absent_and_who_lost_every_point_is_not():
    st = R.start(P, 0); assert R.absent(st) is None
    t, seat, v = RALLIES[0]; st = R.check(st, P[seat], 1, v, t); assert R.absent(st) == P[1 - seat]
    st = R.check(st, P[1 - seat], 2, [0, 1, 0, -1], t + 3000); assert R.absent(st) is None
