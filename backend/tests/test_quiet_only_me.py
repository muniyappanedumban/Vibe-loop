"""An "Only me" Drop (audience "quiet"): its author, and nobody else by any read. Stored posts aren't rewritten."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

def u(c, i): return login(c, f"{i}@demo.vibeloop.app")
def drop(client, h, audience="quiet", **more):
    r = client.post("/posts", headers=h, json={"kind": "thought", "text": "only for me @aanya.eats #quietest", "audience": audience, "tags": ["quietest"], **more}); assert r.status_code == 200, r.text; return r.json()["id"]
def mentioned(pid):
    with SessionLocal() as db: return db.query(M.Notice).filter(M.Notice.user_id == "u1", M.Notice.kind == "mention").count() > 0 and any((n.params or {}).get("id") == pid for n in db.query(M.Notice).filter_by(user_id="u1", kind="mention"))
def close_friend():
    with SessionLocal() as db:
        f = db.get(M.Friend, ("usr_riya", "u1")) or M.Friend(user_id="usr_riya", friend_id="u1"); f.close = True; db.merge(f)
        if not db.get(M.Edge, ("u1", "follow", "usr_riya")): db.add(M.Edge(user_id="u1", kind="follow", target="usr_riya"))
        db.commit()

@pytest.mark.parametrize("audience,others_see", [("quiet", False), ("public", True), ("circle", True)])
def test_every_read_by_somebody_else(client, riya, audience, others_see):
    """u1 is a close friend and a follower: whatever a person can be, they don't reach an "Only me" Drop. The same reads see the others (the control)."""
    close_friend(); pid = drop(client, riya, audience); a1 = u(client, "u1")
    ok = lambda r: r.status_code == 200
    reads = {
        "by id": ok(client.get(f"/posts/{pid}", headers=a1)),
        "comments": ok(client.get(f"/posts/{pid}/comments", headers=a1)),
        "react": ok(client.post(f"/posts/{pid}/react", headers=a1, json={"key": "heart"})),
        "comment": ok(client.post(f"/posts/{pid}/comments", headers=a1, json={"text": "hi"})),
        "share": ok(client.post(f"/posts/{pid}/share", headers=a1)),
        "echoes": ok(client.get(f"/posts/{pid}/echoes", headers=a1)),
        "why": ok(client.get(f"/posts/{pid}/why", headers=a1)),
        "profile": pid in [x["id"] for x in client.get("/users/usr_riya/posts", headers=a1).json()["items"]],
        "search": pid in [x["id"] for x in client.get("/search", params={"q": "only for me"}, headers=a1).json()["posts"]],
        "feed": any(pid in [x["id"] for x in (client.get("/feed", params={"mode": m}, headers=a1).json().get("items") or [])] for m in ("fresh", "circle")),
        "chat share": ok(client.post("/bridge/share", headers=a1, json={"convId": "cv_u1", "type": "post", "id": pid})),
        "mention notice": mentioned(pid),
    }
    want = {k: others_see for k in reads}
    if audience != "public": want["chat share"] = others_see      # u1 may see a circle post, so may share it
    assert {k: v for k, v in reads.items() if v is not None} == {k: want[k] for k, v in reads.items() if v is not None}, reads
    for x in ("by id", "comments"): assert ok(client.get(f"/posts/{pid}", headers=riya)) if x == "by id" else ok(client.get(f"/posts/{pid}/comments", headers=riya))      # the author always

def test_the_public_site_and_the_count(client, riya):
    pid = drop(client, riya); a1 = u(client, "u1")
    assert client.get(f"/p/{pid}").status_code == 404
    mine, theirs = client.get("/users/usr_riya/posts", headers=riya).json()["user"]["posts"], client.get("/users/usr_riya/posts", headers=a1).json()["user"]["posts"]
    assert mine == theirs + 1      # nobody else counts it

def test_nobody_else_is_named_or_asked(client, riya):
    r = client.post("/posts", headers=riya, json={"kind": "thought", "text": "x", "audience": "quiet", "collab": "aanya.eats"}); assert r.status_code == 400 and "Only me" in r.text
    with SessionLocal() as db: assert db.get(M.KV, ("collab", "nothing")) is None and not [k for k in db.query(M.KV).filter_by(ns="collab") if (k.value or {}).get("partner") == "u1"]
    pid = drop(client, riya, "public")
    with SessionLocal() as db: db.get(M.Post, pid).collab = "@x"; db.commit()
    assert client.patch(f"/posts/{pid}", headers=riya, json={"audience": "quiet"}).status_code == 400
    with SessionLocal() as db: db.merge(M.KV(ns="collab", key=pid, value={"partner": "u1", "status": "pending", "by": "usr_riya", "at": 1})); p = db.get(M.Post, pid); p.audience = "quiet"; db.commit()
    assert [x for x in client.get("/me/collab-requests", headers=u(client, "u1")).json() if x["postId"] == pid] == []

def test_no_notice_no_removal_request_no_sponsoring(client, riya, monkeypatch):
    from app.config_resolver import BASE
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "creatorTools", True); cache.clear()      # the riya fixture already cached the config with the switch OFF
    pid = drop(client, riya); a1 = u(client, "u1"); pub = drop(client, riya, "public")
    assert client.post(f"/posts/{pub}/removal-request", headers=a1, json={"reason": "i_am_in_it"}).status_code == 200      # the control: open for a public one
    assert client.post("/copyright/notices", headers=a1, json={"postId": pid, "claimantName": "Some One", "claimantEmail": "a@b.co", "work": "my own photograph of this", "goodFaith": True, "accurate": True, "signature": "Some One"}).status_code == 404
    assert client.post(f"/posts/{pid}/removal-request", headers=a1, json={"reason": "i_am_in_it"}).status_code == 404

def test_the_author_still_does_everything(client, riya):
    pid = drop(client, riya)
    assert client.post(f"/posts/{pid}/react", headers=riya, json={"key": "heart"}).status_code == 200
    assert client.post(f"/posts/{pid}/comments", headers=riya, json={"text": "note to self"}).status_code == 200
    assert client.patch(f"/posts/{pid}", headers=riya, json={"audience": "public"}).status_code == 200
    assert client.get(f"/posts/{pid}", headers=u(client, "u1")).status_code == 200      # made public again: everybody, nothing rewritten in between

def test_only_a_public_live_post_is_sponsored_and_shown():
    """The rule both places use (campaign made, ad shown): sponsorable."""
    from types import SimpleNamespace as N
    from app.routes_advertisers import sponsorable
    ok = dict(author_id="o", hidden=False, audience="public", publish_at=None)
    assert sponsorable(N(**ok), "o")
    for bad in ({"audience": "quiet"}, {"audience": "circle"}, {"hidden": True}, {"publish_at": 1}, {"author_id": "x"}): assert not sponsorable(N(**{**ok, **bad}), "o"), bad
    assert not sponsorable(None, "o") and not sponsorable(N(**ok), None)

def test_staff_lists_show_no_words_of_it(client, riya, admin):
    """The schedule list and the views summary: counts and ids, words only of public posts. A report or a case is the way to its words."""
    import time
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "my secret plan", "audience": "quiet", "publishAt": int(time.time() * 1000) + 3_600_000}).json()["id"]
    pub = client.post("/posts", headers=riya, json={"kind": "thought", "text": "a public plan", "audience": "public", "publishAt": int(time.time() * 1000) + 3_600_000}).json()["id"]
    items = {x["id"]: x for x in client.get("/admin/scheduled-posts", headers=admin).json()["items"]}
    assert items[pid]["text"] == "" and items[pub]["text"] == "a public plan" and "secret" not in str(items)
