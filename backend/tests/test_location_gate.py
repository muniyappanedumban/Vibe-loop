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
    e = create_engine("sqlite://"); M.User.__table__.create(e); M.KV.__table__.create(e); M.Audit.__table__.create(e); M.MediaUse.__table__.create(e)   # media_scope asks it when a person changes (piece two)
    monkeypatch.setenv("APP_STAGE", "staging"); monkeypatch.setenv("PUBLIC_API_URL", "https://api.test.example"); monkeypatch.setattr(G, "_machine", lambda: "this-one"); monkeypatch.setattr(G.perms, "user_perms", lambda d, u: {"privacy.write"} if u.role in ("owner", "super_admin") else set()); m = types.ModuleType("app.geo_india_ready"); m.ready = lambda db: True
    monkeypatch.setitem(sys.modules, "app.geo_india_ready", m); import app; monkeypatch.setattr(app, "geo_india_ready", m, raising=False)
    from app import realtime; monkeypatch.setattr(realtime, "feature", lambda d, u, k, side=None: k == "location" and d.info.get("on", True))
    with Session(e) as d:
        d.add_all([user("u1"), user("plain", email="plain@example.com"), user("s1", role="owner", email="s1@x.in"), user("s2", role="super_admin", email="s2@x.in"), user("s3", role="super_admin", email="S1@x.in")])
        d.merge(M.KV(ns="location", key="stage", value={"stage": "staging", "host": "api.test.example", "machine": "this-one"}))
        d.merge(M.KV(ns="location", key="testers", value={"users": {"u1": {}, "plain": {}}})); d.commit(); yield d

def get(d, i): return d.get(M.User, i)
def sign(d, **k): d.merge(M.KV(ns="location", key="signoff", value={"by": "s1", "and": "s2", "text": "the advice", "at": 1, "approvedAt": 2, **k})); d.commit()

def test_open_for_a_test_account_when_everything_is_true(db): assert G.why_not(db, get(db, "u1")) is None and G.allowed(db, get(db, "u1")) is True

@pytest.mark.parametrize("stage", [None, "", "prod", "production", "Staging", "staging ", "test", "true"])
def test_the_stage(db, monkeypatch, stage):
    monkeypatch.delenv("APP_STAGE") if stage is None else monkeypatch.setenv("APP_STAGE", stage)
    monkeypatch.setenv("ENV", "dev"); sign(db)
    assert G.why_not(db, get(db, "u1")) == "stage" and not G.allowed(db, get(db, "plain"))
    monkeypatch.setenv("APP_STAGE", "staging"); assert G.allowed(db, get(db, "u1"))

@pytest.mark.parametrize("row", [None, {}, {"stage": "staging", "machine": "this-one"}, {"stage": "dev", "host": "api.test.example", "machine": "this-one"}, {"stage": "staging", "host": "api.other.example", "machine": "this-one"}, {"stage": "staging", "host": "", "machine": "this-one"}, [], {"stage": "staging", "host": "api.test.example", "machine": "another"}, {"stage": "staging", "host": "api.test.example"}])
def test_a_copied_environment_opens_nothing(db, monkeypatch, row):
    db.delete(db.get(M.KV, ("location", "stage"))); db.flush()
    if row is not None: db.add(M.KV(ns="location", key="stage", value=row))
    db.commit(); assert G.why_not(db, get(db, "u1")) == "stage"
    monkeypatch.setenv("PUBLIC_API_URL", ""); assert G.why_not(db, get(db, "u1")) == "stage"

def test_no_host_and_a_row_without_one_is_closed(db, monkeypatch):
    db.get(M.KV, ("location", "stage")).value = {"stage": "staging", "host": "", "machine": "this-one"}; db.commit()
    monkeypatch.setenv("PUBLIC_API_URL", ""); assert G.why_not(db, get(db, "u1")) == "stage"

