"""Family Scam Shield, Win back customers, QR to shop visits: OFF by default, consent first, no message and no name goes where it shouldn't."""
import pytest
from sqlalchemy import select
from app import biz_visits as V, biz_winback as W, family_shield as F, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login

KEYS = ("rji", "rjiShield", "familyShield", "bizBroadcast", "bizWinBack", "loopvibBusiness", "bizQrVisits")

@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in KEYS: monkeypatch.setitem(BASE["features"], k, True)
    for m in ("biz_tools", "biz_winback", "biz_visits"): monkeypatch.setattr(f"app.{m}.is_business", lambda db, uid: uid == "usr_riya")

@pytest.fixture()
def clean():
    yield
    with SessionLocal() as db:
        for r in db.scalars(select(M.KV).where(M.KV.ns.in_(("famshield", "winback", "shopvisit", "shopvisit_d")))): db.delete(r)
        r = db.get(M.KV, ("bizoptin", "usr_riya"))
        if r: db.delete(r)
        db.commit()

def _notices(uid, route):
    with SessionLocal() as db: return [(n.title, n.body, n.params) for n in db.scalars(select(M.Notice).where(M.Notice.user_id == uid, M.Notice.route == route).order_by(M.Notice.at))]

def test_off_by_default(client, riya):
    assert not any(BASE["features"][k] for k in ("familyShield", "bizWinBack", "bizQrVisits"))
    for p in ("/family-shield", "/me/win-back", "/win-back/offers", "/me/shop-visits", "/shop-visits/abcdefabcdef"): assert client.get(p, headers=riya).status_code == 404, p

def test_family_shield(client, riya, on, clean):
    u1 = login(client, "u1@demo.vibeloop.app")
    with SessionLocal() as db:
        h1 = db.get(M.User, "u1").handle
        for a, b in (("usr_riya", "u1"), ("u1", "usr_riya")):
            if not db.get(M.Friend, (a, b)): db.merge(M.Friend(user_id=a, friend_id=b))
        db.commit()
    assert client.get("/family-shield", headers=riya).json()["tell"] is False
    assert client.put("/family-shield/trusted", headers=riya, json={"handle": "nobody_such"}).status_code == 404
    assert client.put("/family-shield/trusted", headers=riya, json={"handle": h1}).json()["trusted"]["state"] == "asked"
    assert client.post("/family-shield/tell", headers=riya, json={"kind": "police"}).status_code == 409          # tell is off
    client.put("/family-shield", headers=riya, json={"tell": True})
    assert client.post("/family-shield/tell", headers=riya, json={"kind": "police"}).status_code == 409          # u1 hasn't said yes
    assert client.get("/family-shield", headers=u1).json()["asks"][0]["state"] == "asked"
    assert client.post("/family-shield/asks/usr_riya", headers=u1, json={"yes": True}).json()["state"] == "yes"
    assert client.post("/family-shield/tell", headers=riya, json={"kind": "the message itself"}).status_code == 422      # only the fixed words
    assert client.post("/family-shield/tell", headers=riya, json={"kind": "police"}).status_code == 200
    t, b, p = _notices("u1", "FamilyAlert")[-1]; assert "may need you" in t and "police" in b and set(p) == {"id", "kind", "at"}
    for _ in range(F.TELLS_A_DAY - 1): client.post("/family-shield/tell", headers=riya, json={"kind": "other"})
    assert client.post("/family-shield/tell", headers=riya, json={"kind": "other"}).status_code == 429
    assert client.post("/family-shield/asks/usr_riya", headers=u1, json={"yes": False}).json()["state"] is None      # a no at any time
    assert client.get("/family-shield", headers=riya).json()["trusted"] is None

def test_family_admin(client, admin, riya, on, clean):
    assert client.put("/admin/family-shield", headers=riya, json={"helpLine": "112"}).status_code in (401, 403)
    assert client.put("/admin/family-shield", headers=admin, json={"helpLine": "not a number"}).status_code == 422
    r = client.put("/admin/family-shield", headers=admin, json={"words": {"hi": ["giraftari warrant", "x"]}}).json(); assert r["words"] == {"hi": ["giraftari warrant"]} and r["helpLine"] == "1930"
    assert client.get("/family-shield", headers=riya).json()["words"] == ["giraftari warrant"]

