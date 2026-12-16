"""RAJI suggests the next party video: off by default, host only, rules only, never the playing or queued one."""
from types import SimpleNamespace as P
from app.rji_party import pick

def test_off_by_default(client):
    from tests.conftest import login
    h = login(client, "riya@vibeloop.app"); assert client.get("/raji/party/nope/suggest", headers=h).status_code == 404

def test_pick_order_and_skips():
    cur = P(id="c", author_id="a", interest="Food", mood="Happy", at=0)
    pool = [P(id="c", author_id="a", interest="Food", mood="Happy", at=9), P(id="q", author_id="a", interest="X", mood="X", at=8),
            P(id="s1", author_id="a", interest="X", mood="X", at=5), P(id="i1", author_id="b", interest="Food", mood="X", at=7),
            P(id="m1", author_id="b", interest="X", mood="Happy", at=6), P(id="no", author_id="b", interest="X", mood="X", at=10)]
    assert [p.id for p in pick(cur, pool, {"c", "q"})] == ["s1", "i1", "m1"]
    assert len(pick(cur, pool * 3, set(), most=2)) == 2
