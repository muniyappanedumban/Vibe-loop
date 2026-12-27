"""A part that is switched off is turned on where it is met (owner, 24 Dec 2026).

A closed part answers 404 like a page that doesn't exist, so the admin panel could only say "it is off somewhere". Now an /admin answer that a switch
closed carries that switch's key in X-Switch-Off, and the panel shows the switch itself in that place.
  GET /admin/turn-on?keys=   the same for a list of switches in one answer; a key this server does not know is left out
  GET /admin/turn-on/{key}   its plain name, what comes on with it, and what still keeps it closed
  PUT /admin/turn-on/{key}   turns it on for everyone, with what it needs, in one save
Nothing is loosened: the save is save_layer, so the permission, money, identity and second-person rules of every settings change hold here too."""
import copy
from contextvars import ContextVar
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .route_path import route_path
from .security import audit

_seen: ContextVar[list | None] = ContextVar("switch_off_seen", default=None)
CLOSED = (403, 404, 409)
# Never brought on only because something else needs it: phones can't read sealed chats yet, so nobody could send anything (SwitchDesk ON_NOTE).
ALONE = {"sealed", "sealedOnly"}


def note_off(key: str) -> None:
    """realtime.feature answered OFF for this key while an admin request is running."""
    seen = _seen.get()
    if seen is not None: seen.append(key)


def is_on(cfg: dict, key: str) -> bool:
    """The same note for a route that reads the settings itself: cfg is resolve(db, ...)."""
    ok = cfg["features"].get(key) is True
    if not ok: note_off(key)
    return ok


class SwitchOffHeader:
    """The last switch that was asked and was OFF is the one that closed the route: nothing runs after the refusal."""
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not route_path(scope).startswith("/admin/"): return await self.app(scope, receive, send)
        seen: list = []; token = _seen.set(seen)
        async def out(msg):
            if msg["type"] == "http.response.start" and msg["status"] in CLOSED and seen:
                msg = {**msg, "headers": [*(msg.get("headers") or []), (b"x-switch-off", seen[-1].encode("ascii", "ignore"))]}
            await send(msg)
        try: await self.app(scope, receive, out)
        finally: _seen.reset(token)


STAFF = perm("config")
router = APIRouter()


def _now(db: Session) -> tuple:
    """What plan() reads, once for a whole list."""
    from . import feature_registry as FR
    from .config_resolver import resolve
    cfg = resolve(db, None, narrow=False); extra = {f"addons.{side}.{k}": v for side, box in (cfg.get("addons") or {}).items() if isinstance(box, dict) for k, v in box.items()}
    return {**extra, **cfg["features"]}, FR.holds(db), FR.modes(db)      # an add-on that a part needs (Chat Flame) is kept under addons, not under features

def plan(db: Session, key: str, now: tuple | None = None) -> dict:
    """What has to come on for this one to work: itself, its section's switches and everything it depends on, that is OFF now."""
    from . import feature_center as FC, feature_registry as FR
    if key not in FR._known(): raise HTTPException(404, "Unknown feature")
    f, hs, ms = now or _now(db); need: list[str] = []; todo = [key]
    while todo:
        k = todo.pop(0)
        if k in need or (k != key and f.get(k) is True): continue
        need.append(k); todo += [p for p in FR.parents(k) if p in f] + list(FR.META.get(k, ("", "", "", []))[3])
    name = lambda k: (FC.about(k).get("name") if k in FC.ids() else None) or k  # noqa: E731
    also = [k for k in need if k != key]; stop = None
    if bad := [k for k in also if k in ALONE]: stop = f"It needs {name(bad[0])}. Phones can't use that yet: with it on, nobody could send a message. Turn that on by itself only when the apps are ready."
    elif held := [k for k in need if k in hs]: stop = f"{name(held[0])} was stopped by hand for a {hs[held[0]].get('kind', 'safety')} reason. End that stop in Switch desk first."
    return {"key": key, "name": name(key), "purpose": (FC.about(key).get("purpose") or "") if key in FC.ids() else "", "on": f.get(key) is True, "also": [{"key": k, "name": name(k)} for k in also], "limited": [k for k in need if (ms.get(k) or {}).get("mode", "on") != "on"], "stop": stop, "all": need}


def _release(key: str) -> str | None:
    from . import first_release as F
    if F.no_payments() and key in (*F.MONEY, "earn"): return "Payments are closed on the server for the first store release, so this stays closed until that is lifted."
    if F.no_lifereel() and key == "lifeReel": return "LifeReel is closed on the server for the first store release."
    return None


def _look(p: dict) -> dict: return {k: p[k] for k in ("key", "name", "purpose", "on", "also", "stop")} | {"note": next((r for k in p["all"] if (r := _release(k))), None)}


@router.get("/admin/turn-on")
def look_many(keys: str = Query(max_length=6000), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from . import feature_registry as FR
    ask = list(dict.fromkeys(k for k in keys.split(",") if k)); known = FR._known(); now = _now(db)
    if len(ask) > 200: raise HTTPException(400, "Ask for 200 switches at most")
    return {"items": [_look(plan(db, k, now)) for k in ask if k in known]}


@router.get("/admin/turn-on/{key}")
def look(key: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return _look(plan(db, key))


@router.put("/admin/turn-on/{key}")
def turn_on(key: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from . import feature_registry as FR
    from .config_resolver import resolve
    from .routes_config import save_layer
    from .settings_guard import hold_settings
    hold_settings(db); p = plan(db, key)
    if p["stop"]: raise HTTPException(409, p["stop"])
    r = db.get(M.KV, ("config", "base"), populate_existing=True); base = copy.deepcopy(r.value) if r and isinstance(r.value, dict) else {}
    box = base.setdefault("features", {})
    for k in p["all"]:
        if k.startswith("addons.") and k not in FR._known(): _, side, name = k.split(".", 2); base.setdefault("addons", {}).setdefault(side, {})[name] = True
        else: box[k] = True
    for k in p["limited"]: FR._set_mode(db, k, "on", None, None, a, "Turned on from the page that needs it")
    audit(db, a.handle, "feature.switch", f"asked: {', '.join(p['all'])} on: from the page that needs it"[:300])
    done = save_layer(db, a, "base", base)
    if not (isinstance(done, dict) and done.get("ok")): return done      # waits for a second person (202)
    on = resolve(db, None, narrow=False)["features"].get(key) is True
    return {"key": key, "name": p["name"], "on": on, "also": p["also"], "note": None if on else next((r for k in p["all"] if (r := _release(k))), None) or "It was saved as on, but another rule still keeps it off. Open it in Switch desk to see which."}
