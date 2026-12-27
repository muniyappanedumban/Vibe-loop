"""vl8's preview parts, end to end on real home visits and real lifts (21 Dec): a helper and the customer who booked them; a person, a driver and a ride."""
import pytest
from app import models as M, models_lift as L
from app.config_resolver import BASE
from app.db import SessionLocal
from app.more_parts import LIFT, SHOP
from tests.test_home_services import A, ask, at, home, me  # noqa: F401
from tests.test_lift import lift, want, yes, pick, pay, see, ok  # noqa: F401
from tests.test_shop_drivers import people  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
HOME = [k for k, v in SHOP.items() if v[2] == "Home services"]


def test_home_parts_on_a_real_visit(client, riya, admin, home, me, monkeypatch):
    for p in HOME: monkeypatch.setitem(BASE["features"], p, True)
    u = f"/home/helpers/{A}"; get = lambda h, p: client.get(u + p, headers=h)      # noqa: E731
    assert get(me, "/days?month=2026-12").status_code == 404      # not booked yet: nothing
    bid = ask(client, me, at(9)).json()["id"]; b = f"/home/bookings/{bid}"
    c = ok(get(me, "/card")); assert c["name"] == "Meena" and c["checked"] is False and "No papers were asked for" in c["raji"]      # this kind needs no paper, so the card doesn't say papers were checked (test_home_services has both answers)
    ok(client.put(u + "/skills", headers=riya, json={"skills": ["Deep clean", "Elder care"]})); assert client.put(u + "/skills", headers=me, json={"skills": ["x y"]}).status_code == 422
    ok(client.put(f"/admin/home/skills/{A}", headers=admin, json={"seen": ["Deep clean", "Nope"], "reason": "saw the certificate"}))
    assert ok(get(me, "/skills"))["items"] == [{"name": "Deep clean", "seen": True}, {"name": "Elder care", "seen": False}]
    from app.more_parts import _today
    ok(client.post(u + "/days", headers=me, json={"day": _today(), "came": True})); d = ok(get(me, f"/days?month={_today()[:7]}")); assert d["came"] == 1 and d["missed"] == 0
    assert client.post(u + "/days", headers=me, json={"day": "2999-01-01", "came": True}).status_code == 422      # never a future day
    assert client.post(u + "/days", headers=riya, json={"day": _today(), "came": True}).status_code == 422      # the customer marks, not the helper
    lid = ok(client.post(u + "/leave", headers=riya, json={"day": "2999-01-02", "why": "Wedding"}))["id"]
    ok(client.post(f"{u}/leave/{lid}/answer", headers=me, json={"yes": True})); assert ok(get(me, "/leave"))["items"][0]["mine"] == "yes"
    ok(client.put(u + "/menu", headers=me, json={"days": {"mon": ["Idli", "Sambar"]}})); assert ok(get(riya, "/menu"))["items"][0]["days"]["mon"] == ["Idli", "Sambar"]
    ok(client.post(u + "/needs", headers=riya, json={"booking": bid, "items": ["Rice", "Dal", "Rice"]})); assert ok(get(me, "/needs"))["items"] == ["Rice", "Dal"]
    assert ok(client.post(u + "/needs/approve", headers=me))["lines"] == ["Rice", "Dal"] and ok(get(me, "/needs"))["items"] == []
    ok(client.put(b + "/checklist", headers=me, json={"items": ["Sweep", "Dishes"]})); assert ok(client.post(b + "/checklist/1", headers=riya))["done"] is True
    assert client.post(b + "/checklist/0", headers=me).status_code == 404      # only the helper ticks
    assert [x["done"] for x in ok(client.get(b + "/checklist", headers=me))["items"]] == [False, True]
    ok(client.post(b + "/diary/new", headers=riya, json={"text": "Amma ate lunch, walked 10 minutes"})); assert ok(client.get(b + "/diary", headers=me))["items"][0]["text"].startswith("Amma")
    assert client.post(b + "/diary/new", headers=me, json={"text": "fake"}).status_code == 404
    ok(client.post(u + "/gifts", headers=me, json={"what": "Saree", "day": "2026-01-14"})); assert ok(get(me, "/gifts"))["items"][0]["what"] == "Saree"
    monkeypatch.setitem(BASE["features"], "homeMenu", False); assert get(me, "/menu").status_code == 404      # OFF again: gone


