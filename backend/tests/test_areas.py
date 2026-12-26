"""Areas of the app (step 67): one switch closes the pages in the app and the addresses on the server; what is under way can be finished."""
import re
from pathlib import Path
from app import areas as A, models as M
from app.screen_rules import ESSENTIAL
ADMIN = Path(__file__).parents[2] / "admin/src/appScreens.ts"


def _set(client, admin, v): 
    A._cache["at"] = -1e9
    was = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    r = client.put("/admin/config/base", headers=admin, json={**{k: x for k, x in was.items() if k != "areas"}, **({"areas": v} if v else {})}); A._cache["at"] = -1e9
    return r


def test_pages_are_real_once_and_never_essential():
    if ADMIN.exists():
        app = set(re.findall(r"'([A-Za-z0-9]+)'", ADMIN.read_text())); assert not [p for a in A.AREAS.values() for p in a["pages"] if p not in app]
    every = [p for a in A.AREAS.values() for p in a["pages"]]
    assert len(every) == len(set(every)) and not set(every) & ESSENTIAL


def test_what_is_refused():
    no = [("GET", "/shop/products"), ("POST", "/shop/checkout"), ("POST", "/shop/orders"), ("POST", "/lift/rides"), ("GET", "/games/registry"), ("GET", "/travel/browse"), ("POST", "/jobs/12/apply")]
    ok = [("GET", "/shop/orders"), ("POST", "/shop/orders/7/cancel"), ("GET", "/shop/cases/3"), ("POST", "/lift/rides/7/sos"), ("GET", "/lift/trips"), ("GET", "/travel/emergency"), ("GET", "/business/invoices/2"),
          ("GET", "/shopping"), ("GET", "/posts"), ("GET", "/admin/shop"), ("OPTIONS", "/shop/products")]
    assert [x for x in no if not A.refused(*x)] == [] and [x for x in ok if A.refused(*x)] == []


def test_close_and_open(client, admin, riya):
    first = client.get("/shop/home", headers=riya)
    assert first.headers.get("x-error-code") != "area_closed" and client.get("/app-config", headers=riya).json()["areas"]["shop"] is True
    assert client.get("/admin/areas", headers=riya).status_code == 403
    assert {a["id"] for a in client.get("/admin/areas", headers=admin).json()["items"] if a["always"]} == {"safe"}
    for bad in ({"safe": False}, {"nothing": False}, {"shop": 1}, {k: False for k in A.AREAS if k not in ("safe", "go")}): assert _set(client, admin, bad).status_code >= 400, bad
    try:
        r = _set(client, admin, {"shop": False}); assert r.status_code == 200, r.text
        cfg = client.get("/app-config", headers=riya).json()
        assert cfg["areas"]["shop"] is False and cfg["screens"]["ShopHome"] is False and cfg["screens"].get("ShopOrders") is not False and cfg["screens"].get("LiftGo") is not False
        for h in (riya, {}):
            r = client.get("/shop/home", headers=h); assert (r.status_code, r.headers.get("x-error-code")) == (403, "area_closed"), r.text
        assert client.get("/shop/orders", headers=riya).headers.get("x-error-code") != "area_closed"
    finally: assert _set(client, admin, None).status_code == 200
    again = client.get("/shop/home", headers=riya); assert again.status_code == first.status_code
    assert client.get("/app-config", headers=riya).json()["screens"].get("ShopHome") is not False


def test_closed_for_a_time(client, admin, riya):
    now, h = M.now_ms(), 3_600_000
    row = lambda f: [{"key": "part", "feature": f, "on": False, "startAt": now - h, "endAt": now + h}]
    was = client.get("/admin/feature-schedules", headers=admin).json()
    assert client.put("/admin/feature-schedules", headers=admin, json=row("area:safe")).status_code == 400
    try:
        r = client.put("/admin/feature-schedules", headers=admin, json=row("area:play")); assert r.status_code == 200, r.text
        A._cache["at"] = -1e9
        assert client.get("/app-config", headers=riya).json()["areas"]["play"] is False
        assert client.get("/games/registry", headers=riya).headers.get("x-error-code") == "area_closed"
    finally: client.put("/admin/feature-schedules", headers=admin, json=was); A._cache["at"] = -1e9
    assert client.get("/games/registry", headers=riya).headers.get("x-error-code") != "area_closed"
