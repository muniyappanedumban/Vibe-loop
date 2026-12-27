"""A part that is switched off is turned on where it is met (owner, 24 Dec 2026).

A closed part answers 404 like a page that doesn't exist, so the admin panel could only say "it is off somewhere". Now an /admin answer that a switch
closed carries that switch's key in X-Switch-Off, and the panel shows the switch itself in that place.
  GET /admin/turn-on?keys=   the same for a list of switches in one answer; a key this server does not know is left out
  GET /admin/turn-on/{key}   its plain name, what comes on with it, and what still keeps it closed
  PUT /admin/turn-on/{key}   turns it on for everyone, with what it needs, in one save
  POST /admin/turn-on-many   {keys, dryRun}: all that may go on together; the others are named with the reason (launch_control.alone and held)
  POST /admin/turn-on-undo   {id}: puts back what the last press of this member of staff changed, and nothing older
Nothing is loosened: the save is save_layer, so the permission, money, identity and second-person rules of every settings change hold here too."""
import copy
import secrets
from contextvars import ContextVar
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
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


def _asks(p: dict) -> list[dict]:
    """What deserves one Yes before it goes on: the switch itself when it is money or protects people, and anything of money, ads or protection that comes along."""
    from . import feature_center as FC, feature_registry as FR
    from .launch_control import ALONE_RISK, LICENCE, _hold, own_risk
    from .settings_guard import money_switches
    money = money_switches(); key = p["key"]; risk = (*FR.META.get(key, ("", "", "normal")),)[2]; out = []
    if key in money or risk in ALONE_RISK or key in FC.QUIET or LICENCE.search(key): out.append({"key": key, "name": p["name"], "why": "money" if key in money or risk == "money" else "a licence" if LICENCE.search(key) else "protection"})
    return out + [{**x, "why": "money or ads" if w.startswith("Money") else "a licence" if "licence" in w else "protection"} for x in p["also"] if (w := own_risk(x["key"], money))] + [{**x, "why": "kept back until now"} for x in p["also"] if x["key"] in _hold()["hold"] and not own_risk(x["key"], money)]


def _put_on(base: dict, keys: list[str]) -> dict:
    """Sets the switches in the base layer and says what stood there before: {path: True | False | None}."""
    from . import feature_registry as FR
    was = {}
    for k in keys:
        box, name = base.setdefault("features", {}), k
        if k.startswith("addons.") and k not in FR._known(): _, side, name = k.split(".", 2); box = base.setdefault("addons", {}).setdefault(side, {})
        was[k] = box.get(name); box[name] = True
    return was


def _press(db: Session, a: M.User, was: dict, modes: dict) -> str:
    """Kept for Undo: only the last press of this member of staff."""
    i = secrets.token_hex(8); db.merge(M.KV(ns="appcfg", key=f"pressLast:{a.id}", value={"id": i, "was": was, "modes": modes})); db.commit(); return i


def _look(p: dict) -> dict: return {k: p[k] for k in ("key", "name", "purpose", "on", "also", "stop")} | {"asks": [] if p["on"] else _asks(p), "note": next((r for k in p["all"] if (r := _release(k))), None)}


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
    was = _put_on(base, p["all"]); old = {k: {x: v for x, v in m.items() if x in ("mode", "platforms", "minAppVersion")} for k, m in FR.modes(db).items() if k in p["limited"]}
    for k in p["limited"]: FR._set_mode(db, k, "on", None, None, a, "Turned on from the page that needs it")
    audit(db, a.handle, "feature.switch", f"asked: {', '.join(p['all'])} on: from the page that needs it"[:300])
    done = save_layer(db, a, "base", base)
    if not (isinstance(done, dict) and done.get("ok")): return done      # waits for a second person (202)
    on = resolve(db, None, narrow=False)["features"].get(key) is True
    return {"key": key, "name": p["name"], "on": on, "also": p["also"], "undo": _press(db, a, was, old), "note": None if on else next((r for k in p["all"] if (r := _release(k))), None) or "It was saved as on, but another rule still keeps it off. Open it in Switch desk to see which."}


