"""RAJI's 15 helpers for staff: OFF, each on by itself, only with its right, counts from our own records, and a request that changes nothing."""
import pytest
from sqlalchemy import delete, select
from app import makerchecker as MC, models as M, models_lift as L, models_shop as S, raji_helpers as H
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_app_family import second_staff
R = {"reason": "checked for the test"}; STORE = "sst_helpers"

@pytest.fixture()
def on(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", "rjiAdmin", "rajiHelpers"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    def wipe():
        with SessionLocal() as db:
            db.execute(delete(M.KV).where(M.KV.ns == "rji", M.KV.key == H.KEY)); db.execute(delete(MC.ApprovalRequest).where(MC.ApprovalRequest.target == "raji.prepared"))
            db.execute(delete(S.ShopBooking).where(S.ShopBooking.store_id == STORE)); db.execute(delete(S.ShopOffer).where(S.ShopOffer.id.like("sof_help%"))); db.execute(delete(L.LiftOrder).where(L.LiftOrder.id.like("lor_help%"))); db.execute(delete(S.ShopStore).where(S.ShopStore.id == STORE)); db.commit()
    wipe(); yield; wipe()

def turn(c, h, key, on_=True, code=200): r = c.put(f"/admin/rji/helpers/{key}", headers=h, json={"on": on_, **R}); assert r.status_code == code, r.text; return r
def found(c, h, key): r = c.get(f"/admin/rji/helpers/{key}", headers=h); assert r.status_code == 200, r.text; return {x["id"]: x for x in r.json()["items"]}

def test_off_and_only_for_staff(client, admin, riya, on, monkeypatch):
    assert client.get("/admin/rji/helpers", headers=riya).status_code == 403 and client.get("/admin/rji/helpers").status_code == 401
    xs = client.get("/admin/rji/helpers", headers=admin).json(); assert len(xs["items"]) == 15 and not any(x["on"] for x in xs["items"])
    assert client.get("/admin/rji/helpers/tables", headers=admin).status_code == 409 and client.get("/admin/rji/helpers/nope", headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], "rajiHelpers", False)
    for m, p in (("get", ""), ("get", "/tables")): assert getattr(client, m)(f"/admin/rji/helpers{p}", headers=admin).status_code == 404
    turn(client, admin, "tables", code=404)

def test_every_check_of_all_fifteen_can_be_counted(client, admin, on):
    for k in H.HELPERS:
        turn(client, admin, k); xs = found(client, admin, k)
        assert len(xs) == len(H.HELPERS[k][4]) and all(isinstance(x["n"], int) and x["n"] >= 0 and x["why"] and x["page"].startswith("/") for x in xs.values()), (k, xs)
        turn(client, admin, k, False)

def test_each_right_sees_its_own_helpers(client, admin, on):
    h = second_staff(client)
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=h).json()["id"]).role = "support"; db.commit()
    keys = {x["key"] for x in client.get("/admin/rji/helpers", headers=h).json()["items"]}
    assert "support" in keys and not keys & {"payments", "gst", "settlement", "prices"}
    turn(client, admin, "payments"); assert client.get("/admin/rji/helpers/payments", headers=h).status_code == 403; turn(client, h, "support", code=403)

def test_bookings_offers_and_lifts_are_counted(client, admin, on):
    for k in ("tables", "coupons", "restaurants", "zones", "rides", "prices"): turn(client, admin, k)
    was = {k: {i: x["n"] for i, x in found(client, admin, k).items()} for k in ("tables", "coupons", "restaurants", "zones", "rides")}; now = M.now_ms(); hint = found(client, admin, "prices")["hint"]["n"]
    with SessionLocal() as db:
        db.add(S.ShopStore(id=STORE, owner_id="usr_riya", name="Helpers Test", state="open", town="Goa", state_code="GA", hours={})); db.flush()
        for i, (st, at, begin, data) in enumerate((("asked", now - 3 * H.HOUR, now + H.HOUR, {}), ("asked", now, now + 5 * H.DAY, {}), ("asked", now - 3 * H.HOUR, now + H.HOUR, {"home": {"x": 1}}), ("yes", now - 9 * H.DAY, now - 3 * H.DAY, {}))):
            db.add(S.ShopBooking(id=f"sbk_help{i}", store_id=STORE, user_id="usr_riya", from_at=begin, state=st, at=at, data=data, key=f"help-{i}"))
        db.add_all([S.ShopOffer(id="sof_help1", name="Over", state="live", until_at=now - 1000), S.ShopOffer(id="sof_help2", name="Used", state="live", most_uses=2, used=2), S.ShopOffer(id="sof_help3", name="Fine", state="live")])
        base = dict(person_id="usr_riya", service="bike", from_name="A", to_name="B", km=5, state_code="GA", end_at=now + H.HOUR)
        db.add(L.LiftOrder(id="lor_help_p", number="LF-HELP-P", key="hp", state="asking", later_at=now + H.HOUR, begin_at=now + H.HOUR, **base))
        for i in range(10): db.add(L.LiftOrder(id=f"lor_help{i}", number=f"LF-HELP-{i}", key=f"h{i}", state="ended" if i < 6 else "done", driver_id=None if i < 6 else "usr_riya", offer=3000, begin_at=now - H.DAY, state_at=now - 2 * H.DAY, **base))
        db.commit()
    new = {k: {i: x["n"] - was[k][i] for i, x in found(client, admin, k).items()} for k in was}
    assert new["tables"] == {"no_answer": 1, "soon": 1, "not_closed": 1, "lost": 0, "offer_over": 0}      # a visit at home is not a table
    assert new["coupons"] == {"over": 1, "used": 1, "ending": 0, "waiting": 0} and new["restaurants"]["no_hours"] == 1 and new["restaurants"]["nothing"] == 1 and new["zones"]["no_point"] == 1 and new["rides"]["planned"] == 1
    x = found(client, admin, "prices")["hint"]; assert x["n"] == hint + 1 and "GA, bike: nobody took 6 of 10; the middle offer was ₹30." in x["more"] and "you decide" in x["more"]
    assert "usr_riya" not in str(found(client, admin, "tables")) and "Helpers Test" not in str(found(client, admin, "restaurants"))

