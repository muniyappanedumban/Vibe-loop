"""app-config capabilities come from the real routes."""
from fastapi import APIRouter, FastAPI
from app.main import app
from app.routes_config import capabilities


def make(add):
    a = FastAPI(); add(a); return capabilities(a)


def test_missing_route_is_false(): assert make(lambda a: None) == {"deactivate": False}
def test_route_on_the_app():
    assert make(lambda a: a.post("/me/deactivate")(lambda: 1)) == {"deactivate": True}
def test_route_in_an_included_router():
    r = APIRouter(); r.post("/me/deactivate")(lambda: 1); assert make(lambda a: a.include_router(r)) == {"deactivate": True}
def test_another_method_or_path_does_not_count():
    assert make(lambda a: a.get("/me/deactivate")(lambda: 1)) == {"deactivate": False}
    assert make(lambda a: a.post("/me/deactivate/x")(lambda: 1)) == {"deactivate": False}


def test_this_server_tells_the_truth():
    """True exactly when the module that owns the route is in this tree."""
    import importlib.util
    assert capabilities(app)["deactivate"] is (importlib.util.find_spec("app.routes_deactivate") is not None)


def test_in_app_config_and_not_admin_editable(client, admin):
    want = capabilities(app); base = client.get("/admin/config/layers", headers=admin).json().get("base") or {}
    client.put("/admin/config/base", headers=admin, json={**base, "capabilities": {"deactivate": not want["deactivate"]}})
    assert client.get("/app-config").json()["capabilities"] == want
