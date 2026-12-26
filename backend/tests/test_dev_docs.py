"""Developer page (devDocs, OFF): OFF = 404; ON lists only real public API routes and the webhook events, never admin routes."""
from app.cache import cache
from app.config_resolver import BASE


def test_dev_docs(client, monkeypatch):
    assert client.get("/developers").status_code == 404
    monkeypatch.setitem(BASE["features"], "devDocs", True); cache.clear()
    r = client.get("/developers"); t = r.text
    assert r.status_code == 200 and "/business-api/messages" in t and "lead.created" in t and "/admin/" not in t and 'lang="en-IN"' in t


def test_the_page_reads_only_the_public_routes():
    """The first reader waited 20 seconds while the list of the whole app was made; the page needs a few dozen lines of it."""
    import time
    from app import dev_docs
    from app.main import app
    was = app.openapi_schema; t = time.process_time(); got = dev_docs.routes(app)
    assert time.process_time() - t < 3 and app.openapi_schema is was
    assert got and got == sorted(got, key=lambda x: (x[1], x[0])) and all(p.startswith(dev_docs.PUBLIC) for _, p, _ in got)
    from app.route_index import addresses
    there = {a for r in app.routes for a in addresses(r) if str(a).startswith(dev_docs.PUBLIC)}; shown = {p for _, p, _ in got}
    assert "/business-api/messages" in shown and shown <= there and len(shown) >= len(there) * 0.8
