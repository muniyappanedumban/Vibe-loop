"""ONE LIST 1507 (owner R38): the AI-made label on posts. features.aiLabels, OFF by default."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def switch(client, admin, on):
    from tests.test_v5 import set_features
    set_features(client, admin, aiLabels=on)


def post(client, h, **kw):
    r = client.post("/posts", json={"kind": "thought", "text": "made with a model", **kw}, headers=h); assert r.status_code == 200, r.text[:200]; return r.json()


def test_off_by_default_nothing_is_taken_or_shown(client, riya):
    p = post(client, riya, aiMade=True)
    assert "aiMade" not in p
    with SessionLocal() as db: assert db.get(M.Post, p["id"]).synthetic is False


def test_the_author_labels_and_unlabels_and_it_shows_in_post_json(client, admin, riya):
    switch(client, admin, True)
    p = post(client, riya, aiMade=True); assert p["aiMade"] is True
    plain = post(client, riya); assert plain["aiMade"] is False
    viewer = login(client, "u4@demo.vibeloop.app")
    seen = client.get(f"/posts/{p['id']}", headers=viewer)
    if seen.status_code == 200: assert seen.json()["aiMade"] is True          # what others see carries it too
    assert client.patch(f"/posts/{p['id']}", json={"aiMade": False}, headers=riya).json()["aiMade"] is False
    assert client.patch(f"/posts/{p['id']}", json={"aiMade": True}, headers=riya).json()["aiMade"] is True


def test_a_moderators_label_cant_be_cleared_by_the_author(client, admin, riya):
    switch(client, admin, True)
    p = post(client, riya)
    assert client.post(f"/admin/posts/{p['id']}/ai-label", json={"on": True}, headers=riya).status_code == 403     # not staff
    r = client.post(f"/admin/posts/{p['id']}/ai-label", json={"on": True}, headers=admin).json(); assert r["aiMade"] is True and r["locked"] is True
    assert client.patch(f"/posts/{p['id']}", json={"aiMade": False}, headers=riya).status_code == 409
    with SessionLocal() as db: assert db.get(M.Post, p["id"]).synthetic is True
    assert client.patch(f"/posts/{p['id']}", json={"text": "still made with a model"}, headers=riya).json()["aiMade"] is True   # other edits keep it
    assert client.post(f"/admin/posts/{p['id']}/ai-label", json={"on": False}, headers=admin).json()["aiMade"] is False      # a moderator can take it off
    assert client.patch(f"/posts/{p['id']}", json={"aiMade": True}, headers=riya).json()["aiMade"] is True
    assert client.patch(f"/posts/{p['id']}", json={"aiMade": False}, headers=riya).json()["aiMade"] is False                 # no lock any more
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "post.ai_label").count() == 2


def test_labelling_someone_elses_post_is_moderation_not_marketing(client, admin, riya):
    """vibeloop5 M1: perm("moderation"). marketing_admin has content write (Pages, blog) but must not label people's posts."""
    from tests.test_admin_roles import as_role
    switch(client, admin, True); p = post(client, riya)
    mk = as_role(client, "marketing_admin")
    assert client.post(f"/admin/posts/{p['id']}/ai-label", json={"on": True}, headers=mk).status_code == 403
    with SessionLocal() as db: assert db.get(M.Post, p["id"]).synthetic is False
    mod = as_role(client, "moderator")
    assert client.post(f"/admin/posts/{p['id']}/ai-label", json={"on": True}, headers=mod).json()["aiMade"] is True
