"""meaningSearch: OFF changes nothing; ON without an engine changes nothing; ON with an engine re-orders post rows only."""
from app.config_resolver import BASE
from app import meaning_search as ms


def test_rerank(client, monkeypatch, tmp_path):
    from app.db import SessionLocal
    db = SessionLocal()
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    out = {"results": [{"type": "posts", "title": "a"}, {"type": "people", "title": "p"}, {"type": "posts", "title": "b"}]}
    assert ms.rerank(db, None, "q", out) is out                                  # off
    monkeypatch.setitem(BASE["features"], "meaningSearch", True)
    from app import realtime; monkeypatch.setattr(realtime, "feature", lambda db, u, k: True)
    assert ms.rerank(db, None, "q", out) is out                                  # no engine
    b = tmp_path / "py"; m = tmp_path / "m"; b.write_text("x"); m.mkdir()
    monkeypatch.setattr(ms, "config", lambda db: {**ms.DEFAULTS, "bin": str(b), "model": str(m), "weight": 1.0})
    monkeypatch.setattr(ms, "scores", lambda cfg, q, t: [0.1, 0.9])
    r = ms.rerank(db, None, "q", out)["results"]
    assert [x["title"] for x in r] == ["b", "p", "a"]
    monkeypatch.setattr(ms, "scores", lambda *a: (_ for _ in ()).throw(RuntimeError()))
    assert ms.rerank(db, None, "q", out) is out                                  # failure: unchanged


def test_admin(client, admin):
    r = client.put("/admin/search/meaning", headers=admin, json={"weight": 0.5})
    assert r.status_code == 200 and r.json()["weight"] == 0.5 and r.json()["ready"] is False
