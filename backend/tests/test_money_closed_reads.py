"""A money switch nobody can read answers with the safe side: stopped, second person, KYC. Without a database where it can be; the doors with one."""
from types import SimpleNamespace as N
import pytest
from app import deferral as D, makerchecker as MC, models as M, payouts as P, pay_orders as PO, v2common as V
from app.db import SessionLocal

ODD = ["false", "true", 0, 1, None, [], {}, 2.5]
def row(v): return N(get=lambda *a, **k: N(value=v), scalar=lambda q: v)
NONE = N(get=lambda *a, **k: None, scalar=lambda q: None)

@pytest.mark.parametrize("v,want", [(None, False), ({"on": False}, False), ({"on": False, "by": "x"}, False), ({"on": True}, True), ({}, True), ("x", True), ([], True), (0, True), (False, True), *[({"on": x}, True) for x in ODD]])
def test_a_stop(v, want): assert V.stopped(v) is want
def test_no_row_is_no_stop(): assert V.kill_on(NONE, "signups") is False; V.payouts_stopped(NONE)
@pytest.mark.parametrize("v", [{"on": True}, {"on": "false"}, {}, "x"])
def test_the_payout_stop(v):
    with pytest.raises(PO.PayError) as e: V.payouts_stopped(row(v))
    assert e.value.status_code == 503

@pytest.mark.parametrize("odd", ODD)
def test_the_second_person_is_asked_when_nobody_can_read_it(odd):
    for k, d in MC.DEFAULTS.items():
        s = MC.settings(row({**MC.DEFAULTS, k: odd}))
        if isinstance(d, bool): assert s[k] is True, k
        elif type(odd) is int: assert s[k] == odd, k
        else: assert s[k] == (d if k == "expiryHours" else 0), k
@pytest.mark.parametrize("v", ["x", [], 5, None])
def test_the_whole_row_unreadable(v):
    s = MC.settings(row(v)); assert s["enabled"] is True and s["payoutAbove"] == s["refundAbove"] == s["adjustmentAbove"] == 0
    assert all(MC.needed(row(v), a, 1) for a in ("adjustment", "refund", "payout_paid", "commission", "credit_line", "tax", "policy"))
def test_missing_is_the_default_and_a_stored_no_is_a_no():
    assert MC.settings(NONE) == MC.settings(row({})) == MC.DEFAULTS and MC.settings(row({"enabled": False}))["enabled"] is False and MC.settings(row({"payoutAbove": 500}))["payoutAbove"] == 500
    assert MC.settings(row({"payoutAbove": -1}))["payoutAbove"] == 0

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
    assert client.get("/chats", headers=riya).status_code == 503
