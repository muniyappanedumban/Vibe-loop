"""Message plan of a business (bizMessagePlan, OFF): only people who said yes, a second person's yes to exactly what they read, and the customer's side holds when it goes out."""
import pytest
from sqlalchemy import delete, select
from app import biz_plan as P, models as M, models_ads as A
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login

ME, URL = "usr_riya", "/me/message-plans"

@pytest.fixture
def shop(client, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("bizMessagePlan", "bizBroadcast"): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(P, "_quiet", lambda r, now: False); made = None
    with SessionLocal() as db:
        a = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == ME))
        if not a: a = A.Advertiser(owner_id=ME, business_name="Riya Teas", email="teas@example.com", category="food", status="verified"); db.add(a); db.flush(); made = a.id
        was = a.status; a.status = "verified"; db.merge(M.KV(ns="org", key=a.id, value={"members": {"u3": {"role": "marketing_manager"}}})); db.merge(M.KV(ns="org_seat", key="u3", value={"orgId": a.id})); aid = a.id
        db.merge(M.KV(ns="bizoptin", key=ME, value=["u1", "u2", "u4"])); db.merge(M.KV(ns="bizlists", key=ME, value=[{"id": "all", "name": "Regulars", "members": ["u1", "u2", "u4"]}])); db.commit()
    yield
    with SessionLocal() as db:
        db.execute(delete(M.KV).where(M.KV.ns.in_((P.NS, P.GOT, P.MUTE, "org_seat", "bizoptin", "bizlists", "bizcast")) | ((M.KV.ns == "settings") & (M.KV.key == P.NS)) | ((M.KV.ns == "org") & (M.KV.key == aid))))
        if made: db.execute(delete(A.Advertiser).where(A.Advertiser.id == made))
        else: db.get(A.Advertiser, aid).status = was
        db.commit()

def who(client, i): return login(client, f"{i}@demo.vibeloop.app")
def plan(client, h, pid="plan0001", **k):
    r = client.put(f"{URL}/{pid}", headers=h, json={"text": "Fresh tea is here", "list": "all", **k}); assert r.status_code == 200, r.text; return r.json()
def do(client, h, what, pid="plan0001", code=200, **k):
    r = client.post(f"{URL}/{pid}/{what}", headers=h, json=k); assert r.status_code == code, r.text; return r.json()
def got(uid, text="Fresh tea is here"):
    with SessionLocal() as db: return len([1 for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.sender == ME, M.ChatMsg.text == text)) if uid in db.get(M.Conv, m.conv_id).members])
def go():
    with SessionLocal() as db: return P.send_due(db)

def test_off(client, riya):
    assert BASE["features"]["bizMessagePlan"] is False
    assert client.get(URL, headers=riya).status_code == 404 and client.put(f"{URL}/plan0001", headers=riya, json={"text": "x", "list": "all"}).status_code == 404

def test_nothing_without_a_second_persons_yes(client, riya, admin, shop):
    u3 = who(client, "u3"); t = "Mangoes today"; p = plan(client, riya, text=t); assert p["state"] == "draft" and p["who"]["total"] == 3 and go() == 0
    do(client, riya, "try"); assert got("u1", t) == 0      # only a notice to the one who pressed it
    p = do(client, riya, "ask"); assert p["state"] == "asked" and p["waitsFor"] == "team" and not p["mayYes"] and go() == 0
    do(client, riya, "yes", code=403, seen=p["seen"]); s = next(x for x in client.get(URL, headers=u3).json()["items"]); assert s["mayYes"]
    p2 = plan(client, riya, text="Mangoes tomorrow"); do(client, u3, "yes", code=409, seen=s["seen"]); do(client, riya, "ask"); do(client, u3, "yes", code=409, seen=s["seen"])      # changed while they looked
    assert do(client, u3, "yes", seen=p2["seen"])["state"] == "yes"; p3 = plan(client, riya, text=t); assert p3["state"] == "draft" and go() == 0      # a change takes the yes away
    do(client, riya, "ask"); do(client, u3, "yes", seen=p3["seen"]); assert go() == 3 and go() == 0 and [got(i, t) for i in ("u1", "u2", "u4")] == [1, 1, 1]
    assert client.get(f"{URL}/plan0001", headers=riya).json()["state"] == "sent" and client.put(f"{URL}/plan0001", headers=riya, json={"text": "x", "list": "all"}).status_code == 409
    assert client.get(URL, headers=who(client, "u1")).status_code == 404      # no business of theirs

