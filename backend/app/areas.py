"""Areas of the app the admin opens and closes (owner's design, step 67, 26 Dec). Admin > Screen switches, the first card.

It grows what is there and is no second list: one key `areas` {shop: false} in the same settings layers as `screens`, so who may change it, the second
person, the history and the way back are those of every setting; a set time is a schedule named "area:<id>" (feature_schedule.py). A closed area
  * closes its pages: they are given to the app as `screens.<Page>: false`, so also the app people already have shows "turned off" and hides the buttons;
  * is refused by the server (403, code area_closed) for whoever it is closed for, within CHECK_SEC seconds.
What is under way is never cut off: orders, rides, bookings, bills, refunds, a report or an emergency stay open to finish; only a NEW one is refused.
Safe can't be closed, and three areas have to stay open. Names, pages and addresses: data/areas.json (tests/test_areas.py keeps the pages equal to the app's)."""
import json
import re
import time
from pathlib import Path
from fastapi import APIRouter, Depends
from .perms import perm

router = APIRouter(tags=["config"])

AREAS: dict[str, dict] = json.loads((Path(__file__).parent / "data" / "areas.json").read_text())
ALWAYS, LEAST, CHECK_SEC, SCHEDULE = ("safe",), 3, 15, "area:"
_ROUTES = tuple((p, k) for k, a in AREAS.items() for p in a["routes"])
# A whole word anywhere in the address: something already under way, money, or safety.
_FINISH = re.compile(r"(^|[/-])(orders?|bookings?|bills?|invoices?|receipts?|refunds?|cases?|pay|paid|wallet|parcels?|rides?|trips?|tickets?|sends|requests?|applications|applied|jobs|drivers?|tips|webhook|billing|safety|sos|emergency|reports?|block|delete|export|cancel|leave)(?=[/-]|$)", re.I)
_NEW = re.compile(r"/(orders?|bookings?|rides?|trips?|parcels?|sends|requests?|jobs|applications|apply|checkout)$", re.I)


def area_of(path: str) -> str | None:
    return next((k for p, k in _ROUTES if path == p or path.startswith(p + "/")), None)


def refused(method: str, path: str) -> str | None:
    """The area whose being closed refuses this address, else None."""
    k = area_of(path)
    if not k or method == "OPTIONS": return None
    path = path.rstrip("/")
    return k if (method == "POST" and _NEW.search(path)) or not _FINISH.search(path) else None


def validate(override: dict, merged: dict | None = None) -> str | None:
    a = override.get("areas")
    if a is None: return None
    if not isinstance(a, dict) or any(k not in AREAS or not isinstance(v, bool) for k, v in a.items()): return f"areas has true/false for: {', '.join(AREAS)}"
    if any(a.get(k) is False for k in ALWAYS): return "Safe can't be closed: help, blocks and people's rights are always there"
    if sum(v is not False for v in {**dict.fromkeys(AREAS, True), **(merged or {}), **a}.values()) < LEAST: return "Three parts have to stay open"
    return None


def closed(cfg: dict) -> list[str]:
    a = cfg.get("areas") or {}
    return [k for k in AREAS if a.get(k) is False and k not in ALWAYS] if isinstance(a, dict) else []


def close_pages(cfg: dict) -> dict:
    """The pages of a closed area are off, whatever their own switch says."""
    off = closed(cfg)
    return {**cfg, "areas": {k: k not in off for k in AREAS}, "screens": {**(cfg.get("screens") or {}), **{p: False for k in off for p in AREAS[k]["pages"]}}}


_cache = {"at": -1e9, "on": False}


def _any_closed() -> bool:
    """Is an area closed for anybody (any layer or schedule)? No question to the database for each request."""
    if time.monotonic() - _cache["at"] < CHECK_SEC: return _cache["on"]
    from . import config_resolver as R, feature_schedule as FS, planned_work as PW
    from .db import SessionLocal
    db = SessionLocal()
    try: _cache["on"] = any(closed(v) for v in R.layers(db).values() if isinstance(v, dict)) or any(str(s.get("feature")).startswith(SCHEDULE) for s in FS.items(db)) or any(str(w.get("what")).startswith(SCHEDULE) for w in PW.items(db))
    except Exception: pass      # the last answer stands
    finally: db.close()
    _cache["at"] = time.monotonic(); return _cache["on"]


def _closed_for(authorization: str, area: str) -> bool:
    from . import config_resolver as R, models as M
    from .db import SessionLocal
    from .security import decode_access
    db = SessionLocal()
    try:
        u = None
        if authorization.lower().startswith("bearer "):
            try: u = db.get(M.User, decode_access(authorization[7:].strip()).get("sub"))
            except Exception: u = None      # who this is, the address itself decides
        return area in closed(R.resolve(db, u))
    finally: db.close()


class AreasMiddleware:
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        from .route_path import route_path
        if scope["type"] == "http" and (k := refused(scope["method"], route_path(scope))):
            from starlette.concurrency import run_in_threadpool
            auth = dict(scope.get("headers") or []).get(b"authorization", b"").decode("latin-1")
            if await run_in_threadpool(_any_closed) and await run_in_threadpool(_closed_for, auth, k):
                from fastapi.responses import JSONResponse
                await JSONResponse({"detail": f"{AREAS[k]['name']} is not open yet", "code": "area_closed", "area": k}, status_code=403, headers={"X-Error-Code": "area_closed"})(scope, receive, send)
                return
        await self.app(scope, receive, send)


@router.get("/admin/areas")
def admin_areas(a=Depends(perm("config.read"))):
    """The areas, their pages, and which can't be closed. The switches themselves are the `areas` key of the settings layers."""
    return {"items": [{"id": k, "name": v["name"], "note": v["note"], "pages": v["pages"], "always": k in ALWAYS} for k, v in AREAS.items()], "least": LEAST}
