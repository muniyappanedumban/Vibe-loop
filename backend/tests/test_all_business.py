"""Growth 03 and 05: all kinds of business in one list, with the source; "this is mine" and "take it away" decided by staff (businessList, OFF)."""
import pytest
from sqlalchemy import delete, select
from app import all_business as AB, models as M, shop_admin as SA, travel as T
from app.config_resolver import BASE
from app.db import SessionLocal
from app.geo_india import GeoDistrict, GeoPin
pytestmark = pytest.mark.usefixtures("dated")
def ok(r, code=200): assert r.status_code == code, r.text[:300]; return r.json()


@pytest.fixture()
def world(client, riya, monkeypatch):
    for k in ("businessList", "travel", "travelMap", "travelNearMe"): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(T, "hidden_kinds", lambda *a: {"bar"})
    monkeypatch.setattr(AB, "_checked", lambda db, orgs=None, owner=None, me="": {} if me == "usr_blocked" else {"org1": "Meena Foods"} if owner == "usr_riya" or "org1" in (orgs or []) else {})
    with SessionLocal() as db:
        db.execute(delete(M.KV).where(M.KV.ns.in_((AB.CLAIM, AB.AWAY, AB.HID, AB.MINE)))); db.execute(delete(T.TravelPlace).where(T.TravelPlace.area == "Testpur"))
        db.merge(GeoDistrict(id="TN:testpur", state_code="TN", name="Testpur")); db.merge(GeoPin(pin="699901", state_code="TN", district_id="TN:testpur", office="Testpur", lat=9.01, lng=78.01))
        for i, n, k, la in (("bt1", "Anbu Mess", "restaurant", 9.01), ("bt2", "Selvi Stores", "shop", 9.012), ("bt3", "Far Hotel", "hotel", 9.2), ("bt4", "Old Fort", "attraction", 9.01)): db.add(T.TravelPlace(id=i, area="Testpur", name=n, kind=k, cell="{}:{}".format(*T._cell(la, 78.01)), lat=la, lng=78.01, phone="98400 00000"))
        db.commit()
    yield client, riya
    with SessionLocal() as db: db.execute(delete(T.TravelPlace).where(T.TravelPlace.area == "Testpur")); db.execute(delete(M.KV).where(M.KV.ns.in_((AB.CLAIM, AB.AWAY, AB.HID, AB.MINE)))); db.commit()
def names(c, h, q): return [x["name"] for x in ok(c.get(f"/business-list?{q}", headers=h))["items"] if x["type"] == "place"]


def test_by_district_pin_and_distance(world):
    c, h = world; r = ok(c.get("/business-list?pin=699901", headers=h)); p = [x for x in r["items"] if x["type"] == "place"]; assert [x["name"] for x in p] == ["Anbu Mess", "Selvi Stores"] and p[0]["claimed"] is None and "loopvib.com/licences" in p[0]["source"] and p[0]["sourceAt"] and "98400" not in str(r)
    assert names(c, h, "district=TN:testpur") == ["Anbu Mess", "Selvi Stores"] and names(c, h, "lat=9.01&lng=78.01&km=25") == ["Anbu Mess", "Selvi Stores", "Far Hotel"] and names(c, h, "pin=699901&kind=food") == ["Anbu Mess"] and names(c, h, "pin=699901&q=selvi") == ["Selvi Stores"]
    ok(c.get("/business-list", headers=h), 422); ok(c.get("/business-list?pin=699902", headers=h), 404)


