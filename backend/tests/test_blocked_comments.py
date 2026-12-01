"""Owner, 29 Nov 2026: comments by blocked people are hidden both ways, with the replies under them. Nothing is deleted."""
import pytest
from contextlib import contextmanager
from app.db import SessionLocal
from app import models as M
from tests.test_v6 import u

pytestmark = pytest.mark.usefixtures("dated")   # going live, posting and commenting are for known adults (first release)

@contextmanager
def block(client, a, target):
    assert client.post(f"/edges/block/{target}", headers=a, json={"on": True}).status_code == 200
    try: yield
    finally: assert client.post(f"/edges/block/{target}", headers=a, json={"on": False}).status_code == 200   # unblock (integ: a repeated block within 2 min stays a block, so say what is wanted)

@pytest.fixture
def thread(client, riya):
    """u3's post: u4's root → u5's reply → u2's reply under that; and u2's separate root."""
    p = client.post("/posts", headers=u(client, "u3"), json={"kind": "thought", "text": "thread"}).json()["id"]
    def add(who, text, to=None):
        r = client.post(f"/posts/{p}/comments", headers=u(client, who), json={"text": text, **({"replyTo": to} if to else {})}); assert r.status_code == 200, r.text
        return r.json()["comment"]["id"]
    root = add("u4", "blockedroot"); r1 = add("u5", "answerone", root); r2 = add("u2", "answertwo", r1); other = add("u2", "unrelated")
    return {"p": p, "root": root, "r1": r1, "r2": r2, "other": other}

def listed(client, h, t, sort="old"):
    d = client.get(f"/posts/{t['p']}/comments", headers=h, params={"sort": sort}).json(); return [c["id"] for c in d["items"]], d["total"]
def card(client, h, t):
    d = client.get(f"/posts/{t['p']}", headers=h).json(); return [c["text"] for c in d["comments"]], d["commentCount"], d

WAYS = ["i_block", "they_block"]
def who(client, riya, way): return (riya, "u4") if way == "i_block" else (u(client, "u4"), "usr_riya")

@pytest.mark.parametrize("way", WAYS)
def test_hidden_everywhere_with_its_replies_and_counts_agree(client, riya, thread, way):
    assert listed(client, riya, thread)[1] == 4 and card(client, riya, thread)[1] == 4
    with block(client, *who(client, riya, way)):
        for s in ("old", "new", "top"): assert listed(client, riya, thread, s) == ([thread["other"]], 1), s
        texts, n, d = card(client, riya, thread); assert texts == ["unrelated"] and n == 1
        feed = next(x for x in client.get("/feed?mode=fresh", headers=riya).json()["items"] if x["id"] == thread["p"])
        boot = next(x for x in client.get("/bootstrap", headers=riya).json()["social"]["posts"] if x["id"] == thread["p"])
        for x in (d, feed, boot):
            assert [c["text"] for c in x["comments"]] == ["unrelated"] and x["commentCount"] == 1 and "u4" not in x["authors"] and "u5" not in x["authors"]
        assert listed(client, u(client, "u1"), thread)[1] == 4                       # nobody else is affected
    assert set(listed(client, riya, thread)[0]) == {thread[k] for k in ("root", "r1", "r2", "other")}   # unblocking brings all back
    db = SessionLocal(); assert db.query(M.Comment).filter(M.Comment.post_id == thread["p"]).count() == 4; db.close()

@pytest.mark.parametrize("way", WAYS)
def test_a_hidden_comment_cannot_be_liked_or_answered_by_id(client, riya, thread, way):
    with block(client, *who(client, riya, way)):
        for k in ("root", "r1", "r2"):
            assert client.post(f"/comments/{thread[k]}/like", headers=riya).status_code == 404
            assert client.post(f"/posts/{thread['p']}/comments", headers=riya, json={"text": "sneaky", "replyTo": thread[k]}).status_code == 404
        assert client.post(f"/comments/{thread['other']}/like", headers=riya).status_code == 200

