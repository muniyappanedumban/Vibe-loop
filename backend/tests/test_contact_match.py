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
    monkeypatch.setenv("CONTACT_HMAC_KEYS", "key-2026-b,key-2026-a")
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "contactMatch", True); cache.clear()
    with SessionLocal() as db:
        for i, p in (("usr_riya", RIYA), ("u1", A), ("u2", B)): x = db.get(M.User, i); x.phone, x.phone_verified = p, True
        db.merge(M.KV(ns="contact_find", key="u1", value=True))
        import hashlib, hmac
        mac = hmac.new(b"key-2026-b", A.encode(), hashlib.sha256).hexdigest()
        db.merge(M.KV(ns="contact_hmac", key=mac, value="u1")); db.merge(M.KV(ns="contact_hmac_uid", key="u1", value=mac)); db.commit()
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
    assert ask(client, riya, *[A] * 501).status_code == 400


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
    def spoil(conn, cur, st, params, ctx, many): return (st + " ))" if " kv" in st.lower() and "ns" in st.lower() else st), params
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


def test_nothing_is_matched_without_the_server_key(client, riya, on, monkeypatch):
    monkeypatch.delenv("CONTACT_HMAC_KEYS")
    assert want(client, riya).status_code == 503 and ask(client, riya, A).status_code == 503


def test_only_keyed_hashes_are_stored_and_removed_when_turned_off(client, riya, on):
    want(client, riya)
    with SessionLocal() as db:
        rows = [(r.ns, r.key) for r in db.query(M.KV).filter(M.KV.ns.in_(["contact_hmac", "contact_hmac_uid"]))]
        assert rows and all(RIYA not in k and RIYA[3:] not in k for _, k in rows) and not any(v == RIYA for r in db.query(M.KV) for v in [r.value])
    assert want(client, riya, False).status_code == 200
    with SessionLocal() as db: assert db.get(M.KV, ("contact_hmac_uid", "usr_riya")) is None


def test_delete_my_data_turns_it_off_and_removes_the_keys(client, riya, on):
    want(client, riya)
    did = client.delete("/me/contacts/data", headers=riya); assert did.status_code == 200
    assert client.get("/me/contacts/findable", headers=riya).json() == {"on": False}
    with SessionLocal() as db: assert db.get(M.KV, ("contact_hmac_uid", "usr_riya")) is None


def test_the_old_key_still_matches_after_rotation(client, riya, on, monkeypatch):
    want(client, riya)
    monkeypatch.setenv("CONTACT_HMAC_KEYS", "key-2027-c,key-2026-b,key-2026-a")
    assert ids(ask(client, riya, A)) == ["u1"]


def test_a_registration_survives_dropping_an_old_key(client, riya, on, monkeypatch):
    from tests.conftest import login
    u1 = login(client, "u1@demo.vibeloop.app")
    monkeypatch.setenv("CONTACT_HMAC_KEYS", "key-new,key-old")
    assert want(client, u1, False).status_code == 200 and want(client, u1).status_code == 200 and want(client, riya).status_code == 200
    monkeypatch.setenv("CONTACT_HMAC_KEYS", "key-new")
    assert ids(ask(client, riya, A)) == ["u1"]


def test_search_by_name_is_findable_only_and_escapes_wildcards(client, riya, on):
    with SessionLocal() as db: name = db.get(M.User, "u1").name
    assert client.get("/me/contacts/search", headers=riya, params={"q": name[:4]}).status_code == 403
    want(client, riya)
    assert client.get("/me/contacts/search", headers=riya, params={"q": "ab"}).status_code == 422
    assert "u1" in [x["id"] for x in client.get("/me/contacts/search", headers=riya, params={"q": name[:4]}).json()["items"]]
    assert client.get("/me/contacts/search", headers=riya, params={"q": "%%%"}).json()["items"] == []
    assert client.get("/me/contacts/search", headers=riya, params={"q": "zzzqqq"}).json()["items"] == []


