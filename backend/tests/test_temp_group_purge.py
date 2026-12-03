"""#302: wrapped-up groups are purged tempGroupsDays after closing, via the retention job (dry-run counts them)."""
from sqlalchemy import select, func
from app.db import SessionLocal
from app import models as M
from tests.test_addons_b7 import group_conv

def _age(cid, days):
    db = SessionLocal(); c = db.get(M.Conv, cid); st = {k: dict(v) if isinstance(v, dict) else v for k, v in c.state.items()}
    st["_g"]["closedAt"] = M.now_ms() - days * 86400_000; c.state = st; db.commit(); db.close()

def _set_earlier(days):
    """As if staff had set the period that long ago."""
    with SessionLocal() as db: r = db.get(M.KV, ("privacy", "retention")); r.value = {**r.value, "tempGroupsSet": M.now_ms() - days * 86400_000}; db.commit()

def _msgs(cid):
    db = SessionLocal(); n = db.scalar(select(func.count()).select_from(M.ChatMsg).where(M.ChatMsg.conv_id == cid)); db.close(); return n

def test_purge_after_window(client, riya, admin):
    old, _ = group_conv(client, riya); fresh, _ = group_conv(client, riya)
    for cid in (old, fresh):
        client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "bye"}); client.post(f"/conv/{cid}/close", headers=riya)
    _age(old, 31); _age(fresh, 5)
    assert _msgs(old) > 0
    assert client.put("/admin/retention/policy", headers=admin, json={"tempGroupsDays": 30}).json()["tempGroupsDays"] == 30
    assert client.post("/admin/retention/run", headers=admin).json()["wouldDelete"]["tempGroups"] == 0; _set_earlier(31)      # everybody gets the whole period first
    dry = client.post("/admin/retention/run", headers=admin).json()
    assert dry["wouldDelete"]["tempGroups"] >= 1 and _msgs(old) > 0
    real = client.post("/admin/retention/run?dryRun=false", headers=admin).json()
    assert real["deleted"]["tempGroups"] >= 1
    assert _msgs(old) == 0 and _msgs(fresh) > 0
    db = SessionLocal(); assert db.get(M.Conv, old).state["_g"]["purgedAt"]; db.close()
    assert client.post("/admin/retention/run?dryRun=false", headers=admin).json()["deleted"]["tempGroups"] == 0   # idempotent

def test_kept_until_staff_set_a_period_and_while_on_hold(client, riya, admin):
    """People are told "The history stays readable", and the released version stored its 30 days without using it."""
    from app.chat_privacy import HOLD_NS
    cid, _ = group_conv(client, riya); client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "bye"}); client.post(f"/conv/{cid}/close", headers=riya); _age(cid, 400); n = _msgs(cid); assert n
    told = lambda: client.get(f"/conv/{cid}/group", headers=riya).json()["historyDays"]      # noqa: E731
    purge = lambda: client.post("/admin/retention/run?dryRun=false", headers=admin).json()["deleted"]["tempGroups"]      # noqa: E731
    assert purge() == 0 and _msgs(cid) == n                                                             # nothing saved
    assert told() == 0
    with SessionLocal() as db: db.merge(M.KV(ns="privacy", key="retention", value={"tempGroupsDays": 30, "scheduled": True})); db.commit()
    assert purge() == 0 and _msgs(cid) == n                                                             # saved by the released version
    client.put("/admin/retention/policy", headers=admin, json={"searchHistoryDays": 90}); assert purge() == 0      # another setting saved since
    with SessionLocal() as db: db.merge(M.KV(ns=HOLD_NS, key=cid, value={"kind": "legal"})); db.commit()
    client.put("/admin/retention/policy", headers=admin, json={"tempGroupsDays": 30}); _set_earlier(31); assert purge() == 0 and _msgs(cid) == n and told() == 30
    with SessionLocal() as db: db.delete(db.get(M.KV, (HOLD_NS, cid))); db.commit()
    client.put("/admin/retention/policy", headers=admin, json={"tempGroupsDays": 40}); assert purge() == 0      # another period: counted again
    _set_earlier(41); client.put("/admin/retention/policy", headers=admin, json={"tempGroupsDays": 40}); assert purge() == 1 and _msgs(cid) == 0      # the same one saved again isn't
