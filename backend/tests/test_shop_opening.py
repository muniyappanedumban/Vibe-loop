"""Before the shop opens: a part can't be turned on while one of its lines is open, by any door; what is typed becomes the real fee; the papers are staff's only."""
import pytest
from sqlalchemy import delete, select
from app import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_opening as SO
from app.db import SessionLocal
from tests.test_v6 import u  # noqa: F401
R = "checked for the test"; URL = "/admin/shop/desks/opening"; YES = {"who": "A. Person", "day": "2026-12-01", "ref": "No 12"}

@pytest.fixture(autouse=True)
def clean(client):
    def wipe():
        with SessionLocal() as db:
            db.execute(delete(S.ShopFeeRule)); db.execute(delete(S.ShopPlan)); db.execute(delete(M.KV).where(M.KV.ns == "shop", M.KV.key.in_(("opening", "ruleWords", "sending", "liftpermits")))); db.commit()
    wipe(); yield; wipe()

def fill(client, h, key, values, action="fill"): return client.post(f"{URL}/{key}", headers=h, json={"action": action, "values": values, "reason": R})

def test_nothing_is_done_at_the_start(client, admin):
    with SessionLocal() as db: assert all(not SO.line(db, k)[0] for k in SO.LINES if k not in ("officer", "live_words")) and {p for x in SO.LINES.values() for p in x[3]} <= {"shop", *SA.PARTS}
    r = client.get(URL, headers=admin).json(); assert len(r["rows"]) == len(SO.LINES) - len(SO.LIVE) and not r.get("settings")

def test_no_door_opens_a_part_early(client, admin):
    """The switch, the whole layer and a plan's layer."""
    r = client.put("/admin/features/center/shop/switch", headers=admin, json={"on": True, "reason": R}); assert r.status_code == 409 and "Still needed" in r.json()["detail"]
    base = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.put("/admin/config/base", headers=admin, json={**base, "features": {**(base.get("features") or {}), "shopFood": True}}).status_code == 409
    for layer in ("base", "plan:plus"):
        with SessionLocal() as db, pytest.raises(Exception) as e: SO.refuse(db, layer, {}, {"features": {"shopUpi": True}})
        assert e.value.status_code == 409
    with SessionLocal() as db:
        SO.refuse(db, "user:x", {}, {"features": {"shop": True, "shopQuick": True}}); SO.refuse(db, "base", {"features": {"shopFood": True}}, {"features": {"shopFood": True, "shopVoice": True}}); SO.refuse(db, "base", {"features": {"shopFood": True}}, {"features": {"shopFood": False}})
        with pytest.raises(Exception): SO.refuse(db, "user:x", {}, {"features": {"shopCards": True}})

def test_typed_amounts_are_the_fees(client, admin, monkeypatch):
    """Paise and percent as typed; the second save ends the first rule; the accountant's GST goes on top of a store's fee and inside a buyer's."""
    assert fill(client, admin, "stores", {"opening": 49900, "sale": None}).status_code == 422 and fill(client, admin, "stores", {"opening": -1, "sale": 2}).status_code == 422
    assert fill(client, admin, "stores", {"opening": 49900, "sale": 2.5, "saleMost": 5000}).status_code == 200
    with SessionLocal() as db: assert SO.line(db, "stores")[0] and "Plans for stores" in SO.waits(db, "shop") and "Opening amount and fee for each sale" not in SO.waits(db, "shop")
    assert fill(client, admin, "stores", {"opening": 59900, "sale": 2.5}).status_code == 200
    with SessionLocal() as db:
        g = db.get(M.MediaFile, "shpaper1") or M.MediaFile(id="shpaper1", owner_id=client.get("/me", headers=admin).json()["id"], mime="image/jpeg", size=9); db.add(g); db.commit()
    tax = {"gst": 18, "who": "The accountant", "day": "2026-12-01", "paper": "/media/shpaper1.jpg"}
    assert fill(client, admin, "tax", {**tax, "paper": "/media/nothere1.jpg"}).status_code == 422; r = fill(client, admin, "tax", tax); assert r.status_code == 200, r.text
    with SessionLocal() as db: assert not any("gstBps" in x for x in B.fee_rules(db))      # typed, but our GST number isn't in yet: not taken
    monkeypatch.setattr("app.gst.on", lambda _db: True)
    with SessionLocal() as db:
        live = {x["kind"]: x for x in B.fee_rules(db)}; assert len(B.fee_rules(db)) == 2 and live["opening"]["amount"] == 59900 and live["opening"]["gstBps"] == 1800 and live["opening"]["gstOnTop"] and live["sale_fee"]["bps"] == 250 and not live["sale_fee"].get("most")
        assert len(list(db.scalars(select(S.ShopFeeRule)))) == 6
    d = client.get(f"{URL}/tax", headers=admin).json(); assert d["tags"][0] == "Not given" and "TCS and TDS" in str(d["facts"])      # their one home is Tax rules
    monkeypatch.setattr("app.tax_rules.on", lambda _db: True)
    with SessionLocal() as db: db.merge(M.KV(ns="money", key="tax_rules", value={"tcsBps": 50, "tdsBps": 10})); db.commit()
    d = client.get(f"{URL}/tax", headers=admin).json(); assert d["tags"][0] == "Given" and d["pictures"][0].startswith("/media/shpaper1.jpg?")
    assert fill(client, admin, "tax", {}, "clear").status_code == 200 and client.get(f"{URL}/tax", headers=admin).json()["tags"][0] == "Not given"
    with SessionLocal() as db: db.delete(db.get(M.MediaFile, "shpaper1")); db.commit()

