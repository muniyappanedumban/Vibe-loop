"""Main switches (owner 13 Dec): the whole-product switches in one place. Nothing new is stored: each one reads and writes
the switch that already exists, so there is one source and no duplicate key.

  adsApp   Ads Manager inside the app   features.adsManagerApp   (RjiOff below also refuses the section's calls, marked X-Module: ads)
  adsWeb   Ads Manager website          web property adsPortal   (web_properties: refused at the edge while off)
  landing  Public website               web property landing
  webApp   Web app                      web property webapp     (16 Dec: here too, so that every whole on/off is on one page)
  hush     Hush (private chat, calls)   modules.chat             (middleware answers 503 while off)
  glow     Glow (public social)         modules.social
  rji      RAJI                       features.rji             (RjiOff below: every /rji/* call answers 404 while off)

A change needs a reason and is written to the audit log by the store it belongs to (settings version + snapshot, or the website history).
"""
import re
from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, config_resolver as R, web_properties as W
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

router = APIRouter(tags=["main-switches"])
STAFF = perm("config")
R.BASE["features"].setdefault("hideOffButtons", True); META.setdefault("hideOffButtons", ("both", "vibeloop8", "normal", []))      # owner 16 Dec, said again in the evening: what admin turned off is not shown, so this is ON from the start (mobile/src/lib/openDoor.ts)
SWITCHES: dict[str, tuple[str, str, str, str]] = {      # key: (label, store, name, what OFF does)
    "adsApp": ("Ads Manager inside the app", "features", "adsManagerApp", "The Ads Manager section is hidden in the app and the server refuses its calls."),
    "adsWeb": ("Ads Manager website", "web", "adsPortal", "The Ads Manager website is not served."),
    "landing": ("Public website", "web", "landing", "The public website is not served."),
    "webApp": ("Web app", "web", "webapp", "The web app and its sign-in page are not served."),
    "hush": ("Hush", "modules", "chat", "Private chat and calls are hidden and the server refuses them."),
    "glow": ("Glow", "modules", "social", "The public feed and posting are hidden and the server refuses them."),
    "rji": ("RAJI", "features", "rji", "Every RAJI entry point is hidden and the server refuses every RAJI call."),
}


def _rows(db: Session) -> list[dict]:
    cfg = R.resolve(db, None); web = W.state(db); out = []; base = R.layers(db).get("base") or {}
    for key, (label, store, name, off) in SWITCHES.items():
        if store == "web":
            p = web[name]; out.append({"key": key, "label": label, "on": W.live(p), "offMeans": off, "store": f"website {name}", "address": p["url"], "needsAddress": not p["url"], "heldOff": False})
        else:
            on = cfg[store].get(name) is True; asked = (base.get(store) or {}).get(name, R.BASE[store].get(name)) is True
            out.append({"key": key, "label": label, "on": on, "offMeans": off, "store": f"{store}.{name}", "address": None, "needsAddress": False,
                        "heldOff": asked and not on})      # set ON here, but another switch it depends on is off (Ads Manager, a kill switch, a region)
    return out