def test_win_back(client, admin, riya, on, clean, monkeypatch):
    u1 = login(client, "u1@demo.vibeloop.app"); now = M.now_ms()
    with SessionLocal() as db:
        from app.routes_chat import open_dm
        for uid in ("u1", "u2"):
            c = open_dm(db, db.get(M.User, uid), db.get(M.User, "usr_riya")); db.flush()
            for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.sender == uid)): m.at = now - 90 * W.DAY
            db.add(M.ChatMsg(id=M.nid("m"), conv_id=c.id, sender=uid, text="hello", at=now - 90 * W.DAY))
        db.commit()
    assert client.get("/me/win-back", headers=u1).status_code == 403
    assert client.get("/me/win-back", headers=riya).json()["people"] == 0                                         # nobody said yes
    client.put("/businesses/usr_riya/broadcasts", headers=u1, json={"on": True})
    r = client.post("/me/win-back", headers=riya, json={"percent": 10}).json(); oid = r["items"][0]["id"]; assert r["people"] == "<5" and r["items"][0]["state"] == "review"
    assert client.post("/me/win-back", headers=riya, json={"percent": 20}).status_code == 409
    assert client.get("/win-back/offers", headers=u1).json()["items"] == []                                       # nothing before staff say yes
    assert client.post(f"/admin/win-back/usr_riya/{oid}", headers=riya, json={"ok": True}).status_code in (401, 403)
    assert client.post(f"/admin/win-back/usr_riya/{oid}", headers=admin, json={"ok": True}).status_code == 200
    with SessionLocal() as db: assert db.get(M.KV, ("winback", "got:u2:usr_riya")) is None                        # u2 never agreed
    got = client.get("/win-back/offers", headers=u1).json()["items"]; assert len(got) == 1 and got[0]["percent"] == 10
    oid2 = next(x["id"] for x in client.post("/me/win-back", headers=riya, json={"percent": 20}).json()["items"] if x["state"] == "review")
    client.post(f"/admin/win-back/usr_riya/{oid2}", headers=admin, json={"ok": True}); assert len(client.get("/win-back/offers", headers=u1).json()["items"]) == 1      # one a month
    code = got[0]["code"]; u = client.post("/me/win-back/use", headers=riya, json={"code": code.lower()}); assert u.status_code == 200 and "u1" not in u.text
    assert client.post("/me/win-back/use", headers=riya, json={"code": code}).status_code == 404
    client.put("/businesses/usr_riya/broadcasts", headers=u1, json={"on": False}); assert client.get("/me/win-back", headers=riya).json()["people"] == 0

def test_shop_visits(client, admin, riya, on, clean):
    u1 = login(client, "u1@demo.vibeloop.app"); u2 = login(client, "u2@demo.vibeloop.app")
    d = client.post("/me/shop-visits/codes", headers=riya, json={"name": "Counter"}).json(); code = d["codes"][0]["code"]; assert d["codes"][0]["link"].endswith(code)
    for _ in range(4): client.post("/me/shop-visits/codes", headers=riya, json={})
    assert client.post("/me/shop-visits/codes", headers=riya, json={}).status_code == 409
    s = client.get(f"/shop-visits/{code}", headers=u1).json(); assert s["counted"] is False and client.get("/me/shop-visits", headers=riya).json()["week"] == []      # looking counts nothing
    assert client.post(f"/shop-visits/{code}", headers=u1, json={"from": s["from"][0]["id"] if s["from"] else "none"}).status_code == 200
    assert client.post(f"/shop-visits/{code}", headers=u1, json={"from": "none"}).status_code == 409                  # once a day
    assert client.post(f"/shop-visits/{code}", headers=u2, json={"from": "made_up"}).status_code == 200                # an unknown source is "no ad"
    w = client.get("/me/shop-visits", headers=riya); assert sum(x["visits"] for x in w.json()["week"]) == 2 and "u1" not in [x["id"] for x in w.json()["week"]]
    with SessionLocal() as db: assert all("u1" not in r.key and r.value == {} for r in db.scalars(select(M.KV).where(M.KV.ns == V.SEEN)))
    assert client.get("/shop-visits/%25%25%25%25%25%25%25%25%25%25%25%25", headers=u1).status_code == 404 and client.post(f"/shop-visits/{code}", headers=riya, json={}).status_code == 404
    assert client.put("/admin/shop-visits", headers=admin, json={"codes": 2}).json()["codes"] == 2

def test_raji_opens_them_only_when_on():
    from app.rji_chat import take_me
    for say, key, route in (("open win back", "bizWinBack", "WinBack"), ("open shop visits", "bizQrVisits", "ShopVisits"), ("open family shield", "familyShield", "RjiShield")):
        assert take_me(say, lambda k: k == key)["route"] == route and take_me(say, lambda k: False) is None and take_me(say) is None