def test_a_person_says_it_with_a_day(client, admin, riya):
    assert fill(client, admin, "phones", {"who": "Testers"}).status_code == 422 and fill(client, admin, "phones", {**YES, "day": "2099-01-01"}).status_code == 422 and fill(client, riya, "phones", YES).status_code == 403
    assert fill(client, admin, "phones", YES).status_code == 200
    with SessionLocal() as db: assert SO.waits(db, "shopQuick") == ["Buyer's fee and delivery prices"]
    r = fill(client, admin, "food", {**YES, "ends": "2020-01-01", "paper": None}); assert r.status_code == 422

def test_the_words_change_and_the_rules_stay(client, admin):
    u_ = "/admin/shop/desks/always"; k = "right"
    assert client.put(u_, headers=admin, json={"values": {k: "short"}, "reason": R}).status_code == 422 and client.put(u_, headers=admin, json={"values": {k: "We always put it right for you."}, "reason": R}).status_code == 200
    with SessionLocal() as db: assert SO.words(db)[k] == "We always put it right for you." and SO.words(db)["stars"] == SO.RULES["stars"][0]
    assert client.get("/shop/rules", headers=admin).status_code == 404      # the shop is off

def test_when_money_is_sent(client, admin, monkeypatch):
    from app.config_resolver import BASE
    u_ = "/admin/shop/desks/sending"; put = lambda **v: client.put(u_, headers=admin, json={"values": v, "reason": R}).status_code  # noqa: E731
    assert client.get(u_, headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], "shop", True); assert client.get(u_, headers=admin).json()["rows"] == []
    assert put(storeDays=3, least=10000) == 200 and put(storeDays=None) == 422 and put(storeDays=61) == 422 and put(problemWaits=False) == 400 and put(stopOwing=False) == 200
    with SessionLocal() as db: s = SO.sending(db); assert (s["storeDays"], s["driverDays"], s["least"], s["newDays"], s["stopOwing"]) == (3, 2, 10000, None, False)

def test_before_we_go_live(client, admin):
    """The second tab of the same list: not given, given, checked by a person; nothing is marked by us; the server's lines warn."""
    from app import watch as W
    rows = {r["id"]: r["cells"][2] for r in client.get(f"{URL}?tab=live", headers=admin).json()["rows"]}; assert set(rows) == SO.LIVE and rows["live_papers"] == rows["live_backups"] == rows["live_phones"] == "Not given" and not any(v == "Checked" for v in rows.values())
    with SessionLocal() as db: assert "Live payment keys" in SO.waits(db, "shopUpi") and not any(SO.LINES[k][0] in SO.waits(db, "shop") for k in SO.LIVE) and SO.warn_at(db) == {"disk": 90, "memory": None} and not W._memory(db)["firing"]
    assert fill(client, admin, "live_papers", {}, "check").status_code == 409 and fill(client, admin, "live_signing", YES).status_code == 200
    one = client.get(f"{URL}/live_signing", headers=admin).json(); assert one["tags"][0] == "Given"; assert fill(client, admin, "live_signing", {}, "check").status_code == 200 and client.get(f"{URL}/live_signing", headers=admin).json()["tags"][0] == "Checked"
    assert fill(client, admin, "live_signing", YES).status_code == 200 and client.get(f"{URL}/live_signing", headers=admin).json()["tags"][0] == "Given"      # new words are checked again
    with SessionLocal() as db:
        r = db.get(M.KV, ("shop", "opening")); staff = M.User(id="x", handle=r.value["live_signing"]["by"], role="admin")
        with pytest.raises(Exception) as e: SO.act(db, staff, "live_signing", "check", R, {})
        assert e.value.status_code == 409; db.rollback()
    assert fill(client, admin, "live_phones", {"phone": "Phone A", "what": "calls", "ok": "maybe"}, "tried").status_code == 422
    for k in SO.TRIES: assert fill(client, admin, "live_phones", {"phone": "Phone A", "what": k, "ok": "no" if k == "calls" else "yes"}, "tried").status_code == 200
    with SessionLocal() as db: assert not SO.line(db, "live_phones")[0]
    assert fill(client, admin, "live_phones", {"phone": "phone a", "what": "calls", "ok": "yes"}, "tried").status_code == 200
    one = client.get(f"{URL}/live_phones", headers=admin).json(); assert one["tags"][0] == "Given" and len(one["table"]["rows"]) == len(SO.TRIES)
    assert fill(client, admin, "live_server", {"disk": 100, "memory": 80}).status_code == 422 and fill(client, admin, "live_server", {"disk": 1, "memory": 1}).status_code == 200
    with SessionLocal() as db: assert W._disks(db)["firing"] and "Disk now" in str(SO.one(db, M.User(handle="x", role="owner"), "live_server")["facts"])

