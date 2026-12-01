"""Pinning follows the comments screen: a comment hidden from the post's author by a block can't be pinned by its id. Mutuals follow blocks too."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

AUTHOR, THEM, FRIEND = "usr_riya", "u4", "u3"


def put(*rows):
    with SessionLocal() as db:
        for r in rows: db.merge(r); db.flush()
        db.commit()

def block(a, b): put(M.Edge(user_id=a, kind="block", target=b))

both = pytest.mark.parametrize("a,b", [(AUTHOR, THEM), (THEM, AUTHOR)], ids=["i-blocked", "blocked-me"])


@pytest.fixture()
def thread(client):
    put(M.Post(id="p_pin", author_id=AUTHOR, kind="thought", text="x"), M.Comment(id="c_them", post_id="p_pin", by=THEM, text="secret-words"),
        M.Comment(id="c_under", post_id="p_pin", by=FRIEND, text="answer-words", reply_to="c_them"), M.Comment(id="c_ok", post_id="p_pin", by=FRIEND, text="fine"))


def pinned():
    with SessionLocal() as db: return {i: bool(db.get(M.Comment, i).pinned) for i in ("c_them", "c_under", "c_ok")}


def test_pin_and_unpin_still_work(client, riya, thread):
    assert client.post("/comments/c_them/pin", headers=riya).json()["pinned"] is True and pinned()["c_them"]
    assert client.post("/comments/c_them/pin", headers=riya).json()["pinned"] is False and not any(pinned().values())


@both
@pytest.mark.parametrize("cid", ["c_them", "c_under"])
def test_a_hidden_comment_cannot_be_pinned(client, riya, thread, a, b, cid):
    assert client.post("/comments/c_ok/pin", headers=riya).json()["pinned"] is True
    block(a, b)
    r, missing = client.post(f"/comments/{cid}/pin", headers=riya), client.post("/comments/c_nope/pin", headers=riya)
    assert missing.status_code == 404 and (r.status_code, r.text) == (404, missing.text)
    assert pinned() == {"c_them": False, "c_under": False, "c_ok": True}          # the pinned one stays
    assert client.post("/comments/c_ok/pin", headers=riya).json()["pinned"] is False


@both
@pytest.mark.parametrize("cid", ["c_them", "c_under"])
def test_a_pinned_comment_hidden_later_can_be_unpinned_unread(client, riya, thread, a, b, cid):
    assert client.post(f"/comments/{cid}/pin", headers=riya).json()["pinned"] is True
    block(a, b); r = client.post(f"/comments/{cid}/pin", headers=riya)
    assert r.status_code == 200 and r.json() == {"id": cid, "postId": "p_pin", "pinned": False, "text": "", "user": None, "hidden": True}
    assert not any(pinned().values()) and "words" not in r.text and THEM not in r.text
    assert client.post(f"/comments/{cid}/pin", headers=riya).status_code == 404      # and not pinned again
    assert client.post("/comments/c_ok/pin", headers=riya).json()["pinned"] is True


def test_only_the_author_pins(client, thread):
    assert client.post("/comments/c_ok/pin", headers=login(client, "u3@demo.vibeloop.app")).status_code == 403


@both
def test_mutuals(client, riya, a, b):
    put(M.Edge(user_id=AUTHOR, kind="follow", target=THEM), M.Edge(user_id=THEM, kind="follow", target=FRIEND))
    get = lambda: client.get(f"/users/{FRIEND}/posts", headers=riya).json()["user"]["mutuals"]  # noqa: E731
    before = get(); block(a, b); after = get()
    assert before["count"] == after["count"] + 1 and THEM not in [x["id"] for x in after["sample"]]


def test_shared_friends_count_follows_blocks_suspension_and_leaving(client, riya):
    """vibeloop5 MED: mutualFriends left out nobody; now blocked (either way), suspended and leaving friends don't count."""
    from app.db import SessionLocal
    from app import models as M
    from tests.conftest import login
    with SessionLocal() as db:
        for a, b in (("usr_riya", "u4"), ("u4", "usr_riya"), ("u3", "u4"), ("u4", "u3"), ("usr_riya", "u5"), ("u5", "usr_riya"), ("u3", "u5"), ("u5", "u3")):
            db.merge(M.Friend(user_id=a, friend_id=b))
        db.commit()
    see = lambda: client.get("/users/u3/posts", headers=riya).json()["user"]["mutualFriends"]
    base = see(); assert base >= 2
    with SessionLocal() as db: db.get(M.User, "u4").suspended = True; db.commit()
    assert see() == base - 1
    with SessionLocal() as db: db.get(M.User, "u4").suspended = False; db.commit()
    assert client.post("/edges/block/u5", headers=riya, json={"on": True}).status_code == 200
    assert see() == base - 1
