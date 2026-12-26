"""The charge of a Business API message: with its message in one commit, once, never below zero, in LoopVib's books and in the business's own book. No live price: the numbers here are only of the test."""
import pytest
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import func, select
from app import journal, ledger as L, models as M, models_ads as A
from app.activity import today
from app.biz_api import BizApiMessage as BM, msg_view
from app.config_resolver import BASE
from app.db import SessionLocal
from app.journal import JournalEntry as JE
from app.money_book import MoneyEntry as E
from app.routes_advertisers import wallet, wallet_add
from tests.test_biz_api import setup, key, api
from tests.test_hiring import _ads_manager  # noqa: F401  opens the Ads Manager for every test here
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture
def paid(client, admin, riya, monkeypatch):
    """A business with a price of 50 paise and 120 paise in the wallet."""
    monkeypatch.setattr("app.first_release.no_payments", lambda *a, **k: False)
    oid, u1, uid = setup(client, admin, riya); r = client.put("/admin/biz-api/settings", headers=admin, json={"rule24h": False, "priceModel": "message", "msgPaise": 50}); assert r.status_code == 200, r.text
    client.post(f"/biz-api/{oid}/allow", headers=u1, json={}); k = key(client, riya, purposes=["inbox"]); assert not k.get("test")
    with SessionLocal() as db: wallet_add(db, oid, "adjust", 120 - wallet(db, oid), f"t:{oid}"); db.commit()
    return oid, uid, u1, lambda text="Hi", **h: client.post("/business-api/messages", headers={**api(k), **h}, json={"to": uid, "text": text})

def state(oid):
    with SessionLocal() as db:
        ids = list(db.scalars(select(BM.id).where(BM.org_id == oid)))
        n = lambda q: db.scalar(q)
        return {"wallet": wallet(db, oid), "sent": len(ids), "chat": n(select(func.count()).select_from(M.ChatMsg).where(M.ChatMsg.ref["org"].as_string() == oid)),
                "charged": n(select(func.count()).select_from(A.AdWalletEntry).where(A.AdWalletEntry.advertiser_id == oid, A.AdWalletEntry.kind == "bizapi")),
                "ledger": n(select(func.count()).select_from(L.LedgerEntry).where(L.LedgerEntry.idem.in_([f"adspend:bizapi:{i}" for i in ids]))),
                "journal": n(select(func.count()).select_from(JE).where(JE.idem.like("adspend:%"), JE.idem.in_([f"adspend:bizapi:{i}" for i in ids]))), "wrong": len(journal.integrity_issues(db))}

def all_of(n, left): return {"wallet": left, "sent": n, "chat": n, "charged": n, "ledger": n, "journal": n, "wrong": 0}

def test_each_message_is_charged_once_in_every_book(client, paid):
    oid, _, u1, send = paid; r = send(**{"Idempotency-Key": "a1"}); assert r.status_code == 200, r.text
    assert send(**{"Idempotency-Key": "a1"}).json()["id"] == r.json()["id"] and state(oid) == all_of(1, 70)
    with SessionLocal() as db:      # the chat message is known, so "delivered" and "read" are told
        m = db.get(BM, r.json()["id"]); assert m.msg_id
        for has, told in (({}, "sent"), ({"delivered_at": 5}, "delivered"), ({"delivered_at": 5, "read_at": 6}, "read")):
            db.merge(M.MessageReceipt(message_id=m.msg_id, user_id=m.user_id, **{"delivered_at": None, "read_at": None, **has})); db.flush(); assert msg_view(db, m)["status"] == told
    assert send().status_code == 200; x = send(); assert x.status_code == 402 and state(oid) == all_of(2, 20)      # nothing is sent on credit

def test_two_at_once_cannot_spend_the_same_money(client, paid):
    oid, _, _, send = paid
    with ThreadPoolExecutor(6) as ex: codes = sorted(r.status_code for r in ex.map(lambda i: send(f"Hi {i}"), range(6)))
    assert codes == [200, 200, 402, 402, 402, 402] and state(oid) == all_of(2, 20)

def test_a_charge_that_fails_takes_the_message_with_it(client, paid, monkeypatch):
    oid, _, _, send = paid; monkeypatch.setattr(journal, "on_ad_spend", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no books")))
    with pytest.raises(RuntimeError): send()
    assert state(oid) == all_of(0, 120)

def test_the_business_brings_it_into_its_own_book(client, paid, riya, monkeypatch):
    oid, _, u1, send = paid
    for f in ("moneyBook", "moneyTogether"): monkeypatch.setitem(BASE["features"], f, True)
    new = lambda h: client.post("/me/money", json={"kind": "business", "name": "Shop"}, headers=h).json()["id"]
    bid, other = new(riya), new(u1); fill = lambda b, h: client.post(f"/me/money/{b}/fill?month={today()[:7]}", headers=h)
    assert fill(bid, riya).status_code == 400      # nothing was charged yet, and no store is chosen
    send(); assert fill(bid, riya).json() == {"added": 1, "there": 0}; send(); assert fill(bid, riya).json() == {"added": 0, "there": 1}
    with SessionLocal() as db: assert [(e.amount, e.way, e.category, e.day, e.state) for e in db.scalars(select(E).where(E.book_id == bid))] == [(100, "out", "Tools and software", today(), "ok")]
    assert fill(other, u1).status_code == 400      # somebody else's book never sees it
    assert next(b for b in client.get("/me/money", headers=riya).json()["books"] if b["id"] == bid)["apiCosts"] is True
