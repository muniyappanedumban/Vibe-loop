"""What is OFF in the admin is closed on the server too, also for what the clock does."""
import pytest
from app import models as M
from app.addons import routes_addons_b8 as b8, routes_addons_b15 as b15
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal

PARTS = [("adworks.measure", "get", "/business/measure"), ("adworks.measure", "post", "/business/measure/keys"), 
         ("adworks.teamRoles", "put", "/org/members/u9"), ("adworks.abTests", "post", "/business/experiments"), ("adworks.audienceReport", "get", "/business/campaigns/c1/audience"),
         ("adworks.newCampaigns", "post", "/business/campaigns"), ("adworks.newCampaigns", "post", "/business/campaigns/from-package"), ("adworks.walletTopup", "post", "/business/wallet/topup"), ("adworks.team", "post", "/org/members")]

@pytest.mark.parametrize("key,method,path", PARTS, ids=[p[2].split("?")[0] for p in PARTS])
def test_a_part_of_the_ads_manager_opens_only_with_its_switch(client, riya, monkeypatch, key, method, path):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    for k in ("adsManager", "adNumbersFloor"): monkeypatch.setitem(BASE["features"], k, True)
    ask = lambda: getattr(client, method)(path, headers=riya, **({"json": {}} if method != "get" else {}))  # noqa: E731
    monkeypatch.setitem(BASE["features"], key, False); cache.clear(); r = ask(); assert r.status_code == 403 and r.json()["feature"] == key
    monkeypatch.setitem(BASE["features"], key, True); cache.clear(); assert "feature" not in ask().text
    cache.clear()

def test_reminders_and_wake_ups_wait_behind_their_switch(client, riya, monkeypatch):
    said = []; state = {"on": False}; now = M.now_ms()
    for m in (b8, b15): monkeypatch.setattr(m, "push", lambda uid, *a, **k: said.append(uid)); monkeypatch.setattr(m, "on", lambda db, u, path: state["on"] and u.id == "u1")
    with SessionLocal() as db:
        db.add_all([b8.Reminder(id="rnew", from_id="usr_riya", to_id="u1", note="a", due_at=now - 5), b8.Reminder(id="rold", from_id="usr_riya", to_id="u1", note="b", due_at=now - 2 * 86_400_000),
                    b15.B15WakeCall(id="w1", from_id="usr_riya", to_id="u1", due_at=now - 5)]); db.commit()
        assert b8.deliver_due(db) == 1 and b15.ring_due(db) == 1 and said == [] and db.get(b15.B15WakeCall, "w1").status == "cancelled" and db.get(b8.Reminder, "rnew").status == "pending"
        state["on"] = True; assert b8.deliver_due(db) == 1 and said == ["u1"]      # two days late: listed, not pushed

def test_closed_reminders_do_not_stand_in_the_way_of_open_ones(client, riya, monkeypatch):
    said = []; now = M.now_ms()
    monkeypatch.setattr(b8, "push", lambda uid, *a, **k: said.append(uid)); monkeypatch.setattr(b8, "on", lambda db, u, path: u.id == "u1")
    with SessionLocal() as db:
        db.add_all([b8.Reminder(id=f"off{i}", from_id="u1", to_id="usr_riya", note="a", due_at=now - 9_000) for i in range(501)]); db.add(b8.Reminder(id="open", from_id="usr_riya", to_id="u1", note="b", due_at=now - 5)); db.commit()
        assert b8.deliver_due(db) == 1 and said == ["u1"] and db.get(b8.Reminder, "off0").status == "pending"

def test_measuring_is_asked_for_the_business_the_key_belongs_to(client, riya, monkeypatch):
    from app import realtime, routes_ad_measure as A
    from app.models_ads import Advertiser
    asked = []; monkeypatch.setattr(realtime, "feature", lambda db, u, flag, side=None: asked.append((u.id, flag)) or False)
    monkeypatch.setattr(A, "record", lambda *a, **k: pytest.fail("counted while off"))
    with SessionLocal() as db:
        db.add(Advertiser(id="adv_off", owner_id="usr_riya", business_name="R", email="r@x.in", category="other"))
        db.merge(M.KV(ns="adMeasure", key="adv_off", value={"keySha": A._sha("k1"), "pixelId": "px_off"})); db.commit()
    assert client.post("/measure/conversions", headers={"X-VL-Key": "k1"}, json={"events": [{"event": "lead", "eventId": "e1"}]}).status_code == 403
    assert client.get("/measure/px.gif?p=px_off&e=lead&eid=e1").status_code == 200      # a picture on somebody's website never breaks
    assert asked[-2:] == [("usr_riya", "adworks.measure")] * 2
