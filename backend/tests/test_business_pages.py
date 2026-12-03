"""Verified businesses: the directory, local updates and enquiries. Off by default."""
import pytest
from app import business_pages as B, config_resolver as R, models as M, models_ads as A
from app.cache import cache
from app.db import SessionLocal
from tests.conftest import login

pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture
def on(client, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "businessPages", True); cache.clear(); yield; cache.clear()

@pytest.fixture
def shop(client):
    """u4's verified business in Tamil Nadu."""
    with SessionLocal() as db:
        a = db.query(A.Advertiser).filter_by(owner_id="u4").first() or A.Advertiser(owner_id="u4", business_name="x", email="x@y.in", category="food"); a.business_name, a.status, a.category = "Kaapi Kadai", "verified", "food"; db.add(a); db.flush()
        db.merge(M.KV(ns="org", key=a.id, value={"members": {}, "departments": [], "seats": 5, "legal": {"gstin": B.GST["TN"] + "ABCDE1234F1Z5"}, "verification": {"status": "verified"}})); db.commit(); return a.id

def state(oid, s):
    with SessionLocal() as db: r = db.get(M.KV, ("org", oid)); r.value = {**r.value, "verification": {"status": s}}; db.commit()
def names(client, h, q=""): return [x["name"] for x in client.get("/companies" + q, headers=h).json()["items"]]
def owner(client): return login(client, "u4@demo.vibeloop.app")
def update(client, **k): return client.post("/org/updates", headers=owner(client), json={"text": "Fresh filter coffee", **k})

def test_off_by_default(client, riya, shop): assert client.get("/companies", headers=riya).status_code == 404

def test_the_directory(client, riya, shop, on):
    assert "Kaapi Kadai" in names(client, riya, "?state=TN&category=food&q=kaapi") and "Kaapi Kadai" not in names(client, riya, "?state=KA") and client.get("/companies?state=ZZ", headers=riya).status_code == 400
    state(shop, "pending"); assert "Kaapi Kadai" not in names(client, riya)

def test_updates(client, riya, shop, on):
    now = M.now_ms(); assert update(client, kind="offer").status_code == 400 and update(client, until=now + 100 * B.DAY, kind="offer").status_code == 400
    i = update(client, kind="offer", until=now + B.DAY).json()["id"]; assert update(client).status_code == 200
    near = lambda s: [x["text"] for x in client.get(f"/local/business-updates?state={s}", headers=riya).json()["items"]]      # noqa: E731
    assert len(near("TN")) == 2 and near("KA") == [] and len(client.get(f"/companies/{shop}/updates", headers=riya).json()["items"]) == 2
    with SessionLocal() as db: r = db.get(M.KV, (B.UPD, i)); r.value = {**r.value, "until": now - 1}; db.commit()
    assert len(near("TN")) == 1 and client.delete(f"/org/updates/{i}", headers=riya).status_code == 404
    state(shop, "pending"); assert near("TN") == [] and update(client).status_code == 404

def test_staff_remove_a_reported_one(client, riya, admin, shop, on):
    from app.report_target import state as there
    i = update(client).json()["id"]; assert client.post("/reports", headers=riya, json={"target": f"biz_update:{i}", "reason": "scam"}).status_code == 200
    with SessionLocal() as db: assert there(db, f"biz_update:{i}") == "here"
    assert client.post(f"/admin/business-updates/{i}/remove", headers=riya).status_code == 403 and client.post(f"/admin/business-updates/{i}/remove", headers=admin).status_code == 200
    with SessionLocal() as db: assert there(db, f"biz_update:{i}") == "gone"

def test_an_enquiry(client, riya, shop, on):
    ask = lambda **k: client.post(f"/companies/{shop}/enquiries", headers=riya, json={"subject": "Wedding order", "message": "Coffee for 200 people?", **k})      # noqa: E731
    i = ask().json()["id"]; assert ask().status_code == 409 and client.get("/org/enquiries", headers=riya).status_code in (403, 404)
    got = client.get("/org/enquiries", headers=owner(client)).json()["items"]; assert [x["id"] for x in got] == [i] and "email" not in got[0]["from"]
    assert client.post(f"/org/enquiries/{i}", headers=owner(client), json={"status": "replied"}).status_code == 200 and ask(contact=True).status_code == 200
    assert "email" in client.get("/org/enquiries", headers=owner(client)).json()["items"][0]["from"]
    with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.title.like("%answered your enquiry")).count() == 1

def test_after_90_days_both_are_gone(client, riya, shop, on):
    update(client); client.post(f"/companies/{shop}/enquiries", headers=riya, json={"subject": "Wedding order", "message": "Coffee for 200 people?"})
    with SessionLocal() as db:
        assert B.sweep(db) == 0
        for r in db.query(M.KV).filter(M.KV.ns.in_((B.UPD, B.ENQ))): r.value = {**r.value, "at": M.now_ms() - B.KEEP - 1}
        db.commit(); assert B.sweep(db) == 2

def test_a_restricted_account_writes_nothing(client, riya, shop, on):
    def limit(h):
        with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.settings = {**(u.settings or {}), "restrictedUntil": h and M.now_ms() + h}; db.commit()
    limit(3_600_000); r = client.post(f"/companies/{shop}/enquiries", headers=riya, json={"subject": "Wedding order", "message": "Coffee for 200 people?"}); limit(None); assert r.status_code == 403

def test_the_public_page(client, riya, shop, on, monkeypatch):
    see = lambda: client.get(f"/_site/b/{shop}")      # noqa: E731
    put = lambda o: client.put("/org/public-page", headers=owner(client), json={"on": o, "about": "Filter <b>coffee</b> since 1980"}).status_code      # noqa: E731
    assert see().status_code == 404 and put(True) == 409 and put(False) == 200
    monkeypatch.setitem(R.BASE["features"], "publicSite.business", True); cache.clear()
    assert see().status_code == 404 and put(True) == 200; update(client); r = see()
    assert r.status_code == 200 and "Kaapi Kadai" in r.text and "Tamil Nadu" in r.text and "Fresh filter coffee" in r.text and "&lt;b&gt;coffee" in r.text and "x@y.in" not in r.text and r.headers["cache-control"] == "public, max-age=60"
    state(shop, "pending"); assert see().status_code == 404
    state(shop, "verified"); put(False); assert see().status_code == 404
