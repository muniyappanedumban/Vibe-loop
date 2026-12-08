"""R184 item 2, posts: saving a post to your account has its own switch, postsSave (a released surface: ON by default). With it OFF,
turning a save ON is refused (403); taking a save OFF always works, so nobody is stuck with a save they can't remove."""
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal


def switch(client, admin, **features):
    r = client.put("/admin/config/base", headers=admin, json={"features": features}); assert r.status_code == 200, r.text


def make_post(pid):
    with SessionLocal() as db:
        db.add(M.Post(id=pid, author_id="usr_riya", text="save switch", kind="text", at=M.now_ms() - 60_000)); db.commit()


def test_the_posts_save_switch_is_on_by_default():
    assert BASE["features"]["postsSave"] is True


def test_posts_save_off_refuses_turning_a_save_on(client, riya, admin):
    make_post("sv_post_off")
    switch(client, admin, postsSave=False)
    r = client.post("/edges/save/sv_post_off", headers=riya, json={"on": True})
    assert r.status_code == 403, r.text


def test_posts_save_off_still_lets_a_save_be_taken_off(client, riya, admin):
    make_post("sv_post_undo")
    switch(client, admin, postsSave=True)
    assert client.post("/edges/save/sv_post_undo", headers=riya, json={"on": True}).status_code == 200
    switch(client, admin, postsSave=False)
    assert client.post("/edges/save/sv_post_undo", headers=riya, json={"on": False}).status_code == 200


def test_posts_save_on_lets_a_save_on(client, riya, admin):
    make_post("sv_post_on")
    switch(client, admin, postsSave=True)
    assert client.post("/edges/save/sv_post_on", headers=riya, json={"on": True}).status_code == 200


def test_a_save_of_a_missing_post_is_404_and_writes_no_edge(client, riya, admin):
    switch(client, admin, postsSave=True)
    assert client.post("/edges/save/sv_no_such_post", headers=riya, json={"on": True}).status_code == 404
    with SessionLocal() as db:
        assert db.get(M.Edge, (riya_id(), "save", "sv_no_such_post")) is None


def test_with_the_switch_off_a_missing_post_is_refused_first_and_writes_no_edge(client, riya, admin):
    """The switch is checked before the post lookup (vibeloop1): OFF refuses with 403 whether or not the post exists; no edge either way."""
    switch(client, admin, postsSave=False)
    assert client.post("/edges/save/sv_no_such_post2", headers=riya, json={"on": True}).status_code == 403
    with SessionLocal() as db:
        assert db.get(M.Edge, (riya_id(), "save", "sv_no_such_post2")) is None


def riya_id():
    return "usr_riya"
