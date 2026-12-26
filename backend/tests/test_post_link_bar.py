"""Owner 21 Dec (next phase): a website on an ordinary post (features.postLinks, OFF), checked like link posts."""
from app.config_resolver import BASE


def _post(client, h, link):
    return client.post("/posts", headers=h, json={"kind": "thought", "text": "Our new menu", "link": link})


def test_link_ignored_while_off(client, riya):
    r = _post(client, riya, "https://example.com/menu")
    assert r.status_code == 200 and "link" not in (r.json().get("canvas") or {})


def test_link_on_post_checked(client, riya, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "postLinks", True)
    ok = _post(client, riya, "https://www.example.com/menu").json()
    assert ok["canvas"]["link"] == {"url": "https://www.example.com/menu", "domain": "example.com"}
    for bad in ("http://example.com", "https://127.0.0.1/x", "https://user:pw@example.com", "javascript:alert(1)"):
        assert _post(client, riya, bad).status_code == 400, bad
    client.put("/admin/post-links/blocked", headers=admin, json={"domains": ["bad.example"]})
    assert _post(client, riya, "https://cdn.bad.example/p").status_code == 400
