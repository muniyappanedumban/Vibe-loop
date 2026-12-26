"""A page asks the database as often for forty lines as for four. Found by counting the questions of every page (26 Dec): the watch history asked who may see what
once for EACH line of the list, "My activity" looked every post up again, the app asked for its motion pictures place by place at every start."""
import pytest
from sqlalchemy import event
from app import config, models as M
from app.config_resolver import BASE
from app.db import SessionLocal, engine
from app.models_signals import PostView


@pytest.fixture()
def cost(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 300)
    for k in ("library", "yourActivity"): monkeypatch.setitem(BASE["features"], k, True)
    def ask(path):
        client.get(path, headers=riya)      # warm: what is written once a day is written
        asked = []; f = lambda conn, cur, st, *a: asked.append(st); event.listen(engine, "before_cursor_execute", f)
        try: r = client.get(path, headers=riya); assert r.status_code == 200, r.text
        finally: event.remove(engine, "before_cursor_execute", f)
        return len(asked), r.json()
    return ask


def _posts(a: int, b: int):
    with SessionLocal() as db:
        for i in range(a, b):
            db.merge(M.Post(id=f"cost{i}", author_id=f"u{1 + i % 5}", kind="thought", text=f"post {i}", audience="public", at=M.now_ms())); db.flush()
            db.add(PostView(post_id=f"cost{i}", viewer_id="usr_riya", day="2026-11-29", last_at=M.now_ms() + i)); db.add(M.Comment(id=f"costc{i}", post_id=f"cost{i}", by="usr_riya", text=f"comment {i}", at=M.now_ms() + i))
        db.commit()


@pytest.mark.parametrize("path", ["/me/library/history", "/me/activity"])
def test_forty_lines_cost_what_four_cost(cost, path):
    _posts(0, 6); few, a = cost(path); _posts(6, 39); many, b = cost(path)
    assert len(b["items"]) >= len(a["items"]) + 30 and many <= few + 2, (few, many)


def test_my_activity_still_hides_the_text_of_a_post_i_may_not_see(client, riya, cost):
    _posts(0, 3)
    with SessionLocal() as db: db.get(M.Post, "cost1").hidden = True; db.commit()
    on = {x["postId"]: x["on"] for x in cost("/me/activity")[1]["items"]}
    assert (on["cost0"], on["cost1"], on["cost2"]) == ("post 0", "", "post 2")


def test_the_pictures_the_app_asks_at_every_start_are_one_question(cost, monkeypatch):
    from app import motion_cfg as C
    with SessionLocal() as db:
        db.merge(M.KV(ns="motionAssets", key=C.SLOTS[0], value={"mediaUrl": "/media/a.png", "alt": "A"})); db.merge(M.KV(ns="motionAssets", key=C.SLOTS[1], value={"mediaUrl": "/media/b.png", "startAt": M.now_ms() + 9_000_000})); db.commit()
    n, got = cost("/motion/assets")
    assert got == {C.SLOTS[0]: {"url": "/media/a.png", "alt": "A"}} and n <= 6, n


def test_the_first_answer_of_the_app_asks_once_who_may_not_see_what(client, riya, monkeypatch):
    from app import adult_posts
    real, asked = adult_posts.hidden_for, []
    monkeypatch.setattr(adult_posts, "hidden_for", lambda db, u, ids: (asked.append(list(ids)), real(db, u, asked[-1]))[1])
    _posts(0, 12); assert client.get("/bootstrap", headers=riya).status_code == 200 and len(asked) == 1 and len(asked[0]) >= 12
