"""Old wishes of 25 Nov, all OFF: ad bundles, a Hood with a sponsor, choose what happens next, income that comes back every month, hide at once."""
import pytest
from app import loop_paths as LP, models as M, models_ads as A, statements as ST
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login

pytestmark = pytest.mark.usefixtures("dated")
KEYS = ("adBundles", "hoodSponsor", "loopPaths", "financeRepeating", "quickHide")
def on(client, admin, *keys): assert client.put("/admin/config/base", headers=admin, json={"features": {k: k in keys for k in KEYS} | {"ads": True}}).status_code == 200
@pytest.fixture
def u5(client): return login(client, "u5@demo.vibeloop.app")
@pytest.fixture
def biz(client, u5):
    with SessionLocal() as db:
        a = db.query(A.Advertiser).filter_by(owner_id="u5").first()
        if not a: a = A.Advertiser(owner_id="u5", business_name="Idli House", email="i@example.com", category="food"); db.add(a)
        a.status = "verified"; db.commit(); return a.id

def test_all_off(client, admin, riya, u5, biz):
    assert not any(BASE["features"][k] for k in KEYS)
    for p, h in (("/business/ad-bundles", u5), ("/posts/x/choices", riya), ("/towns/x/sponsor", riya), ("/admin/finance/repeating", admin)): assert client.get(p, headers=h).status_code == 404, p

def test_a_bundle_needs_a_price_and_open_places(client, admin, u5, biz):
    on(client, admin, "adBundles"); n = client.get("/admin/ads/bundles", headers=admin).json()["seen"]
    b = {"name": "Week", "line": "", "placements": ["feed"], "days": 7, "price": None, "on": True}
    put = lambda items, seen: client.put("/admin/ads/bundles", headers=admin, json={"items": items, "seen": seen})      # noqa: E731
    assert put([b], n).status_code == 400 and put([{**b, "placements": ["moon"], "price": 100_000}], n).status_code == 400 and put([{**b, "price": 100_050}], n).status_code == 400
    assert put([{**b, "price": 10_000_000}, {**b, "name": "Later", "on": False}], n).status_code == 200 and put([], n).status_code == 409
    got = client.get("/business/ad-bundles", headers=u5); assert got.status_code == 200, got.text
    assert [x["name"] for x in got.json()["items"]] == ["Week"] and client.get("/admin/ads/bundles", headers=u5).status_code == 403

def test_a_hood_gets_a_sponsor_only_after_two_yes(client, admin, riya, u5, biz):
    on(client, admin, "hoodSponsor")
    with SessionLocal() as db: t = M.Town(name="Spons Hood", owner_id="usr_riya"); db.add(t); db.flush(); tid = t.id; db.add(M.TownMember(town_id=tid, user_id="usr_riya", role="owner")); db.commit()
    at = lambda: next((x["at"] for x in client.get("/admin/hood-sponsors", headers=admin).json()["items"] if x["town"] == tid), 0); page = lambda h: client.get(f"/towns/{tid}/sponsor", headers=h).json(); staff = lambda yes: client.post(f"/admin/hood-sponsors/{tid}/{biz}", headers=admin, json={"yes": yes, "reason": "looked at it", "at": at()})      # noqa: E731
    ask = {"words": "Hot idli from six", "url": "https://example.com", "days": 10}
    assert client.post(f"/business/hood-sponsor/{tid}", headers=u5, json={**ask, "url": "http://x.in"}).status_code == 422 and client.post(f"/business/hood-sponsor/{tid}", headers=u5, json={**ask, "days": 3650}).status_code == 400
    r = client.post(f"/business/hood-sponsor/{tid}", headers=u5, json=ask); assert r.status_code == 200, r.text
    assert client.post(f"/business/hood-sponsor/{tid}", headers=u5, json=ask).status_code == 409 and staff(True).status_code == 409
    assert page(u5)["asks"] == [] and page(u5)["sponsor"] is None and page(riya)["asks"][0]["id"] == biz
    assert client.post(f"/towns/{tid}/sponsor/{biz}", headers=u5, json={"accept": True, "at": at()}).status_code == 403
    old = at(); off = client.delete(f"/business/hood-sponsor/{tid}", headers=u5).json(); again = client.post(f"/business/hood-sponsor/{tid}", headers=u5, json=ask)
    assert off["mine"] is None and again.status_code == 409      # a waiting time
    with SessionLocal() as db: r = db.get(M.KV, ("hoodsponsor", f"{tid}:{biz}")); r.value = {**r.value, "closed": M.now_ms() - 31 * 86_400_000}; db.commit()
    ask = {**ask, "words": "Other words now"}; assert client.post(f"/business/hood-sponsor/{tid}", headers=u5, json=ask).status_code == 200 and at() != old
    assert client.post(f"/towns/{tid}/sponsor/{biz}", headers=riya, json={"accept": True, "at": old}).status_code == 409      # nobody says yes to words they did not see
    assert client.post(f"/towns/{tid}/sponsor/{biz}", headers=riya, json={"accept": True, "at": at()}).status_code == 200 and page(u5)["sponsor"] is None
    assert client.post(f"/admin/hood-sponsors/{tid}/{biz}", headers=admin, json={"yes": True, "reason": "looked at it", "at": old}).status_code == 409
    assert staff(True).status_code == 200 and page(u5)["sponsor"]["words"] == ask["words"]
    with SessionLocal() as db: r = db.get(M.User, "usr_riya"); was = r.profile; r.profile = {k: v for k, v in was.items() if k != "birthDate"}; db.commit()
    p = page(riya); assert p["sponsor"] is None and p["running"] is True      # no known age, no advertising; the owner can still end it
    with SessionLocal() as db: db.get(M.User, "usr_riya").profile = was; db.commit()
    with SessionLocal() as db: db.get(A.Advertiser, biz).status = "suspended"; db.commit()
    assert page(riya)["sponsor"] is None
    with SessionLocal() as db: db.get(A.Advertiser, biz).status = "verified"; db.commit()
    gone = client.delete(f"/towns/{tid}/sponsor/now", headers=riya); assert gone.status_code == 200 and page(u5)["sponsor"] is None

