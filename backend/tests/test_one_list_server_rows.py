"""ONE LIST rows 361–720 whose server behaviour had no named test (vibeloop2's triage, 1 Dec). Each case names its row."""
from tests.test_sandbox import sandbox  # noqa: F401  (fixture)
from tests.test_v5 import set_features


def test_row557_only_inr_is_the_base_currency(client, admin):
    assert client.put("/admin/money/settings", headers=admin, json={"currency": "USD"}).status_code == 400
    assert "Only INR" in client.put("/admin/money/settings", headers=admin, json={"currency": "EUR"}).json()["detail"]
    assert client.put("/admin/money/settings", headers=admin, json={"currency": "INR"}).status_code == 200


def test_row557_country_pricing_keeps_india(client, admin):
    assert client.put("/admin/money/country-pricing", headers=admin, json={"US": {"currency": "USD", "symbol": "$"}}).status_code == 400


def test_row591_share_counts_and_only_known_targets(client, riya):
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "share me"}).json()["id"]
    a = client.post(f"/posts/{pid}/share", headers=riya, json={"to": "external"}).json()["shares"]
    b = client.post(f"/posts/{pid}/share", headers=riya, json={"to": "chat"}).json()["shares"]
    assert b == a + 1 and client.post(f"/posts/{pid}/share", headers=riya, json={"to": "fax"}).status_code == 400


def test_row618_subscriptions_switch_closes_plans_and_subscribe(client, riya, admin):
    set_features(client, admin, subscriptions=False)
    assert client.get("/money/plans", headers=riya).status_code == 403
    assert client.post("/money/subscribe", headers=riya, json={"planId": "pl_x"}).status_code == 403


def test_row431_regional_trends_rank_only_that_states_listening(client, riya):
    import datetime as dt
    from app import models as M, regional_trends as RT
    from app.db import SessionLocal
    from app.models_signals import PostView
    day = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"); now = M.now_ms()
    with SessionLocal() as db:
        for pid, sound, tag in (("p_tn_sound", "snd_tamil", "kolam"), ("p_ka_sound", "snd_kannada", "dosa")):
            db.add(M.Post(id=pid, author_id="usr_riya", kind="sound", text="", audience="public", sound=sound, tags=[tag], hue=1, at=now))
        viewers = {"TN": ["u1", "u2", "u3"], "KA": ["u4", "u5", "u6"]}; n = 9_100_000      # explicit ids: SQLite runners don't fill BIGINT keys
        for st, ids in viewers.items():
            for v in ids:
                db.get(M.User, v).state = st
                n += 1; db.add(PostView(id=n, post_id="p_tn_sound" if st == "TN" else "p_ka_sound", viewer_id=v, day=day, first_at=now, last_at=now))
        db.commit()
        tn = RT.compute(db, 24, "TN", None)
        assert [s["key"] for s in tn["sounds"]] == ["snd_tamil"] and [t["key"] for t in tn["tags"]] == ["kolam"]
        assert "snd_tamil" not in [s["key"] for s in RT.compute(db, 24, "KA", None)["sounds"]]


def test_row376_search_type_filter_narrows_results(client, riya):
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "zoya chai filter check"})
    every = client.get("/search/v3", params={"q": "zoya", "type": "all"}, headers=riya).json()["results"]
    people = client.get("/search/v3", params={"q": "zoya", "type": "people"}, headers=riya).json()["results"]
    posts = client.get("/search/v3", params={"q": "zoya", "type": "posts"}, headers=riya).json()["results"]
    kinds = lambda rs: {x["type"] for x in rs}   # noqa: E731   (search_v3: the type each result was found as)
    assert {"people", "posts"} <= kinds(every)                      # needs Postgres (pg_trgm): SQLite runners can't run search v3
    assert people and kinds(people) == {"people"} and posts and kinds(posts) == {"posts"}



