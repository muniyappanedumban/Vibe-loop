"""The public page of a verified business. Off by default. The directory, updates and enquiries: test_hiring, test_business_buzz, test_company_enquiry."""
import pytest
from app import business_site as B, config_resolver as R, models as M, models_ads as A
from app.cache import cache
from app.db import SessionLocal
from tests.conftest import login

pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture
def shop(client):
    """u4's verified business in Tamil Nadu."""
    with SessionLocal() as db:
        a = db.query(A.Advertiser).filter_by(owner_id="u4").first() or A.Advertiser(owner_id="u4", business_name="x", email="x@y.in", category="food"); a.business_name, a.status, a.category = "Kaapi Kadai", "verified", "food"; db.add(a); db.flush()
        db.merge(M.KV(ns="org", key=a.id, value={"members": {}, "departments": [], "seats": 5, "legal": {"gstin": B.GST["TN"] + "ABCDE1234F1Z5"}, "verification": {"status": "verified"}})); db.commit(); return a.id

def state(oid, s):
    with SessionLocal() as db: r = db.get(M.KV, ("org", oid)); r.value = {**r.value, "verification": {"status": s}}; db.commit()
def owner(client): return login(client, "u4@demo.vibeloop.app")
def update(client): return client.post("/org/updates", headers=owner(client), json={"text": "Fresh filter coffee"})

def test_the_public_page(client, riya, shop, monkeypatch):
    see = lambda: client.get(f"/_site/b/{shop}")      # noqa: E731
    put = lambda o: client.put("/org/public-page", headers=owner(client), json={"on": o, "about": "Filter <b>coffee</b> since 1980"}).status_code      # noqa: E731
    assert see().status_code == 404 and put(True) == 409 and put(False) == 200
    opened = lambda: client.get("/org/public-page", headers=owner(client)).json()["open"]; assert opened() is False      # noqa: E731
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); [monkeypatch.setitem(R.BASE["features"], k, True) for k in ("publicSite.business", "businessBuzz")]; cache.clear()
    assert see().status_code == 404 and put(True) == 200 and opened() is True; update(client); r = see()
    assert r.status_code == 200 and "Kaapi Kadai" in r.text and "Tamil Nadu" in r.text and "Fresh filter coffee" in r.text and "&lt;b&gt;coffee" in r.text and "x@y.in" not in r.text and r.headers["cache-control"] == "public, max-age=60"
    state(shop, "pending"); assert see().status_code == 404
    no = client.put("/org/public-page", headers=owner(client), json={"on": True}); assert no.status_code == 409 and "Get verified" in no.json()["detail"]      # says why, not "not found"
    state(shop, "verified"); put(False); assert see().status_code == 404; cache.clear()

def test_after_90_days_updates_and_enquiries_are_gone(client):
    with SessionLocal() as db:
        for ns in (B.UPD, B.ENQ):
            for k, at in (("sw:old", M.now_ms() - B.KEEP - 1), ("sw:new", M.now_ms())): db.merge(M.KV(ns=ns, key=k, value={"by": "u4", "from": "u4", "orgId": "sw", "at": at}))
        db.commit(); assert B.sweep(db) >= 2 and {r.key for r in db.query(M.KV).filter(M.KV.key.startswith("sw:"))} == {"sw:new"}
        db.query(M.KV).filter(M.KV.key == "sw:new").delete(); db.commit()
