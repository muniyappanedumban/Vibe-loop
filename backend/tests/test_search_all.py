"""R165 one search over every category: OFF by default; each category keeps its own finder's rules; blocks, private accounts and under-18s."""
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_v5 import set_features


def ask(c, h, q, **kw): return c.get("/search/all", headers=h, params={"q": q, **kw})


def test_off_by_default_then_every_category_answers(client, riya, admin):
    assert ask(client, riya, "kaveri").status_code == 404
    set_features(client, admin, unifiedSearch=True)
    try:
        r = ask(client, riya, "kaveri"); assert r.status_code == 200, r.text
        from app.search_all import CATS
        assert r.json()["failed"] == [] and set(r.json()["results"]) == set(CATS) - {"audio"}      # R187: the Audio tab (searchTabAudio) starts OFF
        assert set(ask(client, riya, "kaveri", cats="people,hashtags,nope").json()["results"]) == {"people", "hashtags"}
    finally: set_features(client, admin, unifiedSearch=False)


def test_blocked_and_private_people_and_strangers_under_18_stay_out(client, riya, admin):
    with SessionLocal() as db:
        for uid, name, k in (("sa_blk", "Zephyrine Blocked", {}), ("sa_teen", "Zephyrine Young", {"profile": {"birthDate": "2012-01-01"}}), ("sa_ok", "Zephyrine Open", {})):
            if not db.get(M.User, uid): db.add(M.User(id=uid, email=f"{uid}@t.example", handle="@" + uid.replace("_", ""), name=name, role="user", password_hash="!x", **k))
        db.add(M.Edge(user_id="usr_riya", kind="block", target="sa_blk")); db.commit()
    set_features(client, admin, unifiedSearch=True)
    try:
        ids = {p["id"] for p in ask(client, riya, "zephyrine", cats="people").json()["results"]["people"]}
        assert "sa_ok" in ids and "sa_blk" not in ids and "sa_teen" not in ids
        p = ask(client, riya, "zephyrine", cats="people").json()["results"]["people"][0]; assert p["report"] == {"targetType": "user", "targetId": p["id"]}
    finally:
        set_features(client, admin, unifiedSearch=False)
        with SessionLocal() as db: db.query(M.Edge).filter_by(user_id="usr_riya", target="sa_blk").delete(); db.commit()


def test_a_minor_sees_no_jobs_stays_or_ads(client, riya, admin):
    set_features(client, admin, unifiedSearch=True, jobs=True, ads=True)
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); was = dict(u.profile or {}); u.profile = {**was, "birthDate": "2012-01-01"}; db.commit()
    try:
        res = ask(client, riya, "shop", cats="jobs,stays,ads,partnerships").json()["results"]
        assert res == {"jobs": [], "stays": [], "ads": [], "partnerships": []}
    finally:
        with SessionLocal() as db: db.get(M.User, "usr_riya").profile = was; db.commit()
        set_features(client, admin, unifiedSearch=False, jobs=False, ads=False)


def test_private_search_leaves_no_history(client, riya, admin):
    set_features(client, admin, unifiedSearch=True)
    try:
        before = client.get("/me/search-history", headers=riya).json()
        ask(client, riya, "riya", private=1)
        assert client.get("/me/search-history", headers=riya).json() == before
    finally: set_features(client, admin, unifiedSearch=False)


def test_an_under_18_or_suspended_authors_event_does_not_show_to_strangers(client, riya, admin):
    with SessionLocal() as db:
        for uid, k in (("sa_kid", {"profile": {"birthDate": "2012-01-01"}}), ("sa_gone", {"suspended": True})):
            if not db.get(M.User, uid): db.add(M.User(id=uid, email=f"{uid}@t.example", handle="@" + uid.replace("_", ""), name="N " + uid, role="user", password_hash="!x", **k))
        db.flush()
        for i, a in (("lv_sa1", "sa_kid"), ("lv_sa2", "sa_gone"), ("lv_sa3", "u1")):
            if not db.get(M.LiveEvent, i): db.add(M.LiveEvent(id=i, author_id=a, title="Quasarfest night", at=M.now_ms(), hue=200, room=i, status="live", audience="public", started_at=M.now_ms()))
        db.commit()
    set_features(client, admin, unifiedSearch=True)
    try:
        ids = {e["id"] for e in ask(client, riya, "quasarfest", cats="events").json()["results"]["events"]}
        assert ids == {"lv_sa3"}
    finally: set_features(client, admin, unifiedSearch=False)


def test_business_search_only_shows_verified_live_pages_and_names_no_private_records(client, riya, admin):
    """R169 s10: businesses, products, services and offers are categories of the same search."""
    from app.models_ads import Advertiser
    with SessionLocal() as db:
        for i, owner, st in (("adv_sa1", "u2", "verified"), ("adv_sa2", "u3", "pending")):
            if not db.get(Advertiser, i): db.add(Advertiser(id=i, owner_id=owner, business_name=f"Marigoldmart {st}", email=f"{i}@t.example", category="grocery", status=st))
        db.commit()
    set_features(client, admin, unifiedSearch=True, businessPage=True)
    try:
        r = ask(client, riya, "marigoldmart", cats="businesses,products,services,offers,partnerships").json()
        assert set(r["results"]) == {"businesses", "products", "services", "offers", "partnerships"} and r["failed"] == []
        assert all(b["id"] != "adv_sa2" for b in r["results"]["businesses"])      # not verified: never
        assert ask(client, riya, "marigoldmart", cats="businesses", businessCategory="pharmacy").json()["results"]["businesses"] == []
    finally: set_features(client, admin, unifiedSearch=False, businessPage=False)
