"""ONE LIST 1016 scheduled live: off by default; schedule / list / remind / cancel / start from the row; time window,
cap, adults only, blocks and followers-only respected; never fakes a broadcast without the media server."""
import pytest
from app.config_resolver import BASE
from app import routes_live_schedule as S, models as M
from app.models import now_ms
from app.db import SessionLocal
from tests.test_live import person, on, CFG
pytestmark = pytest.mark.usefixtures("dated")   # adult-only gates ask a known age; the seed has none on purpose


@pytest.fixture()
def sl(monkeypatch): monkeypatch.setitem(BASE["features"], "scheduledLive", True)

def soon(mins=60): return now_ms() + mins * 60_000


def test_off_by_default(client, riya):
    assert client.post("/live/scheduled", headers=riya, json={"title": "Chai talk", "at": soon()}).status_code == 403


def test_schedule_window_cap_teen(client, admin, riya, sl, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["limits"], "liveScheduledMax", 1)   # R96: the cap is the admin key; set before the first request, so no cached config holds the old value
    on(client, admin)
    assert client.put("/admin/config/base", headers=admin, json={"screens": {"Live": True}, "limits": {"liveScheduledMax": 1}}).status_code == 200   # and the way an admin sets it
    assert client.post("/live/scheduled", headers=riya, json={"title": "Too soon", "at": soon(1)}).status_code == 400
    assert client.post("/live/scheduled", headers=riya, json={"title": "Too far", "at": soon(31 * 24 * 60)}).status_code == 400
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


def test_signed_out(client, admin, sl):
    on(client, admin)    # with screens.Live OFF the screen switch answers 403 before sign-in is even checked (vibeloop6 PG)
    assert client.get("/live/scheduled").status_code == 401


def test_reminders_become_notices_at_start(client, admin, riya, sl):
    """SL1: 'Remind me' is not a dead row: at start every reminded person (not a blocked one) gets a notice."""
    from sqlalchemy import select
    on(client, admin)
    v = client.post("/live/scheduled", headers=riya, json={"title": "Chai talk", "at": soon(10)}).json()
    a = person("usr_sl_ra"); b = person("usr_sl_rb")
    client.post(f"/live/scheduled/{v['id']}/remind", headers=a); client.post(f"/live/scheduled/{v['id']}/remind", headers=b)
    client.post("/edges/block/usr_sl_rb", headers=riya)                       # blocked after asking: not told
    assert client.post(f"/live/scheduled/{v['id']}/start", headers=riya).status_code == 200
    with SessionLocal() as db:
        got = {n.user_id for n in db.scalars(select(M.Notice).where(M.Notice.kind == "live"))}
    assert "usr_sl_ra" in got and "usr_sl_rb" not in got


def test_people_left_over_after_a_crash_are_told_once(client, admin, riya, sl, monkeypatch):
    from app import routes_live_schedule as LS
    on(client, admin); monkeypatch.setattr(LS, "TELL_AT_ONCE", 2); monkeypatch.setattr(LS, "_tell", lambda lid: None)      # the task never ran
    v = client.post("/live/scheduled", headers=riya, json={"title": "Long list", "at": soon(10)}).json()
    for i in range(5): client.post(f"/live/scheduled/{v['id']}/remind", headers=person(f"usr_sl_l{i}"))
    told = lambda db: sorted(n.user_id for n in db.query(M.Notice).filter(M.Notice.kind == "live") if (n.params or {}).get("id") == v["id"])   # noqa: E731
    assert client.post(f"/live/scheduled/{v['id']}/start", headers=riya).status_code == 200
    with SessionLocal() as db:
        assert told(db) == []; LS.tell_due(db); LS.tell_due(db)
        assert told(db) == [f"usr_sl_l{i}" for i in range(5)]


def test_missed_schedules_expire(client, admin, riya, sl, monkeypatch):
    """SL2: a schedule whose time passed long ago doesn't count against the cap and can't be started."""
    on(client, admin); monkeypatch.setitem(BASE["limits"], "liveScheduledMax", 1); __import__("app.config", fromlist=["x"]); monkeypatch.setattr(__import__("app.config", fromlist=["x"]), "CONFIG_CACHE_TTL_SEC", 0)   # R96: the cap is the admin key now; config cache off so the new value is read
    v = client.post("/live/scheduled", headers=riya, json={"title": "Missed one", "at": soon(10)}).json()
    with SessionLocal() as db: db.get(M.LiveEvent, v["id"]).at = now_ms() - 3 * 3600_000; db.commit()
    assert client.post(f"/live/scheduled/{v['id']}/start", headers=riya).status_code == 409
    assert client.post("/live/scheduled", headers=riya, json={"title": "Next one", "at": soon(30)}).status_code == 200


def test_hidden_rows_dont_use_up_the_page(client, admin, riya, sl):
    """SL3: other people's followers-only lives can't fill the viewer's page."""
    on(client, admin)
    for i in range(3): client.post("/live/scheduled", headers=riya, json={"title": f"Followers {i}", "at": soon(20 + i), "audience": "followers"})
    other = person("usr_sl_page")
    open_one = client.post("/live/scheduled", headers=person("usr_sl_host2"), json={"title": "Open later", "at": soon(60)}).json()
    assert [x["id"] for x in client.get("/live/scheduled?limit=1", headers=other).json()] == [open_one["id"]]


def test_one_live_says_how_it_stands_and_hidden_ones_look_like_none(client, admin, riya, sl, monkeypatch):
    """The curtain asks for one live only: no list of a hundred that a full evening pushes it out of."""
    on(client, admin); a, b = person("usr_sl_one"), person("usr_sl_two"); new = lambda t, who=riya, **k: client.post("/live/scheduled", headers=who, json={"title": t, "at": soon(), **k}).json()["id"]      # noqa: E731
    lid = new("Chai talk"); see = lambda who=a, i=lid: client.get(f"/live/scheduled/{i}", headers=who)      # noqa: E731
    def put(i=lid, **k):
        with SessionLocal() as db:
            for x, y in k.items(): setattr(db.get(M.LiveEvent, i), x, y)
            db.commit()
    r = see().json(); assert r["state"] == "planned" and abs(r["now"] - now_ms()) < 60_000 and r["title"] == "Chai talk" and r["reminders"] == 0
    for mins, state in ((14, "planned"), (16, "late"), (119, "late"), (121, "missed")): put(at=soon(-mins)); assert see().json()["state"] == state, mins
    for status, state in (("live", "live"), ("ended", "over"), ("cancelled", "off")): put(status=status); assert see().json()["state"] == state
    none = see(i="lv_none"); assert none.status_code == 404
    same = lambda r: (r.status_code, r.json()) == (404, none.json())      # noqa: E731
    f = new("Only followers", audience="followers"); assert same(see(i=f)) and see(riya, f).status_code == 200
    put(status="scheduled", at=soon()); me = client.get("/me", headers=b).json()["id"]; assert see(b).status_code == 200; client.post(f"/edges/block/{me}", headers=riya); assert same(see(b))
    with SessionLocal() as db: db.merge(M.KV(ns="live_mod", key=lid, value={"removed": [client.get("/me", headers=a).json()["id"]]})); db.commit()
    assert same(see(a)); put(status="held"); assert same(see(riya))
    assert client.get(f"/live/scheduled/{lid}").status_code == 401; monkeypatch.setitem(BASE["features"], "scheduledLive", False)
    from app import config; monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); assert see(riya).status_code == 403
