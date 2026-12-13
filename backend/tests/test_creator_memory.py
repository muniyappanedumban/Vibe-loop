"""L1645/1647/1651: what worked, failed ideas with their reason, and a never-repeat flag that idea-check brings back (features.creatorMemory, OFF)."""
import pytest
from app.config_resolver import BASE
from app.cache import cache


@pytest.fixture
def on(monkeypatch):
    for k in ("creatorTools", "creatorMemory"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); yield; cache.clear()


def test_off_by_default(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "creatorTools", True); cache.clear()
    assert client.get("/me/creator-memory", headers=riya).status_code == 404
    assert "neverRepeat" not in client.post("/me/idea-check", headers=riya, json={"text": "a long unboxing video of a phone"}).json()


def test_worked_failed_and_never_repeat(client, riya, admin, on):
    assert client.post("/me/creator-memory", headers=riya, json={"kind": "failed", "text": "long unboxing video of a phone"}).status_code == 400      # a reason is kept
    assert client.post("/me/creator-memory", headers=riya, json={"kind": "maybe", "text": "x" * 10}).status_code == 400
    bad = client.post("/me/creator-memory", headers=riya, json={"kind": "failed", "text": "long unboxing video of a phone", "reason": "people left after ten seconds", "neverRepeat": True}).json()
    good = client.post("/me/creator-memory", headers=riya, json={"kind": "worked", "text": "short tips in Tamil", "neverRepeat": True}).json()
    assert bad["neverRepeat"] is True and good["neverRepeat"] is False      # only a failed idea can be marked never-repeat
    assert [x["id"] for x in client.get("/me/creator-memory?kind=failed", headers=riya).json()["items"]] == [bad["id"]]
    warn = client.post("/me/idea-check", headers=riya, json={"text": "an unboxing video of my new phone, long"}).json()["neverRepeat"]
    assert [w["id"] for w in warn] == [bad["id"]] and warn[0]["reason"] == "people left after ten seconds"
    assert client.get("/me/creator-memory", headers=admin).json()["items"] == []      # private to the person


def test_deleting_works_with_the_switch_off(client, riya, on, monkeypatch):
    m = client.post("/me/creator-memory", headers=riya, json={"kind": "worked", "text": "morning posts did well"}).json()
    monkeypatch.setitem(BASE["features"], "creatorMemory", False); cache.clear()
    gone = client.delete(f"/me/creator-memory/{m['id']}", headers=riya)
    assert gone.status_code == 200
    gone = client.delete(f"/me/creator-memory/{m['id']}", headers=riya)
    assert gone.status_code == 404


def test_a_try_out_is_neither_boosted_nor_sold_early(client, riya, monkeypatch):
    import pytest
    from fastapi import HTTPException
    from app import early_access as EA, models as M, spark_boost as SB
    from app.db import SessionLocal
    from app.routes_creator_tools import _put
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "a try-out", "audience": "public"}).json()["id"]
    with SessionLocal() as db: SB._target(db, "post", pid, "usr_riya"); _put(db, f"exp:{pid}", {"on": True}); db.commit()
    with SessionLocal() as db:
        with pytest.raises(HTTPException) as e: SB._target(db, "post", pid, "usr_riya")
        assert "try-out" in e.value.detail
        monkeypatch.setattr(EA, "_on", lambda *a: True); monkeypatch.setattr(EA, "settings", lambda db: {"maxHours": 48, "pricePaise": 900}); monkeypatch.setattr("app.monetize_eligibility.eligible", lambda *a: True)
        with pytest.raises(HTTPException) as e: EA.set_window(pid, EA.WindowIn(hours=2), db.get(M.User, "usr_riya"), db)
        assert "try-out" in e.value.detail
