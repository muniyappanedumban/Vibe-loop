"""R114 port: geo_india_ready (location_gate.py on the tip imported it, and it was missing). Two different staff declare, with a source and a licence,
how many districts and PIN codes each of the 36 states has; only exactly those, imported after it, and no demo row, make it ready. Every doubt is no."""
import pytest
from app import models as M, geo_india_ready as G
from app.db import SessionLocal
from app.geo_india import STATES, GeoDistrict, GeoPin
from tests.conftest import login


def second_staff(client):
    with SessionLocal() as db:
        a = db.get(M.User, "usr_admin")
        if not db.get(M.User, "usr_ops2"):
            db.add(M.User(id="usr_ops2", email="ops2@vibeloop.app", handle="@ops2", name="Ops Two", role="owner", password_hash=a.password_hash)); db.commit()
    return login(client, "ops2@vibeloop.app")


def body(n=1):
    return {"states": {s[0]: {"districts": n, "pincodes": n} for s in STATES}, "source": "Test source list", "licence": "Test licence text", "reason": "Testing the two-person rule"}


def fill(n=1):
    with SessionLocal() as db:
        db.query(GeoPin).delete(); db.query(GeoDistrict).delete(); db.commit()
        for code, *_ in STATES:
            for i in range(n):
                db.add(GeoDistrict(id=f"{code}-d{i}", state_code=code, name=f"D{i}", demo=False))
                db.add(GeoPin(pin=f"{code}{i:04d}"[:6], state_code=code, district_id=f"{code}-d{i}", demo=False) if hasattr(GeoPin, "pin") else GeoPin(id=f"{code}{i}", state_code=code, district_id=f"{code}-d{i}", demo=False))
        db.commit()


def test_nothing_declared_is_not_ready(client, admin):
    with SessionLocal() as db: assert G.ready(db) is False
    r = client.get("/admin/geo/ready", headers=admin).json(); assert r["ready"] is False and any(m["kind"] == "not_declared" for m in r["missing"])


def test_one_person_cannot_declare_and_approve(client, admin):
    assert client.post("/admin/geo/declared", headers=admin, json=body()).json() == {"waitsForSecond": True}
    assert client.post("/admin/geo/declared/approve", headers=admin).status_code == 403
    assert client.get("/admin/geo/ready", headers=admin).json()["waitsForSecond"] is True


def test_all_36_or_nothing(client, admin):
    b = body(); b["states"].pop(STATES[0][0])
    assert client.post("/admin/geo/declared", headers=admin, json=b).status_code == 400


def test_two_people_and_exact_counts_still_wait_for_the_small_groups_port(client, admin):
    assert client.post("/admin/geo/declared", headers=admin, json=body()).status_code == 200
    assert client.post("/admin/geo/declared/approve", headers=second_staff(client)).status_code == 200
    fill(1)
    with SessionLocal() as db:
        why = G.ready_why(db)
        assert {m["kind"] for m in why} == {"counts_elsewhere"} and G.ready(db) is False      # only the places still counting small groups stand in the way


def test_exact_counts_and_nothing_elsewhere_is_ready_and_any_doubt_is_not(client, admin, monkeypatch):
    monkeypatch.setattr(G, "ELSEWHERE", ())
    assert client.post("/admin/geo/declared", headers=admin, json=body()).status_code == 200
    assert client.post("/admin/geo/declared/approve", headers=second_staff(client)).status_code == 200
    fill(1)
    with SessionLocal() as db: assert G.ready(db) is True
    with SessionLocal() as db: db.add(GeoDistrict(id="XX-demo", state_code=STATES[0][0], name="Demo", demo=True)); db.commit()
    with SessionLocal() as db: assert G.ready(db) is False                                   # a demo row
    with SessionLocal() as db: db.query(GeoDistrict).filter_by(id="XX-demo").delete(); db.commit(); assert G.ready(db) is True
    fill(2)
    with SessionLocal() as db: assert G.ready(db) is False                                   # one too many per state


def test_only_staff(client, riya):
    assert client.get("/admin/geo/ready", headers=riya).status_code in (401, 403)
    assert client.post("/admin/geo/declared", headers=riya, json=body()).status_code in (401, 403)