def test_row431_views_filed_under_an_india_day_still_count(client):      # vibeloop3: F-DAY writes PostView.day in IST
    import datetime as dt
    from app import models as M, regional_trends as RT
    from app.db import SessionLocal
    from app.models_signals import PostView
    ist = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d"); now = M.now_ms(); n = 9_200_000
    with SessionLocal() as db:
        db.add(M.Post(id="p_ist", author_id="usr_riya", kind="sound", text="", audience="public", sound="snd_ist", tags=[], hue=1, at=now))
        for v in ("u1", "u2", "u3"):
            db.get(M.User, v).state = "TN"; n += 1; db.add(PostView(id=n, post_id="p_ist", viewer_id=v, day=ist, first_at=now, last_at=now))
        db.commit()
        assert "snd_ist" in [s["key"] for s in RT.compute(db, 24, "TN", None)["sounds"]]


def test_row512_a_group_event_reaches_its_guests_only(client, riya):
    from app import planner as P
    from tests.conftest import login
    t0 = P.now_ms(); u1, u2 = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app")
    e = client.post("/me/planner/events", json={"title": "Family lunch", "at": t0 + 3_600_000, "guests": ["u1"]}, headers=riya).json()
    mine = lambda h: any(x["id"] == e["id"] and x["owner"] == "usr_riya" for x in client.get("/me/planner/events", headers=h).json()["items"])      # noqa: E731
    assert not mine(u1) and client.post(f"/me/planner/invites/usr_riya/{e['id']}", json={"accept": True}, headers=u1).status_code == 200 and mine(u1)     # a guest sees it once they said yes (d81d5f54a)
    assert all(x["id"] != e["id"] for x in client.get("/me/planner/events", headers=u2).json()["items"])                                   # someone else doesn't
    assert client.post(f"/me/planner/events/usr_riya/{e['id']}/rsvp", json={"answer": "yes"}, headers=u2).status_code == 404               # nor may answer
    assert client.post(f"/me/planner/events/usr_riya/{e['id']}/rsvp", json={"answer": "yes"}, headers=u1).json()["rsvp"] == {"u1": "yes"}


def test_row542_ai_key_check_calls_the_chosen_provider_without_spending(monkeypatch):
    from app import routes_integrations as RI
    seen = []
    class R: status_code = 200
    monkeypatch.setattr(RI.httpx, "get", lambda url, **k: seen.append((url, k.get("headers"), k.get("params"))) or R())
    assert RI.test_ai({"provider": "openai", "apiKey": "sk-test"})["ok"] and seen[-1][0] == "https://api.openai.com/v1/models" and seen[-1][1] == {"Authorization": "Bearer sk-test"}
    assert RI.test_ai({"provider": "gemini", "apiKey": "g"})["ok"] and seen[-1][0].endswith("/v1beta/models") and seen[-1][2] == {"key": "g"}
    assert RI.test_ai({"provider": "other", "apiKey": "x"})["ok"] is False                 # models list only: no tokens are spent


def test_row551_the_legacy_chat_slot_never_serves_and_the_switch_closes_glow_ads(client, riya, admin):
    """Row 551: the owner approved Hush ads after the first release (R26; vibeloop5's feat/hush-ads-switch, test_hush_ads). Here only
    the legacy chat_list slot is asked: it never serves, and the ads switch closes Glow ads."""
    assert client.get("/ads/slot", params={"place": "chat_list"}, headers=riya).json() == {"ad": None, "slab": None}
    set_features(client, admin, ads=False)
    r = client.get("/ads/slot", params={"place": "feed"}, headers=riya)
    assert r.status_code == 403 or r.json()["ad"] is None


