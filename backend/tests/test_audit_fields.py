"""auditFields (booking27 A3): role, before, after, record, second person's request and source as fields of their own, filled by themselves; never a secret; append-only."""
import csv, io
import pytest
from sqlalchemy import select
from app import audit_chain as AC, audit_fields as AF, models as M, security as S
from app.config_resolver import BASE
from app.db import SessionLocal

@pytest.fixture
def plus(monkeypatch, client):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], AF.SWITCH, True); cache.clear(); yield monkeypatch
    cache.clear()

def last(db, action): return db.scalar(select(M.Audit).where(M.Audit.action == action).order_by(M.Audit.id.desc()).limit(1))
LIMIT = {"quoteMinutes": 41}

def test_off_a_line_is_as_before(client, admin):
    client.put("/admin/money/recon/settings", headers=admin, json={"hourUtc": 20})
    with SessionLocal() as db: assert last(db, "recon.settings").more is None
    assert "more" not in client.get("/admin/audit?limit=1", headers=admin).json()[0] and client.get("/admin/audit.csv?limit=1", headers=admin).text.splitlines()[0] == "id,at_ms,actor,action,detail"

def test_a_change_of_a_setting_shows_what_it_was_and_became(client, admin, plus):
    client.put("/admin/money/recon/settings", headers=admin, json={"hourUtc": 19}); r = client.put("/admin/money/recon/settings", headers={**admin, "X-Request-ID": "req-audit-0001"}, json={"hourUtc": 22}); assert r.status_code == 200
    x = next(a for a in client.get("/admin/audit?q=recon.settings", headers=admin).json()); m = x["more"]; assert m["before"]["money.recon.hourUtc"] == 19 and m["after"]["money.recon.hourUtc"] == 22 and m["ref"] == "money.recon" and m["role"] == "owner"
    assert m["request"].startswith("PUT /admin/money/recon/settings") and m["request"].endswith(r.headers["X-Request-ID"]) and "approval" not in m
    assert x["id"] in [a["id"] for a in client.get("/admin/audit?ref=money.recon&role=owner", headers=admin).json()] and client.get("/admin/audit?ref=money.recon&role=support", headers=admin).json() == []
    rows = list(csv.DictReader(io.StringIO(client.get("/admin/audit.csv?ref=money.recon", headers=admin).text))); assert rows[0]["role"] == "owner" and '"money.recon.hourUtc": 22' in rows[0]["after"]

def test_no_secret_and_no_name_is_kept(client, plus):
    assert AF._safe("apiKey", "abc") == "changed" and AF._safe("vpa", "a@b") == "changed" and AF._safe("x", "me@home.in") == "changed" and AF._safe("x", "9876543210") == "changed" and AF._safe("x", {"holderName": "Riya", "on": True, "n": 5}) == {"holderName": "changed", "on": True, "n": 5}
    with SessionLocal() as db:
        t = S.SOURCE.set("PUT /admin/x r1")
        try:
            db.merge(M.KV(ns="integrations", key="t_af", value={"keySecret": "s3cret"})); db.merge(M.KV(ns="money", key="t_af", value={"upiId": "loop@bank", "on": True})); S.audit(db, "anu", "t.af", "two things"); db.flush(); m = last(db, "t.af").more
        finally: S.SOURCE.reset(t)
        assert "s3cret" not in str(m) and "loop@bank" not in str(m) and m["after"] == {"money.t_af.upiId": "changed", "money.t_af.on": True} and m["before"] == {"money.t_af.upiId": "changed", "money.t_af.on": None} or m["before"]["money.t_af.upiId"] is None; db.rollback()

def test_a_state_and_the_second_persons_request_are_kept_also_when_flushed_before(client, plus):
    with SessionLocal() as db:
        o = M.Order(user_id="u1", kind="service", ref_id="", amount=500, provider="payu", status="created"); db.add(o); db.commit(); oid = o.id
        t, p = S.SOURCE.set("POST /admin/y r2"), S.APPROVAL.set("apq_12345678")
        try: o.status = "failed"; db.flush(); S.audit(db, "nobody", "t.state", f"{oid} closed"); db.flush(); m = last(db, "t.state").more; S.audit(db, "nobody", "t.none", "nothing changed"); db.flush(); n = last(db, "t.none").more
        finally: S.SOURCE.reset(t); S.APPROVAL.reset(p)
        assert (m["before"], m["after"], m["ref"], m["approval"], m["role"]) == ({"status": "created"}, {"status": "failed"}, oid, "apq_12345678", "system") and "after" not in n; db.rollback()
        S.audit(db, "job:x", "t.job", "by itself"); db.flush(); assert last(db, "t.job").more is None; db.rollback()      # not staff's doing

def test_the_seal_covers_the_fields_and_old_seals_stay_good():
    a, b = M.Audit(id=1, at=1, actor="a", action="b", detail="c"), M.Audit(id=1, at=1, actor="a", action="b", detail="c", more={"role": "owner"})
    import hashlib, hmac
    old = hmac.new(AC._key(), b"", hashlib.sha256); old.update("\x1e1\x1f1\x1fa\x1fb\x1fc".encode()); assert AC._digest("", [a]) == old.hexdigest() != AC._digest("", [b])
