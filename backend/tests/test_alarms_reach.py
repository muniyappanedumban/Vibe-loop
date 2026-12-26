"""What somebody has to know now reaches the phone, not only the list in the app: the safe word and Help in danger go past quiet hours; orders and lifts say it in our own fixed words;
meetings, jobs and RAJI only with features.pushMoreKinds (OFF)."""
import glob, time
import pytest
from app import help_now as H, models as M, push
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_notice_kinds import sent  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture
def u1(client):
    h = login(client, "u1@demo.vibeloop.app")
    hour = time.gmtime().tm_hour
    with SessionLocal() as db:
        x = db.get(M.User, "u1"); keep = dict(x.settings or {}); x.settings = {**keep, "quietHours": {"on": True, "from": (hour - 1) % 24, "to": (hour + 2) % 24, "tzOffsetMin": 0}}; db.commit()      # now, whatever the time is; "to": 24 is no hour and was dropped, so this ended at 7 in the morning
    yield h
    with SessionLocal() as db: db.get(M.User, "u1").settings = keep; db.query(M.Edge).filter_by(kind="block", user_id="usr_riya").delete(); db.commit()

def kv(ns, key, value):
    with SessionLocal() as db: db.merge(M.KV(ns=ns, key=key, value=value)); db.commit()
def to(sent, uid): return [m for m in sent if uid in m["to"]]      # noqa: F811

def test_the_safe_word_calls_the_trusted_contacts_past_quiet_hours(client, riya, u1, sent, monkeypatch):  # noqa: F811
    for k in ("safeWord", "trustedContacts"): monkeypatch.setitem(BASE["features"], k, True)
    kv("trusted", "usr_riya", {"ids": []}); assert client.post("/me/sos", headers=riya, json={}).status_code == 409      # nobody chosen: said, not swallowed
    kv("trusted", "usr_riya", {"ids": ["u1", "u3"]})
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", kind="block", target="u3")); db.commit()
    a = client.post("/me/sos", headers=riya, json={"late": 25}).json(); assert a["sent"] == 1, a      # the blocked one isn't told
    got = to(sent, "u1"); assert len(got) == 1 and got[0]["title"].endswith("may need help") and "25 minutes ago" in got[0]["body"] and got[0]["priority"] == "high"
    assert client.post("/me/sos", headers=riya, json={}).json() == {"sent": 0, "again": True, "id": a["id"]} and len(to(sent, "u1")) == 1
    assert client.get("/addons/b17/silent", headers=u1).json()["alerts"][0]["id"] == a["id"]
    assert client.get("/safe-circle", headers=riya).json()["mine"]["people"][0]["told"] is True      # also with SafeCircle off: a call that runs is found
    assert client.post(f"/safe-circle/{a['id']}/answer", headers=u1, json={"status": "coming"}).status_code == 200
    assert client.post(f"/safe-circle/{a['id']}/end", headers=riya).status_code == 200
    b = client.post("/me/sos", headers=riya, json={}).json(); assert b["sent"] == 1 and b["id"] != a["id"]      # ended, and used again: a new call

def test_help_in_danger_reaches_a_phone_with_quiet_hours(client, riya, u1, sent, monkeypatch):  # noqa: F811
    monkeypatch.setitem(BASE["features"], "helpNow", True)
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == H.CALL).delete(); db.commit()
    kv(H.SET, "usr_riya", {"trusted": [{"id": "u1", "ok": True}], "nearOk": False, "who": H.WHO, "asks": []})
    r = client.post("/me/help-now/start", headers=riya, json={}).json()["running"]; assert r["told"] == 1
    got = to(sent, "u1"); assert [m["title"].endswith("needs help") for m in got] == [True] and got[0]["data"]["params"] == {"id": r["id"]} and got[0]["priority"] == "high"
    with SessionLocal() as db: assert H.still(db, r["id"], "u1") and not H.still(db, r["id"], "u3")
    assert client.post(f"/help-now/{r['id']}/come", headers=u1).status_code == 200
    assert [(m["title"], m["body"]) for m in to(sent, "usr_riya")] == [("LoopVib", "Something new for you")]      # on the locked screen of the one in danger: nothing about help
    client.post("/me/help-now/stop", headers=riya); assert to(sent, "u1")[-1]["title"].endswith("is fine now")
    with SessionLocal() as db: assert not H.still(db, r["id"], "u1")      # over: not tried again

def test_the_sixth_call_in_an_hour_is_an_ordinary_one(client, riya, u1, sent, monkeypatch):  # noqa: F811
    """Somebody who presses start again and again doesn't ring the same person all night."""
    monkeypatch.setitem(BASE["features"], "helpNow", True)
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == H.CALL).delete(); db.commit()
    kv(H.SET, "usr_riya", {"trusted": [{"id": "u1", "ok": True}], "nearOk": False, "who": H.WHO, "asks": []})
    for _ in range(6): assert client.post("/me/help-now/start", headers=riya, json={}).status_code == 200; client.post("/me/help-now/stop", headers=riya)
    assert sum(m["title"].endswith("needs help") for m in to(sent, "u1")) == H.LOUD_PER_HOUR == sum(m["title"].endswith("is fine now") for m in to(sent, "u1"))      # quiet hours hold the ordinary ones back