class ManyIn(BaseModel): keys: list[str] = Field(min_length=1, max_length=300); dryRun: bool = False
class UndoIn(BaseModel): id: str = Field(min_length=8, max_length=40)


@router.post("/admin/turn-on-many")
def turn_on_many(b: ManyIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """The list a page shows, in one press. Money, ads, protection, licences, engines nobody tried and parts without a test stay off and are named."""
    from . import launch_control as L
    from .routes_config import save_layer
    from .settings_guard import hold_settings, money_switches
    hold_settings(db); rows = {r["id"]: r for r in L.rows(db)}; now = _now(db); money = money_switches(); on, left, want = [], [], []
    for k in dict.fromkeys(b.keys):
        r = rows.get(k)
        if not r or r["state"] == "on": continue
        tested = r["state"] == "ready" or (r["built"] or "").startswith("Tests:")
        why = r["blocks"] or (r["why"] if r["state"] == "no" else None) or L.alone(k, money=money) or L.held(k)
        if not why and k.startswith("addons."): p = {"stop": None, "all": [k], "limited": []}
        elif not why: p = plan(db, k, now); why = p["stop"] or next((f"It needs {rows[n]['name'] if n in rows else n}: {w}" for n in p["all"] if n != k and (w := L.held(n) or L.own_risk(n, money))), None) or ("Limited in Switch desk: open it there" if p["limited"] else None)
        if not why and not tested: why = "No test names it yet"
        if why: left.append({"id": k, "name": r["name"], "why": why}); continue
        on.append({"id": k, "name": r["name"], "also": [rows[n]["name"] if n in rows else n for n in p["all"] if n != k]}); want += [n for n in p["all"] if n not in want]
    if b.dryRun or not want: return {"on": on, "left": left, "dryRun": b.dryRun}
    r = db.get(M.KV, ("config", "base"), populate_existing=True); base = copy.deepcopy(r.value) if r and isinstance(r.value, dict) else {}; was = _put_on(base, want)
    audit(db, a.handle, "feature.switch", f"asked: {len(want)} on together from Switch desk: {', '.join(want)}"[:300])
    done = save_layer(db, a, "base", base)
    if not (isinstance(done, dict) and done.get("ok")): return done      # waits for a second person (202)
    return {"on": on, "left": left, "dryRun": False, "undo": _press(db, a, was, {})}


@router.post("/admin/turn-on-undo")
def undo(b: UndoIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from . import feature_registry as FR
    from .routes_config import save_layer
    from .settings_guard import hold_settings
    hold_settings(db); last = db.get(M.KV, ("appcfg", f"pressLast:{a.id}"), populate_existing=True); v = last.value if last else {}
    if v.get("id") != b.id: raise HTTPException(409, "There is something newer, so this can't be undone here any more. Use the switch itself")
    r = db.get(M.KV, ("config", "base"), populate_existing=True); base = copy.deepcopy(r.value) if r and isinstance(r.value, dict) else {}; back, left = [], []
    for k, was in v["was"].items():
        box, name = base.setdefault("features", {}), k
        if k.startswith("addons.") and k not in FR._known(): _, side, name = k.split(".", 2); box = base.setdefault("addons", {}).setdefault(side, {})
        if box.get(name) is not True: left.append(k); continue      # somebody changed it since: theirs stays
        if was is None: box.pop(name)
        else: box[name] = was
        back.append(k)
    audit(db, a.handle, "feature.switch", f"asked: undo of the last press: {', '.join(back)}"[:300])
    done = save_layer(db, a, "base", base)
    if not (isinstance(done, dict) and done.get("ok")): return done
    for k, m in v["modes"].items():
        if k in back and k not in FR.modes(db): FR._set_mode(db, k, m.get("mode", "on"), m.get("platforms"), m.get("minAppVersion"), a, "Undo of the last press")
    db.delete(last); db.commit(); return {"back": back, "left": left}
