"""Owner docs B 58 + 61: public Watch, Trending, Categories, Communities and embeds. OFF = not found; only public Drops of visible members; never indexed."""
import pytest
from app import models as M
from app.cache import cache
from app.db import SessionLocal

pytestmark = pytest.mark.usefixtures("dated")   # only people known to be adults are shown
PATHS = ("/_site/watch", "/_site/trending", "/_site/categories", "/_site/c/Food", "/_site/communities")


def put(client, admin, **f):
    b = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.put("/admin/config/base", json={**b, "features": {**(b.get("features") or {}), **f}}, headers=admin).status_code == 200


def fresh():
    for k in ("watch", "trending", "categories", "c:Food"): cache.delete(f"site:d:{k}")


def choose(u, on): s = dict(u.social or {}); u.social = {**s, "privacy": {**(s.get("privacy") or {}), "searchEngines": on}}


def seed():
    fresh()
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.verified = True; choose(u, True)
        a = M.Post(author_id=u.id, kind="motion", media_kind="video", media_url="/media/x.mp4", text="Public Flick for Watch", interest="Food", audience="public")
        db.add_all([a, M.Post(author_id=u.id, kind="motion", media_kind="video", text="Circle-only Flick", interest="Food", audience="circle"),
                    M.Town(name="Open Hood QA", open=True, owner_id=u.id), M.Town(name="Closed Hood QA", open=False, owner_id=u.id), M.Town(name="Approval Hood QA", open=True, approval=True, owner_id=u.id)])
        db.flush(); db.add(M.PostReaction(user_id="u1", post_id=a.id, key="heart")); db.commit(); return a.id


def test_off_by_default(client):
    pid = seed()
    for path in (*PATHS, f"/_site/embed/p/{pid}"): assert client.get(path).status_code == 404, path
    assert "/watch" not in client.get("/_site/").text


def test_only_public_content_is_shown(client, admin):
    seed(); put(client, admin, **{"publicSite.discover": True})
    for path in ("/_site/watch", "/_site/trending", "/_site/c/Food"):
        r = client.get(path); assert r.status_code == 200 and "Public Flick for Watch" in r.text and "Circle-only" not in r.text and "noindex" in r.text, path
    assert "Food" in client.get("/_site/categories").text and client.get("/_site/c/Nothing-here").status_code == 404 and client.get("/_site/c/" + "x" * 41).status_code == 404
    t = client.get("/_site/communities").text; assert "Open Hood QA" in t and "Closed Hood QA" not in t and "Approval Hood QA" not in t
    with SessionLocal() as db: choose(db.get(M.User, "usr_riya"), False); db.commit()
    assert "Open Hood QA" not in client.get("/_site/communities").text      # its owner did not choose to be on the open web
    assert "/watch" in client.get("/_site/").text


def test_someone_who_goes_private_is_gone_at_once_though_the_list_is_kept(client, admin):
    seed(); put(client, admin, **{"publicSite.discover": True}); assert "Public Flick" in client.get("/_site/watch").text
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "social_private": True}; db.commit()
    assert "Public Flick" not in client.get("/_site/watch").text


def test_an_embed_needs_the_authors_choice(client, admin):
    pid = seed(); put(client, admin, **{"publicSite.embed": True}); url = f"/_site/embed/p/{pid}"
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); s = dict(u.social or {}); u.social = {**s, "privacy": {**(s.get("privacy") or {}), "searchEngines": False}}; db.commit()
    assert client.get(url).status_code == 404 and "Put this Drop" not in client.get(f"/_site/p/{pid}").text
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); s = dict(u.social or {}); u.social = {**s, "privacy": {**(s.get("privacy") or {}), "searchEngines": True}}; db.commit()
    r = client.get(url); assert r.status_code == 200 and "Public Flick" in r.text and "<script" not in r.text and "frame-ancestors *" in r.headers["content-security-policy"]
    assert f"/embed/p/{pid}" in client.get(f"/_site/p/{pid}").text
    assert client.put("/admin/site/settings", headers=admin, json={"sections": {"posts": False}}).status_code == 200 and client.get(url).status_code == 404


def test_what_people_type_is_never_a_category(client, admin):
    seed(); put(client, admin, **{"publicSite.discover": True})
    with SessionLocal() as db: db.add(M.Post(author_id="usr_riya", kind="thought", text="x", interest="My secret word", audience="public")); db.commit()
    assert "My secret word" not in client.get("/_site/categories").text and client.get("/_site/c/My%20secret%20word").status_code == 404


