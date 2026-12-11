"""Glow gaps L1617 (Loop vs previous Loop, features.loopCompare OFF) and L1613 (a failed Loop goes into the owner's private Learning
Archive when archived, features.learningArchive OFF, needs creatorMemory)."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal

RIYA = "usr_riya"


def _loop(title: str, opened: int, kinds: list[str]) -> str:
    with SessionLocal() as db:
        l = M.Loop(owner_id=RIYA, title=title, template="t", opened_at=opened, window_hours=100_000, min_score=70)
        db.add(l); db.flush()
        for i, k in enumerate(kinds):
            db.add(M.Reaction(loop_id=l.id, member_id=f"m{i}", version="A", kind=k, text="this part works well for me", at=opened + 1000))
        db.commit(); return l.id


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    return lambda *ks: [monkeypatch.setitem(BASE["features"], k, True) for k in ks]


def test_vs_previous_is_off_then_owner_only_and_counts_only(client, riya, admin, on):
    t = M.now_ms()
    first = _loop("learn first", t - 10_000_000, ["skip", "skip", "work", "share"])
    second = _loop("learn second", t - 5_000_000, ["share", "share", "forme", "share"])
    assert client.get(f"/loops/{second}/vs-previous", headers=riya).status_code == 404                # OFF
    on("loopCompare")
    got = client.get(f"/loops/{second}/vs-previous", headers=riya).json()
    assert got["loop"]["id"] == second and got["previous"]["id"] == first
    assert got["loop"]["kinds"]["share"] == 3 and got["previous"]["kinds"]["skip"] == 2
    assert got["scoreChange"] == got["loop"]["score"] - got["previous"]["score"] and got["scoreChange"] > 0
    assert "m0" not in str(got)                                                                         # never who reacted
    assert client.get(f"/loops/{second}/vs-previous", headers=admin).status_code == 404               # nobody else's Loop


def test_archiving_a_failed_loop_puts_it_in_the_owners_memory_once(client, riya, on):
    bad = _loop("learn failed idea", M.now_ms() - 1_000_000, ["skip", "skip", "work", "skip"])
    assert client.patch(f"/loops/{bad}", headers=riya, json={"status": "archived"}).status_code == 200   # OFF: archived, nothing added
    on("creatorTools", "creatorMemory")
    assert not [x for x in client.get("/me/creator-memory", headers=riya).json()["items"] if x.get("loopId") == bad]
    on("learningArchive")
    client.patch(f"/loops/{bad}", headers=riya, json={"status": "testing"})
    assert client.patch(f"/loops/{bad}", headers=riya, json={"status": "archived"}).status_code == 200
    client.patch(f"/loops/{bad}", headers=riya, json={"status": "archived"})                           # again: still once
    mine = [x for x in client.get("/me/creator-memory?kind=failed", headers=riya).json()["items"] if x.get("loopId") == bad]
    assert len(mine) == 1 and mine[0]["text"] == "learn failed idea" and "chose Skip" in mine[0]["reason"]


def test_a_loop_that_passed_is_not_archived_as_failed(client, riya, on):
    on("creatorTools", "creatorMemory", "learningArchive")
    good = _loop("learn good idea", M.now_ms() - 1_000_000, ["share", "share", "forme", "share"])
    assert client.patch(f"/loops/{good}", headers=riya, json={"status": "archived"}).status_code == 200
    assert not [x for x in client.get("/me/creator-memory", headers=riya).json()["items"] if x.get("loopId") == good]