def test_staff_of_some_places_see_only_those(client, admin, on, monkeypatch):
    from app import shop_admin as SA
    turn(client, admin, "restaurants"); turn(client, admin, "coupons")
    with SessionLocal() as db: db.add(S.ShopStore(id=STORE, owner_id="usr_riya", name="Helpers Test", state="open", town="Goa", state_code="GA", hours={})); db.commit()
    monkeypatch.setattr(SA, "where_of", lambda db, a: SA.Where(("GA",))); ga = found(client, admin, "restaurants")["no_hours"]["n"]
    monkeypatch.setattr(SA, "where_of", lambda db, a: SA.Where(("SK",))); assert ga >= 1 and found(client, admin, "restaurants")["no_hours"]["n"] == 0
    assert all(x["n"] is None and "all of India" in x["more"] for x in found(client, admin, "coupons").values())

def test_a_check_that_breaks_says_so(client, admin, on, monkeypatch):
    turn(client, admin, "gst"); n, t, r, p, cs = H.HELPERS["gst"]
    def bad(*a): raise RuntimeError("x")
    monkeypatch.setitem(H.HELPERS, "gst", (n, t, r, p, [H.Check("number", "a", "b", "/money", bad, True), cs[1]])); xs = found(client, admin, "gst"); assert xs["number"]["n"] is None and "couldn't" in xs["number"]["more"] and xs["no_rate"]["n"] is not None

def test_a_request_needs_somebody_else_and_changes_nothing(client, admin, on):
    turn(client, admin, "coupons"); url = "/admin/rji/helpers/coupons/prepare"; ask = {"check": "over", "note": "End this old offer today, please"}
    def offer(): 
        with SessionLocal() as db: x = db.get(S.ShopOffer, "sof_help1"); return x and x.state
    if not found(client, admin, "coupons")["over"]["n"]: assert client.post(url, headers=admin, json=ask).status_code == 409      # nothing to decide
    with SessionLocal() as db: db.add(S.ShopOffer(id="sof_help1", name="Over", state="live", until_at=M.now_ms() - 1000)); db.commit()
    r = client.post(url, headers=admin, json=ask); assert r.status_code == 202, r.text
    rid = r.json()["request"]["id"]; assert client.post(url, headers=admin, json=ask).status_code == 409      # one at a time
    assert client.post(f"/admin/approvals/requests/{rid}/approve", headers=admin, json={"note": "ok"}).status_code == 403      # never one's own
    with SessionLocal() as db: a2 = M.User(id="u_help2", email="help2@example.test", name="Two", handle="help_two", password_hash="x", role="owner"); out = MC.decide(db, rid, a2, True, "fine"); assert out.status == "executed" and out.result["ok"] is True
    assert offer() == "live"
    assert client.post("/admin/rji/helpers/tables/prepare", headers=admin, json=ask).status_code == 409

def test_the_help_pages_are_drafts_once(client, admin, on, monkeypatch):
    slugs = [p[0] for p in H.PAGES]
    with SessionLocal() as db: db.execute(delete(M.Page).where(M.Page.slug.in_(slugs))); db.commit()
    try:
        assert client.post("/admin/rji/helpers-pages", headers=admin).json()["drafts"] == slugs and client.post("/admin/rji/helpers-pages", headers=admin).json() == {"category": False, "drafts": []}
        assert client.get(f"/support/help/{slugs[0]}").status_code == 404
        with SessionLocal() as db:
            for p in db.scalars(select(M.Page).where(M.Page.slug.in_(slugs))): assert p.published is False; p.published = True
            db.commit()
        assert client.get(f"/support/help/{slugs[0]}").status_code == 404      # published, but the switch is off
        monkeypatch.setitem(BASE["features"], "rajiBookingHelp", True); assert client.get(f"/support/help/{slugs[0]}").status_code == 200
        assert slugs[5] in [x["slug"] for x in client.get("/support/help/search?q=GST bill").json()["items"]]
    finally:
        with SessionLocal() as db: db.execute(delete(M.Page).where(M.Page.slug.in_(slugs))); db.commit()

def test_the_doors_exist():
    import pathlib, re
    root = pathlib.Path(__file__).parents[2]; app = (root / "mobile/src/screens/extras/index.ts").read_text() + (root / "mobile/src/navigation/routes.ts").read_text(); adm = (root / "admin/src/App.tsx").read_text()
    from app import shop_admin as SA
    for *_, doors in H.PAGES:
        for _, r in doors: assert re.search(rf"\b{r}\b", app), r
    for h in H.HELPERS.values():
        for c in h[4]:
            if "desk=" in c.page: assert c.page.split("desk=")[1] in SA.DESKS, c.page
            else: assert f"['{c.page[1:]}'," in adm, c.page