@pytest.mark.parametrize("born", ["2012-01-01", None])
def test_a_minor_by_date_of_birth_or_an_unknown_age_is_never_shown(client, admin, born):
    pid = seed(); put(client, admin, **{"publicSite.discover": True, "publicSite.embed": True})
    assert "Public Flick" in client.get("/_site/watch").text and client.get(f"/_site/embed/p/{pid}").status_code == 200
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**{k: v for k, v in (u.profile or {}).items() if k != "birthDate"}, **({"birthDate": born} if born else {})}; db.commit()
    for path in ("/_site/watch", "/_site/trending", "/_site/c/Food"): assert "Public Flick" not in client.get(path).text, path
    assert client.get(f"/_site/embed/p/{pid}").status_code == 404 and "Open Hood QA" not in client.get("/_site/communities").text
    assert client.get(f"/_site/p/{pid}").status_code == (404 if born else 200)      # a known minor has no public page at all


def test_many_private_people_in_a_row_do_not_empty_the_page(client, admin):
    seed(); put(client, admin, **{"publicSite.discover": True})
    with SessionLocal() as db:
        u = db.get(M.User, "u6"); u.profile = {**(u.profile or {}), "social_private": True}; t = M.now_ms()
        db.add_all([M.Post(author_id="u6", kind="motion", media_kind="video", text="private", audience="public", at=t + i) for i in range(120)]); db.commit()
    r = client.get("/_site/watch"); assert "Public Flick" in r.text and "stale" not in r.headers["cache-control"]


@pytest.mark.parametrize("gone", ["leaving", "erased", "suspended"])
def test_somebody_leaving_or_removed_is_gone_at_once_though_the_list_is_kept(client, admin, gone):
    pid = seed(); put(client, admin, **{"publicSite.discover": True, "publicSite.embed": True}); pages = ("/_site/watch", "/_site/trending", "/_site/c/Food")
    for path in pages: assert "Public Flick" in client.get(path).text, path
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); s = dict(u.settings or {}); name, handle = u.name, u.handle
        if gone == "suspended": u.suspended = True
        else: u.settings = {**s, **({"deleteAt": M.now_ms() + 10**9} if gone == "leaving" else {"deletedAt": M.now_ms()})}
        db.commit()
    for path in pages: r = client.get(path); assert r.status_code == 200 and "Public Flick" not in r.text and name not in r.text and handle not in r.text, path
    assert client.get(f"/_site/embed/p/{pid}").status_code == 404 and "Open Hood QA" not in client.get("/_site/communities").text


def test_the_author_turns_embedding_off_for_one_drop(client, admin, riya):
    """L1468 (11 Dec): per-Drop embed choice. Off: the embed is gone and the snippet isn't offered; on again: back. Others can't change it."""
    pid = seed(); put(client, admin, **{"publicSite.embed": True}); url = f"/_site/embed/p/{pid}"
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); choose(u, True); db.commit()
    assert client.get(url).status_code == 200
    assert client.get(f"/posts/{pid}/share-settings", headers=riya).json()["allowEmbed"] is True
    assert client.put(f"/posts/{pid}/embed-settings", headers=riya, json={"allow": False}).json()["allowEmbed"] is False
    assert client.get(url).status_code == 404 and "Put this Drop" not in client.get(f"/_site/p/{pid}").text
    s = client.get(f"/posts/{pid}/share-settings", headers=riya).json(); assert s["allowEmbed"] is False and "allowDuets" in s and "allowDownloads" in s
    assert client.put(f"/posts/{pid}/embed-settings", headers=admin, json={"allow": True}).status_code == 404     # only the author
    client.put(f"/posts/{pid}/embed-settings", headers=riya, json={"allow": True}); assert client.get(url).status_code == 200


def test_site_ad_only_when_the_admin_ticks_site(client):
    """vl9 21 Dec: our own ads on the public video website, only those ticked "site"; never a paid campaign; nothing without ads live."""
    from app.db import SessionLocal
    from app import models as M
    from app.public_discover import _site_ad
    with SessionLocal() as db:
        assert _site_ad(db, "watch") == "" or "Sponsored" in _site_ad(db, "watch")
        db.add(M.Ad(id="site-t1", title="Our festival", body="", cta="See", url="https://example.org/f", sponsor="LoopVib", places=["feed"], active=True)); db.commit()
        assert "Our festival" not in _site_ad(db, "watch")
        a = db.get(M.Ad, "site-t1"); a.places = ["site_watch"]; db.commit()
        assert "Our festival" not in _site_ad(db, "trending")
        out = _site_ad(db, "watch")
        from app.promo_settings import live
        assert ("Our festival" in out and 'rel="sponsored noopener"' in out) if live(db) else out == ""
        db.delete(a); db.commit()


