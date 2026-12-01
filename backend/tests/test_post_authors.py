"""Owner phone report: a feed post showed "Unknown". /bootstrap lists only accounts with role "creator"; posts now carry their authors."""
from app.db import SessionLocal
from app import models as M
from tests.test_v6 import u

def _role(uid, role):
    db = SessionLocal(); x = db.get(M.User, uid); old = x.role; x.role = role; db.commit(); db.close(); return old

def test_author_outside_the_creators_list_has_a_name(client, riya):
    a1 = u(client, "u1"); p = client.post("/posts", headers=a1, json={"kind": "thought", "text": "who am I"}).json()
    s = client.post("/sparks", headers=a1, json={"text": "blink author"}).json()
    client.post(f"/posts/{p['id']}/comments", headers=u(client, "u2"), json={"text": "hi there"})
    old = _role("u1", "viewer"); old2 = _role("u2", "viewer")
    try:
        b = client.get("/bootstrap", headers=riya).json()["social"]
        assert not any(c["id"] in ("u1", "u2") for c in b["creators"])          # the reason it showed "Unknown"
        feed = client.get("/feed?mode=fresh", headers=riya).json()["items"]
        for x in (next(i for i in b["posts"] if i["id"] == p["id"]), next(i for i in feed if i["id"] == p["id"])):
            assert x["by"] == "u1" and x["authors"]["u1"]["name"] and x["authors"]["u1"]["handle"].startswith("@") and x["authors"]["u2"]["name"]
            assert set(x["authors"]["u1"]) == {"id", "name", "handle", "hue", "badge", "avatar"}   # a label, not the profile
        k = next(i for i in b["sparks"] if i["id"] == s["id"]); assert k["authors"]["u1"]["name"]
    finally: _role("u1", old); _role("u2", old2)

def test_own_post_sends_no_author_for_me(client, riya):
    assert client.post("/posts", headers=riya, json={"kind": "thought", "text": "mine"}).json()["authors"] == {}

def _post(client, h, text="labelled"): return client.post("/posts", headers=h, json={"kind": "thought", "text": text}).json()
def _get(client, h, pid): return client.get("/posts/" + pid, headers=h)
def _comment(client, h, pid): assert client.post(f"/posts/{pid}/comments", headers=h, json={"text": "nice one"}).status_code == 200
def _set(uid, **kw):
    db = SessionLocal(); x = db.get(M.User, uid); old = {k: getattr(x, k) for k in kw}
    for k, v in kw.items(): setattr(x, k, v)
    db.commit(); db.close(); return old

def test_blocked_either_way_gets_no_label(client, riya):
    p = _post(client, u(client, "u3")); _comment(client, u(client, "u4"), p["id"])
    assert set(_get(client, riya, p["id"]).json()["authors"]) == {"u3", "u4"}
    for h, target in ((riya, "u4"), (u(client, "u4"), "usr_riya")):          # I block the commenter; the commenter blocks me
        client.post(f"/edges/block/{target}", headers=h)
        try: assert set(_get(client, riya, p["id"]).json()["authors"]) == {"u3"}
        finally: client.post(f"/edges/block/{target}", headers=h)            # toggle back
    for h, target in ((riya, "u3"), (u(client, "u3"), "usr_riya")):          # blocked author: the post itself stays out, as before
        client.post(f"/edges/block/{target}", headers=h)
        try: assert _get(client, riya, p["id"]).status_code == 404 and all(x["id"] != p["id"] for x in client.get("/feed?mode=fresh", headers=riya).json()["items"])
        finally: client.post(f"/edges/block/{target}", headers=h)

def test_suspended_has_no_label_and_deletion_pending_is_hidden_like_everywhere(client, riya):
    p = _post(client, u(client, "u3")); _comment(client, u(client, "u4"), p["id"])
    old = _set("u4", suspended=True)
    try: assert set(_get(client, riya, p["id"]).json()["authors"]) == {"u3"}
    finally: _set("u4", **old)
    db = SessionLocal(); s = dict(db.get(M.User, "u4").settings or {}); db.close()
    old = _set("u4", settings={**s, "deleteAt": M.now_ms() + 86_400_000})    # leaving (integ leaving.py): hidden from everyone else at once, so no label either
    try:
        b = client.get("/users/u4/posts", headers=riya); a = _get(client, riya, p["id"]).json()["authors"]
        assert "u4" not in a and b.status_code != 200, (a, b.status_code)
    finally: _set("u4", **old)

def test_persona_faces_never_travel_with_a_post(client, riya):
    p = _post(client, u(client, "u3")); db = SessionLocal(); x = db.get(M.User, "u3"); prof, name = dict(x.profile or {}), x.name; db.close()
    old = _set("u3", profile={**prof, "personas": {"close": {"name": "Secret Close", "bio": "b"}, "work": {"name": "Secret Work", "bio": "b"}, "workIds": ["usr_riya"]}})
    try:
        r = _get(client, riya, p["id"]); assert r.json()["authors"]["u3"]["name"] == name and "Secret" not in r.text
    finally: _set("u3", **old)

def test_hush_photo_never_becomes_the_label_photo(client, riya):
    p = _post(client, u(client, "u3")); db = SessionLocal(); s = dict(db.get(M.User, "u3").settings or {}); db.close()
    for vis in ("nobody", "friends", "everyone"):
        old = _set("u3", avatar_social=None, avatar_chat="/media/hushonly.png", settings={**s, "hush": {**(s.get("hush") or {}), "photoVisibility": vis}})
        try: r = _get(client, riya, p["id"]); assert r.json()["authors"]["u3"]["avatar"] is None and "hushonly" not in r.text, vis
        finally: _set("u3", **old)

def test_signed_out_and_public_site_get_nothing_new(client, riya):
    p = _post(client, u(client, "u3"), "public page post"); pid = p["id"]
    for path in (f"/posts/{pid}", "/feed?mode=fresh", "/bootstrap"): assert client.get(path).status_code in (401, 403), path
    r = client.get(f"/_site/p/{pid}"); assert r.status_code == 200 and '"authors"' not in r.text   # 200, so this can't pass on an error page

def test_a_50_post_page_adds_exactly_one_query(client, riya):
    from sqlalchemy import event
    from app import serial
    db = SessionLocal(); me = db.get(M.User, "usr_riya")
    posts = [M.Post(id=f"qp_{i}", author_id=f"u{1 + i % 6}", kind="thought", text="q") for i in range(50)]
    db.add_all(posts); db.commit(); ids = [x.id for x in posts]
    try:
        for x in posts: db.refresh(x)
        n = []; hook = lambda *a: n.append(a[2]); eng = db.get_bind()
        def count(f): n.clear(); event.listen(eng, "before_cursor_execute", hook); f(); event.remove(eng, "before_cursor_execute", hook); return len(n)
        serial.posts_json(db, posts, me)   # warm the per-request config cache first: a fixed cost, not a per-page one
        with_labels = count(lambda: serial.posts_json(db, posts, me)); keep = serial.authors_for
        serial.authors_for = lambda *a: {}
        try: without = count(lambda: serial.posts_json(db, posts, me))
        finally: serial.authors_for = keep
        assert with_labels - without == 1, (with_labels, without)
    finally: db.query(M.Post).filter(M.Post.id.in_(ids)).delete(); db.commit(); db.close()
