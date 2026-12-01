"""/me/media-prefs (Vibe Lite) and /links/resolve: the two routes the app called with no server route (vibeloop6 api_map)."""
from tests.conftest import login
from app.db import SessionLocal
from app import models as M

def u(c, i): return login(c, f"{i}@demo.vibeloop.app")
def lite(c, admin, on): r = c.put("/admin/config/base", headers=admin, json={"features": {"vibeLite": on}}); assert r.status_code == 200, r.text


def test_media_prefs_off_by_default_then_saved_and_validated(client, riya, admin):
    assert client.get("/me/media-prefs", headers=riya).status_code == 404
    assert client.put("/me/media-prefs", headers=riya, json={"autoplay": "never"}).status_code == 404
    lite(client, admin, True)
    assert client.get("/me/media-prefs", headers=riya).json() == {"autoplay": "always"}
    assert client.put("/me/media-prefs", headers=riya, json={"autoplay": "never"}).json() == {"autoplay": "never"}
    assert client.get("/me/media-prefs", headers=riya).json()["autoplay"] == "never"
    assert client.put("/me/media-prefs", headers=riya, json={"autoplay": "sometimes"}).status_code == 422
    assert client.put("/me/media-prefs", headers=riya, json={"autoplay": "wifi", "evil": 1}).status_code == 422
    lite(client, admin, False)          # admin turns Lite off: the app puts the person's own choice back, which must work
    assert client.put("/me/media-prefs", headers=riya, json={"autoplay": "wifi"}).status_code == 200


def _post(c, h):
    r = c.post("/posts", headers=h, json={"text": "link me"}); assert r.status_code == 200, r.text; return r.json()["id"]


def test_links_resolve_ours_only(client, riya):
    site = client.get("/app-config", headers=riya).json()["links"]["site"]
    pid = _post(client, riya)
    me = client.get("/me", headers=riya).json()
    assert client.get("/links/resolve", headers=riya, params={"url": f"{site}/p/{pid}"}).json() == {"route": "PostDetail", "params": {"id": pid}}
    assert client.get("/links/resolve", headers=riya, params={"url": f"vibeloop://p/{pid}"}).json()["route"] == "PostDetail"
    r = client.get("/links/resolve", headers=riya, params={"url": f"vibeloop://@{me['handle'].lstrip('@')}"}).json()
    assert r == {"route": "CreatorProfile", "params": {"id": me["id"]}}
    for bad in ("https://evil.example/p/" + pid, f"{site}/p/{pid}/../../admin", "javascript:alert(1)", f"{site}/settings", "vibeloop://p/nope-not-there"):
        assert client.get("/links/resolve", headers=riya, params={"url": bad}).status_code in (404, 422), bad


def test_links_resolve_hides_what_the_app_would_hide(client, riya):
    pid = _post(client, riya); site = client.get("/app-config", headers=riya).json()["links"]["site"]
    other = u(client, "u3"); rid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        p = db.get(M.Post, pid); p.hidden = True; db.commit()
    assert client.get("/links/resolve", headers=other, params={"url": f"{site}/p/{pid}"}).status_code == 404
    with SessionLocal() as db:
        db.get(M.User, rid).suspended = True; db.commit()
    assert client.get("/links/resolve", headers=other, params={"url": f"vibeloop://@riya"}).status_code == 404
