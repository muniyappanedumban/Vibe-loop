"""L1533: a named safety event with an end time switches chosen features off for people in its places, needs a second admin, and
clears itself at the end time. It lives in location_rules' own row (no second store)."""
from types import SimpleNamespace

import pytest

from app import feature_registry as FR, location_rules as LR, models as M
from app.db import SessionLocal

OWNER = SimpleNamespace(handle="owner")
KA = {"country": "IN", "state": "KA", "city": "", "pin": ""}


def event(name="Flood watch", keys=("polls",), place=None, ends=None):
    return {"id": f"ev_{name[:4]}", "name": name, "endsAt": ends or M.now_ms() + 3_600_000, "keys": list(keys),
            "rule": {"country": {}, "state": {"KA": "off"}, "district": {}, "area": {}, "radius": [], **(place or {})}}


def ctx(events, place=KA): return {"place": place, "rules": {}, "emergencyOff": False, "events": events}


@pytest.fixture(autouse=True)
def clean():
    with SessionLocal() as db:
        r = db.get(M.KV, LR.ROW)
        if r: r.value = {**(r.value or {}), "events": []}; db.commit()
    yield
    with SessionLocal() as db:
        r = db.get(M.KV, LR.ROW)
        if r: r.value = {**(r.value or {}), "events": []}; db.commit()


def test_an_event_switches_named_features_off_in_its_places_only():
    f, why = FR.apply({"polls": True, "tips": True}, {}, {}, "u", {}, {}, None, ctx([event()]))
    assert f["polls"] is False and why["polls"] == "event:Flood watch" and f["tips"] is True
    assert FR.apply({"polls": True}, {}, {}, "u", {}, {}, None, ctx([event()], {"state": "TN"}))[0]["polls"] is True
    assert FR.apply({"polls": True}, {}, {}, "u", {}, {}, None, ctx([event()], None))[0]["polls"] is True       # unknown place: not named


KEEP = ["e2ee", "chatSafety", "safetyNumbers", "safetyWords", "deviceBlock", "reportDeepfake", "passwordLogin", "passkeys",
        "emergency_info", "safeCircle", "chatExport", "speakUp", "location_consent", "hiddenVault"]


def test_everything_means_everything_but_safety_sign_in_and_rights():
    f, _ = FR.apply({"polls": True, **{k: True for k in KEEP}}, {}, {}, "u", {}, {}, None, ctx([event(keys=["*"])]))
    assert f["polls"] is False and all(f[k] is True for k in KEEP), {k: f[k] for k in KEEP if not f[k]}


@pytest.mark.parametrize("key", KEEP)
def test_an_event_refuses_to_name_them(key):
    from fastapi import HTTPException
    with SessionLocal() as db, pytest.raises(HTTPException) as e:
        LR._event_in(db, {"name": "Flood watch", "endsAt": M.now_ms() + 3_600_000, "keys": [key], "place": {"state": {"KA": "off"}}})
    assert e.value.status_code in (400, 404)      # 404: a key this build doesn't know


def test_an_ended_event_clears_itself():
    with SessionLocal() as db:
        r = db.get(M.KV, LR.ROW) or M.KV(ns=LR.ROW[0], key=LR.ROW[1], value={})
        r.value = {**(r.value or {}), "events": [event(ends=M.now_ms() - 1), event("Still on")]}; db.merge(r); db.commit()
        assert [e["name"] for e in LR.load(db)["events"]] == ["Still on"]


def test_events_need_a_second_admin_and_the_version(client, admin):
    v = client.get("/admin/features/where-events", headers=admin).json()["version"]
    body = {"name": "Flood watch", "endsAt": M.now_ms() + 3_600_000, "keys": ["polls"], "place": {"state": {"KA": "off"}}, "reason": "event test"}
    assert client.put("/admin/features/where-events", headers=admin, json=body).status_code == 422                       # no version
    assert client.put("/admin/features/where-events", headers=admin, json={**body, "version": v}).status_code == 202
    with SessionLocal() as db: assert LR.load(db)["events"] == []                                                          # waits
    bad = [{**body, "place": {"state": {"KA": "on"}}}, {**body, "endsAt": M.now_ms() - 1}, {**body, "keys": ["e2ee"]}, {**body, "place": {}}, {**body, "name": "x"}]
    for b in bad: assert client.put("/admin/features/where-events", headers=admin, json={**b, "version": v}).status_code in (400, 422), b


def test_adding_and_ending_through_the_executors():
    with SessionLocal() as db:
        ev = event(); LR.add_event(db, {"event": ev, "reason": "test", "base": LR._events_ver(db)}, OWNER)
        assert [e["id"] for e in LR.load(db)["events"]] == [ev["id"]]
        stale = LR._ver([])
        with pytest.raises(Exception): LR.add_event(db, {"event": event("Other"), "reason": "t", "base": stale}, OWNER)      # changed since asked
        db.rollback()
        LR.drop_event(db, {"id": ev["id"], "reason": "test", "base": LR._events_ver(db)}, OWNER)
        assert LR.load(db)["events"] == []
