"""Volleyball in a competition: the referee passes a whole honest match and refuses what can't happen."""
import json, pathlib
import pytest
from app.game_rules import Illegal, volleyball_ref as R

RALLIES = json.loads((pathlib.Path(__file__).parent / "volleyball_rallies.json").read_text())     # written by mobile/test/volleyball.test.ts
P = ["a", "b"]; SERVE, BUMP, SET, SPIKE, TIP, BLOCK = range(6)


def _until(stop=lambda st, seat, v: False):
    st = R.start(P, 0)
    for n, (t, seat, v) in enumerate(RALLIES, 1):
        if stop(st, seat, v): return st, n, t, seat, v
        st = R.check(st, P[seat], n, v, t)
    return st, None, None, None, None


def _touch(kind, mine=None): return _until(lambda st, seat, v: len(v) == 15 and v[5] == kind and (mine is None or (st["ref"]["b"]["by"] == seat) == mine))


def _no(st, seat, n, v, t):
    with pytest.raises(Illegal): R.check(st, P[seat], n, v, t)


def _ch(v, **k): return [k.get(f"_{i}", q) for i, q in enumerate(v)]


def test_an_honest_match_is_passed_to_the_end():
    st, *_ = _until(); res = st["result"]; s = res["scores"]
    assert max(s.values()) >= 15 and s[res["winner"]] == max(s.values()) and min(s.values()) > 2 and {v[5] for _, _, v in RALLIES if len(v) > 5} == set(range(6))


def test_what_cannot_happen_is_refused():
    st, n, t, seat, v = _touch(BUMP, mine=False); R.check(st, P[seat], n, v, t)                       # a received ball, as it was: fine
    _no(st, 1 - seat, n, v, t); _no(st, seat, n + 1, v, t); _no(st, seat, n - 1, v, t)
    _no(st, seat, n, _ch(v, _0=v[0] + 5), t)                                                          # points of my own making
    _no(st, seat, n, _ch(v, _12=300), t); _no(st, seat, n, _ch(v, _11=900), t)                        # no such flight
    _no(st, seat, n, _ch(v, _8=30 if v[8] > 500 else 970), t)                                         # touched from where the ball wasn't
    _no(st, seat, n, _ch(v, _4=2), t); _no(st, seat, n, [*v[:14], True], t)                           # a touch left out; not a number
    _no(st, seat, n, v, st["ref"]["at"] + 10); _no(st, seat, n, v, t + 60_000)                        # before it came; long after
    _no(st, seat, n, [v[0] + 1, v[1], v[2], v[3]], t)                                                 # I can only give a point away
    lost = R.check(st, P[seat], n, [v[0], v[1] + 1, 1, -1], t); assert lost["ref"]["srv"] == 1 - seat and lost["ref"]["b"] is None
    _no(lost, seat, n + 1, [v[0], v[1] + 2, 1, -1], t + 10)                                           # no rally, no point


def test_the_rules_of_touches_spikes_and_blocks():
    st, n, t, seat, v = _touch(SET, mine=True); other_man = st["ref"]["b"]["man"]; _no(st, seat, n, _ch(v, _6=other_man), t)   # the same player twice
    st, n, t, seat, v = _touch(TIP, mine=True); st["ref"]["b"]["touches"] = 2; _no(st, seat, n, _ch(v, _4=3, _5=BUMP, _7=0, _11=600, _12=1000, _13=2400), t)   # a fourth touch
    st, n, t, seat, v = _touch(SPIKE); R.check(st, P[seat], n, v, t); _no(st, seat, n, _ch(v, _6=1), t); _no(st, seat, n, _ch(v, _12=200), t)   # the teammate never spikes; too fast
    st, n, t, seat, v = _touch(BLOCK); R.check(st, P[seat], n, v, t); _no(st, seat, n, _ch(v, _9=800), t)                        # blocked far from the net
    st["ref"]["b"]["kind"] = "serve"; _no(st, seat, n, v, t)                                          # nobody blocks a serve


def test_my_own_touches_take_as_long_as_the_ball_flies():
    st, n, t, seat, v = _touch(SET, mine=True); due = st["ref"]["b"]["due"]; _no(st, seat, n, v, due + 10)


def test_silence_loses_the_rally_but_only_in_a_match_both_have_begun():
    st = R.start(P, 0); t, seat, v = RALLIES[0]; st = R.check(st, P[seat], 1, v, t)
    _no(st, 0, 2, [1, 0, 0, -1, 1], t + 60_000)                                                       # the other side never came: staff decide
    st, n, t, seat, v = _until(lambda st, seat, v: all(st["ref"]["begun"]) and st["ref"]["b"] and R._owes(st["ref"]) == seat)
    me = 1 - seat; sc = st["ref"]["score"]; claim = [sc[me] + 1, sc[seat], 0, -1, 1]; at = st["ref"]["at"]
    _no(st, me, n, claim, at + 3000); _no(st, seat, n, [sc[seat] + 1, sc[me], 0, -1, 1], at + 60_000)   # they still have time; not mine to claim
    won = R.check(st, P[me], n, claim, at + 9000); assert won["ref"]["score"][me] == sc[me] + 1 and won["ref"]["srv"] == me


def test_who_never_came_is_absent_and_who_lost_every_point_is_not():
    st = R.start(P, 0); assert R.absent(st) is None
    t, seat, v = RALLIES[0]; st = R.check(st, P[seat], 1, v, t); assert R.absent(st) == P[1 - seat]
    st = R.check(st, P[1 - seat], 2, [0, 1, 0, -1], t + 3000); assert R.absent(st) is None