def test_mine_and_away(world, admin):
    c, h = world; ok(c.post("/business-list/bt1/mine", json={"note": "My name is on the board"}, headers=admin), 409); ok(c.post("/business-list/bt1/mine", json={"note": "My name is on the board"}, headers=h)); ok(c.post("/business-list/bt1/mine", json={"note": "once more"}, headers=h), 409)
    with SessionLocal() as db:
        a = db.scalar(select(M.User).where(M.User.role == "owner")); rows = AB.read(db, a, SA.Ask(SA.Where()))["rows"]; rid = next(r["id"] for r in rows if r["cells"][0] == "Anbu Mess"); assert {x["key"] for x in AB.one(db, a, rid)["actions"]} == {"yes", "no"}
        AB.act(db, a, rid, "yes", "The licence shows it", {}); db.commit(); assert [x["key"] for x in AB.one(db, a, rid)["actions"]] == ["no"]
    assert next(x for x in ok(c.get("/business-list?pin=699901", headers=h))["items"] if x["id"] == "bt1")["claimed"] == {"id": "org1", "name": "Meena Foods"}
    with SessionLocal() as db: assert AB.claimed(db, ["bt1"], "usr_blocked") == {} and AB.claimed(db, ["bt1"], "usr_riya")      # a block hides the name: business_site.businesses(uid)
    ok(c.post("/business-list/bt1/mine", json={"note": "also mine"}, headers=h), 409)
    ok(c.post("/business-list/bt2/remove", json={"why": "home"}, headers=h))
    with SessionLocal() as db:
        a = db.scalar(select(M.User).where(M.User.role == "owner")); AB.act(db, a, "bizremove|bt2:usr_riya", "yes", "It is a home", {}); db.commit()
        T._load(db, T.FileIn(area="Testpur", places=[{"id": i, "name": n, "kind": "shop", "lat": 9.01, "lng": 78.01} for i, n in (("bt2", "Selvi Stores"), ("bt5", "New Shop"))])); db.commit()
    assert names(c, h, "pin=699901") == ["New Shop"] and {(x["what"], x["state"]) for x in ok(c.get("/business-list/asked", headers=h))["items"]} == {("mine", "yes"), ("remove", "yes")}


def test_my_lists_and_off(world, monkeypatch):
    c, h = world; it = [{"type": "place", "id": "bt1", "name": "Anbu Mess"}]; l = ok(c.put("/business-lists/new", json={"name": "To call", "items": it * 2}, headers=h))["items"][0]; assert len(l["items"]) == 1
    ok(c.put(f"/business-lists/{l['id']}", json={"name": "Done", "items": []}, headers=h)); ok(c.put("/business-lists/nope", json={"name": "x", "items": []}, headers=h), 404); monkeypatch.setitem(BASE["features"], "businessList", False)
    ok(c.get("/business-list?pin=699901", headers=h), 404); assert ok(c.get("/business-lists", headers=h))["items"][0]["name"] == "Done"; left = ok(c.delete(f"/business-lists/{l['id']}", headers=h)); assert left["items"] == []


def _more(*ps):
    with SessionLocal() as db:
        for i, n, k, la, hrs in ps: db.add(T.TravelPlace(id=i, area="Testpur", name=n, kind=k, cell="{}:{}".format(*T._cell(la, 78.01)), lat=la, lng=78.01, hours=hrs))
        db.commit()

def test_open_now_once_and_every_kind(world):
    """Only places that say their hours count as open; a point and a building of one shop are one line; schools, repairs and offices are there."""
    c, h = world; _more(("bt6", "Selvi Stores", "shop", 9.0123, ""), ("bt7", "Day And Night Garage", "repair", 9.01, "24/7"), ("bt8", "Vaigai Tailors", "tailor", 9.01, ""), ("bt9", "Selvi Stores", "shop", 9.03, ""))
    assert names(c, h, "district=TN:testpur") == ["Anbu Mess", "Day And Night Garage", "Selvi Stores", "Vaigai Tailors"] or names(c, h, "lat=9.01&lng=78.01&km=25").count("Selvi Stores") == 2      # 2 km away: another shop
    assert names(c, h, "pin=699901&open=true") == ["Day And Night Garage"] and names(c, h, "pin=699901&kind=repair") == ["Day And Night Garage"] and names(c, h, "pin=699901&kind=wear") == ["Vaigai Tailors"]
    assert {"learn", "repair", "office", "wear"} <= {k["key"] for k in ok(c.get("/business-list?pin=699901", headers=h))["kinds"]}

