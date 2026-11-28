"""#302: wrapped-up groups are purged tempGroupsDays after closing, via the retention job (dry-run counts them)."""
from sqlalchemy import select, func
from app.db import SessionLocal
from app import models as M
from tests.test_addons_b7 import group_conv

def _age(cid, days):
    db = SessionLocal(); c = db.get(M.Conv, cid); st = {k: dict(v) if isinstance(v, dict) else v for k, v in c.state.items()}
    st["_g"]["closedAt"] = M.now_ms() - days * 86400_000; c.state = st; db.commit(); db.close()

def _msgs(cid):
    db = SessionLocal(); n = db.scalar(select(func.count()).select_from(M.ChatMsg).where(M.ChatMsg.conv_id == cid)); db.close(); return n

def test_purge_after_window(client, riya, admin):
    old, _ = group_conv(client, riya); fresh, _ = group_conv(client, riya)
    for cid in (old, fresh):
        client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "bye"}); client.post(f"/conv/{cid}/close", headers=riya)
    _age(old, 31); _age(fresh, 5)
    assert _msgs(old) > 0
    dry = client.post("/admin/retention/run", headers=admin).json()
    assert dry["wouldDelete"]["tempGroups"] >= 1 and _msgs(old) > 0
    real = client.post("/admin/retention/run?dryRun=false", headers=admin).json()
    assert real["deleted"]["tempGroups"] >= 1
    assert _msgs(old) == 0 and _msgs(fresh) > 0
    db = SessionLocal(); assert db.get(M.Conv, old).state["_g"]["purgedAt"]; db.close()
    assert client.post("/admin/retention/run?dryRun=false", headers=admin).json()["deleted"]["tempGroups"] == 0   # idempotent

def test_policy_says_enforced(client, admin):
    m = client.get("/admin/retention/policy", headers=admin).json()["modules"]
    assert m["tempGroupsDays"]["enforced"] is True and m["leadFormsDays"]["enforced"] is False
