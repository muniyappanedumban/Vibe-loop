"""A money switch nobody can read answers with the safe side: stopped, second person, KYC. Without a database where it can be; the doors with one."""
from types import SimpleNamespace as N
import pytest
from app import deferral as D, makerchecker as MC, models as M, payouts as P, pay_orders as PO, v2common as V
from app.db import SessionLocal

ODD = ["false", "true", 0, 1, None, [], {}, 2.5]
def row(v): return N(get=lambda *a, **k: N(value=v), execute=lambda q: N(first=lambda: ("k", v)))
NONE = N(get=lambda *a, **k: None, execute=lambda q: N(first=lambda: None))

@pytest.mark.parametrize("v,want", [(None, True), ({"on": False}, False), ({"on": False, "by": "x"}, False), ({"on": True}, True), ({}, True), ("x", True), ([], True), (0, True), (False, True), *[({"on": x}, True) for x in ODD]])
def test_a_stop(v, want): assert V.stopped(v) is want
def test_no_row_is_no_stop(): assert V.kill_on(NONE, "signups") is False; V.payouts_stopped(NONE)
@pytest.mark.parametrize("v", [{"on": True}, {"on": "false"}, {}, "x", None])
def test_the_payout_stop(v):
    with pytest.raises(PO.PayError) as e: V.payouts_stopped(row(v))
    assert e.value.status_code == 503

@pytest.mark.parametrize("odd", ODD)
def test_the_second_person_is_asked_when_nobody_can_read_it(odd):
    for k, d in MC.DEFAULTS.items():
        s = MC.settings(row({**MC.DEFAULTS, k: odd}))
        if isinstance(d, bool): assert s[k] is True, k
        elif k == "expiryHours": assert s[k] == (odd if odd == 1 and type(odd) is int else d), k
        elif type(odd) is int: assert s[k] == odd, k
        else: assert s[k] == 0, k
@pytest.mark.parametrize("v", ["x", [], 5, None])
def test_the_whole_row_unreadable(v):
    s = MC.settings(row(v)); assert s["enabled"] is True and s["payoutAbove"] == s["refundAbove"] == s["adjustmentAbove"] == 0
    assert all(MC.needed(row(v), a, 1) for a in ("adjustment", "refund", "payout_paid", "commission", "credit_line", "tax", "policy"))
def test_missing_is_the_default_and_a_stored_no_is_a_no():
    assert MC.settings(NONE) == MC.settings(row({})) == MC.DEFAULTS and MC.settings(row({"enabled": False}))["enabled"] is False and MC.settings(row({"payoutAbove": 500}))["payoutAbove"] == 500
    assert MC.settings(row({"payoutAbove": -1}))["payoutAbove"] == 0

@pytest.mark.parametrize("h,want", [(0, 72), (-1, 72), (721, 72), (1, 1), (720, 720)])
def test_how_long_a_request_lives(h, want): assert MC.settings(row({"expiryHours": h}))["expiryHours"] == want

@pytest.mark.parametrize("v,want", [({}, True), ({"required": True}, True), ({"required": False}, False), *[({"required": x}, True) for x in ODD], ("x", True), ([], True), (None, True)])
def test_kyc(v, want): assert P.kyc_settings(row(v))["required"] is want
def test_kyc_without_a_row(): assert P.kyc_settings(NONE)["required"] is True
@pytest.mark.parametrize("v,want", [({}, True), ({"enabled": False}, False), ({"enabled": True}, True), *[({"enabled": x}, True) for x in ODD], ("x", True), (None, True)])
def test_deferral(v, want): assert D.on(row(v)) is want
@pytest.mark.parametrize("v,want", [({"on": True}, True), ({"on": False}, False), ({}, False), ("x", False), (None, False), *[({"on": x}, False) for x in ODD]])
def test_asking_the_live_gateway(v, want): assert PO.live_on(row(v)) is want

# ---- the doors
@pytest.mark.parametrize("bad", [{}, {"on": "false"}, {"on": 0}, {"on": None}, {"other": True}])
def test_staff_cant_store_a_stop_nobody_can_read(client, admin, bad):
    with SessionLocal() as db: before = db.get(M.KV, ("kill", "payouts")).value
    assert client.put("/admin/kv/kill/payouts", headers=admin, json=bad).status_code == 400
    with SessionLocal() as db: assert db.get(M.KV, ("kill", "payouts")).value == before