def test_a_proof_photo_is_for_staff_only_and_goes_with_the_answer(world, admin):
    import base64
    c, h = world; png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="); url = ok(c.post("/media", files={"file": ("a.png", png, "image/png")}, headers=h))["url"].split("?")[0]
    assert c.post("/business-list/bt1/mine", json={"note": "Not my photo", "photo": "/media/" + "f" * 32 + ".png"}, headers=h).status_code >= 400
    ok(c.post("/business-list/bt1/mine", json={"note": "The board over the door", "photo": url}, headers=h)); uses = lambda db: db.scalar(select(M.MediaUse).where(M.MediaUse.place == "bizclaim"))
    with SessionLocal() as db:
        a = db.scalar(select(M.User).where(M.User.role == "owner")); other = db.scalar(select(M.User).where(M.User.id.notin_([a.id, "usr_riya"]), M.User.role.notin_(("owner", "admin")))); ref = uses(db).ref_id; rid = "bizclaim|" + ref
        assert AB.one(db, a, rid)["pictures"] and AB.may_see(db, a, ref) and AB.may_see(db, db.get(M.User, "usr_riya"), ref) and not AB.may_see(db, other, ref)
        AB.act(db, a, rid, "no", "It is another shop", {}); db.commit(); assert uses(db) is None and "photo" not in db.get(M.KV, ("bizclaim", ref)).value
    assert "/media/" not in str(ok(c.get("/business-list/asked", headers=h)))


def test_farm_markets_only_with_the_switch(world, monkeypatch):
    """Next phase 56 farmerMap (OFF): a "Farm produce and markets" kind over the open map data's markets."""
    c, h = world
    assert "farm" not in [k["key"] for k in ok(c.get("/business-list?pin=699901", headers=h))["kinds"]]; ok(c.get("/business-list?pin=699901&kind=farm", headers=h), 422)
    monkeypatch.setitem(BASE["features"], "farmerMap", True); monkeypatch.setitem(AB.KINDS, "farm", ("Farm produce and markets", ("restaurant",)))   # the test town has no market
    assert names(c, h, "pin=699901&kind=farm") == ["Anbu Mess"]


def test_claim_by_sms_code_uses_the_one_sms_path(world, monkeypatch):
    """placeClaimSms (OFF): a code to the map's phone number for the place; the fake sender only; staff photo check stays the other way."""
    from app import auth_otp, places_next as PN
    c, h = world
    with SessionLocal() as db: db.get(T.TravelPlace, "bt1").phone = "98765 43210"; db.get(T.TravelPlace, "bt2").phone = ""; db.commit()
    ok(c.post("/business-list/bt1/sms-code", headers=h), 404)
    monkeypatch.setitem(BASE["features"], "placeClaimSms", True)
    monkeypatch.setattr(auth_otp, "deliver", lambda *a, **k: None); ok(c.post("/business-list/bt1/sms-code", headers=h), 503)      # SMS not set up: photo check
    got = []; monkeypatch.setattr(auth_otp, "deliver", lambda db, ch, to, name, code, kind="": got.append((ch, to, code)) or True)
    r = ok(c.post("/business-list/bt1/sms-code", headers=h)); assert got[0][:2] == ("sms", "+919876543210") and r["sentTo"].endswith("210") and "98765" not in r["sentTo"]
    ok(c.post("/business-list/bt1/sms-code", headers=h), 429)                                             # a minute between codes
    ok(c.post("/business-list/bt1/sms-check", json={"code": "000000" if got[0][2] != "000000" else "111111"}, headers=h), 422)
    ok(c.post("/business-list/bt1/sms-check", json={"code": got[0][2]}, headers=h))
    with SessionLocal() as db: v = db.get(M.KV, (AB.CLAIM, "bt1:usr_riya")).value; assert v["state"] == "yes" and v["by"] == "sms"
    ok(c.post("/business-list/bt2/sms-code", headers=h), 409)                                             # no phone on the map: photo instead
    with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns == PN.SMS_NS)); db.commit()
