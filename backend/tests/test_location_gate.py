"""The gate for places: each condition alone closes it, all together open it. The logic runs on an in-memory database; the routes on the test database."""
import sys, types
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app import location_gate as G, models as M

ADULT = {"birthDate": "1990-01-01"}
def user(i, **k): return M.User(**{"id": i, "email": f"{i}@demo.vibeloop.app", "handle": "@" + i, "name": i, "role": "user", "hue": 1, "password_hash": "x", "verified": True, "suspended": False, "profile": dict(ADULT), "settings": {}, "social": {}, **k})

@pytest.fixture
def db(monkeypatch):
    e = create_engine("sqlite://"); M.User.__table__.create(e); M.KV.__table__.create(e); M.Audit.__table__.create(e)
    monkeypatch.setenv("APP_STAGE", "staging"); m = types.ModuleType("app.geo_india_ready"); m.ready = lambda db: True
    monkeypatch.setitem(sys.modules, "app.geo_india_ready", m); import app; monkeypatch.setattr(app, "geo_india_ready", m, raising=False)
    from app import realtime; monkeypatch.setattr(realtime, "feature", lambda d, u, k, side=None: k == "location" and d.info.get("on", True))
    with Session(e) as d:
        d.add_all([user("u"), user("plain", email="plain@example.com"), user("s1", role="owner", email="s1@x.in"), user("s2", role="super_admin", email="s2@x.in"), user("s3", role="super_admin", email="S1@x.in")])
        d.merge(M.KV(ns="location", key="testers", value={"users": {"u": {}, "plain": {}}})); d.commit(); yield d

def get(d, i): return d.get(M.User, i)
def sign(d, **k): d.merge(M.KV(ns="location", key="signoff", value={"by": "s1", "and": "s2", "text": "the advice", "at": 1, "approvedAt": 2, **k})); d.commit()

def test_open_for_a_test_account_when_everything_is_true(db): assert G.why_not(db, get(db, "u")) is None and G.allowed(db, get(db, "u")) is True

@pytest.mark.parametrize("stage", [None, "", "prod", "production", "Staging", "staging ", "test", "true"])
def test_the_stage(db, monkeypatch, stage):
    monkeypatch.delenv("APP_STAGE") if stage is None else monkeypatch.setenv("APP_STAGE", stage)
    monkeypatch.setenv("ENV", "dev"); sign(db)
    assert G.why_not(db, get(db, "u")) == "stage" and not G.allowed(db, get(db, "plain"))
    monkeypatch.setenv("APP_STAGE", "dev"); assert G.allowed(db, get(db, "u"))

@pytest.mark.parametrize("answer", [False, None, 1, "yes"])
def test_the_list_of_places(db, answer):
    sys.modules["app.geo_india_ready"].ready = lambda d: answer
    assert G.why_not(db, get(db, "u")) == "places"

def test_no_list_at_all_or_one_that_fails(db):
    def boom(d): raise RuntimeError("x")
    sys.modules["app.geo_india_ready"].ready = boom; assert G.why_not(db, get(db, "u")) == "error" and G.allowed(db, get(db, "u")) is False
    del sys.modules["app.geo_india_ready"].ready; assert G.allowed(db, get(db, "u")) is False

def test_the_switch_and_nobody(db):
    db.info["on"] = False; assert G.why_not(db, get(db, "u")) == "switch"; db.info["on"] = True
    assert G.why_not(db, None) == "switch" and G.allowed(db, get(db, "u"))

@pytest.mark.parametrize("profile", [{}, {"birthDate": None}, {"birthDate": "2015-01-01"}, {"birthDate": "x"}, {"birthDate": "1990-01-01", "teen": True}])
def test_only_known_adults(db, profile):
    sign(db); u = get(db, "u"); u.profile = profile; db.commit(); assert G.why_not(db, u) == "age"

@pytest.mark.parametrize("change", [{"suspended": True}, {"settings": {"deletedAt": 5}}, {"settings": {"deleteAt": 5}}])
def test_not_suspended_not_leaving(db, change):
    sign(db); u = get(db, "u"); [setattr(u, k, v) for k, v in change.items()]; db.commit(); assert G.why_not(db, u) == "account"

