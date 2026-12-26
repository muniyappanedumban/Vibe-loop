"""Owner audit 20 Dec (A20-10-07): walk every RAJI route that changes something and prove none of them sets a price, a refund,
an ad's status or a payment, or deletes something that is not the asker's own RAJI item. Static: reads each route's own code."""
import inspect
import re

FORBIDDEN = re.compile(r"\.(price|price_paise|amount_paise|refund_paise)\s*=(?!=)|\brefund\(|\bmark_paid\(|\.status\s*=\s*[\"'](active|live|approved|paid|refunded)[\"']|M\.(Ad|AdCampaign|Payment|Payout|Refund)\b[^\n]*\.delete")
OWN_DELETE = re.compile(r"(user_id|owner_id|owner|uid)\s*==|\.user_id\s*!=|\bu\.id\b|\b(_one|_mine|_own|drop_reminder)\(db, u,")      # _one(db, u, …) reads under the asker's own key (rji_pictures)


def _raji_routes():
    from tests.test_scale_readiness import all_routes      # the one walker that also opens wrapped routers
    for path, r in all_routes():
        f = getattr(r, "endpoint", None); mod = getattr(f, "__module__", "") or ""
        if not re.search(r"\.(rji_|raji_|own_raji)", mod): continue
        if not ({"POST", "PUT", "PATCH", "DELETE"} & set(getattr(r, "methods", ()) or ())): continue
        if path.startswith("/admin/"): continue          # staff routes: perm-checked and audited elsewhere
        yield path, r, f


def test_raji_routes_exist():
    assert sum(1 for _ in _raji_routes()) > 20


def test_no_raji_route_sets_money_or_ad_status():
    bad = [f"{p} ({f.__module__}.{f.__name__})" for p, r, f in _raji_routes() if FORBIDDEN.search(inspect.getsource(f))]
    assert not bad, bad


def test_raji_deletes_are_the_askers_own():
    bad = [p for p, r, f in _raji_routes() if "DELETE" in r.methods and not OWN_DELETE.search(inspect.getsource(f))]
    assert not bad, bad
