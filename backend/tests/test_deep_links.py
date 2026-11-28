"""§18 universal share + deep links: canonical public URLs, resolve to app routes, private/hidden never leak, foreign hosts refused."""
import os
from app.db import SessionLocal
from app import models as M

SITE = "https://www-staging.vibeloop.dendoadd.in"


def _site(monkeypatch): monkeypatch.setenv("SITE_URL", SITE)

def _public_post(client, riya):
    return client.post("/posts", json={"kind": "thought", "text": "share me"}, headers=riya).json()["id"]


def test_share_post_and_profile_give_canonical_urls(client, riya, monkeypatch):
    _site(monkeypatch); pid = _public_post(client, riya)
    r = client.post("/share", json={"kind": "post", "id": pid}); assert r.status_code == 200
    assert r.json()["url"] == f"{SITE}/p/{pid}"
    r = client.post("/share", json={"kind": "profile", "id": "usr_riya"}).json()
    assert r["url"].startswith(f"{SITE}/@") and "VibeLoop" in r["text"]


def test_resolve_round_trip(client, riya, monkeypatch):
    _site(monkeypatch); pid = _public_post(client, riya)
    url = client.post("/share", json={"kind": "post", "id": pid}).json()["url"]
    assert client.get("/links/resolve", params={"url": url}).json() == {"route": "PostDetail", "params": {"id": pid}}
    purl = client.post("/share", json={"kind": "profile", "id": "usr_riya"}).json()["url"]
    assert client.get("/links/resolve", params={"url": purl}).json() == {"route": "CreatorProfile", "params": {"id": "usr_riya"}}
    assert client.get("/links/resolve", params={"url": f"vibeloop://p/{pid}"}).json()["route"] == "PostDetail"


def test_hidden_and_private_never_leak(client, riya, monkeypatch):
    _site(monkeypatch); pid = _public_post(client, riya)
    db = SessionLocal(); p = db.get(M.Post, pid); p.hidden = True; db.commit(); db.close()
    assert client.post("/share", json={"kind": "post", "id": pid}).status_code == 403
    a = client.get("/links/resolve", params={"url": f"{SITE}/p/{pid}"}); b = client.get("/links/resolve", params={"url": f"{SITE}/p/nope123"})
    assert a.status_code == b.status_code == 404 and a.json() == b.json()   # hidden looks exactly like missing
    db = SessionLocal(); u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "teen": True}; db.commit(); h = u.handle.lstrip("@"); db.close()
    assert client.post("/share", json={"kind": "profile", "id": "usr_riya"}).status_code == 403
    assert client.get("/links/resolve", params={"url": f"{SITE}/@{h}"}).status_code == 404


def test_foreign_hosts_and_bad_input_refused(client, riya, monkeypatch):
    _site(monkeypatch); pid = _public_post(client, riya)
    for bad in (f"https://evil.example/p/{pid}", f"http://www-staging.vibeloop.dendoadd.in/p/{pid}", f"{SITE}/admin", f"{SITE}/p/../x", "javascript:alert(1)", f"{SITE}/@a%2Fb"):
        assert client.get("/links/resolve", params={"url": bad}).status_code == 404, bad
    monkeypatch.setenv("SHARE_HOSTS", "evil.example")
    assert client.get("/links/resolve", params={"url": f"https://evil.example/p/{pid}"}).status_code == 200   # only when explicitly listed
    assert client.post("/share", json={"kind": "story", "id": pid}).status_code == 422


def test_aasa_empty_unless_configured(client, monkeypatch):
    assert client.get("/_site/.well-known/apple-app-site-association").json() == {"applinks": {"details": []}}
    monkeypatch.setenv("IOS_APP_IDS", "ABCDE12345.app.vibeloop.mobile")
    d = client.get("/_site/.well-known/apple-app-site-association").json()["applinks"]["details"][0]
    assert d["appIDs"] == ["ABCDE12345.app.vibeloop.mobile"]


def test_spoofed_host_header_never_used(client, riya, monkeypatch):
    """Security review (vibeloop6): links come from SITE_URL only, never from the request's Host header."""
    pid = _public_post(client, riya)
    monkeypatch.delenv("SITE_URL", raising=False); monkeypatch.setenv("ENV", "dev")   # staging runs ENV=dev: still no fallback
    assert client.post("/share", json={"kind": "post", "id": pid}, headers={"Host": "evil.example"}).status_code == 503
    assert client.get("/links/resolve", params={"url": f"https://evil.example/p/{pid}"}, headers={"Host": "evil.example"}).status_code == 503
    _site(monkeypatch)
    r = client.post("/share", json={"kind": "post", "id": pid}, headers={"Host": "evil.example"}).json()
    assert r["url"] == f"{SITE}/p/{pid}"
    assert client.get("/links/resolve", params={"url": f"https://evil.example/p/{pid}"}, headers={"Host": "evil.example"}).status_code == 404
    monkeypatch.setenv("SITE_URL", "http://insecure.example")   # a non-https SITE_URL is refused outside dev
    assert client.post("/share", json={"kind": "post", "id": pid}).status_code == 503


def test_resolve_is_rate_limited(client, monkeypatch):
    _site(monkeypatch)
    codes = [client.get("/links/resolve", params={"url": f"{SITE}/@nobody{i}"}).status_code for i in range(125)]
    assert codes[0] == 404 and codes[-1] == 429