def test_the_customers_side_holds_when_it_goes_out(client, riya, admin, shop, monkeypatch):
    u1, u2, u3 = who(client, "u1"), who(client, "u2"), who(client, "u3"); t = "Rain offer"; p = plan(client, riya, text=t); do(client, riya, "ask"); do(client, u3, "yes", seen=p["seen"])
    assert client.put(f"/businesses/{ME}/mute", headers=u1, json={"on": True}).json()["items"][0]["quietUntil"] > M.now_ms() + 29 * P.DAY; client.put(f"/businesses/{ME}/broadcasts", headers=u2, json={"on": False})      # both after the yes
    monkeypatch.setattr("app.push.in_quiet_hours", lambda s, now=None: True); assert go() == 0 and client.get(f"{URL}/plan0001", headers=riya).json()["state"] == "sending"      # u4 sleeps
    monkeypatch.setattr("app.push.in_quiet_hours", lambda s, now=None: False); assert go() == 1 and [got(i, t) for i in ("u1", "u2", "u4")] == [0, 0, 1]
    b = plan(client, riya, "plan0002", text="Once more"); assert b["who"]["now"] == 0 and b["who"]["week"] == "<5"; do(client, riya, "ask", "plan0002", 409)      # one in a week
    r = client.post("/me/broadcast-lists/all/send", headers=riya, json={"text": "The old way"}); assert r.status_code == 200, r.text
    assert got("u1", "The old way") == 0 and got("u4", "The old way") == 1      # mute holds there too
    assert client.put(f"/businesses/{ME}/mute", headers=u1, json={"on": False}).json()["items"][0]["quietUntil"] is None

def test_stop_time_and_staff(client, riya, admin, shop):
    t = "Later one"; later = M.now_ms() + 3 * P.DAY; p = plan(client, riya, text=t, at=later); assert client.put(f"{URL}/plan0002", headers=riya, json={"text": "x", "list": "all", "at": later + 200 * P.DAY}).status_code == 422
    with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns == "org_seat")); r = db.scalar(select(M.KV).where(M.KV.ns == "org", M.KV.key == db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == ME)))); r.value = {"members": {}}; db.commit()
    assert do(client, riya, "ask")["waitsFor"] == "staff"; d = client.get("/admin/message-plans", headers=admin).json(); assert d["items"][0]["owner"]["id"] == ME and d["items"][0]["text"] == t and d["items"][0]["askedAt"] > M.now_ms() - 600_000
    a = f"/admin/message-plans/{ME}/plan0001/"; assert client.post(a + "yes", headers=riya, json={"seen": p["seen"]}).status_code == 403 and client.post(a + "no", headers=admin, json={}).status_code == 422 and client.post(a + "yes", headers=admin, json={"seen": "old"}).status_code == 409
    assert client.post(a + "yes", headers=admin, json={"seen": p["seen"]}).status_code == 200 and go() == 0 and got("u1", t) == 0; assert do(client, riya, "stop")["state"] == "stopped"
    with SessionLocal() as db: r = db.get(M.KV, (P.NS, f"{ME}:plan0001")); r.value = {**r.value, "at": 1}; db.commit()
    assert go() == 0 and got("u1", t) == 0
    assert client.put("/admin/message-plans", headers=admin, json={"perWeek": 2, "perWeekAll": 5, "quietFrom": 22, "quietTo": 8}).json()["rules"]["perWeek"] == 2 and client.put("/admin/message-plans", headers=riya, json={}).status_code == 403

def test_indias_quiet_hours():
    from datetime import datetime
    at = lambda h: int(datetime(2026, 12, 16, h, 30, tzinfo=P.IST).timestamp() * 1000); r = dict(P.RULES)      # noqa: E731
    assert [P._quiet(r, at(h)) for h in (8, 9, 20, 21, 23, 2)] == [True, False, False, True, True, True] and not P._quiet({**r, "quietTo": 21}, at(3))

def test_leaving_takes_it_along(client, riya, shop):
    plan(client, riya)
    with SessionLocal() as db:
        db.merge(M.KV(ns=P.NS, key="u9:plan0009", value={"name": "a", "text": "b", "list": "all", "at": None, "state": "sending", "by": ME, "members": [ME, "u1"], "done": [ME]})); db.flush(); P.erase(db, ME)
        assert db.get(M.KV, (P.NS, f"{ME}:plan0001")) is None; v = db.get(M.KV, (P.NS, "u9:plan0009")).value; assert v["members"] == ["u1"] and v["done"] == [] and v["by"] == ""; db.rollback()
