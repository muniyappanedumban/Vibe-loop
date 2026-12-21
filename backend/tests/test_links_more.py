"""vl9 22 Dec: link card look, read later, short links with opens, dead-link notice. All OFF by default."""
import hashlib
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_public_discover import put
from tests.conftest import login

pytestmark = pytest.mark.usefixtures("dated")
KEYS = ("linkCardStyle", "readLater", "shortLinks", "linkStats", "deadLinks")


def _riya(client):
    with SessionLocal() as db: em = db.get(M.User, "usr_riya").email
    return login(client, em)


def test_off_by_default(client, admin):
    from app.config_resolver import BASE
    assert not any(BASE["features"][k] for k in KEYS)
    put(client, admin, **{k: False for k in KEYS}); h = _riya(client)
    for path in ("/me/link-card", "/me/read-later", "/me/short-links", "/me/links/dead"): assert client.get(path, headers=h).status_code == 404


def test_links_when_on(client, admin):
    put(client, admin, **{k: True for k in KEYS}); h = _riya(client)
    assert client.put("/me/link-card", json={"style": "small"}, headers=h).json()["style"] == "small"
    assert client.get("/me/link-card", headers=h).json()["style"] == "small"
    client.post("/me/read-later", json={"url": "https://example.com/a"}, headers=h)
    assert client.get("/me/read-later", headers=h).json()["items"][0]["url"] == "https://example.com/a"
    client.delete("/me/read-later", params={"url": "https://example.com/a"}, headers=h)
    assert client.get("/me/read-later", headers=h).json()["items"] == []
    assert client.post("/me/read-later", json={"url": "http://127.0.0.1/x"}, headers=h).status_code >= 400
    s = client.post("/me/short-links", json={"url": "https://example.com/b"}, headers=h).json()
    r = client.get(s["path"], follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "https://example.com/b"
    assert client.get("/me/short-links", headers=h).json()["links"][0]["opens"] == 1
    put(client, admin, shortLinks=False)
    assert client.get(s["path"], follow_redirects=False).status_code == 404
    put(client, admin, shortLinks=True)
    with SessionLocal() as db:
        p = M.Post(author_id="usr_riya", text="see https://example.com/gone now", kind="text"); db.add(p); db.commit(); pid = p.id
        from app.link_preview import norm, NS
        db.merge(M.KV(ns=NS, key=hashlib.sha256(norm("https://example.com/gone").encode()).hexdigest()[:40], value={"error": "That page isn't there any more", "status": 422, "until": 0})); db.commit()
    assert {"post": pid, "url": "https://example.com/gone"} in client.get("/me/links/dead", headers=h).json()["links"]


def test_shop_price_off_by_default():
    from app import config_resolver as CR
    assert CR.BASE["features"].get("linkShopPrice") is False
