"""HGV2-22 service credits: packs top up only after a verified payment, small services paid with credits, reserve/capture/
release, freeze, staff adjust, cap, no transfer or cash-out."""
import pytest
from app.db import SessionLocal
from app import service_credits as SC
pytestmark = pytest.mark.usefixtures("dated")   # quotes are for adults (price_book.adults_only, Mac line); the seed's people have no date of birth


@pytest.fixture()
def sandbox(monkeypatch):
    import app.sandbox as S
    monkeypatch.setattr(S, "SANDBOX_MONEY", True)
    return S

def buy_pack(client, h, code="credit_packs.basic_package", pay=True):
    q = client.post("/pricing/quote", headers=h, json={"items": [{"code": code}]}).json()
    r = client.post(f"/pricing/quotes/{q['id']}/confirm", headers=h, json={}).json()
    if pay: client.post(r["payUrl"][r["payUrl"].index("/sandbox/"):], data={"result": "paid"})
    return r


def test_pack_credits_only_after_payment(client, riya, sandbox):
    buy_pack(client, riya, pay=False)
    assert client.get("/me/service-credits", headers=riya).json()["available"] == 0
    buy_pack(client, riya)
    c = client.get("/me/service-credits", headers=riya).json()
    assert c["available"] == 2500 and c["reserved"] == 0 and c["entries"][0]["kind"] == "topup"


def test_pay_small_service_with_credits(client, riya, sandbox):
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "jobs.individual_job_posting"}]}).json()
    assert q["payWithCredits"] and not q["payDirect"]
    assert client.post(f"/pricing/quotes/{q['id']}/pay-credits", headers=riya).status_code == 402  # no credits yet
    buy_pack(client, riya)
    r = client.post(f"/pricing/quotes/{q['id']}/pay-credits", headers=riya).json()
    assert r["status"] == "paid" and r["provider"] == "credits" and r["available"] == 2000
    assert client.post(f"/pricing/quotes/{q['id']}/pay-credits", headers=riya).status_code == 409  # once
    rc = client.get(f"/me/service-orders/{r['orderId']}/receipt", headers=riya).json()
    assert rc["lines"][0]["status"] == "paid" and rc["total"] == 500
    p = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "credit_packs.mini_package"}]}).json()
    assert not p["payWithCredits"] and client.post(f"/pricing/quotes/{p['id']}/pay-credits", headers=riya).status_code == 400


def test_reserve_capture_release(client, riya, sandbox):
    buy_pack(client, riya)
    with SessionLocal() as db:
        SC.reserve(db, "usr_riya", 900, "job:1"); SC.reserve(db, "usr_riya", 500, "job:2"); db.commit()
        assert SC.balance(db, "usr_riya") == {"available": 1100, "reserved": 1400}
        SC.capture(db, "usr_riya", "job:1"); SC.release(db, "usr_riya", "job:2"); db.commit()
        assert SC.balance(db, "usr_riya") == {"available": 1600, "reserved": 0}
        assert SC.release(db, "usr_riya", "job:1") is None and SC.capture(db, "usr_riya", "job:2") is None  # settled holds stay settled
        with pytest.raises(Exception): SC.reserve(db, "usr_riya", 5000, "job:3")
        db.rollback()


def test_freeze_and_admin(client, riya, admin, sandbox):
    buy_pack(client, riya)
    assert client.post("/admin/service-credits/usr_riya/freeze", headers=riya, json={"reason": "abuse"}).status_code == 403
    f = client.post("/admin/service-credits/usr_riya/freeze", headers=admin, json={"reason": "chargeback check"}).json()
    assert f["frozen"] and f["freezeReason"] == "chargeback check"
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "jobs.individual_job_posting"}]}).json()
    assert client.post(f"/pricing/quotes/{q['id']}/pay-credits", headers=riya).status_code == 423
    client.post("/admin/service-credits/usr_riya/unfreeze", headers=admin, json={"reason": "cleared"})
    assert client.post(f"/pricing/quotes/{q['id']}/pay-credits", headers=riya).status_code == 200
    a = client.post("/admin/service-credits/usr_riya/adjust", headers=admin, json={"amount": 300, "reason": "goodwill", "key": "t1"}).json()
    assert a["available"] == 2300
    assert client.post("/admin/service-credits/usr_riya/adjust", headers=admin, json={"amount": 300, "reason": "goodwill", "key": "t1"}).status_code == 409
    assert client.post("/admin/service-credits/usr_riya/adjust", headers=admin, json={"amount": -99999, "reason": "oops"}).status_code == 409


def test_cap_and_no_transfer(client, riya, sandbox):
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "credit_packs.enterprise_package", "qty": 3}]})
    assert q.status_code == 400 and "capped" in q.json()["detail"]
    paths = set(client.get("/openapi.json").json()["paths"]) if client.get("/openapi.json").status_code == 200 else {getattr(r, "path", "") for r in client.app.routes}
    assert not any("credit" in p and ("transfer" in p or "withdraw" in p or "cashout" in p) for p in paths)


def test_bonus_on_a_pack_set_by_the_admin(client, riya, sandbox):
    from app import models as M
    def pct(n):
        with SessionLocal() as db: r = db.get(M.KV, ("money", "settings")); db.merge(M.KV(ns="money", key="settings", value={**((r.value if r else None) or {}), "packBonusPct": n})); db.commit()
    pct(20)
    try: oid = buy_pack(client, riya).get("orderId")
    finally: pct(0)
    c = client.get("/me/service-credits", headers=riya).json(); assert c["available"] == 3000 and {e["note"] for e in c["entries"]} >= {"credit pack", "bonus credits"}
    with SessionLocal() as db:
        oid = oid or db.scalar(SC.select(SC.ServiceCreditEntry.ref).where(SC.ServiceCreditEntry.note == "bonus credits")); line = int(db.scalar(SC.select(SC.ServiceCreditEntry.idem).where(SC.ServiceCreditEntry.idem.like(f"topup:{oid}:%"))).split(":")[-1])
        assert SC.topup(db, "usr_riya", 2500, oid, line) is None and SC.pack_left(db, "usr_riya", oid) == 3000      # told twice: once only; a full refund takes the bonus too
        SC.bonus_back(db, "usr_riya", oid, "d1"); SC.bonus_back(db, "usr_riya", oid, "d1"); db.commit(); assert SC.balance(db, "usr_riya")["available"] == 2500
