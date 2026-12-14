"""My Style (owner 14 Dec 2026): OFF by default, adults only, nothing about the body comes here, the staff's words by season, place and state."""
import base64, io
import pytest
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M, my_style as Y

@pytest.fixture()
def on(monkeypatch):
    monkeypatch.setitem(BASE["features"], "myStyle", True); cache.clear()
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); was = dict(u.profile or {}); u.profile = {**was, "birthDate": "1995-01-01", "teen": False}; db.commit()
    yield
    with SessionLocal() as db: db.get(M.User, "usr_riya").profile = was; db.commit()
    with SessionLocal() as db: db.query(M.KV).filter((M.KV.ns == "maker_use") | (M.KV.key.in_(("myStyle", "maker")))).delete(); db.commit()
    cache.clear()

def test_off(client, riya): assert BASE["features"]["myStyle"] is False and client.get("/style", headers=riya).status_code == 403 and client.post("/maker/use", headers=riya, json={"tool": "style"}).status_code == 403

def test_adults_only(client, riya, on):
    assert client.get("/style", headers=riya).status_code == 200; uid = client.get("/me", headers=riya).json()["id"]
    def born(d):
        with SessionLocal() as db: u = db.get(M.User, uid); was = (u.profile or {}).get("birthDate"); u.profile = {**(u.profile or {}), "birthDate": d}; db.commit(); return was
    was = born("2012-01-01")
    try: assert client.get("/style", headers=riya).status_code == 403
    finally: born(was)

def test_every_state_and_advice(on):
    with SessionLocal() as db:
        s = Y.settings(db); assert set(s["months"]) == {"IN", *Y.STATE_NAMES} and all(len(m) == 12 for m in s["months"].values()) and set(s["local"]) <= set(Y.STATE_NAMES)
        a = Y.advice(db, "TN", 11, "temple"); assert a["season"] == "Rainy" and "Veshti" in a["local"]["men"] and Y.advice(db, "TN", 13) is None and Y.advice(db, "??", 1)["season"] == "Cold" and Y.advice(db, "??", 1)["local"] is None

def test_staff_words(client, riya, admin, on):
    put = lambda **b: client.put("/admin/style", headers=admin, json=b)
    assert put(parts={"hair": False}, local={"GA": {"men": "Linen", "women": ""}}, months={"GA": "h" * 12}).status_code == 200 and put(seasons={"hot": {"name": "Summer", "wear": "Cotton"}}).status_code == 200
    d = client.get("/style", headers=riya).json(); assert d["parts"]["hair"] is False and d["parts"]["week"] and d["local"]["GA"]["men"] == "Linen" and d["months"]["GA"] == "h" * 12 and d["seasons"]["hot"]["name"] == "Summer" and d["seasons"]["cold"]["name"] == "Cold" and d["status"]["on"]
    assert put(weekly={"day": 6, "hour": 9}).json()["weekly"] == {"on": True, "day": 6, "hour": 9} and put(parts={}).json()["weekly"]["day"] == 6 and put(weekly={"hour": 2}).status_code == 422
    for bad in ({"months": {"GA": "hh"}}, {"months": {"XX": "h" * 12}}, {"months": {"GA": "z" * 12}}, {"local": {"XX": {}}}, {"parts": {"nope": True}}, {"places": {"daily": {"name": "A" * 40}}}): assert put(**bad).status_code == 422, bad
    assert client.put("/admin/style", headers=riya, json={}).status_code in (401, 403)

def test_count_and_pdf(client, riya, admin, on):
    rule = {"freePerDay": 1, "paid": False, "slab": None, "ads": False, "plans": []}; assert client.put("/admin/maker", headers=admin, json={"design": rule, "story": rule, "style": rule}).status_code == 200
    use = lambda: client.post("/maker/use", headers=riya, json={"tool": "style"}).status_code; assert use() == 200 and use() == 429
    from PIL import Image
    b = io.BytesIO(); Image.new("RGB", (1260, 1782), "navy").save(b, "PNG"); r = client.post("/maker/design/pdf", headers=riya, json={"kind": "style", "png": base64.b64encode(b.getvalue()).decode()}); assert r.status_code == 200 and base64.b64decode(r.json()["pdf"])[:4] == b"%PDF"
