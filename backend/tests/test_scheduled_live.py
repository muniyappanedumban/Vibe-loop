"""ONE LIST 1016 scheduled live: off by default; schedule / list / remind / cancel / start from the row; time window,
cap, adults only, blocks and followers-only respected; never fakes a broadcast without the media server."""
import pytest
from app.config_resolver import BASE
from app import routes_live_schedule as S, models as M
from app.models import now_ms
from app.db import SessionLocal
from tests.test_live import person, on, CFG


@pytest.fixture()
def sl(monkeypatch): monkeypatch.setitem(BASE["features"], "scheduledLive", True)

def soon(mins=60): return now_ms() + mins * 60_000


def test_off_by_default(client, riya):
    assert client.post("/live/scheduled", headers=riya, json={"title": "Chai talk", "at": soon()}).status_code == 403


def test_schedule_window_cap_teen(client, admin, riya, sl, monkeypatch):
    on(client, admin)
    assert client.post("/live/scheduled", headers=riya, json={"title": "Too soon", "at": soon(1)}).status_code == 400
    assert client.post("/live/scheduled", headers=riya, json={"title": "Too far", "at": soon(31 * 24 * 60)}).status_code == 400
    monkeypatch.setattr(S, "MAX_PENDING", 1)
    v = client.post("/live/scheduled", headers=riya, json={"title": "Chai talk", "at": soon()}).json()
    assert v["status"] == "scheduled" and v["mine"] is True and v["reminders"] == 0
    assert client.post("/live/scheduled", headers=riya, json={"title": "Another", "at": soon()}).status_code == 409
    teen = person("usr_sl_teen", teen=True)
    assert client.post("/live/scheduled", headers=teen, json={"title": "Teen live", "at": soon()}).status_code == 403


def test_list_remind_blocks_followers(client, admin, riya, sl):
    on(client, admin)
    v = client.post("/live/scheduled", headers=riya, json={"title": "Followers only", "at": soon(), "audience": "followers"}).json()
    other = person("usr_sl_v")
    assert v["id"] not in [x["id"] for x in client.get("/live/scheduled", headers=other).json()]       # not a follower
    assert client.post(f"/live/scheduled/{v['id']}/remind", headers=other).status_code == 403
    pub = client.post("/live/scheduled", headers=riya, json={"title": "Open to all", "at": soon(90)}).json()
    r = client.post(f"/live/scheduled/{pub['id']}/remind", headers=other).json(); assert r["remindMe"] is True and r["reminders"] == 1
    me = client.get("/me", headers=other).json()["id"]
    client.post(f"/edges/block/{me}", headers=riya)
    assert pub["id"] not in [x["id"] for x in client.get("/live/scheduled", headers=other).json()]      # blocked: never listed


def test_start_and_cancel(client, admin, riya, sl, monkeypatch):
    on(client, admin, plug=False)
    v = client.post("/live/scheduled", headers=riya, json={"title": "Chai talk", "at": soon(10)}).json()
    other = person("usr_sl_x")
    assert client.post(f"/live/scheduled/{v['id']}/start", headers=other).status_code == 404               # not the host
    assert client.post(f"/live/scheduled/{v['id']}/start", headers=riya).status_code == 503                # no media server: no fake live
    with SessionLocal() as db: assert db.get(M.LiveEvent, v["id"]).status == "scheduled"
    on(client, admin)
    s = client.post(f"/live/scheduled/{v['id']}/start", headers=riya).json()
    assert s["status"] == "live" and s["token"] and s["url"] == CFG["url"]
    later = client.post("/live/scheduled", headers=riya, json={"title": "Later one", "at": soon(600)}).json()
    assert client.post(f"/live/scheduled/{later['id']}/start", headers=riya).status_code == 409             # too early
    client.post(f"/live/scheduled/{later['id']}/remind", headers=other)
    assert client.delete(f"/live/scheduled/{later['id']}", headers=riya).json() == {"ok": True}
    with SessionLocal() as db:
        assert db.get(M.LiveEvent, later["id"]).status == "cancelled"
        assert db.get(M.Edge, ("usr_sl_x", "remind", later["id"])) is None


def test_signed_out(client):
    assert client.get("/live/scheduled").status_code == 401