@pytest.mark.parametrize("way", WAYS)
def test_my_own_reply_under_it_stays_mine_and_stands_alone(client, riya, thread, way):
    mine = client.post(f"/posts/{thread['p']}/comments", headers=riya, json={"text": "myanswer", "replyTo": thread["root"]}).json()["comment"]["id"]
    with block(client, *who(client, riya, way)):
        d = client.get(f"/posts/{thread['p']}/comments", headers=riya).json(); m = next(c for c in d["items"] if c["id"] == mine)
        assert m["replyTo"] is None and {c["id"] for c in d["items"]} == {mine, thread["other"]} and d["total"] == 2
    db = SessionLocal(); assert db.get(M.Comment, mine).reply_to == thread["root"]; db.close()          # only the view changed

def test_photo_and_video_comments_are_hidden_too(client, riya, thread):
    db = SessionLocal(); c = db.get(M.Comment, thread["root"]); c.media_url = "/media/blockedvideo1.mp4"; db.commit(); db.close()
    assert "blockedvideo1" in client.get(f"/posts/{thread['p']}/comments", headers=riya).text
    with block(client, riya, "u4"):
        for path in (f"/posts/{thread['p']}/comments", f"/posts/{thread['p']}", "/feed?mode=fresh", "/bootstrap"): assert "blockedvideo1" not in client.get(path, headers=riya).text, path

@pytest.mark.parametrize("way", WAYS)
def test_no_notice_or_mention_across_a_block(client, riya, way):
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "mine"}).json()["id"]
    q = client.post("/posts", headers=u(client, "u3"), json={"kind": "thought", "text": "theirs"}).json()["id"]
    db = SessionLocal(); h = db.get(M.User, "usr_riya").handle; before = db.query(M.Notice).filter(M.Notice.user_id == "usr_riya").count(); db.close()
    with block(client, *who(client, riya, way)):
        a4 = u(client, "u4")
        assert client.post(f"/posts/{p}/comments", headers=a4, json={"text": "hello"}).status_code == 404
        assert client.post(f"/posts/{q}/comments", headers=a4, json={"text": f"hi {h}"}).status_code == 200
    db = SessionLocal(); assert db.query(M.Notice).filter(M.Notice.user_id == "usr_riya").count() == before; db.close()

def test_post_owner_can_still_delete_and_staff_still_see(client, riya, admin, thread):
    with block(client, u(client, "u3"), "u4"):
        assert thread["root"] not in listed(client, u(client, "u3"), thread)[0]
        assert client.post("/edges/block/u4", headers=riya).status_code == 200 and client.post("/edges/block/u4", headers=riya).status_code == 200
        assert thread["root"] in listed(client, admin, thread)[0]                                         # moderation is not blocked by members' blocks
        assert client.delete(f"/comments/{thread['root']}", headers=u(client, "u3")).status_code == 200

def test_no_extra_query_per_page(client, riya):
    from sqlalchemy import event, true
    from app import serial
    db = SessionLocal(); me = db.get(M.User, "usr_riya"); posts = [M.Post(id=f"bq_{i}", author_id=f"u{1 + i % 6}", kind="thought", text="q") for i in range(50)]
    db.add_all(posts); db.commit(); ids = [p.id for p in posts]; db.add_all([M.Comment(post_id=i, by="u2", text="c") for i in ids]); db.commit()
    try:
        for p in posts: db.refresh(p)
        me.id; n = []; hook = lambda *a: n.append(1); eng = db.get_bind()
        def count():
            n.clear(); event.listen(eng, "before_cursor_execute", hook)
            try: serial.posts_json(db, posts, me)
            finally: event.remove(eng, "before_cursor_execute", hook)
            return len(n)
        count()   # warm the config cache first: a fixed cost, not a per-page one
        now = count(); keep = serial.comments_visible; serial.comments_visible = lambda *a: true()
        try: without = count()
        finally: serial.comments_visible = keep
        assert now == without, (now, without)
    finally:
        db.query(M.Comment).filter(M.Comment.post_id.in_(ids)).delete(); db.query(M.Post).filter(M.Post.id.in_(ids)).delete(); db.commit(); db.close()

def test_without_a_viewer_nothing_breaks_and_no_names_go_out(client, riya, thread):
    """preload_posts(me=None): the old call shape. Same comments as before this change, no author labels, no block lookup."""
    from app import serial
    db = SessionLocal(); p = db.get(M.Post, thread["p"])
    try: pre = serial.preload_posts(db, [p]); assert len(pre["comments"][p.id]) == 4 and pre["ccount"][p.id] == 4 and pre["authors"] == {}
    finally: db.close()

