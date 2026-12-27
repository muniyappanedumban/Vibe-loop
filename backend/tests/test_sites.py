"""vl9 21 Dec: LoopVib Sites. All OFF by default; a download opens only after a paid order (no real money here: the webhook step is
called directly, as price_book.on_paid would)."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_public_discover import put
from tests.conftest import login

pytestmark = pytest.mark.usefixtures("dated")
KEYS = ("sites", "sitesResume", "sitesBusiness", "sitesBio", "sitesCards", "sitesIdCards", "sitesDownloads", "sitesPrint", "sitesRaji")
RES = {"kind": "resume", "title": "Meena Selvam", "fields": {"role": "Accountant", "email": "meena@example.in", "experience": "4 years"}}


def _riya(client):
    with SessionLocal() as db: em = db.get(M.User, "usr_riya").email
    return login(client, em)


def test_off_by_default(client, admin):
    from app.config_resolver import BASE
    assert not any(BASE["features"][k] for k in KEYS)
    put(client, admin, **{k: False for k in KEYS})
    h = _riya(client)
    assert client.get("/me/sites", headers=h).status_code == 404
    assert client.post("/me/sites", json=RES, headers=h).status_code == 404


def test_make_share_pay_download(client, admin):
    put(client, admin, **{k: True for k in KEYS})
    h = _riya(client)
    s = client.post("/me/sites", json=RES, headers=h).json()
    assert client.get(f"/_site/s/{s['slug']}").status_code == 404                  # not published yet
    assert client.get(f"/me/sites/{s['id']}/share", headers=h).status_code == 400
    client.post(f"/me/sites/{s['id']}/publish", headers=h)
    sh = client.get(f"/me/sites/{s['id']}/share", headers=h).json()
    assert sh["qr"] == sh["link"] and sh["link"].endswith(f"/s/{s['slug']}") and sh["promote"]["route"] == "BusinessCampaignNew"
    assert "Meena Selvam" in client.get(f"/_site/s/{s['slug']}").text
    assert client.get(f"/me/sites/{s['id']}/download/pdf", headers=h).status_code == 409      # no price set by the admin: not on sale
    from app import price_book as PB, sites as SI
    with SessionLocal() as db:
        PB.ensure(db); i = db.get(PB.PriceItem, SI.code("pdf")); i.active, i.price = True, 4900; db.commit()
    r = client.get(f"/me/sites/{s['id']}/download/pdf", headers=h)
    assert r.status_code == 402 and r.json()["detail"]["pay"]["site"] == f"{s['id']}.pdf"
    q = client.post("/pricing/quote", json={"items": [{"code": SI.code("pdf"), "site": f"{s['id']}.pdf"}]}, headers=h)
    assert q.status_code == 200, q.text
    with SessionLocal() as db: SI.grant(db, "usr_riya", f"{s['id']}.pdf", "ord_test1"); db.commit()
    d = client.get(f"/me/sites/{s['id']}/download/pdf", headers=h).json()
    assert d["qr"] == d["link"]
    path = "/_site" + d["link"].split("/_site", 1)[1]
    f = client.get(path)
    assert f.status_code == 200 and f.content[:4] == b"%PDF"
    assert client.get(path.replace("&t=", "&t=0")).status_code == 404     # a changed link
    with SessionLocal() as db: SI.revoke(db, "usr_riya", f"{s['id']}.pdf", "ord_test1"); db.commit()
    assert client.get(f"/me/sites/{s['id']}/download/pdf", headers=h).status_code == 402


def test_kinds_files_raji_admin(client, admin):
    put(client, admin, **{k: True for k in KEYS})
    h = _riya(client)
    assert client.post("/me/sites", json={"kind": "idcard", "title": "Aadhaar card", "fields": {}}, headers=h).status_code == 400
    biz = client.post("/me/sites", json={"kind": "business", "title": "Sri Murugan Tailors", "fields": {"phone": "9800000000"},
                      "pages": [{"name": "Home", "blocks": [{"type": "services", "text": "Stitching"}]}, {"name": "Prices", "blocks": [{"type": "prices", "text": "Ask us"}]}]}, headers=h).json()
    card = client.post("/me/sites", json={"kind": "card", "title": "Arun Kumar", "fields": {"role": "Electrician"}}, headers=h).json()
    from app import sites as SI
    with SessionLocal() as db:
        for sid in (biz["id"], card["id"]):
            s = SI._get(db, sid)
            for fmt in SI.FORMATS: assert SI.render(s, fmt)[0]
    assert client.post("/me/sites/raji", json={"text": "i have teh experiance .", "ask": "tidy"}, headers=h).json()["text"] == "I have the experience."
    assert client.get(f"/me/sites/{card['id']}/check", headers=h).json()["notes"]
    client.post(f"/me/sites/{biz['id']}/publish", headers=h)
    assert "Ask us" in client.get(f"/_site/s/{biz['slug']}?page=1").text
    assert any(x["id"] == biz["id"] for x in client.get("/admin/sites", headers=admin).json()["sites"])
    client.put(f"/admin/sites/{biz['id']}/hide", headers=admin)
    assert client.get(f"/_site/s/{biz['slug']}").status_code == 404
    assert client.put("/admin/sites/settings", json={"free": ["png"], "max": 5}, headers=admin).json()["free"] == ["png"]
    assert client.get(f"/me/sites/{card['id']}/download/png", headers=h).status_code == 200      # the admin made PNG free
    put(client, admin, sitesCards=False)
    assert client.get(f"/me/sites/{card['id']}/download/png", headers=h).status_code == 404
    client.put("/admin/sites/settings", json={"free": [], "max": 20}, headers=admin)
    with SessionLocal() as db:      # grade 27 Dec: hiding a site and changing the settings leave a history line
        from sqlalchemy import select
        assert {x.action for x in db.scalars(select(M.Audit).where(M.Audit.action.in_(["sites.hide", "sites.settings"])))} == {"sites.hide", "sites.settings"}


def test_search_engines(client, admin, monkeypatch):
    """SEO: a site is indexed and in the sitemap only when its maker chose search; an ID card never; a paid file is never crawled."""
    monkeypatch.setenv("SITE_INDEX", "1")
    put(client, admin, **{k: True for k in KEYS})
    h = _riya(client)
    a = client.post("/me/sites", json={**RES, "search": True}, headers=h).json()
    b = client.post("/me/sites", json={"kind": "card", "title": "Quiet Card", "fields": {}}, headers=h).json()
    i = client.post("/me/sites", json={"kind": "idcard", "title": "Event Pass", "fields": {}, "search": True}, headers=h).json()
    for x in (a, b, i): client.post(f"/me/sites/{x['id']}/publish", headers=h)
    pa = client.get(f"/_site/s/{a['slug']}").text
    assert "index,follow" in pa and '"@type": "ProfilePage"' in pa.replace('":"', '": "') or '"ProfilePage"' in pa
    assert "noindex" in client.get(f"/_site/s/{b['slug']}").text and "noindex" in client.get(f"/_site/s/{i['slug']}").text
    sm = client.get("/_site/sitemap.xml").text
    assert f"/s/{a['slug']}<" in sm and f"/s/{b['slug']}<" not in sm and f"/s/{i['slug']}<" not in sm
    assert "Disallow: /s/*/file/" in client.get("/_site/robots.txt").text


def test_website_manager(client, admin, monkeypatch):
    """Versions, backup, search text, page-open counts, contact form, domain check (the fetch is faked: nothing leaves the test), health."""
    MK = ("sitesVersions", "sitesDomains", "sitesSeo", "sitesAnalytics", "sitesForms")
    put(client, admin, **{k: True for k in KEYS + MK})
    h = _riya(client)
    s = client.post("/me/sites", json={**RES, "kind": "business", "title": "Kavi Bakery"}, headers=h).json()
    client.put(f"/me/sites/{s['id']}", json={**RES, "kind": "business", "title": "Kavi Bakery 2"}, headers=h)
    v = client.get(f"/me/sites/{s['id']}/versions", headers=h).json()["versions"]
    assert v[0]["title"] == "Kavi Bakery"
    assert client.post(f"/me/sites/{s['id']}/versions/0/restore", headers=h).json()["title"] == "Kavi Bakery"
    bk = client.get(f"/me/sites/{s['id']}/backup", headers=h).json()
    assert client.post(f"/me/sites/{s['id']}/backup", json={"data": {**bk, "title": "From backup"}}, headers=h).json()["title"] == "From backup"
    assert client.post(f"/me/sites/{s['id']}/backup", json={"data": {**bk, "kind": "card"}}, headers=h).status_code == 400
    client.put(f"/me/sites/{s['id']}/seo", json={"title": "Best cakes in Salem", "description": "Fresh every morning"}, headers=h)
    client.post(f"/me/sites/{s['id']}/publish", headers=h)
    page = client.get(f"/_site/s/{s['slug']}").text
    assert "Best cakes in Salem" in page and "Write to us" in page
    assert client.get(f"/me/sites/{s['id']}/stats", headers=h).json()["opens"] >= 1
    assert client.post(f"/_site/s/{s['slug']}/form", json={"name": "Ravi", "contact": "98000 00000", "message": "Cake for Sunday?"}).status_code == 200
    assert client.get(f"/me/sites/{s['id']}/forms", headers=h).json()["answers"][0]["name"] == "Ravi"
    d = client.put(f"/me/sites/{s['id']}/domain", json={"domain": "www.kavibakery.in"}, headers=h).json()
    from app import link_preview as LP
    monkeypatch.setattr(LP, "fetch", lambda db, url, **k: {"body": d["token"].encode(), "type": "text/plain"})
    assert client.post(f"/me/sites/{s['id']}/domain/check", headers=h).json()["state"] == "verified"
    monkeypatch.setattr(LP, "fetch", lambda db, url, **k: {"body": b"wrong", "type": "text/plain"})
    assert client.post(f"/me/sites/{s['id']}/domain/check", headers=h).json()["state"] == "waiting"
    assert any(x["domain"] == "www.kavibakery.in" for x in client.get("/admin/sites/domains", headers=admin).json()["domains"])
    assert client.put(f"/me/sites/{s['id']}/domain", json={"domain": "x.loopvib.app"}, headers=h).status_code == 400
    assert "checks" in client.get(f"/me/sites/{s['id']}/health", headers=h).json()
    put(client, admin, sitesForms=False)
    assert "Write to us" not in client.get(f"/_site/s/{s['slug']}").text
    assert client.post(f"/_site/s/{s['slug']}/form", json={"name": "A", "contact": "abc"}).status_code == 404


def _kept(sid, slug):
    with SessionLocal() as db:
        return {ns for ns in ("site", "siteversions", "siteforms", "sitestats") if db.get(M.KV, (ns, sid)) is not None} | ({"siteslug"} if db.get(M.KV, ("siteslug", slug)) is not None else set())


def test_a_site_goes_with_its_maker(client, admin, monkeypatch):
    """27 Dec (vibeloop11): a site is public only while its maker is here; a deleted site and an erased account leave nothing of it behind."""
    monkeypatch.setenv("SITE_INDEX", "1")
    put(client, admin, **{k: True for k in (*KEYS, "sitesAnalytics")})
    h = _riya(client)
    a = client.post("/me/sites", json={**RES, "search": True}, headers=h).json()
    b = client.post("/me/sites", json={"kind": "bio", "title": "Meena links", "fields": {}, "search": True}, headers=h).json()
    for x in (a, b):
        client.post(f"/me/sites/{x['id']}/publish", headers=h)
        assert client.put(f"/me/sites/{x['id']}", json={"kind": x["kind"], "title": x["title"], "fields": {"tagline": "hello"}, "search": True}, headers=h).status_code == 200   # keeps an earlier version
        assert client.get(f"/_site/s/{x['slug']}").status_code == 200                                                              # and one visit is counted
    assert {"site", "siteversions", "sitestats", "siteslug"} <= _kept(a["id"], a["slug"])
    # deleting one site takes its versions, counts and address too
    assert client.delete(f"/me/sites/{b['id']}", headers=h).json() == {"ok": True}
    assert _kept(b["id"], b["slug"]) == set() and client.get(f"/_site/s/{b['slug']}").status_code == 404
    assert f"/s/{a['slug']}<" in client.get("/_site/sitemap.xml").text
    # the maker asked to close the account: the page is gone at once and search engines are not sent to it
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.settings = {**(u.settings or {}), "deleteAt": M.now_ms() + 86_400_000}; db.commit()
    from app.cache import cache
    cache.clear()
    assert client.get(f"/_site/s/{a['slug']}").status_code == 404
    assert f"/s/{a['slug']}<" not in client.get("/_site/sitemap.xml").text
    # the account is erased: nothing of the site stays, and running it again is harmless
    from app import erase_extra as E
    with SessionLocal() as db:
        assert "loopvib sites" not in E.run(db, "usr_riya"); db.commit()
    assert _kept(a["id"], a["slug"]) == set()
    with SessionLocal() as db:
        assert db.get(M.KV, ("sites", "usr_riya")) is None
        from app import sites as SI
        SI.erase(db, "usr_riya"); db.commit()


def test_public_site_colours_read(client, admin):
    """27 Dec (vibeloop11): text on the look's accent is white on a deep colour and dark on a light one; the site's dark mode stays inside the
    site box (the page frame keeps its colours); the site's nav rules do not reach the frame's nav."""
    from app import sites as SI
    assert SI.on_accent("#2a62f0") == "#fff" and SI.on_accent("#ffb21e") == "#141634" and SI.on_accent("bad") == "#fff"
    put(client, admin, **{k: True for k in KEYS})
    h = _riya(client)
    s = client.post("/me/sites", json=RES, headers=h).json()
    client.post(f"/me/sites/{s['id']}/publish", headers=h)
    html = client.get(f"/_site/s/{s['slug']}").text
    assert "--at:#fff" in html and "color:var(--at)" in html and '<div class="lvsite">' in html and ".lvsite nav{" in html and "}nav{display:flex;gap:14px;padding:12px 20px" not in html      # the site's nav rule no longer reaches the frame's nav
    assert "prefers-color-scheme:dark){.lvsite{" in html and 'opacity:.7;font-size:13px">Made with' not in html and ".lvsite>footer{" in html