def test_a_drivers_sixth_call_is_ordinary_and_a_private_block_hides_none(client, riya, u1, sent, monkeypatch):  # noqa: F811
    from app import perms, shop_drivers as D
    monkeypatch.setattr(perms, "staff_with", lambda db, *r: [db.get(M.User, "u1")]); monkeypatch.setattr(D, "_mine", lambda *a: True)
    mine = lambda db: db.query(M.KV).filter(M.KV.ns == "driverhelp", M.KV.key.startswith("usr_riya:"))      # noqa: E731
    notes = lambda db: db.query(M.Notice).filter_by(user_id="u1", title="A driver needs help")      # noqa: E731
    with SessionLocal() as db: mine(db).delete(); notes(db).delete(); db.add(M.Edge(user_id="usr_riya", kind="block", target="u1")); db.commit()
    for _ in range(6):
        assert client.post("/me/driver/help", headers=riya, json={"kind": "accident"}).status_code == 200
        with SessionLocal() as db:
            for x in mine(db): x.value = {**x.value, "at": x.value["at"] - 130_000}      # later than two minutes: a new call
            db.commit()
    with SessionLocal() as db: assert notes(db).count() == 6 and mine(db).count() == 6; mine(db).delete(); notes(db).delete(); db.commit()
    assert [m["title"] for m in to(sent, "u1")] == ["A driver needs help"] * H.LOUD_PER_HOUR      # quiet hours hold the sixth back

def test_who_is_told_follows_the_right_and_not_the_name_of_the_role(client):
    """The shop's own role is told of a driver in need; a role that can't open the page is not."""
    from app.perms import staff_with
    kv("custom_role", "def:Shop drivers", {"perms": ["shop_drivers.read", "shop_drivers.write"]}); kv("custom_role", "user:sw_shop", {"name": "Shop drivers"})
    with SessionLocal() as db:
        for i, role, out in (("sw_shop", "custom", False), ("sw_words", "translator", False), ("sw_gone", "support", True)): db.merge(M.User(id=i, handle="@" + i, name=i, email=i + "@t.test", password_hash="x", role=role, suspended=out))
        db.commit(); got = {x.id for x in staff_with(db, "shop_drivers.write", "support.write")}
        try: assert "sw_shop" in got and not got & {"sw_words", "sw_gone"} and any(x.role == "owner" for x in staff_with(db, "nothing.write"))
        finally: db.query(M.User).filter(M.User.id.in_(["sw_shop", "sw_words", "sw_gone"])).delete(); db.query(M.KV).filter(M.KV.ns == "custom_role", M.KV.key.in_(["def:Shop drivers", "user:sw_shop"])).delete(); db.commit()

def tell(kind, title):
    with SessionLocal() as db: db.add(M.Notice(user_id="usr_riya", kind=kind, title=title, body="Asha, 98400 12345", route="ShopOrder", params={"id": "o1"})); db.commit()

def test_an_order_says_it_in_our_words(client, riya, sent, monkeypatch):  # noqa: F811
    tell("orders", "Your driver is here"); tell("orders", "Your booking at Asha's home")
    assert [(m["title"], m["body"]) for m in to(sent, "usr_riya")] == [("LoopVib", "Your driver is here"), ("LoopVib", push.GLOW_WORDS["orders"])]
    names = lambda: [t["kind"] for c in client.get("/me/notification-types", headers=riya).json()["categories"].values() for t in c]      # noqa: E731
    assert "orders" not in names(); monkeypatch.setitem(BASE["features"], "lift", True); assert "orders" in names() and "meeting" not in names()
    assert client.put("/me/notification-types", headers=riya, json={"types": {"orders": False}}).status_code == 200
    tell("orders", "Your driver is here"); assert len(to(sent, "usr_riya")) == 2
    client.put("/me/notification-types", headers=riya, json={"types": {"orders": True}})
    code = "".join(open(f).read() for f in glob.glob("app/*.py") if not f.endswith("/push.py")); assert not [t for t in push.PLAIN_ORDERS if f'"{t}"' not in code]

def test_meetings_jobs_and_raji_wait_for_the_switch(sent, monkeypatch):  # noqa: F811
    assert BASE["features"]["pushMoreKinds"] is False
    for k in push.MORE: tell(k, "Meeting invite: Asha")
    assert to(sent, "usr_riya") == []; monkeypatch.setitem(BASE["features"], "pushMoreKinds", True)
    for k in push.MORE: tell(k, "Meeting invite: Asha")
    assert {m["body"] for m in to(sent, "usr_riya")} == {push.GLOW_WORDS[k] for k in push.MORE}
