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


def test_the_second_look(client, admin, riya, monkeypatch, tmp_path):
    """answerSorter: off, stopped, no files, busy or broken: nothing changes. With its files: only the first posts change places among themselves."""
    import fcntl, os, sys
    from app import ai_stop, rji_models, realtime
    from app.db import SessionLocal
    out = {"results": [{"type": "posts", "title": "bus"}, {"type": "people", "title": "p"}, {"type": "posts", "title": "best dosa"}, {"type": "posts", "title": "dosa"}]}
    assert BASE["features"]["answerSorter"] is False and client.put("/admin/search/meaning", headers=riya, json={"sorterMost": 5}).status_code == 403
    assert client.put("/admin/search/meaning", headers=admin, json={"sorterMost": 1}).status_code == 422
    a = client.get("/admin/search/meaning", headers=admin).json(); assert a["sorterReady"] is False and a["sorterWaits"].startswith("Waits for its files")
    exe = tmp_path / "py"; m = tmp_path / "m"; m.mkdir(); seen = tmp_path / "seen"
    exe.write_text(f"#!{sys.executable}\nimport json,sys,os\nd=json.loads(sys.stdin.read()); open({str(seen)!r},'w').write(' '.join(sorted(os.environ))); print(json.dumps([len(x) if 'dosa' in x else 0 for x in d['texts']]))"); exe.chmod(0o755)
    a = client.put("/admin/search/meaning", headers=admin, json={"sorterBin": str(exe), "sorterModel": str(m)}).json(); assert a["sorterReady"] is False and "config.json" in a["sorterWaits"]
    (m / "config.json").write_text("{}"); a = client.get("/admin/search/meaning", headers=admin).json(); assert a["sorterReady"] is True and a["sorterWaits"] == "" and a["ready"] is False
    monkeypatch.setenv("SECRET_FOR_TEST", "x"); on = {"answerSorter"}; monkeypatch.setattr(realtime, "feature", lambda db, u, k: k in on)
    with SessionLocal() as db:
        row = next(x for x in rji_models.others(db) if x["id"] == "bge-reranker-v2-m3"); assert row["ready"] is True and not row["waits"]
        titles = lambda: [x["title"] for x in ms.rerank(db, None, "dosa", out)["results"]]
        assert titles() == ["best dosa", "p", "dosa", "bus"] and "SECRET_FOR_TEST" not in seen.read_text()
        monkeypatch.setattr(ms, "config", lambda db, real=ms.config: {**real(db), "sorterMost": 2}); assert titles() == ["best dosa", "p", "bus", "dosa"]      # only the first two are read
        one = {"results": out["results"][:2]}; assert ms.rerank(db, None, "dosa", one) is one and ms.rerank(db, None, "dosa", {}) == {}
        from app.render import media_dir
        with open(os.path.join(media_dir(), ".answer_sorter.lock"), "a") as f: fcntl.flock(f, fcntl.LOCK_EX); assert ms.rerank(db, None, "dosa", out) is out      # somebody else has it
        monkeypatch.setattr(ai_stop, "stopped", lambda db: True); assert ms.rerank(db, None, "dosa", out) is out
        monkeypatch.setattr(ai_stop, "stopped", lambda db: False); exe.write_text(f"#!{sys.executable}\nprint('[1]')"); assert ms.rerank(db, None, "dosa", out) is out      # a wrong answer
        on.clear(); assert ms.rerank(db, None, "dosa", out) is out