def test_lift_parts_on_a_real_ride(lift, admin, monkeypatch):
    x = lift
    for p in LIFT: monkeypatch.setitem(BASE["features"], p, True)
    o = want(x)
    ok(x.c.post(f"/lift/orders/{o['id']}/notes", headers=x.u, json={"bag": "M", "pet": True})); assert see(x, o)["notes"] == {"bag": "M", "pet": True}
    assert x.c.post(f"/lift/orders/{o['id']}/notes", headers=x.u, json={"spot": "/media/nothing.jpg"}).status_code == 422
    from tests.test_v6 import upload_png
    mine, theirs = upload_png(x.c, x.u), upload_png(x.c, x.u2)
    assert x.c.post(f"/lift/orders/{o['id']}/notes", headers=x.u, json={"spot": theirs}).status_code == 422      # somebody else's photo
    assert ok(x.c.post(f"/lift/orders/{o['id']}/notes", headers=x.u, json={"spot": mine}))["notes"]["spot"] == mine and see(x, o)["notes"]["bag"] == "M"
    assert x.c.post(f"/lift/orders/{o['id']}/notes", headers=x.u2, json={"bag": "S"}).status_code == 404      # somebody else's lift
    yes(x, o); pick(x, o); pay(o); st = see(x, o)
    who = x.d if ok(x.c.get("/lift/work", headers=x.d))["running"] else x.d2
    ok(x.c.post(f"/lift/orders/{o['id']}/step", headers=who, json={"to": "here"})); ok(x.c.post(f"/lift/orders/{o['id']}/step", headers=who, json={"to": "riding", "code": st["code"]}))
    with SessionLocal() as db: r = db.get(L.LiftOrder, o["id"]); r.live = {"lat": 12.05, "lng": 78.0, "at": M.now_ms() - 30 * 60_000}; db.commit()
    assert ok(x.c.get(f"/lift/orders/{o['id']}/check", headers=x.u))["ask"] is True
    h = ok(x.c.post(f"/lift/orders/{o['id']}/check", headers=x.u, json={"ok": False})); assert h["call"] == "112"
    ok(x.c.post(f"/lift/orders/{o['id']}/check", headers=x.u, json={"ok": True})); assert ok(x.c.get(f"/lift/orders/{o['id']}/check", headers=x.u))["ask"] is False
    with SessionLocal() as db: r = db.get(L.LiftOrder, o["id"]); r.live = {"lat": 12.1, "lng": 78.0, "at": M.now_ms()}; db.commit()
    assert ok(x.c.get(f"/lift/orders/{o['id']}/check", headers=x.u))["ask"] is False      # it moved


def test_lift_queue_commute_green(lift, admin, monkeypatch):
    x = lift
    for p in LIFT: monkeypatch.setitem(BASE["features"], p, True)
    from app.kvutil import kv_put
    with SessionLocal() as db: kv_put(db, "lift", "area", {"TN": {p: True for p in (*LIFT, "liftBike", "liftCar", "liftAuto")}}); db.commit()
    assert x.c.put("/admin/lift/queues", headers=x.u, json={"items": [], "reason": "x y z"}).status_code in (401, 403)
    assert x.c.put("/admin/lift/queues", headers=admin, json={"items": [{"name": "Bus stand", "state": "T1"}], "reason": "first"}).status_code == 422
    q = ok(x.c.put("/admin/lift/queues", headers=admin, json={"items": [{"name": "Bus stand", "state": "TN"}, {"name": "Station", "state": "KA"}], "reason": "first"}))["items"]
    assert [p["name"] for p in ok(x.c.get("/lift/queues", headers=x.d))["items"]] == ["Bus stand"]      # Karnataka isn't open
    qid = q[0]["id"]; assert ok(x.c.post(f"/lift/queues/{qid}/join", headers=x.d))["mine"] == 1 and ok(x.c.post(f"/lift/queues/{qid}/join", headers=x.d2))["mine"] == 2
    assert x.c.post(f"/lift/queues/{qid}/join", headers=x.u).status_code == 409      # no vehicle: no place in the queue
    ok(x.c.post(f"/lift/queues/{qid}/leave", headers=x.d)); assert ok(x.c.get("/lift/queues", headers=x.d2))["items"][0]["mine"] == 1
    c = ok(x.c.put("/lift/me/commute?state=TN", headers=x.u, json={"days": [0, 1, 2, 3, 4, 4], "at": "09:00", "fromName": "Home", "toName": "Office"}))["commute"]; assert c["days"] == [0, 1, 2, 3, 4]
    assert ok(x.c.get("/lift/me/commute?state=TN", headers=x.u))["commute"]["toName"] == "Office"
    assert x.c.get("/lift/me/commute?state=KA", headers=x.u).status_code == 404
    g = ok(x.c.get("/lift/me/green?state=TN", headers=x.u)); assert g["shared"] == 0 and g["co2Kg"] is None and g["raji"]
