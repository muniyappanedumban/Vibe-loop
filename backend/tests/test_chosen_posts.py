"""A Drop for chosen people: somebody who wasn't chosen finds it nowhere; taken off the list, it closes at once; phone numbers give nothing away."""
import pytest
from sqlalchemy import select
from app import config, models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_creatives import PNG
from tests.test_contact_match import A, B, on as numbers      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
def upload(c, h): return c.post("/media", files={"file": ("a.png", PNG, "image/png")}, headers=h).json()["url"]
SECRET = "zqxsecretwords"

@pytest.fixture
def sw(client, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    for k in ("chosenPosts", "chosenFlicks", "chosenPickNumber"): monkeypatch.setitem(BASE["features"], k, True)
    yield lambda k, v: (monkeypatch.setitem(BASE["features"], k, v), cache.clear())
    cache.clear()

def who(c, n): h = login(c, f"u{n}@demo.vibeloop.app"); return h, c.get("/me", headers=h).json()["id"]
def post(c, h, ids, mode="only", **k): return c.post("/posts", headers=h, json={"kind": "thought", "text": f"{SECRET} #zqxtag", "tags": ["zqxtag"], "place": "Zqxplace", "audience": "chosen", "chosen": {"mode": mode, "ids": ids}, **k})


def test_off_by_default_and_never_posted_wider(client, riya):
    _, a = who(client, 1); assert all(BASE["features"][k] is False for k in ("chosenPosts", "chosenFlicks", "chosenPickNumber"))
    assert post(client, riya, [a]).status_code == 403 and client.get("/me/share-groups", headers=riya).status_code in (404,)
    with SessionLocal() as db: assert not db.scalar(select(M.Post.id).where(M.Post.text.contains(SECRET)))


def test_bad_lists_are_refused(client, riya, sw):
    h, a = who(client, 1); assert post(client, riya, ["usr_riya"]).status_code == 400 and post(client, riya, []).status_code == 422 and client.post("/posts", headers=riya, json={"kind": "thought", "text": "x", "audience": "chosen"}).status_code == 400
    assert client.post("/posts", headers=riya, json={"kind": "thought", "text": "x", "audience": "public", "chosen": {"ids": [a]}}).status_code == 400      # people were picked: never posted for everybody by mistake
    with SessionLocal() as db: db.add(M.Edge(user_id=a, kind="block", target="usr_riya")); db.commit()
    no, gone = post(client, riya, [a]), post(client, riya, ["nobody-here"]); assert no.status_code == gone.status_code == 400 and no.json() == gone.json()      # a block and no such account sound the same
    _, b = who(client, 2); assert post(client, riya, [b], collab="@u1").status_code in (400, 404)


@pytest.mark.timeout(900)   # asks every GET route twice, as a friend who was not chosen and signed out
def test_somebody_not_chosen_finds_it_nowhere(client, admin, riya, sw, monkeypatch):
    from app.main import app
    (ha, a), (hb, b) = who(client, 1), who(client, 2); url = upload(client, riya)
    with SessionLocal() as db:
        for x in (a, b):
            for p in ((x, "usr_riya"), ("usr_riya", x)): db.merge(M.Friend(user_id=p[0], friend_id=p[1], close=True))
            db.merge(M.Edge(user_id=x, kind="follow", target="usr_riya"))
        db.commit()
    before = client.get("/users/usr_riya", headers=hb).json().get("posts")
    r = post(client, riya, [a], kind="photo", mediaUrl=url, text=f"{SECRET} #zqxtag @u2"); assert r.status_code == 200, r.text; pid = r.json()["id"]; name = url.split("/")[-1].split(".")[0]
    assert client.get(f"/posts/{pid}", headers=ha).status_code == 200 and client.get(f"/posts/{pid}", headers=hb).status_code == 404
    assert pid in client.get("/feed?mode=circle", headers=ha).text and pid not in client.get("/feed?mode=circle", headers=hb).text
    leaks, n = [], 0; bad = (pid, SECRET, name, "zqxtag", "Zqxplace")
    for p, v in sorted(app.openapi()["paths"].items()):
        if "get" not in v or p.startswith("/admin"): continue
        q = p
        for part in ("pid", "postId", "post_id", "id"): q = q.replace("{%s}" % part, pid)
        for part in ("uid", "user_id", "userId"): q = q.replace("{%s}" % part, "usr_riya")
        q = q.replace("{tag}", "zqxtag").replace("{place}", "Zqxplace").replace("{q}", SECRET).replace("{handle}", "riya").replace("{name}", url.split("/")[-1])
        if "{" in q: continue
        need = [x["name"] for x in v["get"].get("parameters", []) if x["in"] == "query" and (x["name"] in ("q", "tag", "query", "name", "place") or x.get("required"))]
        params = {k: ("zqxtag" if "tag" in k else "Zqxplace" if k in ("place", "name") else SECRET) for k in need}
        for h in (hb, {}):
            try: r = client.get(q, headers=h, params=params, follow_redirects=False)
            except Exception: continue
            n += 1; t = r.text
            if r.status_code < 400 and any(x in t.replace(q, "") for x in bad) and not all(x not in t or x in q or x in params.values() for x in bad): leaks.append((p, r.status_code, [x for x in bad if x in t]))
    assert n > 500 and leaks == [], leaks
    assert client.get("/users/usr_riya", headers=hb).json().get("posts") == before      # not even the count moves
    for m, p, j in (("POST", f"/posts/{pid}/react", {"key": "heart"}), ("POST", f"/posts/{pid}/comments", {"text": "hi"}), ("POST", f"/posts/{pid}/repost", {}), ("POST", f"/posts/{pid}/save", {}), ("POST", f"/posts/{pid}/removal-request", {"reason": "other"}), ("GET", f"/posts/{pid}/chosen", None), ("PUT", f"/posts/{pid}/chosen", {"ids": [b]})):
        assert client.request(m, p, json=j, headers=hb).status_code in (400, 403, 404, 405, 422), p
    with SessionLocal() as db: assert not [x for x in db.scalars(select(M.Notice).where(M.Notice.user_id == b)) if pid in str(x.params) or SECRET in (x.body or "")] and [x for x in db.scalars(select(M.Notice).where(M.Notice.user_id == a)) if pid in str(x.params)]
    assert client.get(f"/posts/{pid}/chosen", headers=ha).status_code == 404 and b not in client.get(f"/posts/{pid}", headers=ha).text.replace("@u2", "")      # a chosen one doesn't learn who else was
    sw("privateShareLinks", True); assert client.post(f"/posts/{pid}/private-links", headers=riya, json={"hours": 1}).status_code == 409


def test_taken_off_the_list_it_closes_at_once_files_too(client, riya, sw):
    (ha, a), (hb, b) = who(client, 1), who(client, 2); url = upload(client, riya); pid = post(client, riya, [a, b], kind="photo", mediaUrl=url).json()["id"]
    link = client.get(f"/posts/{pid}", headers=ha).json()["view"][url]; assert client.get(link).status_code in (200, 302, 307) and client.get(url).status_code in (403, 404)
    r = client.put(f"/posts/{pid}/chosen", headers=riya, json={"ids": [b]}); assert r.status_code == 200 and [x["id"] for x in r.json()["people"]] == [b]
    assert client.get(f"/posts/{pid}", headers=ha).status_code == 404 and client.get(link).status_code in (403, 404) and client.get(f"/posts/{pid}", headers=hb).status_code == 200
    sw("chosenPosts", False); assert client.get(f"/posts/{pid}", headers=hb).status_code == 200 and client.get(f"/posts/{pid}", headers=ha).status_code == 404      # off never opens it wider
    assert client.put(f"/posts/{pid}/chosen", headers=riya, json={"ids": [a, b]}).status_code == 403
    sw("chosenPosts", True)
    with SessionLocal() as db: db.add(M.Edge(user_id=b, kind="block", target="usr_riya")); db.commit()
    assert client.get(f"/posts/{pid}", headers=hb).status_code == 404 and client.put(f"/posts/{pid}/chosen", headers=riya, json={"ids": [b, a]}).status_code == 200      # blocks win; the one who blocked is never named as the reason
    assert client.patch(f"/posts/{pid}", headers=riya, json={"text": "new words"}).json()["audience"] == "chosen" and client.get(f"/posts/{pid}", headers=ha).status_code == 200
    assert client.patch(f"/posts/{pid}", headers=riya, json={"audience": "public", "chosen": {"ids": [a]}}).status_code == 400 and client.get(f"/posts/{pid}", headers=riya).json()["audience"] == "chosen"      # people picked, another audience: nothing changes
    assert client.patch(f"/posts/{pid}", headers=riya, json={"audience": "quiet"}).status_code == 200 and client.get(f"/posts/{pid}", headers=ha).status_code == 404
    with SessionLocal() as db: assert db.get(M.KV, ("chosenPost", pid)) is None
    assert client.patch(f"/posts/{pid}", headers=riya, json={"audience": "chosen"}).status_code == 400 and client.patch(f"/posts/{pid}", headers=riya, json={"audience": "chosen", "chosen": {"ids": [a]}}).status_code == 200 and client.get(f"/posts/{pid}", headers=ha).status_code == 200


def test_everyone_except(client, riya, sw):
    (ha, a), (hb, b) = who(client, 1), who(client, 2); pid = post(client, riya, [b], "except").json()["id"]
    assert client.get(f"/posts/{pid}", headers=ha).status_code == 200 and client.get(f"/posts/{pid}", headers=hb).status_code == 404
    assert pid in client.get("/feed?mode=fresh", headers=ha).text and pid not in client.get("/feed?mode=fresh", headers=hb).text


def test_a_lost_list_opens_for_nobody_and_erasure_takes_people_off(client, riya, sw):
    from app import chosen_posts as CP
    (ha, a), (_, b) = who(client, 1), who(client, 2); pid = post(client, riya, [a, b]).json()["id"]
    assert client.put("/me/share-groups", headers=riya, json={"items": [{"name": "Family", "ids": [a, b]}]}).json()["items"][0]["name"] == "Family"
    with SessionLocal() as db: CP.forget_person(db, b); db.commit(); assert db.get(M.KV, ("chosenPost", pid)).value["ids"] == [a] and db.get(M.KV, ("shareGroups", "usr_riya")).value["items"][0]["ids"] == [a]
    with SessionLocal() as db: db.delete(db.get(M.KV, ("chosenPost", pid))); db.commit()
    assert client.get(f"/posts/{pid}", headers=ha).status_code == 404 and pid not in client.get("/feed?mode=fresh", headers=ha).text


def test_a_number_says_nothing_about_who_has_an_account(client, riya, sw, numbers):      # noqa: F811
    assert client.put("/me/contacts/findable", headers=riya, json={"on": True}).status_code == 200; ask = lambda n: client.post("/me/chosen/number", headers=riya, json={"phone": n})      # noqa: E731
    assert [x["id"] for x in ask(A).json()["items"]] == ["u1"]; hidden, none = ask(B), ask("+919811112222"); assert hidden.status_code == none.status_code == 200 and hidden.json() == none.json() == {"items": []}
    sw("chosenPickNumber", False); assert ask(A).status_code == 404


def test_the_chosen_never_learn_of_each_other(client, riya, sw):
    """vibeloop9's hole: comments, replies, likes, votes, Echoes, tags and numbers told one chosen person about another."""
    (ha, a), (hb, b) = who(client, 1), who(client, 2)
    pid = post(client, riya, [a, b], poll={"q": "Tea?", "options": ["Yes", "No"]}).json()["id"]; say = lambda h, t, **k: client.post(f"/posts/{pid}/comments", headers=h, json={"text": t, **k})
    first = say(ha, "from a @u2"); assert first.status_code == 200, first.text; ca = first.json()["comment"]["id"]
    say(riya, "answer to a", replyTo=ca); own = say(riya, "for all").json()["comment"]["id"]; say(hb, "from b")
    assert say(hb, "x", replyTo=ca).status_code == 404 and client.post(f"/comments/{ca}/like", headers=hb).status_code == 404
    client.post(f"/comments/{own}/like", headers=ha); client.post(f"/posts/{pid}/react", headers=ha, json={"key": "heart"}); client.post(f"/posts/{pid}/share", headers=ha)
    voted = client.post(f"/posts/{pid}/vote", headers=ha, json={"option": 0})
    with SessionLocal() as db: db.add(M.Echo(post_id=pid, by=a, url="/media/zz.m4a", duration_sec=3)); db.commit()
    r = client.get(f"/posts/{pid}/comments", headers=hb).json(); assert [x["text"] for x in r["items"]] == ["for all", "from b"] and r["total"] == 2 and r["items"][0]["likes"] == 0
    p = client.get(f"/posts/{pid}", headers=hb); d = p.json(); assert "from a" not in p.text and "answer to a" not in p.text and a not in d["authors"]
    assert d["commentCount"] == 2 and not any(d["reactions"].values()) and d["views"] is None and d["shares"] is None
    assert voted.status_code == 200, voted.text; assert [o["votes"] for o in d["poll"]["options"]] == [0, 0]
    for q in ("echoes", "tags", "why"): assert a not in client.get(f"/posts/{pid}/{q}", headers=hb).text
    with SessionLocal() as db: assert not [x for x in db.scalars(select(M.Notice).where(M.Notice.user_id == b)) if "from a" in (x.body or "") or "mentioned" in (x.title or "")]
    o = client.get(f"/posts/{pid}", headers=riya).json(); assert o["reactions"]["heart"] == 1 and o["shares"] == 1 and o["commentCount"] == 4      # the author sees everything
    assert voted.status_code == 200, voted.text; assert o["poll"]["options"][0]["votes"] == 1
    assert [x["text"] for x in client.get(f"/posts/{pid}/comments", headers=ha).json()["items"]] == ["from a @u2", "answer to a", "for all"]


def test_a_hidden_post_never_makes_its_author_a_suggestion(client, riya, sw):
    (_, a), (hb, b) = who(client, 1), who(client, 2)
    with SessionLocal() as db:
        u = db.get(M.User, b); u.social = {**(u.social or {}), "interests": ["zqxhobby"]}; db.commit()
    assert post(client, riya, [a], interest="zqxhobby").status_code == 200
    r = client.get("/onboarding/suggestions", headers=hb); assert r.status_code == 200 and "zqxhobby" not in r.text.lower()


def test_what_the_chosen_wrote_never_opens_to_others(client, riya, sw):
    ha, a = who(client, 1); go = lambda p, x: client.patch(f"/posts/{p}", headers=riya, json={"audience": x}).status_code
    quiet = post(client, riya, [a]).json()["id"]; assert go(quiet, "public") == 200      # nobody answered: the author may open it
    pid = post(client, riya, [a]).json()["id"]; client.post(f"/posts/{pid}/comments", headers=riya, json={"text": "mine"}); assert client.post(f"/posts/{pid}/comments", headers=ha, json={"text": "hi"}).status_code == 200
    assert go(pid, "public") == go(pid, "circle") == 409 and go(pid, "quiet") == 200 and go(pid, "public") == 409      # nor by way of "Only me"
    assert client.get(f"/posts/{pid}", headers=ha).status_code == 404 and client.get(f"/posts/{pid}", headers=riya).json()["audience"] == "quiet"


def test_somebody_leaving_is_not_named_but_stays_left_out(client, riya, sw):
    """Who is deleting their account isn't named to the author either; saving the list they can't be seen on doesn't let them in again."""
    (ha, a), (_, b), (_, c) = who(client, 1), who(client, 2), who(client, 3); pid = post(client, riya, [a, b], "except").json()["id"]; url = f"/posts/{pid}/chosen"
    def leave(at):
        with SessionLocal() as db: u = db.get(M.User, a); u.settings = {**{k: v for k, v in (u.settings or {}).items() if k != "deleteAt"}, **({"deleteAt": at} if at else {})}; db.commit()
    leave(2**45)
    assert [x["id"] for x in client.get(url, headers=riya).json()["people"]] == [b]
    r = client.put(url, headers=riya, json={"mode": "except", "ids": [b, c]}); assert r.status_code == 200 and [x["id"] for x in r.json()["people"]] == [b, c]
    leave(None); assert client.get(f"/posts/{pid}", headers=ha).status_code == 404 and {x["id"] for x in client.get(url, headers=riya).json()["people"]} == {a, b, c}


def test_a_leaving_person_stays_left_out_through_groups_and_other_choices(client, riya, sw):
    """vibeloop9: the group saved back without them, "only" in between, and "Only me" in between never let them in again."""
    (ha, a), (_, b), (_, c) = who(client, 1), who(client, 2), who(client, 3)
    def leave(at):
        with SessionLocal() as db: u = db.get(M.User, a); u.settings = {**{k: v for k, v in (u.settings or {}).items() if k != "deleteAt"}, **({"deleteAt": at} if at else {})}; db.commit()
    def sees(pid): return client.get(f"/posts/{pid}", headers=ha).status_code == 200
    groups = lambda *g: client.put("/me/share-groups", headers=riya, json={"items": [{"name": n, "ids": i} for n, i in g]})
    assert groups(("Family", [a, b]), ("One", [a])).status_code == 200; through_only, through_me = [post(client, riya, [a, b], "except").json()["id"] for _ in range(2)]; leave(2**45)
    r = groups(("Relatives", [b]), ("One", [])); assert r.status_code == 200 and [[p["id"] for p in g["people"]] for g in r.json()["items"]] == [[b], []]      # saved back as shown, one renamed
    whole = post(client, riya, [b], "except").json()["id"]
    url = f"/posts/{through_only}/chosen"; assert client.put(url, headers=riya, json={"mode": "only", "ids": [c]}).status_code == 200 and a not in client.get(url, headers=riya).text
    edit = lambda **k: client.patch(f"/posts/{through_me}", headers=riya, json=k); assert edit(audience="quiet").status_code == 200 and edit(audience="chosen", chosen={"mode": "except", "ids": [b]}).status_code == 200
    leave(None); assert not sees(through_only) and client.put(url, headers=riya, json={"mode": "except", "ids": [b]}).status_code == 200
    assert not sees(through_only) and not sees(through_me) and not sees(whole)
    assert [{p["id"] for p in g["people"]} for g in client.get("/me/share-groups", headers=riya).json()["items"]] == [{a, b}, {a}]
    assert client.put(url, headers=riya, json={"mode": "except", "ids": [b]}).status_code == 200 and sees(through_only)      # seen again on the list, the author can take them off it
