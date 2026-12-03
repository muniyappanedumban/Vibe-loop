"""app-config capabilities come from the real routes."""
from fastapi import APIRouter, FastAPI
from app.main import app
from app.routes_config import capabilities


def make(add):
    a = FastAPI(); add(a); return capabilities(a)


def test_missing_route_is_false(): assert make(lambda a: None) == {"deactivate": False, "chatPeek": False}
def test_route_on_the_app():
    assert make(lambda a: a.post("/me/deactivate")(lambda: 1)) == {"deactivate": True, "chatPeek": False}
def test_route_in_an_included_router():
    r = APIRouter(); r.post("/me/deactivate")(lambda: 1); assert make(lambda a: a.include_router(r)) == {"deactivate": True, "chatPeek": False}
def test_another_method_or_path_does_not_count():
    assert make(lambda a: a.get("/me/deactivate")(lambda: 1)) == {"deactivate": False, "chatPeek": False}
    assert make(lambda a: a.post("/me/deactivate/x")(lambda: 1)) == {"deactivate": False, "chatPeek": False}


def test_chat_peek_needs_the_parameter_not_just_the_route():
    def old(cid: str, limit: int = 100): return 1
    def new(cid: str, peek: bool = False): return 1
    url = "/conv/{cid}/messages"
    assert make(lambda a: a.get(url)(old))["chatPeek"] is False
    assert make(lambda a: a.get(url)(new))["chatPeek"] is True
    assert make(lambda a: a.post(url)(new))["chatPeek"] is False
    r = APIRouter(); r.get(url)(new); assert make(lambda a: a.include_router(r))["chatPeek"] is True


def test_this_server_tells_the_truth():
    """True exactly when the module that owns the route is in this tree."""
    import importlib.util
    assert capabilities(app)["deactivate"] is (importlib.util.find_spec("app.routes_deactivate") is not None)
    import inspect
    from app.routes_chat import get_messages
    assert capabilities(app)["chatPeek"] is ("peek" in inspect.signature(get_messages).parameters)


def test_in_app_config_and_not_admin_editable(client, admin):
    want = capabilities(app); base = client.get("/admin/config/layers", headers=admin).json().get("base") or {}
    client.put("/admin/config/base", headers=admin, json={**base, "capabilities": {k: not v for k, v in want.items()}})
    assert client.get("/app-config").json()["capabilities"] == want
