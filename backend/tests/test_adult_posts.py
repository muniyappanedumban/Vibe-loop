"""R193 (c) 18+ block (adult_posts.py): OFF by default; while ON a post marked 18+ is hidden from anyone not known to be 18+."""
import pytest
from app import models as M, adult_posts as AP
from app.db import SessionLocal

pytestmark = pytest.mark.usefixtures("dated")


def switch(c, admin, on):
    assert c.put("/admin/config/base", headers=admin, json={"features": {"adultBlock": on}}).status_code == 200


@pytest.fixture
def post():
    with SessionLocal() as db:
        p = db.scalar(M.select(M.Post).where(M.Post.author_id == "usr_riya").limit(1)) if hasattr(M, "select") else None
        if p is None:
            from sqlalchemy import select
            p = db.scalar(select(M.Post).where(M.Post.author_id == "usr_riya").limit(1))
        pid = p.id
    yield pid
    with SessionLocal() as db:
        if (k := db.get(M.KV, (AP.NS, pid))): db.delete(k); db.commit()


def test_only_author_or_staff_marks(client, riya, admin, post):
    other = __import__("tests.conftest", fromlist=["login"]).login(client, "u1@demo.vibeloop.app")
    assert client.put(f"/posts/{post}/adult", headers=other, json={"on": True}).status_code == 403
    assert client.put(f"/posts/{post}/adult", headers=riya, json={"on": True}).json() == {"id": post, "adult": True, "cat": "adult"}


def test_staff_mark_stays(client, riya, admin, post):
    assert client.put(f"/posts/{post}/adult", headers=admin, json={"on": True}).status_code == 200
    assert client.put(f"/posts/{post}/adult", headers=riya, json={"on": False}).status_code == 403


def test_hidden_only_while_on_and_only_from_not_known_adults(client, riya, admin, post):
    client.put(f"/posts/{post}/adult", headers=riya, json={"on": True})
    with SessionLocal() as db:
        assert AP.hidden_for(db, None, [post]) == set()          # switch OFF: nothing hidden
    switch(client, admin, True)
    with SessionLocal() as db:
        assert AP.hidden_for(db, None, [post, "nope"]) == {post}  # signed out: not known
        teen = db.get(M.User, "u1"); p = dict(teen.profile or {}); keep = dict(p); p["teen"] = True; teen.profile = p; db.commit()
        try: assert AP.hidden_for(db, db.get(M.User, "u1"), [post]) == {post}
        finally: teen = db.get(M.User, "u1"); teen.profile = keep; db.commit()
        assert AP.hidden_for(db, db.get(M.User, "usr_riya"), [post]) == set()   # a known adult (seed adults have an 18+ birth date)
    switch(client, admin, False)


def test_admin_chooses_kinds_and_age(client, riya, admin, post):
    client.put(f"/posts/{post}/adult", headers=riya, json={"on": True, "cat": "alcohol"})
    assert client.put("/admin/config/base", headers=admin, json={"features": {"adultBlock": True}, "safety": {"ageContentAllowed": ["adult"]}}).status_code == 200
    with SessionLocal() as db: assert AP.hidden_for(db, db.get(M.User, "usr_riya"), [post]) == {post}     # alcohol not allowed: hidden from adults too
    assert client.put("/admin/config/base", headers=admin, json={"safety": {"ageContentAllowed": ["adult", "alcohol"], "ageContentMinAge": 21}}).status_code == 200
    with SessionLocal() as db:
        from app.adult import birth_of
        from app.routes_trust import age_of
        u = db.get(M.User, "usr_riya"); want = set() if age_of(birth_of(u)) >= 21 else {post}
        assert AP.hidden_for(db, u, [post]) == want
    assert client.put("/admin/config/base", headers=admin, json={"features": {"adultBlock": False}, "safety": {"ageContentAllowed": ["adult", "alcohol", "gambling", "violence", "dating"], "ageContentMinAge": 18}}).status_code == 200


def test_section_age(client, riya, admin):
    from app import section_age as SA
    assert SA.section_of("/conv/x") == "hush" and SA.section_of("/blinks") == SA.section_of("/sparks/s1") == "blink" and SA.section_of("/search/v2") == "drift" and SA.section_of("/posts/1") == "glow"
    assert SA.section_of("/conversion") is None and SA.section_of("/me") is None
    assert client.put("/admin/config/base", headers=admin, json={"features": {"sectionAge": True}, "safety": {"minAgeBlink": 21}}).status_code == 200
    SA._cache["at"] = 0.0
    try:
        with SessionLocal() as db:
            from app.adult import birth_of
            from app.routes_trust import age_of
            u = db.get(M.User, "usr_riya"); old = age_of(birth_of(u))
            assert SA.too_young(db, u, "blink") == (None if old >= 21 else 21)
            assert SA.too_young(db, u, "hush") is None
            assert SA.too_young(db, None, "blink") is None
            kept = u.profile; u.profile = {k: v for k, v in kept.items() if k != "birthDate"}      # no known age: every section says its age, before anything is made
            assert SA.closed(db, u, {"sectionAge": True})["blink"] == 21 and SA.closed(db, u, {}) == {} and SA.closed(db, None, {"sectionAge": True}) == {}
            db.rollback()
    finally:
        assert client.put("/admin/config/base", headers=admin, json={"features": {"sectionAge": False}, "safety": {"minAgeBlink": 18}}).status_code == 200
        SA._cache["at"] = 0.0


def test_feed_drops_hidden_posts(client, riya, admin, post):
    from tests.conftest import login
    client.put(f"/posts/{post}/adult", headers=riya, json={"on": True})
    switch(client, admin, True)
    try:
        with SessionLocal() as db: t = db.get(M.User, "u1"); keep = dict(t.profile or {}); t.profile = {**keep, "teen": True}; db.commit()
        h = login(client, "u1@demo.vibeloop.app")
        for path in ("/feed?mode=fresh", "/feed/v2?mode=fresh"):
            ids = [i["id"] for i in client.get(path, headers=h).json()["items"]]
            assert post not in ids, path
    finally:
        with SessionLocal() as db: db.get(M.User, "u1").profile = keep; db.commit()
        switch(client, admin, False)


def test_author_reads_the_mark_on_the_edit_page(client, riya, admin):
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "mark me"}).json()["id"]; url = f"/posts/{pid}/adult"
    set_on = lambda v: client.put("/admin/config/base", headers=admin, json={"features": {"adultBlock": v}})
    set_on(False); assert client.get(url, headers=riya).status_code == 404
    set_on(True)
    try:
        assert client.get(url, headers=riya).json() == {"adult": False, "cat": None, "byTeam": False}
        assert client.put(url, headers=riya, json={"on": True}).status_code == 200 and client.get(url, headers=riya).json()["adult"] is True
        assert client.get(url, headers=admin).status_code == 404      # the author's page only
        client.put(url, headers=riya, json={"on": False}); client.put(url, headers=admin, json={"on": True}); assert client.get(url, headers=riya).json()["byTeam"] is True
    finally: set_on(False)