def test_video_site_parts(client, admin):
    """vl9 21 Dec: Flicks shelf on Watch, next screenful by scrolling, channel tabs, search filters; all only while the pages are on."""
    seed(); put(client, admin, **{"publicSite.discover": True})
    w = client.get("/_site/watch").text
    assert "vs-shelf" in w and "Public Flick for Watch" in w and "vs-more" in w
    more = client.get("/_site/watch?page=1&part=1")
    assert more.status_code == 200 and "<html" not in more.text.lower()
    with SessionLocal() as db: h = db.get(M.User, "usr_riya").handle.lstrip("@")
    ch = client.get(f"/_site/@{h}?tab=flicks").text
    assert 'class="vs-tabs"' in ch and "Public Flick for Watch" in ch and "Circle-only Flick" not in ch
    assert "Public Flick" not in client.get(f"/_site/@{h}?tab=about").text.split("vs-grid")[1]
    s = client.get("/_site/search?q=Public%20Flick&type=videos").text
    assert "Public Flick for Watch" in s and 'aria-current="page">Videos' in s
    assert "Public Flick for Watch" not in client.get("/_site/search?q=Public%20Flick&type=people").text
    pid = seed(); v = client.get(f"/_site/p/{pid}").text
    assert "vs-watch" in v and "Up next" in v
    f = client.get("/_site/flicks").text
    assert "fl-one" in f and "Public Flick for Watch" in f and "Circle-only Flick" not in f
    with SessionLocal() as db:
        db.add_all([M.Comment(post_id=pid, by="usr_riya", text="Lovely public words"), M.Comment(post_id=pid, by="usr_riya", text="Held words", held=True)]); db.commit()
    v = client.get(f"/_site/p/{pid}").text
    assert "Lovely public words" in v and "Held words" not in v and "ago" in v
    put(client, admin, **{"publicSite.discover": False})
    assert "vs-tabs" not in client.get(f"/_site/@{h}").text
    assert "vs-watch" not in client.get(f"/_site/p/{pid}").text


def test_you_links_and_card_video(client, admin):
    """vl9 21 Dec: the signed-in parts are links to the web app or app page (no second copy); cards carry the video for the length badge and preview."""
    seed(); put(client, admin, **{"publicSite.discover": True})
    w = client.get("/_site/watch").text
    for n in ("Subscriptions", "History", "Playlists", "Watch later", "Upload", "Notifications"): assert f"</span>{n}</a>" in w, n
    assert 'data-v="/media/x.mp4"' in w and "vs-len" in w


def test_a_drop_its_fans_pay_to_see_first_is_on_no_public_page(client, admin, monkeypatch):
    """L1415: until the window ends it isn't readable without signing in, whichever way the switch stands. Afterwards it comes back by itself."""
    monkeypatch.setenv("SITE_INDEX", "1")      # the site map names Drops only on the real site
    pid = seed(); put(client, admin, **{"publicSite.discover": True, "publicSite.embed": True, "sharePage": True}); word = "First for the fans of Riya"      # its own words: the tests before left others
    with SessionLocal() as db: who = db.get(M.User, "usr_riya").handle.lstrip("@"); db.get(M.Post, pid).text = word; db.commit()
    lists = ("/_site/watch", "/_site/trending", "/_site/c/Food", "/_site/flicks", f"/_site/@{who}", f"/_site/@{who}?tab=flicks", "/_site/search?q=fans+of+riya", "/_site/sitemap.xml")
    shown = lambda p: (word in (t := client.get(p).text)) or f"/p/{pid}" in t      # noqa: E731
    before = {p for p in lists if shown(p)}; assert {"/_site/watch", "/_site/trending", "/_site/c/Food", "/_site/search?q=fans+of+riya", "/_site/sitemap.xml"} <= before, before
    assert word in client.get(f"/_site/p/{pid}").text and client.get(f"/_site/embed/p/{pid}").status_code == 200
    def window(until):
        with SessionLocal() as db: db.merge(M.KV(ns="early", key="posts", value={pid: {"until": until, "by": "usr_riya"}})); db.commit()
        cache.clear()
    window(M.now_ms() + 3_600_000)
    assert [p for p in lists if shown(p)] == [] and word not in client.get(f"/_site/p/{pid}").text and client.get(f"/_site/embed/p/{pid}").status_code == 404
    window(M.now_ms() - 1); assert {p for p in lists if shown(p)} == before and word in client.get(f"/_site/p/{pid}").text
