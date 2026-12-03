"""What is OFF in the admin is closed on the server too, also for what the clock does."""
import pytest
from app import models as M
from app.addons import routes_addons_b8 as b8, routes_addons_b15 as b15
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal

PARTS = [("adworks.measure", "get", "/business/measure"), ("adworks.measure", "post", "/business/measure/keys"), ("adworks.measure", "post", "/measure/conversions"),
         ("adworks.measure", "get", "/measure/px.gif?p=x&e=lead&eid=e1"), ("adworks.abTests", "post", "/business/experiments"), ("adworks.audienceReport", "get", "/business/campaigns/c1/audience")]

@pytest.mark.parametrize("key,method,path", PARTS, ids=[p[2].split("?")[0] for p in PARTS])
def test_a_part_of_the_ads_manager_opens_only_with_its_switch(client, riya, monkeypatch, key, method, path):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    for k in ("adsManager", "adNumbersFloor"): monkeypatch.setitem(BASE["features"], k, True)
    ask = lambda: getattr(client, method)(path, headers=riya, **({"json": {}} if method == "post" else {}))  # noqa: E731
    monkeypatch.setitem(BASE["features"], key, False); cache.clear(); r = ask(); assert r.status_code == 403 and r.json()["feature"] == key
    monkeypatch.setitem(BASE["features"], key, True); cache.clear(); assert "feature" not in ask().text
    cache.clear()

def test_reminders_and_wake_ups_wait_behind_their_switch(client, riya, monkeypatch):
    said = []; state = {"on": False}; now = M.now_ms()
    for m in (b8, b15): monkeypatch.setattr(m, "push", lambda uid, *a, **k: said.append(uid)); monkeypatch.setattr(m, "on", lambda db, u, path: state["on"])
    with SessionLocal() as db:
        db.add_all([b8.Reminder(id="rnew", from_id="usr_riya", to_id="u1", note="a", due_at=now - 5), b8.Reminder(id="rold", from_id="usr_riya", to_id="u1", note="b", due_at=now - 2 * 86_400_000),
                    b15.B15WakeCall(id="w1", from_id="usr_riya", to_id="u1", due_at=now - 5)]); db.commit()
        assert b8.deliver_due(db) == 0 and b15.ring_due(db) == 1 and said == [] and db.get(b15.B15WakeCall, "w1").status == "cancelled" and db.get(b8.Reminder, "rnew").status == "pending"
        state["on"] = True; assert b8.deliver_due(db) == 2 and said == ["u1"]      # two days late: listed, not pushed
