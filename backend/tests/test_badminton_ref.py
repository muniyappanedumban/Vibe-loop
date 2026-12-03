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