def test_an_ordinary_account_on_the_list_is_no_test_account(db):
    assert G.why_not(db, get(db, "plain")) == "account"
    sign(db); assert G.allowed(db, get(db, "plain"))

@pytest.mark.parametrize("users", [None, [], "u", ["u"], {}])
def test_an_unreadable_list_is_empty(db, users):
    db.merge(M.KV(ns="location", key="testers", value={"users": users})); db.commit(); assert G.why_not(db, get(db, "u")) == "account"

@pytest.mark.parametrize("bad", [{"and": "s1"}, {"and": "s3"}, {"and": "u"}, {"and": "nobody"}, {"and": None}, {"by": ""}, {"text": ""}, {"approvedAt": None}, {"approvedAt": "2"}])
def test_the_signoff_is_two_different_people_of_the_staff(db, bad):
    sign(db, **bad); assert G.signed_off(db) is False and not G.allowed(db, get(db, "plain"))
    sign(db); assert G.signed_off(db) is True and G.allowed(db, get(db, "plain"))

def test_it_ends_when_one_of_them_is_staff_no_more(db):
    for change in ({"suspended": True}, {"role": "user"}, {"settings": {"deletedAt": 1}}):
        sign(db); u = get(db, "s2"); keep = {k: getattr(u, k) for k in change}; assert G.signed_off(db)
        [setattr(u, k, v) for k, v in change.items()]; db.commit(); assert not G.signed_off(db)
        [setattr(u, k, v) for k, v in keep.items()]; db.commit()

def test_the_routes_on_the_logic(db):
    from fastapi import HTTPException
    def no(code, f, *a):
        try: f(*a)
        except HTTPException as e: return e.status_code == code
        return False
    t, s1, s2, s3 = "the lawyer's words, long enough", get(db, "s1"), get(db, "s2"), get(db, "s3")
    assert no(409, G.approve_signoff, G.SignIn(text=t), s2, db); db.rollback()
    G.ask_signoff(G.SignIn(text=t), s1, db); assert not G.signed_off(db)
    for who in (s1, s3): assert no(403, G.approve_signoff, G.SignIn(text=t), who, db); db.rollback()
    assert no(409, G.approve_signoff, G.SignIn(text=t + "!"), s2, db); db.rollback()
    assert G.approve_signoff(G.SignIn(text=t), s2, db) == {"signedOff": True} and no(409, G.approve_signoff, G.SignIn(text=t), s2, db); db.rollback()
    G.ask_signoff(G.SignIn(text=t + " new"), s2, db); assert not G.signed_off(db)      # a new text ends the old one
    G.approve_signoff(G.SignIn(text=t + " new"), s1, db); assert G.signed_off(db)
    G.withdraw_signoff(G.ReasonIn(reason="the advice has changed"), s1, db); assert not G.signed_off(db)
    R = "a test of the list"
    assert no(400, G.add_tester, G.TesterIn(userId="plain", reason=R), s1, db); db.rollback()
    G.drop_tester("u", G.ReasonIn(reason=R), s1, db); assert G.why_not(db, get(db, "u")) == "account" and no(404, G.drop_tester, "u", G.ReasonIn(reason=R), s1, db); db.rollback()
    G.add_tester(G.TesterIn(userId="u", reason=R), s1, db); assert G.allowed(db, get(db, "u")) and "plain" in G.get_gate(None, s1, db)["testers"]
    assert [x.action for x in db.query(M.Audit).order_by(M.Audit.id)] == ["location.signoff.ask", "location.signoff.approve", "location.signoff.ask", "location.signoff.approve", "location.signoff.withdraw", "location.tester.remove", "location.tester.add"]
    assert G.get_gate("plain", s1, db)["closedBy"] == "account" and G.get_gate("u", s1, db)["closedBy"] is None

def test_closed_today_and_for_staff_only(client, riya, admin):
    assert client.get("/admin/location/gate", headers=riya).status_code == 403
    r = client.get("/admin/location/gate?uid=usr_riya", headers=admin).json(); assert r["stage"] is False and r["closedBy"] == "stage" and r["signedOff"] is False
    for p in ("signoff", "signoff/approve", "signoff/withdraw", "testers", "testers/u/remove"): assert client.post(f"/admin/location/{p}", headers=riya, json={"text": "x" * 30, "reason": "x" * 20, "userId": "u"}).status_code == 403
