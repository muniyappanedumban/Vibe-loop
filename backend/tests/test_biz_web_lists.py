"""A business's website page (biz_webpage.py), its suppliers and places, "I am coming" to an event (biz_extra.py), and a page with a chosen time."""
import pytest
from app import biz_extra as X, biz_webpage as W, business_site as B, config_resolver as R, models as M, models_ads as A
from app.cache import cache
from app.db import SessionLocal
from tests.conftest import login

pytestmark = pytest.mark.usefixtures("dated")
PAGE = {"word": "kaapi-kadai", "title": "Kaapi Kadai", "desc": "Filter coffee in Dharmapuri", "about": "Filter <b>coffee</b> since 1980", "contact": "98765 43210", "parts": [{"title": "Offers", "text": "Two for one on Monday"}]}

@pytest.fixture
def on(monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    for k in ("publicSite.business", "bizWebPage", "businessBuzz", "bizEvents", "loopvibBusiness", "bizSuppliers", "bizPlaces"): monkeypatch.setitem(R.BASE["features"], k, True)
    cache.clear(); yield; cache.clear()

@pytest.fixture
def shop(client):
    with SessionLocal() as db:
        a = db.query(A.Advertiser).filter_by(owner_id="u4").first() or A.Advertiser(owner_id="u4", business_name="x", email="x@y.in", category="food"); a.business_name, a.status, a.category = "Kaapi Kadai", "verified", "food"; db.add(a); db.flush()
        db.merge(M.KV(ns="org", key=a.id, value={"members": {}, "departments": [], "seats": 5, "legal": {"gstin": B.GST["TN"] + "ABCDE1234F1Z5"}, "verification": {"status": "verified"}})); db.commit(); oid = a.id
    yield oid
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns.in_((W.NS, W.WORD, W.VISITS, X.SUP, X.PLACE, X.COMING, B.NS, B.UPD))).delete(synchronize_session=False); db.commit()

def owner(client): return login(client, "u4@demo.vibeloop.app")

def test_off_is_off(client, shop):
    h = owner(client); assert {client.get(p, headers=h).status_code for p in ("/org/web-page", "/org/suppliers", "/org/places")} == {404}

def test_only_a_checked_version_is_public(client, admin, shop, on):
    h = owner(client); see = lambda k=shop: client.get(f"/_site/b/{k}", headers={"user-agent": "Mozilla/5.0"}); put = lambda **x: client.put("/org/web-page", headers=h, json={**PAGE, **x})      # noqa: E731
    assert client.put("/org/public-page", headers=h, json={"on": True, "about": ""}).status_code == 200
    assert client.put("/org/public-page", headers=h, json={"on": True, "about": "Not checked by anybody"}).status_code == 409      # no way round the check
    assert put(word="loopvib-pay").status_code == 409 and put(word="A!").status_code == 422 and put(parts=[{"title": "x", "text": " "}]).status_code == 422 and put(contact="write to me").status_code == 422
    assert put().status_code == 200 and "since 1980" not in see().text
    assert client.post("/org/web-page/send", headers=h, json={}).json()["state"] == "waiting" and put().status_code == 409 and "since 1980" not in see().text
    row = client.get("/admin/business-pages", headers=admin).json()["items"]; assert [x["id"] for x in row] == [shop] and client.get("/admin/business-pages", headers=h).status_code == 403
    assert client.post(f"/admin/business-pages/{shop}", headers=admin, json={"yes": False}).status_code == 422
    assert client.post(f"/admin/business-pages/{shop}", headers=admin, json={"yes": True}).status_code == 200
    r = see("kaapi-kadai"); assert r.status_code == 200 and "&lt;b&gt;coffee" in r.text and "Two for one" in r.text and "tel:9876543210" in r.text and "LocalBusiness" in r.text and "/b/kaapi-kadai" in r.text and see().status_code == 200
    with SessionLocal() as db: assert ("/b/kaapi-kadai" in [p for p, _ in W.listed(db)])
    assert sum(d["n"] for d in client.get("/org/web-page", headers=h).json()["visits"]) >= 2
    put(about="A new text nobody has checked", search=False); assert "nobody has checked" not in see().text      # the page stays as it was
    client.post("/org/web-page/send", headers=h, json={"publishAt": M.now_ms() + 3_600_000}); client.post(f"/admin/business-pages/{shop}", headers=admin, json={"yes": True}); assert "nobody has checked" not in see().text
    with SessionLocal() as db: r = db.get(M.KV, (W.NS, shop)); r.value = {**r.value, "next": {**r.value["next"], "at": M.now_ms() - 1}}; db.commit()
    assert "nobody has checked" in see().text and 'content="noindex' in see().text and client.get("/org/web-page", headers=h).json()["old"][0]["title"] == "Kaapi Kadai"
    assert client.post(f"/admin/business-pages/{shop}/stop", headers=admin, json={"reason": "The picture isn't yours"}).status_code == 200 and see().status_code == 404
    v = client.get("/org/web-page", headers=h).json(); assert v["state"] == "refused" and v["live"] is None and not v["shown"] and v["draft"]["about"].startswith("A new text")