def test_the_stage_is_written_on_the_server(db, monkeypatch):
    db.delete(db.get(M.KV, ("location", "stage"))); db.commit(); assert not G.allowed(db, get(db, "u1"))
    for stage, env, url in (("prod", "prod", "https://a.b"), ("staging", "dev", "https://a.b"), ("staging", "staging", ""), ("", "staging", "https://a.b")):
        monkeypatch.setenv("APP_STAGE", env); monkeypatch.setenv("PUBLIC_API_URL", url)
        with pytest.raises(SystemExit): G.set_stage(db, stage)
    monkeypatch.setenv("APP_STAGE", "staging"); monkeypatch.setenv("PUBLIC_API_URL", "https://API.test.example/x"); G.set_stage(db, "staging", "api.test.example", lambda x: None); assert G.allowed(db, get(db, "u1"))
    assert not [r for r in G.router.routes if "stage" in r.path]

@pytest.mark.parametrize("answer", [False, None, 1, "yes"])
def test_the_list_of_places(db, answer):
    sys.modules["app.geo_india_ready"].ready = lambda d: answer
    assert G.why_not(db, get(db, "u1")) == "places"

def test_no_list_at_all_or_one_that_fails(db):
    def boom(d): raise RuntimeError("x")
    sys.modules["app.geo_india_ready"].ready = boom; assert G.why_not(db, get(db, "u1")) == "error" and G.allowed(db, get(db, "u1")) is False
    del sys.modules["app.geo_india_ready"].ready; assert G.allowed(db, get(db, "u1")) is False

def test_the_switch_and_nobody(db):
    db.info["on"] = False; assert G.why_not(db, get(db, "u1")) == "switch"; db.info["on"] = True
    assert G.why_not(db, None) == "switch" and G.allowed(db, get(db, "u1"))

@pytest.mark.parametrize("profile", [{}, {"birthDate": None}, {"birthDate": "2015-01-01"}, {"birthDate": "x"}, {"birthDate": "1990-01-01", "teen": True}])
def test_only_known_adults(db, profile):
    sign(db); u = get(db, "u1"); u.profile = profile; db.commit(); assert G.why_not(db, u) == "age"

@pytest.mark.parametrize("change", [{"suspended": True}, {"settings": {"deletedAt": 5}}, {"settings": {"deleteAt": 5}}])
def test_not_suspended_not_leaving(db, change):
    sign(db); u = get(db, "u1"); [setattr(u, k, v) for k, v in change.items()]; db.commit(); assert G.why_not(db, u) == "account"

def test_an_ordinary_account_on_the_list_is_no_test_account(db):
    assert G.why_not(db, get(db, "plain")) == "account"
    sign(db); assert G.signed_off(db) and G.why_not(db, get(db, "plain")) == "account"      # the sign-off opens nothing
    x = get(db, "plain"); x.email = "x@demo.vibeloop.app"; db.commit(); assert G.why_not(db, x) == "account"      # an address proves nothing
    u = get(db, "u1"); u.email = "taken@example.com"; db.commit(); assert G.why_not(db, u) == "account"

def test_the_age_is_told_of_test_accounts_only(db):
    for i in ("u1", "plain"): get(db, i).profile = {}
    db.commit(); assert G.why_not(db, get(db, "u1")) == "age" and G.why_not(db, get(db, "plain")) == "account"

def test_the_question_writes_nothing_of_the_caller(db):
    u = get(db, "u1"); db.add(M.KV(ns="x", key="pending", value={})); assert G.allowed(db, u) and any(isinstance(o, M.KV) and o.ns == "x" for o in db.new)

@pytest.mark.parametrize("users", [None, [], "u1", ["u1"], {}])
def test_an_unreadable_list_is_empty(db, users):
    db.merge(M.KV(ns="location", key="testers", value={"users": users})); db.commit(); assert G.why_not(db, get(db, "u1")) == "account"

