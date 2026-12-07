"""Public website switches (R114 port): the whole site, one section, rollback. Default = everything on, as before."""


def put(client, admin, **b):
    r = client.put("/admin/site/settings", headers=admin, json=b); assert r.status_code == 200, r.text; return r.json()


def test_site_off_shows_only_the_notice_and_legal_stays(client, admin, riya):
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "public chai"}).json()
    assert client.get(f"/_site/p/{p['id']}").status_code == 200
    put(client, admin, enabled=False, message="Back at 6 <b>pm</b>")
    for path in ("/_site/", "/_site/glow", "/_site/help", f"/_site/p/{p['id']}", "/_site/@riya.makes", "/_site/search?q=riya", "/_site/sitemap.xml", "/_site/robots.txt", "/_site/llms.txt"):
        r = client.get(path, follow_redirects=False); assert r.status_code == 503, path
        assert "Back at 6 &lt;b&gt;pm" in r.text and "public chai" not in r.text and "Search creators" not in r.text and r.headers["cache-control"] == "no-store", path
    assert client.get("/_site/delete-account").status_code == 200 and client.get("/_site/.well-known/assetlinks.json").status_code == 200
    assert client.get("/_site/legal/privacy").status_code != 503
    put(client, admin, enabled=True); assert client.get(f"/_site/p/{p['id']}").status_code == 200


def test_a_section_off_hides_its_pages_and_every_link_to_it(client, admin, riya):
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "tagged #chai"}).json()
    before = client.get(f"/_site/p/{p['id']}").text; assert '/hush"' in before and 'role="search"' in before and "/@riya.makes" in before
    put(client, admin, sections={"hush": False, "search": False, "profiles": False})
    for path in ("/_site/hush", "/_site/search?q=x", "/_site/@riya.makes"): assert client.get(path, follow_redirects=False).status_code == 404, path
    h = client.get(f"/_site/p/{p['id']}").text
    body = h[h.index("<body"):]
    assert '/hush"' not in body and 'role="search"' not in body and 'href="http://testserver/_site/@riya.makes"' not in body and '/glow"' in body
    assert "/hush<" not in client.get("/_site/sitemap.xml").text and "/hush)" not in client.get("/_site/llms.txt").text
    put(client, admin, sections={"hush": True, "search": True, "profiles": True}); assert client.get(f"/_site/p/{p['id']}").text == before


def test_help_and_blog_have_no_links_until_something_is_published(client):
    from app import models as M
    from app.db import SessionLocal
    def publish(slugs, on):
        with SessionLocal() as db:
            for s in slugs: db.get(M.Page, s).published = on
            db.commit()
    with SessionLocal() as db:
        was = [p.slug for p in db.query(M.Page).filter(M.Page.published.is_(True), M.Page.kind.in_(("faq", "guide", "blog", "news")))]
        db.add(M.Page(slug="r151-guide", module="glow", kind="guide", title="A guide", summary="", body="x", published=False, updated_by="@t")); db.commit()
    seen = lambda: [x in client.get(path).text for path, x in (("/_site/about", '/help"'), ("/_site/sitemap.xml", "/help<"), ("/_site/llms.txt", "/help)"), ("/_site/about", '/blog"'), ("/_site/sitemap.xml", "/blog<"))]   # noqa: E731
    try:
        publish(was, False); assert seen() == [False] * 5
        assert "· ·" not in " ".join(client.get("/_site/about").text.split()) and client.get("/_site/help").status_code == 200
        publish(["r151-guide"], True); assert seen() == [True, True, True, False, False]
    finally:
        publish(was, True)
        with SessionLocal() as db: db.delete(db.get(M.Page, "r151-guide")); db.commit()


def test_validation_permission_and_rollback(client, admin, riya):
    assert client.put("/admin/site/settings", headers=riya, json={"enabled": False}).status_code == 403
    for bad in ({"enabled": "no"}, {"sections": {"legal": False}}, {"sections": {"blog": 0}}, {"message": " "}, {"bogus": 1}):   # legal can't be switched off
        assert client.put("/admin/site/settings", headers=admin, json=bad).status_code == 400, bad
    put(client, admin, sections={"blog": False}); put(client, admin, enabled=False)
    v = client.post("/admin/site/rollback", headers=admin).json(); assert v["enabled"] is True and v["sections"]["blog"] is False
    assert client.post("/admin/site/rollback", headers=admin).json()["sections"]["blog"] is True
    assert client.post("/admin/site/rollback", headers=admin).status_code == 409