def test_choices_open_only_what_the_viewer_may_see(client, admin, riya, u5):
    on(client, admin, "loopPaths")
    with SessionLocal() as db:
        ps = [M.Post(author_id="usr_riya", kind="photo", text=f"path {i}") for i in range(3)] + [M.Post(author_id="u5", kind="photo", text="theirs")]; db.add_all(ps); db.commit(); a, b, c, x = [p.id for p in ps]
    put = lambda items: client.put(f"/posts/{a}/choices", headers=riya, json={"items": [{"words": w, "postId": p} for w, p in items]})      # noqa: E731
    assert put([("Theirs", x)]).status_code == 400 and put([("Me", a)]).status_code == 400 and client.get(f"/posts/{a}/choices", headers=u5).status_code == 404
    assert put([("Go left", b), ("Go right", c)]).status_code == 200
    with SessionLocal() as db: assert [w["words"] for w in LP.choices(db, [a], db.get(M.User, "u5"))[a]] == ["Go left", "Go right"]; db.get(M.Post, b).hidden = True; db.commit()
    with SessionLocal() as db: assert [w["words"] for w in LP.choices(db, [a], db.get(M.User, "u5"))[a]] == ["Go right"]
    assert put([]).json()["items"] == []
    on(client, admin)
    with SessionLocal() as db: assert LP.choices(db, [a], db.get(M.User, "u5")) == {}

def test_a_year_is_brought_to_thirty_days_and_unpaid_is_left_out(client, admin):
    on(client, admin, "financeRepeating"); now = M.now_ms(); far = now + 400 * 86_400_000
    with SessionLocal() as db: was = ST.repeating(db, now, True)["month"]
    with SessionLocal() as db:
        p = M.Plan(name="Rep year", period="year", prices={}); db.add(p); db.flush(); pid = p.id
        for st, amount in (("paid", 365_000), ("created", 999_000), ("paid", 0)):
            o = M.Order(user_id="usr_riya", kind="subscription", ref_id=pid, amount=amount, provider="t", status=st, test_mode=True); db.add(o); db.flush()
            db.add(M.Subscription(user_id="usr_riya", plan_id=pid, renews_at=far, order_id=o.id))
        db.commit()
    with SessionLocal() as db:
        r = ST.repeating(db, now, True); mine = next(x for x in r["plans"] if x["id"] == pid)
        from app.routes_subs import period_ms
        assert mine["count"] == 1 and mine["month"] == round(365_000 * ST.MONTH / period_ms(db, pid)) and r["month"] - was == pytest.approx(mine["month"], abs=1) and pid not in str(ST.repeating(db, now))
    assert client.get("/admin/finance/repeating", headers=admin).json()["year"] >= 0
    on(client, admin)