def test_taking_an_unreadable_stop_off_needs_the_second_person(client, admin):
    from tests.test_stop_off import pressers
    h = pressers(client)
    with SessionLocal() as db: db.merge(M.KV(ns="kill", key="payouts", value={"on": "x"})); db.commit()
    assert client.put("/admin/kv/kill/payouts", headers=h, json={"on": False}).status_code == 202
    with SessionLocal() as db: assert db.get(M.KV, ("kill", "payouts")).value == {"on": "x"}
    assert client.put("/admin/kv/kill/payouts", headers=h, json={"on": True}).status_code == 200
def test_a_payout_is_refused_while_the_stop_cant_be_read(client, riya):
    with SessionLocal() as db: db.merge(M.KV(ns="kill", key="payouts", value={"on": "x"})); db.commit()
    assert client.post("/payouts", headers=riya, json={"amount": 500, "approvalToken": "x" * 40}).status_code in (503, 422)
def test_the_middleware_stops_what_it_cant_read(client, riya):
    with SessionLocal() as db: db.merge(M.KV(ns="kill", key="chat", value={"on": 1})); db.commit()
    assert client.get("/conv", headers=riya).status_code == 503

def null(key):
    from sqlalchemy import text
    with SessionLocal() as db: db.execute(text("UPDATE kv SET value = 'null' WHERE ns = 'kill' AND key = :k"), {"k": key}); db.commit()
def test_a_stored_null_is_a_stop_for_every_reader(client, riya, admin):
    for k in ("payouts", "publishing", "signups", "chat"): null(k)
    with SessionLocal() as db:
        assert V.kill_on(db, "signups") is True
        with pytest.raises(PO.PayError): V.payouts_stopped(db)
    assert client.post("/payouts", headers=riya, json={"amount": 500, "approvalToken": "x" * 40}).status_code in (503, 422)
    assert client.get("/conv", headers=riya).status_code == 503
    from app import main
    with SessionLocal() as db: assert main.kv_get("kill", None, db)["publishing"] is None
def test_whoever_repairs_the_second_persons_setting(client, admin):
    """One finance person may repair the row to "on" alone. Switching it off, or raising a limit, needs the other one, as always."""
    with SessionLocal() as db: db.merge(M.KV(ns="money", key="makerchecker", value={"enabled": "x", "payoutAbove": "y"})); db.commit()
    assert client.put("/admin/approvals/settings", headers=admin, json={"enabled": True, "payoutAbove": 0}).status_code == 200
    with SessionLocal() as db: v = db.get(M.KV, ("money", "makerchecker")).value; assert v["enabled"] is True and v["payoutAbove"] == 0
    assert client.put("/admin/approvals/settings", headers=admin, json={"enabled": False}).status_code == 202
def doors(client, riya):
    """The same three requests each time; what is looked at is only whether a stop answered."""
    import uuid
    n = uuid.uuid4().hex[:8]
    r = {"signups": client.post("/auth/register", json={"email": f"{n}@example.com", "birthDate": "1995-01-01", "handle": f"p{n}", "name": "New Person"}),
         "payouts": client.post("/payouts", headers=riya, json={"amount": 500, "approvalToken": "x" * 40}), "chat": client.get("/conv", headers=riya)}
    return {k: x.status_code == 503 and "kill switch" in x.text for k, x in r.items()}, {k: x.status_code for k, x in r.items()}
def test_no_row_at_all_everything_runs(client, riya):
    """The real database: the rows are deleted, not faked. First the same doors with a stop, so that "runs" isn't another refusal."""
    for k in ("signups", "payouts", "chat"):
        with SessionLocal() as db: db.merge(M.KV(ns="kill", key=k, value={"on": True})); db.commit()
    stop, codes = doors(client, riya); assert stop == {"signups": True, "payouts": True, "chat": True}, codes
    with SessionLocal() as db:
        for k in db.query(M.KV).filter_by(ns="kill"): db.delete(k)
        db.commit()
    with SessionLocal() as db:
        assert db.query(M.KV).filter_by(ns="kill").count() == 0
        assert not any(V.kill_on(db, k) for k in ("signups", "payouts", "chat", "publishing", "social", "otp")); V.payouts_stopped(db)
    stop, codes = doors(client, riya); assert stop == {"signups": False, "payouts": False, "chat": False}, codes
    assert codes["chat"] == 200 and codes["signups"] == 200, codes
