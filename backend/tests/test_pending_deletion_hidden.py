"""vibeloop3, 30 Nov: while an account's deletion waits (grace days, or an erasure hold) it is hidden from everyone, as if
already gone: profile and posts, Blinks and feeds, search, @ID lookup, follow lists, and new messages. Cancelling restores it."""
import pytest
from sqlalchemy import select
from tests.conftest import login
from tests.test_trust_safety import otp, H
from app.db import SessionLocal
from app import models as M
from app.v2common import blocked_between, pending_deletion_ids

RIYA = "usr_riya"


@pytest.fixture()
def gone(client):
    """Riya asks for deletion (default grace). Returns (viewer headers, a token Riya can cancel with, one of her posts)."""
    with SessionLocal() as db:
        if not db.get(M.Edge, (RIYA, "follow", "u1")): db.add(M.Edge(user_id=RIYA, kind="follow", target="u1"))
        pid = db.scalar(select(M.Post.id).where(M.Post.author_id == RIYA, M.Post.hidden == False, M.Post.publish_at.is_(None)).limit(1))  # noqa: E712
        db.commit()
    viewer = login(client, "u2@demo.vibeloop.app")
    before = {"posts": client.get(f"/users/{RIYA}/posts", headers=viewer).status_code, "post": client.get(f"/posts/{pid}", headers=viewer).status_code if pid else None}
    tok = otp(client, "@riya.makes")["token"]
    assert client.post("/me/delete", headers=H(tok), json={"confirm": "@riya.makes"}).json()["scheduled"]
    return viewer, pid, before


def test_profile_and_posts_are_hidden(client, gone):
    viewer, pid, before = gone
    assert before["posts"] == 200 and client.get(f"/users/{RIYA}/posts", headers=viewer).status_code == 404
    if pid: assert before["post"] == 200 and client.get(f"/posts/{pid}", headers=viewer).status_code == 404


def test_feeds_and_blinks_leave_them_out(client, gone):
    viewer, _, _ = gone
    b = client.get("/bootstrap", headers=viewer).json()
    assert RIYA not in str(b.get("posts", [])) and RIYA not in str(b.get("sparks", []))
    assert RIYA not in str(client.get("/feed", params={"mode": "fresh"}, headers=viewer).json())


def test_search_and_id_lookup_find_no_one(client, gone):
    viewer, _, _ = gone
    r = client.get("/search", params={"q": "riya"}, headers=viewer).json()
    assert all(x["id"] != RIYA for x in r["people"]) and RIYA not in str(r["posts"])
    assert client.get("/users/lookup", params={"handle": "@riya.makes"}, headers=viewer).status_code == 404


def test_follow_lists_leave_them_out(client, gone):
    viewer, _, _ = gone
    assert all(x["id"] != RIYA for x in client.get("/users/u1/followers", headers=viewer).json()["items"])
    assert client.get(f"/users/{RIYA}/following", headers=viewer).status_code == 404


def test_no_new_messages_to_them(client, gone):
    with SessionLocal() as db: assert blocked_between(db, "u2", RIYA) and blocked_between(db, RIYA, "u2")


def test_cancel_shows_them_again(client, gone):
    viewer, _, _ = gone
    tok = otp(client, "@riya.makes")["token"]
    assert client.post("/me/deletion/cancel", headers=H(tok)).json()["scheduled"] is False
    assert client.get(f"/users/{RIYA}/posts", headers=viewer).status_code == 200
    assert any(x["id"] == RIYA for x in client.get("/users/u1/followers", headers=viewer).json()["items"])
    with SessionLocal() as db: assert RIYA not in pending_deletion_ids(db) and not blocked_between(db, "u2", RIYA)


def test_without_a_request_nobody_is_hidden(client):
    with SessionLocal() as db: assert RIYA not in pending_deletion_ids(db)


@pytest.mark.parametrize("mod", ["routes_addons_b3", "routes_addons_b10", "routes_addons_b12", "routes_addons_b13"])
def test_add_on_lists_hide_them_too(client, gone, mod):     # vibeloop5's P1: the add-ons have their own blocked_ids
    import importlib
    f = importlib.import_module(f"app.addons.{mod}").blocked_ids
    with SessionLocal() as db: assert RIYA in f(db, "u2") and "u2" not in f(db, "u2")
    tok = otp(client, "@riya.makes")["token"]; client.post("/me/deletion/cancel", headers=H(tok))
    with SessionLocal() as db: assert RIYA not in f(db, "u2")


def test_people_i_blocked_is_not_filled_by_pending_ones(client, gone):
    viewer, _, _ = gone
    assert RIYA not in [x["id"] for x in client.get("/me/blocked", headers=viewer).json()]


def test_friends_no_longer_list_somebody_who_is_leaving_until_they_cancel(client):
    from app.db import SessionLocal
    from app import models as M
    from tests.test_live import person
    a = person("usr_lf_a"); person("usr_lf_b")
    with SessionLocal() as db: db.merge(M.Friend(user_id="usr_lf_a", friend_id="usr_lf_b")); db.merge(M.Friend(user_id="usr_lf_b", friend_id="usr_lf_a")); db.commit()
    ids = lambda: [f["id"] for f in client.get("/friends", headers=a).json()["friends"]]
    def leave(at):
        with SessionLocal() as db: u = db.get(M.User, "usr_lf_b"); u.settings = {**(u.settings or {}), "deleteAt": at}; db.commit()
    assert ids() == ["usr_lf_b"]; leave(M.now_ms() + 86_400_000); assert ids() == []; leave(None); assert ids() == ["usr_lf_b"]