def test_a_campaign_has_a_page_while_it_runs(client, admin, shop, on, monkeypatch):
    h = owner(client); monkeypatch.setitem(R.BASE["features"], "adsManager", True); cache.clear(); see = lambda i, k="kaapi-kadai": client.get(f"/_site/b/{k}/ad/{i}", headers={"user-agent": "Mozilla/5.0"})      # noqa: E731
    def ad(**x):
        with SessionLocal() as db:
            c = A.Campaign(**{**dict(advertiser_id=shop, name="Monsoon", budget=100_000, status="active", start_at=M.now_ms() - 1000, end_at=M.now_ms() + 3_600_000, targeting={}, creative={"title": "Hot <i>filter</i> coffee", "body": "All week", "url": "javascript:alert(1)"}), **x}); db.add(c); db.commit(); return c.id
    a, adults, draft, over = ad(), ad(targeting={"adultsOnly": True}), ad(status="pending"), ad(end_at=M.now_ms() - 1)
    try:
        assert see(a, shop).status_code == 404      # no checked page of the business yet
        client.put("/org/public-page", headers=h, json={"on": True, "about": ""}); client.put("/org/web-page", headers=h, json=PAGE); client.post("/org/web-page/send", headers=h, json={}); assert client.post(f"/admin/business-pages/{shop}", headers=admin, json={"yes": True}).status_code == 200
        r = see(a); assert r.status_code == 200 and "&lt;i&gt;filter" in r.text and "Ad · Kaapi Kadai" in r.text and "javascript:" not in r.text and 'content="noindex' in r.text
        assert [see(x).status_code for x in (adults, draft, over, "cmp_none")] == [404] * 4
        assert [x["path"] for x in client.get("/org/web-page", headers=h).json()["ads"]] == [f"/b/kaapi-kadai/ad/{a}"]
        with SessionLocal() as db: db.get(A.Campaign, a).status = "paused"; db.commit()
        assert see(a).status_code == 404
    finally:
        with SessionLocal() as db: db.query(A.Campaign).filter(A.Campaign.id.in_((a, adults, draft, over))).delete(synchronize_session=False); db.commit()

def test_the_lists_are_the_business_own(client, riya, shop, on):
    h = owner(client); put = lambda p, **x: client.put(p, headers=h, json=x)      # noqa: E731
    assert put("/org/suppliers", name="Bean House", phone="12").status_code == 422 and put("/org/suppliers", name="Bean House", gstin="12").status_code == 422
    r = put("/org/suppliers", name="Bean House", phone="+91 98765 43210", email="a@bean.in", brings="Coffee"); s = r.json()["items"][0]; assert s["phone"] == "+919876543210"
    with SessionLocal() as db: v = db.get(M.KV, (X.SUP, f"{shop}:{s['id']}")).value; assert "98765" not in str(v) and "bean.in" not in str(v)      # kept encrypted
    p = put("/org/places", kind="warehouse", name="Godown", stock=[{"name": "Beans", "qty": 2, "unit": "kg", "low": 5}, {"name": "Milk", "qty": 9, "low": 1}]).json()["items"][0]; assert p["low"] == ["Beans"]
    assert client.get("/org/suppliers", headers=riya).status_code != 200 or not client.get("/org/suppliers", headers=riya).json()["items"]
    from app.erase_extra import BY_OWNER, BY_PERSON; assert {X.SUP, X.PLACE, W.NS, W.WORD, W.VISITS} <= set(BY_OWNER) and X.COMING in BY_PERSON
    gone = client.delete(f"/org/suppliers/{s['id']}", headers=h); assert gone.json() == {"items": []}

def test_i_am_coming(client, riya, shop, on):
    h = owner(client); now = M.now_ms(); post = lambda **x: client.post("/org/updates", headers=h, json={"kind": "event", "text": "Tasting evening", "validUntil": now + 3 * 86_400_000, **x})      # noqa: E731
    assert post(startAt=now - 1).status_code == 400 and post(startAt=now + 9 * 86_400_000).status_code == 400
    e = post(startAt=now + 86_400_000, place="At the shop").json(); assert e["coming"] == 0 and e["place"] == "At the shop"
    url = f"/companies/{shop}/updates/{e['id']}/coming"; yes = lambda y: client.put(url, headers=riya, json={"yes": y}).json()      # noqa: E731
    assert yes(True) == yes(True) == {"id": e["id"], "startAt": e["startAt"], "place": "At the shop", "coming": 1, "iAmComing": True}
    mine = client.get("/org/updates", headers=h).json()["items"][0]; assert mine["coming"] == 1 and "riya" not in str(mine).lower()      # how many, never who
    assert yes(False)["coming"] == 0; yes(True); client.delete(f"/org/updates/{e['id']}", headers=h)
    with SessionLocal() as db: X.forget_gone(db); assert not db.query(M.KV).filter(M.KV.ns == X.COMING).count()

def test_a_page_at_a_chosen_time(client, admin):
    from app.routes_pages import publish_later
    client.delete("/admin/pages/later-test", headers=admin); client.post("/admin/pages", headers=admin, json={"slug": "later-test", "kind": "blog", "title": "Later", "body": "Words"}); url = "/admin/pages/later-test/later"
    assert client.post(url, headers=admin, json={"at": 5}).status_code == 400 and client.post(url, headers=admin, json={"at": M.now_ms() + 60_000}).json()["publishAt"]
    with SessionLocal() as db:
        assert publish_later(db) == 0 and not db.get(M.Page, "later-test").published
        r = db.get(M.KV, ("page_later", "later-test")); r.value = {**r.value, "at": M.now_ms() - 1}; db.commit(); assert publish_later(db) == 1 and publish_later(db) == 0; db.expire_all(); assert db.get(M.Page, "later-test").published
    assert client.post(url, headers=admin, json={"at": M.now_ms() + 60_000}).status_code == 409; client.delete("/admin/pages/later-test", headers=admin)