def test_a_paid_lift_needs_the_states_paper(client, admin):
    """One paper per state and vehicle; only a checked one that has not ended opens it; whoever gave it doesn't check it."""
    from app import lift_permits as LP
    me = client.get("/me", headers=admin).json()["id"]; url = f"{URL}/live_lift"; P = {"state": "tn", "kind": "bike", "who": "Transport office", "day": "2026-12-01", "ref": "No 1", "ends": "2030-01-01", "paper": "/media/liftpaper1.jpg"}
    with SessionLocal() as db: db.merge(M.MediaFile(id="liftpaper1", owner_id=me, mime="image/jpeg", size=3)); db.commit(); assert not LP.paid_ok(db, "TN", "bike")
    assert fill(client, admin, "live_lift", {**P, "state": "ZZ"}, "permit").status_code == 422 and fill(client, admin, "live_lift", {**P, "paper": None}, "permit").status_code == 422 and fill(client, admin, "live_lift", {**P, "ends": "2020-01-01"}, "permit").status_code == 422
    assert fill(client, admin, "live_lift", P, "permit").status_code == 200
    with SessionLocal() as db:
        assert not LP.paid_ok(db, "TN", "bike"); by = LP._all(db)["TN:bike"]["by"]
        with pytest.raises(Exception) as e: LP.act(db, M.User(id="x", handle=by, role="admin"), "permit_ok", {"at": "TN:bike"})
        assert e.value.status_code == 409; db.rollback()
    assert fill(client, admin, "live_lift", {"at": "TN:bike"}, "permit_ok").status_code == 200 and client.get(url, headers=admin).json()["tags"][0] == "Checked"
    with SessionLocal() as db:
        assert LP.paid_ok(db, "TN", "bike") and not LP.paid_ok(db, "TN", "car") and not LP.paid_ok(db, "KA", "bike") and not LP.paid_ok(db, None, "bike")
        r = db.get(M.KV, ("shop", "liftpermits")); x = dict(r.value); x["TN:bike"] = {**x["TN:bike"], "values": {**x["TN:bike"]["values"], "ends": "2026-01-01"}}; r.value = x; db.flush(); assert not LP.paid_ok(db, "TN", "bike"); db.rollback()
    assert fill(client, admin, "live_lift", {"at": "TN:bike"}, "permit_off").status_code == 200
    with SessionLocal() as db: assert not LP.paid_ok(db, "TN", "bike"); db.delete(db.get(M.MediaFile, "liftpaper1")); db.commit()


def test_what_waits_for_a_person_or_a_paper(client, admin, riya):
    """Owner, 16 Dec 21:10: one place, what, who, done or not, the page where it is done; a key is never kept here; nothing is turned on by it."""
    rows = {x["id"]: x["cells"] for x in client.get(URL + "?tab=live", headers=admin).json()["rows"]}
    want = {"live_sms", "live_numbers", "live_terms", "live_play", "live_apple", "live_domain", "live_firebase", "live_places", "live_support", "live_songs", "live_callserver", "live_translators", "live_checkers", "live_keys"}
    assert want <= set(rows) and all(rows[k][2] == "Not given" for k in want) and all(not SO.LINES[k][3] for k in want - {"live_keys"})
    assert client.get(f"{URL}/live_keys", headers=admin).json()["link"] == {"page": "allkeys", "name": "All Keys"} and client.get(f"{URL}/live_play", headers=riya).status_code == 403
    assert "Manipuri" in str(client.get(f"{URL}/live_translators", headers=admin).json()["facts"])
    for bad in ("rzp_live_" + "a1B2" * 4, "aB3" * 12, "-----BEGIN PRIVATE KEY-----"):
        r = fill(client, admin, "live_play", {**YES, "ref": bad}); assert r.status_code == 422 and bad not in r.text
    assert fill(client, admin, "live_play", {**YES, "ref": "Opened, U72900KA2020PTC123456"}).status_code == 200 and client.get(f"{URL}/live_play", headers=admin).json()["tags"][0] == "Given"
