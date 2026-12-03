"""Permissions, switches and limits are decided by the path the routes are chosen by. With a root_path that is neither request.url.path nor scope["path"]. On the locked Starlette a forged Host
didn't change request.url.path: the Host cases are hardening, for a version where it might."""
import ast, pathlib
import pytest
from starlette.requests import Request
from app import perms, staff_security
from app.route_path import route_path

def scope(path, method="GET", host=b"api.example.test", **k): return {"type": "http", "method": method, "path": path, "query_string": b"", "headers": [(b"host", host)], "scheme": "https", "server": ("api", 443), "root_path": "", **k}

@pytest.mark.parametrize("path", ["/admin/users/x", "/admin/users/a?b", "/admin/users/a#b", "/admin/users/a/b", "//admin/x", "/admin/a\\b", "/admin/a\nb", "/"])
@pytest.mark.parametrize("host", [b"api.example.test", b"x/posts?", b"x/posts#", b"user@x", b"", b"[::1", b"x:99999999"])
def test_it_is_the_path_of_the_route(path, host): assert route_path(scope(path, host=host)) == path
@pytest.mark.parametrize("k,path,want", [({"root_path": "/api"}, "/api/admin/x", "/admin/x"), ({"root_path": "/api/"}, "/api/admin/x", "/api/admin/x"), ({"root_path": "/a/"}, "/a//admin/x", "/admin/x"), ({"root_path": "/"}, "//admin/x", "/admin/x"), ({"root_path": "/api"}, "/api", "/"), ({"root_path": "/api"}, "/apiadmin/x", "/apiadmin/x"),
                                         ({"root_path": "/api"}, "/admin/x", "/admin/x"), ({"root_path": "/"}, "/admin/x", "/admin/x"), ({"root_path": "/admin", "app_root_path": ""}, "/admin/x", "/admin/x"),
                                         ({"root_path": "/api/admin", "app_root_path": "/api"}, "/api/admin/x", "/admin/x")])
def test_a_proxys_prefix_goes_and_a_mounts_stays(k, path, want): assert route_path(scope(path, **k)) == want
def test_without_root_path(): s = scope("/admin/x"); s.pop("root_path"); assert route_path(s) == "/admin/x"

@pytest.mark.parametrize("host", [b"api.example.test", b"x/posts?", b"x/posts#"])
@pytest.mark.parametrize("method,path,want", [("DELETE", "/admin/x/y", "delete"), ("POST", "/admin/payouts/p/decide", "approve"), ("POST", "/admin/payouts/p/decide/", "approve"), ("GET", "/admin/users/export", "export"), ("GET", "/admin/users", None)])
def test_the_action_of_a_staff_request(method, path, want, host): assert perms.action_of(Request(scope(path, method, host))) == want
@pytest.mark.parametrize("host", [b"api.example.test", b"x/posts?"])
def test_the_module_of_a_staff_request(host):
    for names, mod in ((staff_security.HUSH_AREAS, "hush"), (staff_security.GLOW_AREAS, "glow")):
        for p in names: assert staff_security._module_of(route_path(scope(f"/admin/{p}/x", host=host)), None) == mod, p
@pytest.mark.parametrize("host", ["testserver", "x/posts?", "x/posts#"])
def test_a_delete_in_the_admin_is_asked_about_whatever_the_host(client, admin, monkeypatch, host):
    """The guard itself: it must get past its path check. (Some servers refuse such a Host before the app: then it never gets here.)"""
    from app import stepup
    from fastapi import HTTPException
    monkeypatch.setattr(stepup, "_on", lambda db: True); monkeypatch.setattr(stepup, "fresh", lambda a: False)
    from app.db import SessionLocal
    with SessionLocal() as db, pytest.raises(HTTPException) as e: stepup.admin_delete_guard(Request(scope("/admin/promos/x", "DELETE", host.encode())), admin["Authorization"], "", db)
    assert e.value.status_code == 401 and e.value.detail["code"] == "step_up_required"
