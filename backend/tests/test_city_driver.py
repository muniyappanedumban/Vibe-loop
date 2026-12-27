"""Pages for drivers (driverTown, driverCash; OFF): only what staff set is said, with a reason when something is closed; no cash means no such job is offered."""
import pytest
from sqlalchemy import delete
from app import city_driver as CD, city_fare as CF, city_zone as CZ, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_lift import lift, ok      # noqa: F401
from tests.test_shop_drivers import driver, go, job, people      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
SALEM = {"lat": 11.66, "lng": 78.14, "state": "TN", "district": "TN:salem", "pin": "636701", "how": "PIN code"}

@pytest.fixture()
def pages(lift, monkeypatch):      # noqa: F811
    for k in ("driverTown", "driverCash", "rideFares"): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(CZ, "place_of", lambda db, t: dict(SALEM)); yield lift
    with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns == CD.NS)); r = db.get(M.KV, ("lift", CF.KEY)); r and db.delete(r); db.commit()
def town(x, code=200): return ok(x.c.get("/me/driver/town", headers=x.d), code)
def work(x): return {w["service"]: w["why"] if not w["ok"] else True for w in town(x)["work"]}
def free(x): return [j["id"] for j in ok(x.c.post("/me/driver/jobs", headers=x.d, json={}))["free"]]

def test_off_is_nothing(client, people):      # noqa: F811
    h, uid = people[0]; driver(uid); assert not any(BASE["features"][k] for k in ("driverTown", "driverCash", "driverKeep", "chatGo"))
    assert client.get("/me/driver/town", headers=h).status_code == client.get("/me/driver/cash", headers=h).status_code == client.put("/me/driver/cash", headers=h, json={"no": True}).status_code == 404
def test_somebody_who_does_not_drive(pages): assert pages.c.get("/me/driver/town", headers=pages.u).status_code == 404 and pages.c.put("/me/driver/cash", headers=pages.u, json={"no": True}).status_code == 404

def test_my_town_says_what_is_open_and_why_not(pages, monkeypatch):
    x = pages; w = work(x); assert set(w) == {"bike", "car", "way"} and w["bike"] is True and w["car"] is True      # only the vehicles they have
    x.papers["TN"] = False; w = work(x); assert "permission" in w["bike"] and w["way"] is True and [f["service"] for f in town(x)["fares"]] == ["way"]; x.papers["TN"] = True
    with SessionLocal() as db: kv_put(db, "lift", "area", {}); db.commit()
    assert set(work(x).values()) == {"Not open in your place yet"} and town(x)["fares"] == []
    monkeypatch.setattr(CZ, "place_of", lambda db, t: None); t = town(x); assert t["work"] == t["fares"] == []
def test_without_places_nobody_goes_on_duty(pages, monkeypatch):
    x = pages; monkeypatch.setattr(CD.D, "_places", lambda db, u: True); assert town(x)["duty"] is True
    monkeypatch.setattr(CD.D, "_places", lambda db, u: False); assert town(x)["duty"] is False and work(x)["bike"] is True
    monkeypatch.setattr(CD.SA, "live", lambda *a, **k: True); monkeypatch.setattr(CD.SA, "open_at", lambda *a, **k: True)
    with SessionLocal() as db: u = db.scalars(CD.select(M.User).limit(1)).first(); assert "no job can come" in CD._shut(db, u, "quick", dict(SALEM))
def test_a_fare_line_by_line(pages):
    x = pages; f = town(x)["fares"][0]; assert (f["service"], f["start"], f["least"], f["most"], f["minute"], f["floor"], f["night"], f["days"]) == ("bike", 1000, 200, 1000, 0, 0, None, [])
    with SessionLocal() as db: kv_put(db, "lift", CF.KEY, {"TN": {"bike": [{"from": 0, "minute": 50, "floor": 3000, "night": {"pct": 10, "hours": ["22:00", "05:00"]}, "days": [{"day": "2020-01-01", "name": "Gone", "pct": 5}, {"day": "2099-01-14", "name": "Pongal", "pct": 5}]}]}}); db.commit()
    f = town(x)["fares"][0]; assert (f["minute"], f["floor"], f["night"]) == (50, 3000, {"pct": 10, "from": "22:00", "until": "05:00"}) and [d["name"] for d in f["days"]] == ["Pongal"]

def test_no_cash_jobs(client, people, monkeypatch):      # noqa: F811
    h, uid = people[0]; driver(uid, on_since=M.now_ms()); x = type("X", (), {"c": client, "d": h}); a, b = job("sop_cash", cash_paise=5000), job("sop_paid"); assert set(free(x)) == {a, b}
    monkeypatch.setitem(BASE["features"], "driverCash", True); put = lambda no, code=200: ok(client.put("/me/driver/cash", headers=h, json={"no": no}), code)      # noqa: E731
    assert put(True) == {"no": True, "store": False} and put(True)["no"] and free(x) == [b] and ok(client.get("/me/driver/cash", headers=h))["no"]; assert client.post(f"/shop-jobs/{a}/take", headers=h).status_code == 409
    monkeypatch.setitem(BASE["features"], "driverCash", False); assert set(free(x)) == {a, b}; monkeypatch.setitem(BASE["features"], "driverCash", True)
    with SessionLocal() as db:
        from app.lift import erase; erase(db, uid); db.commit(); assert db.get(M.KV, (CD.NS, uid)) is None
    assert put(False)["no"] is False and set(free(x)) == {a, b}
def test_a_job_they_already_have_stays(client, people, monkeypatch):      # noqa: F811
    h, uid = people[0]; driver(uid, on_since=M.now_ms()); a = job("sop_have", cash_paise=5000); ok(client.post(f"/shop-jobs/{a}/take", headers=h)); monkeypatch.setitem(BASE["features"], "driverCash", True); ok(client.put("/me/driver/cash", headers=h, json={"no": True})); go(client, h, a, "picked"); go(client, h, a, "picked")      # the same step twice is one (driverKeep)
def test_a_stores_own_person_has_no_choice(client, people, monkeypatch):      # noqa: F811
    from app.models_shop import ShopStore
    h, uid = people[0]; monkeypatch.setitem(BASE["features"], "driverCash", True)
    with SessionLocal() as db: s = ShopStore(owner_id=people[2][1], name="Own", kind="grocery", state="open", state_code="TN"); db.add(s); db.commit(); sid = s.id
    driver(uid, store_id=sid); assert ok(client.get("/me/driver/cash", headers=h)) == {"no": False, "store": True}; ok(client.put("/me/driver/cash", headers=h, json={"no": True}), 409)
