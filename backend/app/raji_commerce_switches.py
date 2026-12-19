"""Hush x RAJI commerce (owner 19 Dec): the five switches the 14-switch list was missing. All OFF.

The other nine already exist (rji, rajiBusiness, rajiMarketing, rjiMatchedAudience, rjiSupport, rjiVoice, rajiLinks,
rjiScheduling, rajiAhead). Limits by state, city, business and person, emergency holds and the audit log come from the
feature centre; RAJI's own usage caps from rji_limits. A route behind one of these calls feature_center.need(db, u, key),
so OFF also refuses the request on the server.
"""
from .config_resolver import BASE
from .feature_registry import META

from fastapi import HTTPException

KEYS = {"rajiShopping": "normal", "rajiJobs": "normal", "rajiSales": "normal", "rajiUpiOpen": "money", "rajiOrders": "normal"}
for _k, _s in KEYS.items():
    BASE["features"].setdefault(_k, False); META.setdefault(_k, ("rji", "vibeloop10", _s, ["rji", "rajiHush"] if _k in ("rajiShopping", "rajiJobs", "rajiOrders") else ["rji"]))


def raji_need(db, u, key: str) -> None:
    """Like feature_center.need, but answers 404 like every other RAJI route when the part is off (vl10, 19 Dec)."""
    from .feature_center import may
    if not may(db, u, key): raise HTTPException(404, "Not available")