def test_row1520_passwords_are_pbkdf2_sha256_with_600000_rounds_and_a_salt(monkeypatch):
    import base64, hashlib
    from app import security
    from app.security import hash_password, verify_password
    monkeypatch.setattr(security, "hashlib", hashlib)      # conftest makes it cheap for the other tests
    a, b = hash_password("Correct-horse-9"), hash_password("Correct-horse-9")
    assert a.startswith("pbkdf2$") and a != b                                    # salted: never the same twice
    _, n, s, d = a.split("$"); salt = base64.b64decode(s)
    assert n == "600000" and len(salt) == 16 and base64.b64decode(d) == hashlib.pbkdf2_hmac("sha256", b"Correct-horse-9", salt, 600_000)
    assert verify_password("Correct-horse-9", a) and not verify_password("wrong", a)
    old = "pbkdf2$" + s + "$" + base64.b64encode(hashlib.pbkdf2_hmac("sha256", b"Correct-horse-9", salt, 310_000)).decode()
    assert security.old_hash(old) and verify_password("Correct-horse-9", old) and not verify_password("wrong", old)      # accounts made before 26 Dec 2026
    assert not security.old_hash(a) and not verify_password("Correct-horse-9", a.replace("$600000$", "$1$"))


def test_an_older_password_hash_is_made_stronger_at_sign_in(client):
    import base64, hashlib
    from sqlalchemy import select
    from app import models as M, security
    from app.db import SessionLocal
    salt = b"0123456789abcdef"; dk = security.hashlib.pbkdf2_hmac("sha256", b"Older-pass-77", salt, 310_000)
    old = "pbkdf2$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(dk).decode()
    with SessionLocal() as db: uid = db.scalar(select(M.User.id).where(M.User.id == "usr_riya")); db.get(M.User, uid).password_hash = old; db.commit()
    for word, code in (("Wrong-pass-77", 401), ("Older-pass-77", 200), ("Older-pass-77", 200)):
        assert client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": word}).status_code == code
        with SessionLocal() as db: assert security.old_hash(db.get(M.User, uid).password_hash) is (code == 401)


def test_row1481_every_state_and_ut_has_its_gst_code():
    from app import gst
    from app.geo_india import STATES
    codes = {c for _, _, _, c in STATES}
    assert len(STATES) == 36 and len(codes) == 36 and set(gst.STATE_BY_NAME.values()) == codes
    for short, name, code in (("TN", "TAMIL NADU", "33"), ("KA", "KARNATAKA", "29"), ("LA", "LADAKH", "38"), ("DH", None, "26"), ("TS", None, "36"), ("OD", "ODISHA", "21")):
        assert gst.STATE_BY_NAME[short] == code and (name is None or gst.STATE_BY_NAME[name] == code)


def test_row1465_orders_are_in_inr(client, admin, riya, sandbox):   # noqa: F811
    from tests.test_sandbox import money
    money(client, admin)
    oid = client.post("/money/tips", json={"to": "u4", "amount": 10000}, headers=riya).json()["orderId"]
    mine = [o for o in client.get("/money/me", headers=riya).json()["orders"] if o["id"] == oid]
    assert mine and mine[0]["currency"] == "INR" and client.get("/money/me", headers=riya).json()["currency"] == "INR"
    # row 1493 (fee shown BEFORE payment) is NOT met: order.fee is 0 until paid (routes_money.py:100). Money lane, vibeloop5


def test_row1658_a_creator_sets_their_own_payout_minimum(client, riya):
    """Stored and validated (≥ ₹5, in paise ≥ 500). There are no automatic payouts yet, so it's a preference the app shows;
    the platform minimum still decides what a request may be (main.py request_payout)."""
    assert client.put("/settings", headers=riya, json={"minPayout": 100}).status_code == 400
    assert client.put("/settings", headers=riya, json={"minPayout": 250000}).json()["minPayout"] == 250000
    assert client.put("/settings", headers=riya, json={"minPayout": "lots"}).status_code == 422                 # a wrong type is refused (user_json.accept)


