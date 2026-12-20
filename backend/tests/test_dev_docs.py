"""Developer page (devDocs, OFF): OFF = 404; ON lists only real public API routes and the webhook events, never admin routes."""
from app.cache import cache
from app.config_resolver import BASE


def test_dev_docs(client, monkeypatch):
    assert client.get("/developers").status_code == 404
    monkeypatch.setitem(BASE["features"], "devDocs", True); cache.clear()
    r = client.get("/developers"); t = r.text
    assert r.status_code == 200 and "/business-api/messages" in t and "lead.created" in t and "/admin/" not in t and 'lang="en-IN"' in t