@pytest.mark.parametrize("bad", [{"and": "s1"}, {"and": "s3"}, {"and": "u1"}, {"and": "nobody"}, {"and": None}, {"by": ""}, {"text": ""}, {"approvedAt": None}, {"approvedAt": "2"}])
def test_the_signoff_is_two_different_people_of_the_staff(db, bad):
    sign(db, **bad); assert G.signed_off(db) is False
    sign(db); assert G.signed_off(db) is True and G.allowed(db, get(db, "u1")) and not G.allowed(db, get(db, "plain"))

def test_it_ends_when_one_of_them_is_staff_no_more(db):
    for change in ({"suspended": True}, {"role": "user"}, {"role": "support"}, {"settings": {"deletedAt": 1}}):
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
    G.drop_tester("u1", G.ReasonIn(reason=R), s1, db); assert G.why_not(db, get(db, "u1")) == "account" and no(404, G.drop_tester, "u1", G.ReasonIn(reason=R), s1, db); db.rollback()
    G.add_tester(G.TesterIn(userId="u1", reason=R), s1, db); assert G.allowed(db, get(db, "u1")) and "plain" in G.get_gate(None, s1, db)["testers"]
    assert [x.action for x in db.query(M.Audit).order_by(M.Audit.id)] == ["location.signoff.ask", "location.signoff.approve", "location.signoff.ask", "location.signoff.approve", "location.signoff.withdraw", "location.tester.remove", "location.tester.add"]
    assert G.get_gate("plain", s1, db)["closedBy"] == "account" and G.get_gate("u1", s1, db)["closedBy"] is None

def test_closed_today_and_for_staff_only(client, riya, admin):
    assert client.get("/admin/location/gate", headers=riya).status_code == 403
    r = client.get("/admin/location/gate?uid=usr_riya", headers=admin).json(); assert r["stage"] is False and r["closedBy"] == "stage" and r["signedOff"] is False
    for p in ("signoff", "signoff/approve", "signoff/withdraw", "testers", "testers/u/remove"): assert client.post(f"/admin/location/{p}", headers=riya, json={"text": "x" * 30, "reason": "x" * 20, "userId": "u1"}).status_code == 403

def test_what_is_copied_opens_nothing(db, monkeypatch):
    """The environment alone: no row. The database alone: no APP_STAGE. Both: another machine. The host is the server's own setting, never a request's header."""
    import inspect
    assert G.allowed(db, get(db, "u1")) and "Request" not in inspect.getsource(G) and "headers" not in inspect.getsource(G)
    monkeypatch.delenv("APP_STAGE"); assert G.why_not(db, get(db, "u1")) == "stage"
    monkeypatch.setenv("APP_STAGE", "staging"); monkeypatch.setattr(G, "_machine", lambda: "production-1"); assert G.why_not(db, get(db, "u1")) == "stage"

def test_the_command_refuses_a_database_with_ordinary_people(db, monkeypatch):
    db.delete(db.get(M.KV, ("location", "stage"))); db.commit(); said = []
    for typed in ("", "yes", "staging", "other.example"):
        with pytest.raises(SystemExit): G.set_stage(db, "staging", typed, said.append)      # "plain" is an ordinary account
        assert db.get(M.KV, ("location", "stage")) is None
    assert len(said) == 4 and all(x in said[0] for x in ("api.test.example", "this-one", "accounts 5", "neither staff nor seeded 1"))
    db.delete(get(db, "plain")); db.commit(); G.set_stage(db, "staging", "", said.append); assert G.allowed(db, get(db, "u1"))
    db.add(user("other")); db.commit(); G.set_stage(db, "staging", "api.test.example", said.append); assert G.allowed(db, get(db, "u1"))

def test_no_compose_file_fixes_the_machines_name():
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]; n = 0
    for p in [*root.glob("*compose*.y*ml"), *root.glob("*/*compose*.y*ml"), *root.glob("*/*/*compose*.y*ml")]:
        if "node_modules" in p.parts: continue
        n += 1; assert not any(l.strip().startswith("hostname:") for l in p.read_text().splitlines()), p
    assert n
