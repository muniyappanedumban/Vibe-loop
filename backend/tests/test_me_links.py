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
    r = c.post("/posts", headers=h, json={"kind": "thought", "text": "link me"}); assert r.status_code == 200, r.text; return r.json()["id"]


def test_links_resolve_ours_only(client, riya):
    site = client.get("/app-config", headers=riya).json()["links"]["site"]
    pid = _post(client, riya)
    me = client.get("/me", headers=riya).json()
    assert client.get("/links/resolve", headers=riya, params={"url": f"{site}/p/{pid}"}).json() == {"route": "PostDetail", "params": {"id": pid}}
    assert client.get("/links/resolve", headers=riya, params={"url": f"vibeloop://p/{pid}"}).json()["route"] == "PostDetail"
    r = client.get("/links/resolve", headers=riya, params={"url": f"vibeloop://@{me['handle'].lstrip('@')}"}).json()
    assert r == {"route": "CreatorProfile", "params": {"id": me["id"]}}
    assert client.get("/links/resolve", headers=riya, params={"url": f"loopvib://p/{pid}"}).json()["route"] == "PostDetail"
    for bad in ("https://evil.example/p/" + pid, f"{site}/p/{pid}/../../admin", "javascript:alert(1)", f"{site}/settings", "vibeloop://p/nope-not-there"):
        assert client.get("/links/resolve", headers=riya, params={"url": bad}).status_code in (404, 422), bad


def test_links_resolve_hides_what_the_app_would_hide(client, riya):
    pid = _post(client, riya); site = client.get("/app-config", headers=riya).json()["links"]["site"]
    other = u(client, "u3"); me = client.get("/me", headers=riya).json(); rid = me["id"]
    link = f"vibeloop://@{me['handle'].lstrip('@')}"                       # the real handle (seed: @riya.makes), so the 404 below means something
    assert client.get("/links/resolve", headers=other, params={"url": link}).status_code == 200
    with SessionLocal() as db:
        p = db.get(M.Post, pid); p.hidden = True; db.commit()
    assert client.get("/links/resolve", headers=other, params={"url": f"{site}/p/{pid}"}).status_code == 404
    with SessionLocal() as db:
        db.get(M.User, rid).suspended = True; db.commit()
    assert client.get("/links/resolve", headers=other, params={"url": link}).status_code == 404


def test_links_resolve_hidden_account_and_default_port(client, riya):
    from app.v2common import PROFILE_DEFAULTS  # noqa: F401  (hidden lives in the profile)
    site = client.get("/app-config", headers=riya).json()["links"]["site"]; pid = _post(client, riya)
    if site.startswith("https://") and ":" not in site[8:].split("/")[0]:
        host, _, rest = site[8:].partition("/")
        assert client.get("/links/resolve", headers=riya, params={"url": f"https://{host}:443/{rest + '/' if rest else ''}p/{pid}"}).status_code == 200
    me = client.get("/me", headers=riya).json(); rid = me["id"]; link = f"vibeloop://@{me['handle'].lstrip('@')}"
    stranger = u(client, "u2")   # a seeded person who is not riya's friend (seed: riya is friends with u1, u3, u4, u6)
    assert client.get("/links/resolve", headers=stranger, params={"url": link}).status_code == 200            # before: found
    with SessionLocal() as db:
        x = db.get(M.User, rid); x.profile = {**(x.profile or {}), "hidden": True}; db.commit()
    assert client.get("/links/resolve", headers=stranger, params={"url": link}).status_code == 404             # hidden: not to a stranger
    assert client.get("/links/resolve", headers=riya, params={"url": link}).status_code == 200                 # yourself
    assert client.get("/links/resolve", headers=u(client, "u3"), params={"url": link}).status_code == 200      # a friend
