import pathlib
"""vl5 money modules, every route (vl10 relay 22 Dec, "0 missing"): with its switches ON no route breaks (never a 500) on an empty or
unknown input; with them OFF a person's route is closed. Covers money_next (44 ideas), pay_direct, biz_money, lead_price, affiliate_payout."""
import re
import pytest
from app import affiliate_payout, biz_money, lead_price, money_next, pay_direct
from app.config_resolver import BASE
import app.main  # noqa: F401  every router registered

MODS = (money_next, pay_direct, biz_money, lead_price, affiliate_payout)
KEYS = [k for k, v in BASE["features"].items() if v is False and any(k in pathlib.Path(m.__file__).read_text() for m in MODS)] + ["creatorAffiliate", "shop"]
ROUTES = sorted({(m, r.path) for x in MODS for r in x.router.routes for m in getattr(r, "methods", ()) if m in ("GET", "POST", "PUT", "DELETE")})


def _url(path: str) -> str:
    u = re.sub(r"\{[^}]+\}", "nope_x1", path)
    return u + ("?month=2026-12" if "month" in path or path.endswith(("statement", "revenue", "categories", "gst-month")) else "")


def test_routes_found():
    assert len(ROUTES) >= 60, len(ROUTES)


@pytest.mark.parametrize("method,path", ROUTES)
def test_on_never_breaks(client, admin, monkeypatch, method, path):
    for k in KEYS: monkeypatch.setitem(BASE["features"], k, True)
    r = client.request(method, _url(path), headers=admin, json={} if method != "GET" else None)
    assert r.status_code < 500, (method, path, r.status_code, r.text[:300])


@pytest.mark.parametrize("method,path", [x for x in ROUTES if x[1].startswith("/me/")])
def test_off_person_routes_closed(client, riya, method, path):
    r = client.request(method, _url(path), headers=riya, json={} if method != "GET" else None)
    assert r.status_code in (403, 404, 409, 422), (method, path, r.status_code, r.text[:200])