def test_row1453_a_new_lead_notice_names_the_form_never_the_person(client, admin, riya, monkeypatch):
    from tests.test_lead_forms import person, setup
    from app import push, models as M
    from app.db import SessionLocal
    with SessionLocal() as db:      # an adult with a date of birth, as tests/conftest's `dated` fixture does
        x = db.get(M.User, "usr_riya"); x.profile = {**(x.profile or {}), "birthDate": "1995-01-01", "teen": False}; db.commit()
    sent = []; monkeypatch.setattr(push, "queue", lambda uid, kind, title, body, data=None, force=False: sent.append((title, body, str(data))))
    f, code = setup(client, admin, riya)
    from tests.conftest import login
    with SessionLocal() as db:      # the person answering is a signed-in adult, so this holds also after vibeloop5's 057f13ea (signed-out answers: 401)
        y = db.get(M.User, "u1"); y.profile = {**(y.profile or {}), "birthDate": "1996-01-01", "teen": False}; db.commit()
    client.post(f"/f/{code['web']}", json={"values": {"name": "Asha Devi", "phone": "9876543210", "guests": "2"}, "consent": True},
                headers={**person("lf_pii_1"), **login(client, "u1@demo.vibeloop.app")})
    with SessionLocal() as db: notes = [f"{n.title} {n.body} {n.params}" for n in db.query(M.Notice).filter_by(user_id="usr_riya", kind="business").all()]
    blob = " ".join(notes) + " ".join(" ".join(x) for x in sent)
    assert notes and "Asha" not in blob and "9876543210" not in blob


def test_row1788_reviews_from_blocked_or_suspended_people_are_not_shown_or_counted(client, riya):
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db: db.get(M.Review, "rv_vouch_riya_u1").author_id = "u2"; db.commit()      # two other people: nobody blocks themselves, and the one who looks is not suspended
    base = client.get("/users/u1/vouches", headers=riya).json(); assert base["count"] == 2
    authors = [i["author"]["id"] if isinstance(i.get("author"), dict) else i.get("authorId") for i in base["items"]]
    with SessionLocal() as db:
        rows = db.query(M.Review).filter_by(type="vouch", target_id="u1", status="visible").order_by(M.Review.id).all(); a, b = rows[0].author_id, rows[1].author_id
        db.add(M.Edge(user_id="usr_riya", kind="block", target=a)); db.commit()
    r = client.get("/users/u1/vouches", headers=riya).json()
    assert r["count"] == 1 and a not in str(r["items"])
    with SessionLocal() as db: db.get(M.User, b).suspended = True; db.commit()
    r = client.get("/users/u1/vouches", headers=riya).json()
    assert r["count"] == 0 and r["avg"] is None


def test_row1474_contact_form_answers_with_a_real_ticket_and_is_rate_limited(client, riya, monkeypatch):
    from app import ratelimit
    body = {"module": "glow", "category": "technical", "subject": "Upload stuck", "details": "My video stays at 90% for an hour."}
    t = client.post("/support/tickets", headers=riya, json=body).json()
    assert t["ticket"].startswith("SU-") and t["status"] == "open" and client.get(f"/support/tickets/{t['id']}", headers=riya).json()["ticket"] == t["ticket"]   # a real, findable ticket
    monkeypatch.setitem(ratelimit.WRITE_LIMITS, "report", (1, 100, 3600)); ratelimit.limiter.reset()
    client.post("/support/tickets", headers=riya, json={**body, "subject": "Another one"})
    assert client.post("/support/tickets", headers=riya, json={**body, "subject": "And again"}).status_code == 429


def test_row1444_safety_and_privacy_are_never_a_paid_feature():
    """Block, report, encryption, recovery, data export and deletion are for everyone: no plan key may stand for them."""
    from app.routes_subs import FEATURE_KEYS
    banned = ("block", "report", "encrypt", "e2ee", "recover", "export", "delete", "privacy", "safety", "two_factor", "2fa", "mute")
    assert not [k for k in FEATURE_KEYS if any(b in k for b in banned)], FEATURE_KEYS