@pytest.mark.parametrize("host", [b"testserver", b"x/posts?"])
def test_the_businesss_need_is_set_by_the_route(host):
    """Run through the real middleware: what the route would ask for."""
    import asyncio
    from app import biz_access as B
    seen = []
    async def app(sc, receive, send):
        seen.append(B._need.get()); await send({"type": "http.response.start", "status": 200, "headers": []}); await send({"type": "http.response.body", "body": b""})
    async def receive(): return {"type": "http.request", "body": b"", "more_body": False}
    async def send(m): pass
    for path, method in (("/business/campaigns/c1", "POST"), ("/business/campaigns/c1/", "POST"), ("/business/not/known", "POST")):
        seen.clear(); asyncio.run(B.BusinessAccessMiddleware(app)(scope(path, method, host), receive, send))
        assert seen and seen[0][0] == B.need_for(method, path.rstrip("/")), path
    seen.clear(); asyncio.run(B.BusinessAccessMiddleware(app)(scope("/me", "GET", host), receive, send)); assert seen == [None]

ROOTS = ["", "/", "/a", "/a/", "/api", "/api/", "//", "api"]
PATHS = ["/", "//", "/admin/x", "//admin/x", "/a", "/a/", "/a//admin/x", "/a/admin/x", "/api/admin/x", "/api//admin/x", "/apiadmin/x", "/API/admin/x", "/a/a/admin/x", "/admin/x/"]
@pytest.mark.parametrize("root", ROOTS)
@pytest.mark.parametrize("path", PATHS)
def test_the_same_as_starlette_except_the_exact_root(root, path):
    from starlette._utils import get_route_path
    s = scope(path, root_path=root); assert route_path(s) == ("/" if root and path == root else get_route_path(s))

def call(app, sc):
    import asyncio
    out = []
    async def receive(): return {"type": "http.request", "body": b"", "more_body": False}
    async def send(m): out.append(m)
    asyncio.run(app(sc, receive, send)); return out[0]["status"]
@pytest.mark.parametrize("root", ROOTS)
@pytest.mark.parametrize("path", PATHS)
def test_in_a_real_app_the_check_and_the_route_see_the_same(root, path):
    """A middleware stands for the check, the router decides which route runs. The exact root runs none."""
    from starlette.applications import Starlette
    from starlette.responses import PlainTextResponse
    from starlette.routing import Route
    ran, seen = [], []
    def route(name):
        async def run(req): ran.append((name, "/" + req.path_params.get("rest", "admin/x"))); return PlainTextResponse("ok")
        return run
    inner = Starlette(routes=[Route("/admin/x", route("admin")), Route("/{rest:path}", route("other"))])
    async def app(sc, receive, send): seen.append(route_path(sc)); await inner(sc, receive, send)
    status = call(app, scope(path, root_path=root))
    if not root or path != root: assert status == 200 and ran == [("admin" if seen[0] == "/admin/x" else "other", seen[0])]
@pytest.mark.parametrize("root,path", [("", "/admin/x"), ("/api", "/api/admin/x"), ("/a/", "/a//admin/x")])
def test_in_a_mounted_app_the_whole_path_is_seen(root, path):
    from starlette.applications import Starlette
    from starlette.responses import PlainTextResponse
    from starlette.routing import Mount, Route
    seen = []
    async def run(req): seen.append(route_path(req.scope)); return PlainTextResponse("ok")
    assert call(Starlette(routes=[Mount("/admin", app=Starlette(routes=[Route("/x", run)]))]), scope(path, root_path=root)) == 200 and seen == ["/admin/x"]