@router.get("/admin/main-switches")
def get_all(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return _rows(db)


@router.put("/admin/main-switches/{key}")
def put_one(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if key not in SWITCHES: raise HTTPException(404, "Unknown main switch")
    on = b.get("on"); reason = str(b.get("reason") or "").strip()
    if not isinstance(on, bool): raise HTTPException(422, "on must be true or false")
    if not 5 <= len(reason) <= 300: raise HTTPException(422, "A reason (5–300 characters) is required")
    label, store, name, _ = SWITCHES[key]
    if store == "web": W.put_one(name, {"enabled": on, "reason": reason}, a, db)
    else:
        from .routes_config import save_layer
        base = dict(R.layers(db).get("base") or {}); part = dict(base.get(store) or {}); part[name] = on; base[store] = part
        audit(db, a.handle, "main.switch", f"{key} {'ON' if on else 'OFF'} ({reason})"[:300])
        r = save_layer(db, a, "base", base, why=reason)
        if not (isinstance(r, dict) and r.get("ok")): return r      # waiting for a second person's approval: nothing changed yet
    row = next(x for x in _rows(db) if x["key"] == key)
    return row if on else {**row, "on": False, "heldOff": False}      # another request may have kept the old settings for a moment: "off" was saved, so never answer "on"


ADS_IN_APP = frozenset(("campaigns", "creatives", "leads", "audiences", "experiments", "packages", "measure", "studio-creatives"))


class RjiOff:
    """While features.rji is off for the caller, every /rji/* call answers 404 before anything else runs (body checks included), the
    same answer the RAJI routes give themselves. /rji/status stays open: it is how the app learns RAJI is off. Ways out stay open too
    (vibeloop10): a person deleting their own RAJI rows and leaving a team; those routes decide for themselves. Pure ASGI."""
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            from .flags_enforce import route_path, _state
            p = route_path(scope); p = p[3:] if p.startswith("/v1/") else p
            if p.startswith("/rji/") and p != "/rji/status" and scope["method"] not in ("OPTIONS", "DELETE") and not p.endswith("/leave"):
                from starlette.concurrency import run_in_threadpool
                from starlette.responses import JSONResponse
                h = dict(scope.get("headers") or [])
                on, _ = await run_in_threadpool(_state, "rji", h.get(b"authorization", b"").decode("latin-1"), None)
                if not on and p.startswith("/rji/call/"):      # captions in a call work without RAJI (callCaptions, OFF); rji_call.py still refuses RAJI's own parts
                    on, _ = await run_in_threadpool(_state, "callCaptions", h.get(b"authorization", b"").decode("latin-1"), None)
                if not on:
                    await JSONResponse({"detail": "Not found"}, status_code=404)(scope, receive, send); return
            elif p.startswith("/business/") and scope["method"] != "OPTIONS":
                # The Ads Manager section of the app marks its calls X-Module: ads (mobile lib/api.ts moduleCall, vibeloop4). While
                # features.adsManagerApp is off for the caller those calls are refused; the other Business screens send no such mark.
                h = dict(scope.get("headers") or [])
                # The app's older Ads pages send no mark: they are known by the app's own version header, which the website never sends.
                # Bills, refunds, the account and the shop settings stay open in the app.
                if h.get(b"x-module", b"").decode("latin-1").strip().lower() == "ads" or (b"x-app-version" in h and p.split("/")[2] in ADS_IN_APP):
                    from starlette.concurrency import run_in_threadpool
                    from starlette.responses import JSONResponse
                    on, _ = await run_in_threadpool(_state, "adsManagerApp", h.get(b"authorization", b"").decode("latin-1"), None)
                    if not on:
                        await JSONResponse({"detail": "This feature is switched off", "feature": "adsManagerApp"}, status_code=403)(scope, receive, send); return
        await self.app(scope, receive, send)


# ---------------- Which pages the admin panel lists (owner 16 Dec: keep it simple) ----------------
# Hiding takes a page out of the menu and the search for all staff. It is not a lock: roles decide who may do what, and a saved link still opens.
PAGES_KEY = ("admin", "hiddenPages")
ALWAYS = frozenset("dashboard users moderation payouts health flags audit privacy abuse appeals incidents legaldesk roles staffaccess emergency lawful safetydesk childsafety breaches approvals "
                   "settingsapprovals refunds disputes grievance compliance copyright speakup switches switchdesk screens simpleplaces launch identity settings search".split())

def hidden_pages(db: Session) -> list[str]:
    r = db.get(M.KV, PAGES_KEY); return sorted(set((r.value if r else None) or {}) - ALWAYS)

@router.get("/admin/hidden-pages")
def pages_get(a: M.User = Depends(perm()), db: Session = Depends(get_db)): return {"hidden": hidden_pages(db), "always": sorted(ALWAYS), **menu(db)}

# Another name for a page, or another place in the menu: right after a page that stays where it is (27 Dec). Only the menu, the search and the title say it; rights stay with the page.
MENU_KEY = ("admin", "menu"); _PAGE = re.compile(r"[a-z0-9]{2,30}")

def menu(db: Session) -> dict:
    v = ((r.value if (r := db.get(M.KV, MENU_KEY)) else None) or {}); return {"names": v.get("names") or {}, "after": v.get("after") or {}}

class MenuIn(BaseModel):
    names: dict[str, str] = Field(max_length=300); after: dict[str, str] = Field(max_length=300); was: dict; reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/menu")
def menu_put(b: MenuIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    names = {k: " ".join(v.split()) for k, v in b.names.items() if v.strip()}; new = {"names": names, "after": b.after}
    if any(not _PAGE.fullmatch(k) for k in [*names, *b.after, *b.after.values()]): raise HTTPException(422, "That isn't a page name")
    if (bad := sorted((set(names) | set(b.after)) & ALWAYS)): raise HTTPException(422, f"These pages keep their name and place: {', '.join(bad)}")
    if any(not 2 <= len(v) <= 40 or not v.isprintable() for v in names.values()): raise HTTPException(422, "A name has 2 to 40 letters")
    if len({v.casefold() for v in names.values()}) != len(names): raise HTTPException(422, "Two pages can't have the same name")
    if (bad := sorted(k for k, v in b.after.items() if v == k or v in b.after)): raise HTTPException(422, f"{', '.join(bad)}: choose a page that is not moved itself")
    r = kv_lock(db, *MENU_KEY, {}); now = menu(db)
    if {"names": b.was.get("names") or {}, "after": b.was.get("after") or {}} != now: db.rollback(); raise HTTPException(409, "Somebody changed this list since. Load the page again")
    r.value = new
    for w, say in (("names", "name"), ("after", "stands after")):
        for k in sorted({*now[w], *new[w]}):
            if now[w].get(k) != new[w].get(k): audit(db, a.handle, "admin.menu", f"{k}: {say} {now[w].get(k) or 'as built'} -> {new[w].get(k) or 'as built'} ({b.reason})"[:300])
    db.commit(); return new

class PagesIn(BaseModel):
    hidden: list[str] = Field(max_length=300); was: list[str] = Field(max_length=300); reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/hidden-pages")
def pages_put(b: PagesIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    new = sorted(set(b.hidden))
    if any(not re.fullmatch(r"[a-z0-9]{2,30}", k) for k in new): raise HTTPException(422, "That isn't a page name")
    if (bad := sorted(set(new) & ALWAYS)): raise HTTPException(422, f"These pages always stay: {', '.join(bad)}")
    r = kv_lock(db, *PAGES_KEY, {}); now = hidden_pages(db)
    if sorted(set(b.was)) != now: db.rollback(); raise HTTPException(409, "Somebody changed this list since. Load the page again")
    r.value = {k: True for k in new}
    audit(db, a.handle, "admin.pages", f"({b.reason}): " + ("; ".join([f"hidden: {k}" for k in new if k not in now] + [f"shown: {k}" for k in now if k not in new]) or "no change"))
    db.commit(); return {"hidden": new, "always": sorted(ALWAYS)}
