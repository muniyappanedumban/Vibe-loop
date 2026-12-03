"""O3 finding people by phone number (features.contactMatch, OFF): both sides turned it on, and the numbers are forgotten."""
import pytest
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal

pytestmark = pytest.mark.usefixtures("dated")
RIYA, A, B = "+919800000001", "+919800000002", "+919800000003"


@pytest.fixture()
def on(client, dated, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "contactMatch", True); cache.clear()
    with SessionLocal() as db:
        for i, p in (("usr_riya", RIYA), ("u1", A), ("u2", B)): x = db.get(M.User, i); x.phone, x.phone_verified = p, True
        db.merge(M.KV(ns="contact_find", key="u1", value=True)); db.commit()
    yield; cache.clear()


def ask(c, h, *phones): return c.post("/me/contacts/match", headers=h, json={"phones": list(phones)})
def ids(r): assert r.status_code == 200, r.text; return [x["id"] for x in r.json()["items"]]
def want(c, h, v=True): return c.put("/me/contacts/findable", headers=h, json={"on": v})


def test_off_by_default(client, riya):
    assert want(client, riya).status_code == 503 and ask(client, riya, A).status_code == 503
    assert client.get("/me/contacts/findable", headers=riya).json() == {"on": False} and want(client, riya, False).status_code == 200


def test_both_have_to_want_it(client, riya, on):
    assert ask(client, riya, A).status_code == 403
    assert want(client, riya).status_code == 200 and ids(ask(client, riya, A, B, RIYA, "x", "+447700900123")) == ["u1"]      # u2 didn't turn it on
    r = ask(client, riya, "98000 00002"); assert ids(r) == ["u1"] and "980000" not in r.text
    assert want(client, riya, False).status_code == 200 and ask(client, riya, A).status_code == 403


@pytest.mark.parametrize("why", ["unverified", "minor", "no birth date", "blocked", "suspended", "leaving"])
def test_who_is_never_found(client, riya, on, why):
    want(client, riya)
    with SessionLocal() as db:
        x = db.get(M.User, "u1")
        if why == "unverified": x.phone_verified = False
        if why == "minor": x.profile = {**x.profile, "birthDate": f"{M.now_ms() // 31_557_600_000 + 1970 - 15}-01-01"}
        if why == "no birth date": x.profile = {k: v for k, v in x.profile.items() if k != "birthDate"}
        if why == "blocked": db.add(M.Edge(user_id="u1", target="usr_riya", kind="block"))
        if why == "suspended": x.suspended = True
        if why == "leaving": x.settings = {**(x.settings or {}), "deleteAt": M.now_ms() + 86_400_000}
        db.commit()
    assert ids(ask(client, riya, A)) == []


def test_nothing_is_kept_and_the_day_has_an_end(client, riya, on):
    want(client, riya)
    with SessionLocal() as db: n = db.query(M.KV).count(), db.query(M.Audit).count()
    got = [ask(client, riya, A).status_code for _ in range(6)]; assert got == [200] * 5 + [429]
    with SessionLocal() as db: assert (db.query(M.KV).count(), db.query(M.Audit).count()) == n
    assert ask(client, riya, *[A] * 501).status_code == 422


def test_you_need_a_confirmed_number_and_age(client, riya, on):
    with SessionLocal() as db: db.get(M.User, "usr_riya").phone_verified = False; db.commit()
    assert want(client, riya).status_code == 409
    with SessionLocal() as db: x = db.get(M.User, "usr_riya"); x.phone_verified = True; x.profile = {**x.profile, "teen": True}; db.commit()
    assert want(client, riya).status_code == 403


def test_a_failing_lookup_tells_no_log_the_number(client, riya, on):
    """The exception's text is what a server writes to its log; recent() is what capture() kept."""
    import json
    from sqlalchemy import event
    from sqlalchemy.exc import DBAPIError
    from app import observability as O
    want(client, riya)
    with SessionLocal() as db: engine = db.get_bind()
    def spoil(conn, cur, st, params, ctx, many): return (st + " ))" if "phone" in st and NUMBER in str(params) else st), params
    NUMBER = "9800000002"; event.listen(engine, "before_cursor_execute", spoil, retval=True)
    try:
        with pytest.raises(DBAPIError) as e: ask(client, riya, NUMBER)
    finally: event.remove(engine, "before_cursor_execute", spoil)
    assert NUMBER not in str(e.value) and O.recent(5) and NUMBER not in json.dumps(O.recent(5))


def test_every_engine_hides_the_values_and_the_scrubber_takes_the_rest():
    from app import observability as O
    from app.db import make_engine
    assert make_engine("sqlite://").hide_parameters and make_engine("postgresql+psycopg://x@127.0.0.1:1/x").hide_parameters
    s = O.scrub("DETAIL: Key (phone)=(+919800000002) exists; +91 98000-00002, 9800000002, at 1764750000000", 300)
    assert "98000" not in s and "Key (phone)=" in s and "1764750000000" in s


def test_sentry_gets_no_bodies_and_no_variables(monkeypatch):
    import sys, types
    from app import observability as O
    got = {}; monkeypatch.setitem(sys.modules, "sentry_sdk", types.SimpleNamespace(init=lambda **k: got.update(k))); monkeypatch.setenv("SENTRY_DSN", "https://x@example.test/1")
    monkeypatch.setattr(O, "SENTRY", False); O.init_sentry()
    assert got["include_local_variables"] is False and got["max_request_body_size"] == "never" and got["send_default_pii"] is False
