"""R71 search order: OFF records nothing and changes nothing; clicks are counts without user ids, once a day per person; the learned
order only moves results inside one match level; the gate tests on this week's clicks, learned from earlier ones."""
from app import config, ai, ai_search as S
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


def test_train_on_earlier_test_on_this_week():
    rows = [{"source": "search_click", "q": f"q{i}", "w": {"people:a": 5, "people:b": 1}} for i in range(30)]
    held = [{"source": "search_click", "q": f"q{i}", "best": "people:a"} for i in range(30)]
    blob = S.train(rows); assert S.score(blob, held) == 1.0 and S.predict(blob, {"q": "q1"})["people:a"] > S.predict(blob, {"q": "q1"})["people:b"]
    import pytest
    with pytest.raises(ValueError): S.train(rows[:5])


def test_reorder_never_crosses_a_level(monkeypatch):
    items = [{"type": "people", "id": "x", "match": "exact"}, {"type": "people", "id": "y", "match": "prefix"}, {"type": "people", "id": "z", "match": "prefix"}]
    monkeypatch.setattr(S.ai, "on", lambda *a: True)
    monkeypatch.setattr(S.ai, "answer", lambda *a, **k: {"people:z": 0.9, "people:y": 0.1, "people:x": 0.0})
    from app.search_v3 import RANK
    out = S.reorder(None, None, "q", items, RANK, ["people"])
    assert [i["id"] for i in out] == ["x", "z", "y"]


def test_clicks_need_a_shown_result_counted_once_without_ids_or_text(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.created_at = M.now_ms() - 30 * 86_400_000; db.commit()
        tok = S.token(u, "kovai", [{"type": "people", "id": "usr_x"}, {"type": "people", "id": "usr_y"}])
    assert client.post("/search/click", headers=riya, json={"token": tok, "pos": 1}).json() == {"ok": False}   # OFF
    monkeypatch.setitem(BASE["features"], "ai_search", True)
    assert client.post("/search/click", headers=riya, json={"token": tok[:-1] + ("0" if tok[-1] != "0" else "1"), "pos": 1}).status_code == 400   # forged
    assert client.post("/search/click", headers=riya, json={"token": tok, "pos": 5}).status_code == 400              # not shown there
    for _ in range(3): assert client.post("/search/click", headers=riya, json={"token": tok, "pos": 1}).json() == {"ok": True}
    with SessionLocal() as db:
        v = db.get(M.KV, (S.NS, S.qkey("kovai"))).value
        assert list(v["c"]) == ["people:usr_y"] and v["c"]["people:usr_y"] == round(__import__("math").log2(3), 3)   # once a day
        assert "kovai" not in str(v) and "usr_riya" not in str(v)
        db.query(M.KV).filter(M.KV.ns.in_([S.NS, S.SEEN])).delete(synchronize_session=False); db.commit()
    from tests.conftest import login
    assert client.post("/search/click", headers=login(client, "u2@demo.vibeloop.app"), json={"token": tok, "pos": 1}).status_code == 400   # someone else's token


def test_sweep_runs():
    with SessionLocal() as db: assert S.sweep(db) >= 0


def test_search_still_answers_with_the_switch_on(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "ai_search", True)
    r = client.get("/search/v3?q=riya", headers=riya); assert r.status_code == 200 and "results" in r.json()
