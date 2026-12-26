"""What somebody has to know now reaches the phone, not only the list in the app: the safe word and Help in danger go past quiet hours; orders and lifts say it in our own fixed words;
meetings, jobs and RAJI only with features.pushMoreKinds (OFF)."""
import glob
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
    with SessionLocal() as db:
        x = db.get(M.User, "u1"); keep = dict(x.settings or {}); x.settings = {**keep, "quietHours": {"on": True, "from": 0, "to": 24, "tzOffsetMin": 0}}; db.commit()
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
