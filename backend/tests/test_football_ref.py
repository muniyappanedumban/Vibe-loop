"""The football match of a competition is played by the server: no database needed."""
from math import hypot
import pytest
from app.game_rules import Illegal, football_ref as R

T0 = 1_800_000_000_000


def bot(st, s):
    """A person who runs at the goal and shoots: [stick x, stick y, button]."""
    m = R.Match(st["ref"]); i = m.me[s]; p = m.pl[i]; gy, up = (0, -1) if s == 0 else (R.L, 1); a = 0
    if m.has == i:
        x, y = 0.5 - p[0], up
        if hypot(p[0] - 0.5, p[1] - gy) < 0.42: x, a = (1 if m.pl[(1 - s) * 5][0] < 0.5 else -1), 2
        elif i % 5 == 0 or min(R.far(m.pl[j], p) for j in R.outs(1 - s)) < 0.1: a = 1
    else: x, y = m.ball[0] - p[0], m.ball[1] - p[1]; a = 3 if m.has is not None and hypot(x, y) < 0.06 else 0
    n = (hypot(x, y) or 1) * (-1 if s else 1); return [round(x / n * 1000), round(y / n * 1000), a]


def both(now=T0):
    st = R.start(["a", "b"], now); st, _ = R.play(st, "a", [1, 0, 0, 0, 0, 0], now); assert not st["ref"]["on"]; st, _ = R.play(st, "b", [1, 0, 0, 0, 0, 0], now + 50); assert st["ref"]["on"]; return st, now + 50


@pytest.mark.parametrize("lazy", [None, "b"])
def test_a_match_ends_with_one_winner(lazy):
    st, now = both(); k = 1
    while "result" not in st:
        k += 1; now += 100; assert now < T0 + 420_000                        # two halves, extra time, goal celebrations: it always ends
        for s, who in enumerate("ab"):
            if who != lazy and "result" not in st: st, see = R.play(st, who, [k, *bot(st, s), 0, 0], now); assert len(see) == 53
    res = st["result"]; assert res["winner"] in ("a", "b") and not res["draw"]
    if lazy: assert res["winner"] == "a"                                     # somebody who left can't hold the match up


def test_still_level_after_extra_time_the_team_with_the_ball_longer_wins():
    st, now = both(); st["ref"].update(half=3, clock=R.LAST, ours=[10.0, 11.0], freeze=0); st, _ = R.play(st, "a", [2, 0, 0, 0, 0, 0], now + 100); assert st["result"]["winner"] == "b"


def test_a_phone_only_steers():
    for bad in (None, [], [1, 0, 0, 0, 0], [2, 1001, 0, 0, 0, 0], [2, 0, 0, 5, 0, 0], [2, 0, 0, 0, 4, 0], [2, 0, 0, 0, 0, 3], [-1, 0, 0, 0, 0, 0], [2, 0.5, 0, 0, 0, 0], [True, 0, 0, 0, 0, 0]):
        with pytest.raises(Illegal): R.play(both()[0], "a", bad, T0 + 100)
    st, now = both(); st["ref"]["freeze"] = 0; st["ref"]["has"] = None; st["ref"]["air"] = 99; i = st["ref"]["me"][0]; at = st["ref"]["pl"][i]
    k = 1
    for _ in range(50): k += 1; st, _ = R.play(st, "a", [k, 1000, 1000, 0, 0, 0], now)          # fifty messages in no time move nobody
    assert st["ref"]["pl"][i] == at
    st, _ = R.play(st, "a", [k + 1, 1000, 1000, 0, 0, 0], now + 1000); assert R.far(st["ref"]["pl"][i], at) <= R.RUN * 1.01                      # nobody runs faster than the game
    old = st["ref"]["stick"]; st, _ = R.play(st, "a", [2, -1000, 0, 2, 0, 0], now + 1000); assert st["ref"]["stick"] == old                      # an old message doesn't steer


def test_a_tackle_from_far_away_or_too_soon_wins_nothing():
    st, now = both(); r = st["ref"]; r["freeze"] = 0; c = r["has"]; mine = r["me"][1]; assert c < 5
    r["held"] = r["t"] - 1; far, _ = R.play(st, "b", [2, 0, 0, 3, 0, 0], now); assert far["ref"]["has"] == c and far["ref"]["down"][mine] > far["ref"]["t"]
    r["pl"][mine] = [r["pl"][c][0], r["pl"][c][1] - 0.04]; near, _ = R.play(st, "b", [2, 0, 0, 3, 0, 0], now); assert near["ref"]["has"] == mine
    r["held"] = r["t"]; soon, _ = R.play(st, "b", [2, 0, 0, 3, 0, 0], now); assert soon["ref"]["has"] == c


def test_nobody_there_the_match_waits():
    st, now = both(); st, _ = R.play(st, "a", [2, 0, 0, 0, 0, 0], now + 3600_000); assert st["ref"]["t"] < 2


def test_only_a_player_who_never_came_is_absent():
    st = R.start(["a", "b"], 0); assert R.absent(st) is None
    st, _ = R.play(st, "a", [1, 0, 0, 0, 0, 0], 1_000_000); assert R.absent(st) == "b"
    st, _ = R.play(st, "b", [1, 0, 0, 0, 0, 0], 9_000_000); assert R.absent(st) is None      # both came, never together: staff decide
