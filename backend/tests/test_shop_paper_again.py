"""Papers again: a new one beside the old one, three tries, an amount only when the admin set it, a second person, RAJI's own look, and papers the admin made."""
import pytest
from app import models as M, shop_needs as N, shop_pay as SP, shop_reading as R, trust as TR
from app.db import SessionLocal
from app.kvutil import kv_put
from app.trust_models import TrustDoc
from app.config_resolver import BASE
from tests.test_shop_orders import ok, shop      # noqa: F401
from tests.test_v6 import u
NUM = "12345678901234"; WHY = "the photo is not clear"

@pytest.fixture
def food(shop, monkeypatch):      # noqa: F811
    x = shop
    for k in ("trust", "trustVault"): monkeypatch.setitem(BASE["features"], k, True)
    x.me = ok(x.c.get("/me", headers=x.seller))["id"]
    with SessionLocal() as db: db.query(TrustDoc).filter_by(user_id=x.me).delete(); kv_put(db, "shop", "papers", {}); x.staff2 = ok(x.c.get("/me", headers=x.admin))["id"]; from app.models_shop import ShopStore; db.get(ShopStore, x.sid).kind = "food"; db.commit()
    x.add = lambda kind="fssai", number=NUM, code=200, **f: ok(x.c.post("/me/trust/docs", headers=x.seller, json={"kind": kind, "number": number, "validUntil": M.now_ms() + 90 * 86_400_000, **f}), code)
    x.papers = lambda: {p["paper"]: p for p in ok(x.c.get(f"/shop/stores/{x.sid}/papers", headers=x.seller))["papers"]}
    def say(did, action, who=None, code=200, **f):
        with SessionLocal() as db: v = db.get(TrustDoc, did).version
        return ok(x.c.post(f"/admin/trust/docs/{did}/decide", headers=who or x.admin, json={"action": action, "reason": WHY if action != "accept" else "", "seen": v, **f}), code)
    x.say = say
    yield x
    with SessionLocal() as db: kv_put(db, "shop", "papers", {}); kv_put(db, "shop", "settings", {}); db.query(TrustDoc).filter_by(user_id=x.me).delete(); db.commit()

def test_a_new_one_beside_the_old_one(food):
    x = food; a = x.add(); x.say(a["id"], "accept"); assert x.papers()["fssai"]["state"] == "right"
    b = x.add(number="22345678901234"); assert x.papers()["fssai"]["state"] == "right"; x.say(a["id"], "accept", code=409); x.say(b["id"], "reupload"); assert x.papers()["fssai"]["state"] == "right"      # the old one still counts
    c = x.add(number="22345678901235"); x.say(c["id"], "accept")
    with SessionLocal() as db: assert {d.status for d in db.query(TrustDoc).filter_by(user_id=x.me, kind="fssai")} == {"withdrawn", "accepted"}
    assert x.papers()["fssai"]["doc"] == c["id"]; d = x.add(); ok(x.c.delete(f"/me/trust/docs/{d['id']}", headers=x.seller)); assert x.papers()["fssai"]["doc"] == c["id"]; x.add(); x.add(code=409)

def test_tries_amount_and_our_mistake(food):
    x = food
    for n in range(4): d = x.add(); assert d["tries"] == n; x.say(d["id"], "reupload")      # nothing set: never an amount
    with SessionLocal() as db: kv_put(db, "shop", "settings", {"paperAgainFee": 5000}); db.commit()
    r = x.add(code=409)["detail"]; assert r["code"] == "fee" and r["amount"] == 5000; assert x.c.post("/me/trust/docs", headers=x.seller, json={"kind": "fssai", "number": NUM, "payFee": True}).status_code in (402, 409)      # an empty wallet
    with SessionLocal() as db: SP.put(db, x.me, "store", "add", 20_000, "test:add", "for the test"); db.commit(); had = sum(w["amount"] for w in SP.wallet(db, x.me, "store"))
    d = x.add(payFee=True); bal = lambda: sum(w["amount"] for w in _wallet(x.me)); assert bal() == had - 5000  # noqa: E731
    x.say(d["id"], "reupload", ours=True); assert bal() == had; assert x.papers()["fssai"]["tries"] == 4      # our mistake: money back, not counted

def _wallet(uid):
    with SessionLocal() as db: return SP.wallet(db, uid, "store")

def test_a_second_person_looks(food):
    x = food; d = x.add(); x.say(d["id"], "reupload"); url = f"/me/trust/docs/{d['id']}/second"; assert x.c.post(url, headers=x.buyer, json={"why": "It is right"}).status_code == 404
    assert ok(x.c.post(url, headers=x.seller, json={"why": "It is the right one"}))["status"] == "added"; x.say(d["id"], "accept", code=403)
    with SessionLocal() as db: other = db.get(M.User, "u5"); keep = other.role; other.role = "owner"; db.commit()
    try: x.say(d["id"], "reupload", who=u(x.c, "u5")); assert x.c.post(url, headers=x.seller, json={"why": "Once more please"}).status_code == 409
    finally:
        with SessionLocal() as db: db.get(M.User, "u5").role = keep; db.commit()

def test_raji_reads_on_the_server(food, monkeypatch):
    x = food; x.add(); url = f"/shop/stores/{x.sid}/papers/fssai/read"; monkeypatch.setattr(R, "text_of", lambda d: None); assert ok(x.c.put(url, headers=x.seller))["paper"]["state"] == "looking" and x.c.put(url, headers=x.buyer).status_code == 404
    text = lambda n, name: f"Food Safety licence {n} {name} 1 Gandhi Road Bengaluru 560001 valid upto 01-01-2031"  # noqa: E731
    monkeypatch.setattr(R, "text_of", lambda d: text("22345678901234", "Selvi Foods")); r = ok(x.c.put(url, headers=x.seller)); assert r["paper"]["state"] == "again" and "number" in r["says"][-1]
    with SessionLocal() as db: N.said(db, x.me, "fssai", "other", False); db.commit()
    monkeypatch.setattr(R, "text_of", lambda d: text(NUM, "Selvi Foods")); r = ok(x.c.put(url, headers=x.seller)); assert r["paper"]["state"] == "looking"      # food: RAJI and then a person

def test_a_paper_the_admin_made(food):
    x = food; x.say(x.add()["id"], "accept"); code = "own-abcdefghij"; g = {"paper": code, "name": "Fire safety letter", "side": "store", "who": "IN", "level": "needed", "photo": True, "number": True, "on": True, "by": "person", "why": "Kitchens use gas"}
    x.add(code, "AB/12", code=422)
    with SessionLocal() as db: kv_put(db, "shop", "papers", {"spr1": g}); db.commit()
    p = x.papers()[code]; assert (p["name"], p["state"], p["how"], p["ask"]) == ("Fire safety letter", "missing", "needed", "Kitchens use gas")
    with SessionLocal() as db: N.sweep(db)
    from app.models_shop import ShopStore
    with SessionLocal() as db: assert not (db.get(ShopStore, x.sid).settings or {}).get("paperEnded")      # asked, never ended: the store goes on until the day that staff wrote
    d = x.add(code, "AB/12"); x.say(d["id"], "accept"); assert x.papers()[code]["state"] == "right"
    with SessionLocal() as db: kv_put(db, "shop", "papers", {"spr1": {**g, "again": 30}}); db.get(TrustDoc, d["id"]).at -= 40 * 86_400_000; db.commit()
    assert x.papers()[code]["state"] == "ended"
