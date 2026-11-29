"""F14: "Hide reaction counts" hides the numbers from everybody else, at every place that gives them out. The author still sees them."""
import re
import pytest
from sqlalchemy import select
from app import models as M
from app.db import SessionLocal
from app.serial import post_json, preload_posts, counts_hidden


@pytest.fixture()
def db(client):   # client: the seeded database
    with SessionLocal() as s: yield s


def _set(db, u, v):
    u.social = {**(u.social or {}), "privacy": {**((u.social or {}).get("privacy") or {}), "hideLikes": v}}; db.commit()


def _post(db):
    p = db.scalar(select(M.Post).join(M.User, M.User.id == M.Post.author_id).where(M.Post.hidden == False, M.Post.audience == "public", M.Post.publish_at.is_(None), M.User.suspended == False))  # noqa: E712
    p.seed_reactions = {"heart": 7, "m12": 3}; db.commit()
    a = db.get(M.User, p.author_id); other = db.scalar(select(M.User).where(M.User.id != a.id)); return p, a, other


def test_others_get_no_numbers_and_the_author_does(db):
    p, a, o = _post(db); _set(db, a, True)
    d = post_json(db, p, o); assert d["reactionsHidden"] is True and set(d["reactions"].values()) == {0} and "m12" not in d["reactions"]
    d = post_json(db, p, a); assert "reactionsHidden" not in d and d["reactions"]["heart"] >= 7 and d["reactions"]["m12"] >= 3


def test_off_and_never_set_show_them(db):
    p, a, o = _post(db)
    for v in (False, None):
        _set(db, a, v); d = post_json(db, p, o); assert "reactionsHidden" not in d and d["reactions"]["heart"] >= 7


def test_batch_is_decided_per_author(db):
    p, a, o = _post(db); _set(db, a, True)
    q = db.scalar(select(M.Post).where(M.Post.author_id != a.id, M.Post.hidden == False)); b = db.get(M.User, q.author_id); _set(db, b, False)  # noqa: E712
    q.seed_reactions = {"heart": 5}; db.commit(); pre = preload_posts(db, [p, q])
    assert pre["hide"] == {a.id}
    assert post_json(db, p, b, pre)["reactionsHidden"] is True
    assert "reactionsHidden" not in post_json(db, q, a, pre)


def test_the_stored_numbers_stay(db):
    p, a, o = _post(db); _set(db, a, True); post_json(db, p, o); db.commit(); db.refresh(p)
    assert p.seed_reactions == {"heart": 7, "m12": 3}


def test_unreadable_setting_hides():
    for bad in ("x", 1, [], {"privacy": "x"}, {"privacy": []}, {"privacy": {"hideLikes": "yes"}}): assert counts_hidden(bad) is True
    for fine in (None, {}, {"privacy": None}, {"privacy": {}}, {"privacy": {"hideLikes": None}}, {"privacy": {"hideLikes": False}}): assert counts_hidden(fine) is False


def test_public_page_carries_no_number(client, db):
    p, a, o = _post(db); get = lambda: client.get(f"/_site/p/{p.id}")      # the API's own address of the page; only the public host shows it as /p/{id}
    _set(db, a, False); on = get(); assert on.status_code == 200 and f"/p/{p.id}" in on.text and "LikeAction" in on.text and re.search(r"\d+ reactions", on.text)
    _set(db, a, True); off = get(); assert off.status_code == 200 and f"/p/{p.id}" in off.text
    assert "LikeAction" not in off.text and not re.search(r"\d+ reactions", off.text) and "CommentAction" in off.text and re.search(r"\d+ comments", off.text)
