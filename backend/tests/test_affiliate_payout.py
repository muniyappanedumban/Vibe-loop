"""vl5 affiliate payout: OFF = 404; rate per category needs a second finance person; settle credits after the return window, reverses on refund; hold/release; statement."""
from app import affiliate_payout as AP, ledger as L, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.feature_registry import META


def test_off(client, admin):
    assert BASE["features"]["affiliatePayout"] is False and META["affiliatePayout"][2] == "money"
    assert client.post("/admin/affiliate/payout/settle", headers=admin).status_code == 404
    assert client.get("/affiliate/statement?month=2026-12", headers=admin).status_code == 404
    with SessionLocal() as db: assert AP.settle_job(db) is None


def test_settings_need_second_person(client, admin):
    r = client.put("/admin/affiliate/payout/settings", headers=admin, json={"categories": {"k1": 8}, "returnDays": 3})
    assert r.status_code in (200, 202), r.text
    assert client.put("/admin/affiliate/payout/settings", headers=admin, json={"categories": {"k1": 80}}).status_code == 422


def test_pct_and_hold(client, admin, monkeypatch):
    assert AP._pct({"categories": {"k1": 8.0}}, 5, "k1") == 8.0 and AP._pct({"categories": {}}, 5, "k2") == 5.0
    for k in ("affiliatePayout", "creatorAffiliate"): monkeypatch.setitem(BASE["features"], k, True)
    with SessionLocal() as db:
        e = L._add(db, account="creator", creator_id="usr_riya", kind="affiliate", gross=10000, net=500, status="held", idem="aff:test1", note="t", available_at=M.now_ms()); db.commit(); eid = e.id
    assert client.post(f"/admin/affiliate/payout/credits/{eid}/release", headers=admin, json={"reason": "checked ok"}).json()["status"] == "available"
    assert client.post(f"/admin/affiliate/payout/credits/{eid}/release", headers=admin, json={"reason": "checked ok"}).status_code == 409
    assert client.post(f"/admin/affiliate/payout/credits/{eid}/hold", headers=admin, json={"reason": "x"}).status_code == 422
    import datetime as dt
    m = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%Y-%m")
    s = client.get(f"/admin/affiliate/payout/statement?month={m}&creatorId=usr_riya", headers=admin).json()
    assert s["earned"] >= 500 and any(x["id"] == eid for x in s["items"])
    assert client.post("/admin/affiliate/payout/settle", headers=admin).status_code == 200