def test_a_reply_cycle_in_old_data_does_not_hang(client, riya, thread):
    db = SessionLocal(); db.get(M.Comment, thread["root"]).reply_to = thread["r2"]; db.commit(); db.close()   # root -> r1 -> r2 -> root
    with block(client, riya, "u4"): assert listed(client, riya, thread) == ([thread["other"]], 1)

# ---------- live questions (owner, 29 Nov 2026) ----------
@pytest.fixture
def live(client, admin, riya, monkeypatch):
    from tests.test_live import on, person
    from app import routes_live as L
    from app.ratelimit import limiter
    on(client, admin); monkeypatch.setattr(L, "close_room", lambda cfg, room: True); limiter.reset()
    r = client.post("/live", json={"title": "Blocked questions"}, headers=riya); assert r.status_code == 200, r.text; lid = r.json()["id"]
    v, a, o = person("usr_bq_v"), person("usr_bq_a"), person("usr_bq_o")
    ask = lambda h, t: next(q for q in client.post(f"/live/{lid}/questions", json={"text": t}, headers=h).json() if q["mine"])["id"]
    d = {"id": lid, "v": v, "a": a, "o": o, "qa": ask(a, "from blocked?"), "qo": ask(o, "from other?")}
    yield d
    client.post(f"/live/{lid}/end", headers=riya)

def qs(client, h, l): r = client.get(f"/live/{l['id']}/questions", headers=h); assert r.status_code == 200, r.text; return {q["id"]: q for q in r.json()}
def viewer_block(l, way): return (l["v"], "usr_bq_a") if way == "i_block" else (l["a"], "usr_bq_v")

@pytest.mark.parametrize("way", WAYS)
def test_live_question_hidden_both_ways_and_back_after_unblock(client, live, way):
    assert set(qs(client, live["v"], live)) == {live["qa"], live["qo"]}
    with block(client, *viewer_block(live, way)):
        assert set(qs(client, live["v"], live)) == {live["qo"]}
        up = client.post(f"/live/{live['id']}/questions/{live['qo']}/upvote", headers=live["v"]); assert {q["id"] for q in up.json()} == {live["qo"]}
        assert client.post(f"/live/{live['id']}/questions/{live['qa']}/upvote", headers=live["v"]).status_code == 404
        mine = client.post(f"/live/{live['id']}/questions", json={"text": "my question?"}, headers=live["v"]).json()
        assert live["qa"] not in {q["id"] for q in mine} and any(q["mine"] for q in mine)
        own = next(q["id"] for q in mine if q["mine"])
        assert own not in qs(client, live["a"], live) and live["qa"] in qs(client, live["a"], live)       # the other side too; own stays
        assert set(qs(client, live["o"], live)) == {live["qa"], live["qo"], own}                          # nobody else is affected
    assert live["qa"] in qs(client, live["v"], live)

@pytest.mark.parametrize("way", WAYS)
def test_host_can_still_moderate_a_blocked_persons_question_without_the_name(client, riya, live, way):
    with block(client, *((riya, "usr_bq_a") if way == "i_block" else (live["a"], "usr_riya"))):
        q = qs(client, riya, live)[live["qa"]]; assert q["text"] == "from blocked?" and q["author"] is None
        out = client.post(f"/live/{live['id']}/questions/{live['qa']}", json={"action": "hide"}, headers=riya); assert out.status_code == 200
        assert {x["id"] for x in out.json()} == {live["qo"]}

def test_live_moderator_keeps_it_too_but_a_plain_viewer_does_not(client, riya, live):
    with block(client, live["v"], "usr_bq_a"):
        assert live["qa"] not in qs(client, live["v"], live)
        assert client.post(f"/live/{live['id']}/mods", json={"handle": "@usr_bq_v", "on": True}, headers=riya).status_code == 200
        assert qs(client, live["v"], live)[live["qa"]]["author"] is None

def test_host_totals_are_unchanged(client, riya, live):
    n = lambda: client.get(f"/live/{live['id']}/analytics", headers=riya).json()["questions"]["asked"]
    with block(client, live["v"], "usr_bq_a"): assert n() == 2
