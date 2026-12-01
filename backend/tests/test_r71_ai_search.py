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


def test_clicks_off_then_on_counted_once_a_day_without_ids(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    body = {"q": "Kovai", "type": "people", "id": "usr_x", "pos": 3}
    assert client.post("/search/click", headers=riya, json=body).json() == {"ok": False}
    with SessionLocal() as db: assert db.get(M.KV, (S.NS, S.qkey("kovai"))) is None
    monkeypatch.setitem(BASE["features"], "ai_search", True)
    for _ in range(3): assert client.post("/search/click", headers=riya, json=body).json() == {"ok": True}
    with SessionLocal() as db:
        v = db.get(M.KV, (S.NS, S.qkey("kovai"))).value
        assert v["q"] == "kovai" and list(v["c"]) == ["people:usr_x"] and v["c"]["people:usr_x"] == round(__import__("math").log2(5), 3)
        assert "usr_riya" not in str(v) and not any("usr_riya" in r.key for r in db.query(M.KV).filter(M.KV.ns == S.SEEN))
        db.query(M.KV).filter(M.KV.ns.in_([S.NS, S.SEEN])).delete(synchronize_session=False); db.commit()


def test_search_still_answers_with_the_switch_on(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "ai_search", True)
    r = client.get("/search/v3?q=riya", headers=riya); assert r.status_code == 200 and "results" in r.json()