@pytest.mark.parametrize("path,want", [("/api/admin/x", "/admin/x"), ("/admin/x", "/admin/x"), ("/api/sub/x", "/sub/x")])
def test_the_apps_own_root_path_and_a_mount_in_fastapi(path, want):
    """FastAPI sets its own root_path before its middleware: the middleware and the route see the same."""
    from fastapi import FastAPI, Request as Req
    seen = []; app, sub = FastAPI(root_path="/api"), FastAPI()
    class Check:
        def __init__(self, inner): self.inner = inner
        async def __call__(self, sc, receive, send): seen.append(route_path(sc)); await self.inner(sc, receive, send)
    app.add_middleware(Check)
    async def run(request: Req): seen.append(route_path(request.scope)); return {}
    app.get("/admin/x")(run); sub.get("/x")(run); app.mount("/sub", sub)
    assert call(app, scope(path)) == 200 and seen == [want, want]
def test_the_switches_see_the_route_behind_a_root_path(monkeypatch):
    """The feature switch, asked through its real middleware: refused before the route runs."""
    from app import flags_enforce as F
    asked = []; monkeypatch.setattr(F, "flags_for", lambda m, p: asked.append(p) or [])      # c530c2aa: every matching switch is asked (flags_for)
    async def app(sc, receive, send): await send({"type": "http.response.start", "status": 204, "headers": []})
    assert call(F.FeatureGateMiddleware(app), scope("/api/search/v2", root_path="/api")) == 204 and asked == ["/search/v2"]
def test_the_gates_see_it_too(monkeypatch):
    from app import middleware as MW
    asked = []; monkeypatch.setattr(MW, "_gates", lambda h, p, raw, m="GET": asked.append((p, raw)) or (503, "no", []))
    async def app(sc, receive, send): raise AssertionError("ran")
    assert call(MW.SecurityMiddleware(app), scope("/api/posts", root_path="/api")) == 503 and asked == [("/posts", "/posts")]

def test_nobody_decides_by_the_address_again():
    """Text: X.url.path, and scope["path"] or scope.get("path") outside route_path.py. Named are the ones that only write it down (logs, error reports, metrics). Not seen: either of them by another name."""
    import collections
    app = pathlib.Path(perms.__file__).parent; url, raw = [], collections.Counter()
    for p in sorted(app.rglob("*.py")):
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, ast.Attribute) and n.attr == "path" and isinstance(n.value, ast.Attribute) and n.value.attr == "url": url.append((p.name, n.lineno))
            if p.name == "route_path.py": continue
            of, key = (n.value, n.slice) if isinstance(n, ast.Subscript) else (n.func.value, n.args[0]) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get" and n.args else (None, None)
            if isinstance(key, ast.Constant) and key.value == "path" and getattr(of, "attr", getattr(of, "id", "")) == "scope": raw[p.name] += 1
    assert url == [] and raw == {"middleware.py": 2, "observability.py": 2, "api_version.py": 3}, (url, raw)   # api_version: the outermost /v1 prefix strip (Mac line), so every check below sees the plain path

def test_the_body_limit_behind_a_root_path(client):
    """Through the real app: a photo of 2 MB to /media is under the media cap, also when a proxy adds /api (it was measured against the 1 MB cap of other routes)."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app import middleware as MW
    body = b"x" * (MW.MAX_BODY + 1000); assert len(body) < MW.MEDIA_BODY
    r = TestClient(app, root_path="/api").post("/api/media", content=body, headers={"content-type": "application/octet-stream"})
    assert r.status_code != 413, r.text      # refused for its sign-in or its form, never for its size
    assert TestClient(app, root_path="/api").post("/api/posts", content=body, headers={"content-type": "application/json"}).status_code == 413      # and an ordinary route still has its cap
def test_the_timeout_exemption_behind_a_root_path():
    """A long upload or stream isn't cut by the request timeout, also behind /api."""
    import asyncio
    from app import middleware as MW
    async def slow(sc, receive, send):
        await asyncio.sleep(0.2); await send({"type": "http.response.start", "status": 200, "headers": []}); await send({"type": "http.response.body", "body": b""})
    assert call(MW.TimeoutMiddleware(slow, timeout=0.05), scope("/api/media/x.jpg", root_path="/api")) == 200
    assert call(MW.TimeoutMiddleware(slow, timeout=0.05), scope("/api/posts", root_path="/api")) == 504