def test_looking_without_being_findable_is_the_admins_choice(client, riya, on, monkeypatch):
    """contactLookOneWay: who may look changes, who is found never does."""
    assert BASE["features"]["contactLookOneWay"] is False
    want(client, riya, False); assert ask(client, riya, A).status_code == 403
    monkeypatch.setitem(BASE["features"], "contactLookOneWay", True); cache.clear()
    assert ids(ask(client, riya, A, B)) == ["u1"]      # B didn't turn it on: not found, and nothing says the number has an account
    assert client.get("/me/contacts/findable", headers=riya).json() == {"on": False}      # looking never makes anybody findable
    with SessionLocal() as db: db.get(M.User, "usr_riya").phone_verified = False; db.commit()
    assert ask(client, riya, A).status_code == 403


def test_a_result_says_what_is_already_between_the_two(client, riya, on, monkeypatch):
    from sqlalchemy import delete
    from app import ratelimit
    for k in ("contact_match", "contact_match_ip"): monkeypatch.setitem(ratelimit.DAILY, k, 1000)
    from app import user_app as UA; real = UA.limit; monkeypatch.setattr(UA, "limit", lambda db, path, *a, **k: 1000 if path == "limits.contactLooksDay" else real(db, path, *a, **k))      # the tests above used the day's searches
    want(client, riya)
    with SessionLocal() as db:
        db.execute(delete(M.Friend).where(M.Friend.user_id == "usr_riya", M.Friend.friend_id == "u1")); db.execute(delete(M.Edge).where(M.Edge.user_id == "usr_riya", M.Edge.target == "u1")); db.execute(delete(M.FriendRequest).where(M.FriendRequest.from_id == "usr_riya", M.FriendRequest.to_id == "u1")); db.commit()
    said = lambda: [ask(client, riya, A).json()["items"][0][k] for k in ("friend", "requested", "following")]      # noqa: E731
    assert said() == [False, False, False]
    with SessionLocal() as db: db.add(M.FriendRequest(from_id="usr_riya", to_id="u1")); db.add(M.Edge(user_id="usr_riya", kind="follow", target="u1")); db.commit()
    assert said() == [False, True, True]
    with SessionLocal() as db: db.merge(M.Friend(user_id="usr_riya", friend_id="u1")); db.commit()
    assert said()[0] is True


def test_the_admin_sets_how_many_numbers_and_how_often(client, riya, on, monkeypatch):
    """limits.contactNumbersLook and limits.contactLooksDay (owner, 16 Dec): choosing a whole contact list at once needs a higher number."""
    from app import user_app as UA
    real = UA.limit; now = {"limits.contactNumbersLook": 12, "limits.contactLooksDay": 2}
    monkeypatch.setattr(UA, "limit", lambda db, path, *a, **k: now.get(path) or real(db, path, *a, **k))
    want(client, riya); many = [f"98111{i:05d}" for i in range(13)]
    r = ask(client, riya, *many); assert r.status_code == 400 and "12" in r.json()["detail"]      # refused before it is counted
    now["limits.contactNumbersLook"] = 5000
    assert ids(ask(client, riya, *[f"98{i:08d}" for i in range(3000)], A)) == ["u1"]
    assert ask(client, riya, A).status_code == 200 and ask(client, riya, A).status_code == 429


def test_raji_opens_the_contact_page_and_reads_nothing(client, dated, on, monkeypatch):
    from app import rji_zero as R
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        assert R.contacts_answer(db, u, "find Ravi in my contacts")["params"] == {}      # the contact list is switched off
    monkeypatch.setitem(BASE["features"], "contactsPicker", True); cache.clear()
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        a = R.contacts_answer(db, u, "Find Ravi Kumar in my contacts"); assert a["open"] == "FindByNumber" and a["params"] == {"who": "Ravi Kumar"}
        assert R.contacts_answer(db, u, "select all my contacts")["params"] == {} and R.contacts_answer(db, u, "How do I find my contacts on LoopVib?")["kind"] == "contacts"
        for q in ("contact support", "add my emergency contacts", "find a hospital near me"): assert R.contacts_answer(db, u, q) is None, q


def test_scrub_hides_and_is_never_slow():
    import time
    from app.push import _scrub
    assert _scrub("Mail riya.k+a@shop.example.co.in or +91 98765 43210 now") == "Mail ••• or ••• now"
    t = time.process_time()
    for c in ("+", "a", "1", "1 ", "a.", "a@a."): _scrub(c * 100_000)
    assert time.process_time() - t < 1
