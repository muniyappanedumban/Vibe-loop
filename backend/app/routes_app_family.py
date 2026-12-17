"""Our apps — the family of apps shown inside LoopVib (owner request 28 Nov 2026: NXA Ride and more later; R111: the first listing is retired, kept OFF).

A section on Glow Home lists the other apps; each card opens the right store for the phone (Google Play on Android, App
Store on iPhone, a web link otherwise). Everything is admin-controlled and nothing goes live without a second person's
approval (maker-checker, a different person, the owner included). Owner decision 29 Nov 2026: the OWNER may switch the second
person off for Our Apps only (prices and price rules always keep theirs); then a proposer may approve their own change, as an
explicit step recorded as self-approved. A change proposed while the rule was on stays under it:

  * the whole section on/off, its title and subtitle;
  * per app: on/off, name, tagline, icon, order, Android / iOS / web links (each link can be switched off on its own),
    and where it's shown — everywhere, or only in chosen states / cities (users outside see nothing);
  * the LoopVib entry (id "vibeloop") is not a card: it carries the latest + minimum version and store links per
    platform, which /apps/update uses for the in-app "update available" note.

Store links must be https. Play Store / App Store links are recognised and labelled; any other https link is allowed
(the admin pasted it on purpose) and shown as "Open link". No store link is invented: apps start switched off with empty
links until staff fill them in.

  GET  /apps/family?platform=android|ios|web       section for this person (hidden → {enabled:false})
  POST /apps/family/{aid}/open {platform}           count a tap (aggregate only, no per-person record)
  GET  /apps/update?platform=&version=             {updateAvailable, required, latest, minimum, url, message}
  GET  /admin/app-family                           live + pending drafts, tap counts        (marketing.read)
  PUT  /admin/app-family/section                   {enabled, title, subtitle, reason} → pending change
  PUT  /admin/app-family/apps/{aid}                full app record + reason              → pending change
  DELETE /admin/app-family/apps/{aid}?reason=      → pending removal
  PUT|DELETE /admin/app-family/shops/{sid}        a shop WorthIt shows (worthit_shops.py) → pending change; always a second person
  POST /admin/app-family/changes/{cid}/approve|reject {note}   a different staff member decides (self-approval only while the rule is off)
  POST /admin/app-family/changes/{cid}/withdraw      the proposer takes back their own pending change, any time
  PUT  /admin/app-family/second-person {on, reason, confirm?}   owner role only; turning off needs the confirm text
State: kv ns "app_family": "live" (approved config), "change:<cid>" (pending/decided changes), "taps:<aid>:<platform>".
"""
import json, pathlib, re, secrets
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm

router = APIRouter()
NS = "app_family"
READ = perm("marketing.read")
WRITE = perm("marketing.write")
HTTPS = r"^https://[^\s<>\"']{4,400}$"
TOP_ICONS = ("library", "spark", "home", "plus", "loops", "film", "bell", "user")
# Our own apps as they stand in both stores (owner 16 Dec 2026): app/data/own_apps.json. All OFF; a new one is a new row in admin, not new code. The same packages are in
# mobile/src/lib/sisterApps.ts and mobile/plugins/withSisterApps.js, so an Android phone can say "it is here" and open it.
OWN_APPS = tuple((x["id"], x["name"], x["people"], x["android"], x["slug"], x["ios"]) for x in json.loads((pathlib.Path(__file__).parent / "data" / "own_apps.json").read_text(encoding="utf-8")))
SEED = {"section": {"enabled": False, "title": "Our apps", "subtitle": "More from the LoopVib family", "placement": "home", "style": "cards",
                    "topIcon": "library", "topImageUrl": "", "topLabel": "Our apps", "showTagline": True, "openLabel": ""},
        "apps": {
            "vibeloop": {"name": "LoopVib", "selfApp": True, "enabled": True, "order": 0, "product": {"ownership": "platform", "status": "inactive"},
                         "android": {"url": "", "enabled": True, "latestVersion": "", "minVersion": ""},
                         "ios": {"url": "", "enabled": True, "latestVersion": "", "minVersion": ""}, "web": {"url": "", "enabled": False},
                         "updateMessage": "A new version of LoopVib is available."},
            "retired1": {"name": "Retired listing", "tagline": "", "iconUrl": "", "enabled": False, "order": 1, "android": {"url": "", "enabled": True},
                      "ios": {"url": "", "enabled": True}, "web": {"url": "", "enabled": False}, "where": {"scope": "global", "states": [], "cities": []}},
            **{aid: {"name": name, "tagline": "", "iconUrl": "", "enabled": False, "order": n, "people": people, "where": {"scope": "global", "states": [], "cities": []},
                     "product": {"ownership": "platform", "status": "inactive", "androidPackage": pkg, "iosAppId": ios},
                     "android": {"url": f"https://play.google.com/store/apps/details?id={pkg}", "enabled": True}, "ios": {"url": f"https://apps.apple.com/in/app/{slug}/id{ios}", "enabled": True},
                     "web": {"url": "", "enabled": False}}
               for n, (aid, name, people, pkg, slug, ios) in enumerate(OWN_APPS, 2)}}}


# ---------- helpers ----------
CONFIRM_OFF = "ONE PERSON CAN APPROVE"

def second_person(db: Session) -> bool:
    """ON unless the owner switched it off. Anything but a stored False means ON."""
    r = db.get(M.KV, (NS, "policy"))
    return not (r and (r.value or {}).get("secondPerson") is False)

def live(db: Session) -> dict:
    r = db.get(M.KV, (NS, "live"))
    v = dict(r.value) if r else {}
    return {"section": {**SEED["section"], **(v.get("section") or {})}, "apps": _apps(v), "shops": dict(v.get("shops") or {}), "gone": list(v.get("gone") or [])}

def _apps(v: dict) -> dict:
    """What staff saved wins. One of our own apps that came later stands in the list too (OFF) until staff change or remove it."""
    if v.get("apps") is None: return dict(SEED["apps"])
    gone = set(v.get("gone") or []); return {**v["apps"], **{a[0]: SEED["apps"][a[0]] for a in OWN_APPS if a[0] not in v["apps"] and a[0] not in gone}}

def _for(db: Session, app: dict, u: M.User) -> bool:
    """Stores and drivers get the partner app, everybody gets the app for buyers and riders."""
    who = app.get("people") or "everyone"
    if who == "everyone": return True
    from .make_send import people_ids
    return u.id in people_ids(db, who, [u.id])

def package_of(app: dict) -> str | None:
    """The Android name of the app: as typed in, else from its Play Store page."""
    m = re.match(r"^https://play\.google\.com/store/apps/details\?(?:[^#]*&)?id=([A-Za-z][\w.]{2,149})(?:[&#]|$)", (app.get("android") or {}).get("url") or "")
    return (app.get("product") or {}).get("androidPackage") or (m.group(1) if m else None)


def product(db: Session, pid: str) -> dict | None:
    """R170 for the ad engine (bg vibeloop3): one product as the engine needs it, or None when the app has no product record.
    Archived ones come back too (history), with status saying so; the engine runs only status active, not paused, adAuthorised."""
    a = live(db)["apps"].get(pid)
    if not a or not isinstance(a.get("product"), dict): return None
    pr = {**PRODUCT_DEFAULT, **a["product"]}
    return {"id": pid, "name": a.get("name", pid), "logo": a.get("iconUrl", ""), "links": {k: (a.get(k) or {}).get("url", "") for k in ("android", "ios", "web")}, **pr}

def products(db: Session, *, ownership: str | None = None, authorised_only: bool = True) -> list[dict]:
    out = [p for pid in live(db)["apps"] if (p := product(db, pid))]
    return [p for p in out if (ownership is None or p["ownership"] == ownership) and (not authorised_only or (p["adAuthorised"] and p["status"] == "active" and not p["paused"]))]

def store_kind(url: str) -> str:
    if re.match(r"^https://play\.google\.com/", url or ""): return "play_store"
    if re.match(r"^https://(apps|itunes)\.apple\.com/", url or ""): return "app_store"
    return "link" if url else "none"

def _ver(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v or "0")[:4]) or (0,)

def _shown_here(app: dict, u: M.User) -> bool:
    w = app.get("where") or {"scope": "global"}
    if w.get("scope", "global") == "global": return True
    st, city = (u.state or "").upper(), (u.city or "").strip().lower()
    return bool((st and st in [s.upper() for s in w.get("states", [])]) or (city and city in [c.strip().lower() for c in w.get("cities", [])]))

def _link(app: dict, platform: str) -> dict | None:
    """Best link for this phone: its own store first, then web. A switched-off or empty link is skipped."""
    for p in ([platform] if platform == "web" else [platform, "web"]):
        x = app.get(p) or {}
        if x.get("enabled", True) and x.get("url"):
            return {"platform": p, "url": x["url"], "kind": store_kind(x["url"]), "appUrl": (x.get("appUrl") or None) if p != "web" else None}
    return None


# ---------- user side ----------
@router.get("/apps/family")
def family(platform: Literal["android", "ios", "web"] = "android", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .first_release import no_ads
    cfg = live(db)
    if no_ads() or not cfg["section"].get("enabled"): return {"enabled": False, "items": []}
    from .own_apps import hidden
    items = []; away = hidden(db, u.id)      # what this person turned off in "Our own apps"
    for aid, a in sorted(cfg["apps"].items(), key=lambda kv: kv[1].get("order", 99)):
        if a.get("selfApp") or not a.get("enabled") or aid in away or not _shown_here(a, u): continue
        link = _link(a, platform)
        if not link: continue   # nothing to open on this phone → don't show a dead card
        if not _for(db, a, u): continue
        if link["platform"] == "android" and (pkg := package_of(a)): link["package"] = pkg      # opened by its name when it is on the phone
        items.append({"id": aid, "name": a["name"], "tagline": a.get("tagline", ""), "iconUrl": a.get("iconUrl") or None, "people": a.get("people") or "everyone", "link": link})
    if not items: return {"enabled": False, "items": []}
    sec = cfg["section"]
    return {"enabled": True, "title": sec["title"], "subtitle": sec.get("subtitle", ""), "placement": sec.get("placement", "home"), "style": sec.get("style", "cards"),
            "top": {"icon": sec.get("topIcon") or "library", "imageUrl": sec.get("topImageUrl") or None, "label": sec.get("topLabel") or sec["title"]},
            "showTagline": sec.get("showTagline", True), "openLabel": sec.get("openLabel") or None, "items": items}

class OpenIn(BaseModel): platform: Literal["android", "ios", "web"]

@router.post("/apps/family/{aid}/open")
def opened(aid: str, b: OpenIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if aid not in live(db)["apps"]: raise HTTPException(404, "Unknown app")
    from .kvutil import kv_lock
    row = kv_lock(db, NS, f"taps:{aid}:{b.platform}", {"n": 0})
    row.value = {"n": int((row.value or {}).get("n", 0)) + 1}
    db.commit(); return {"ok": True}

@router.get("/apps/update")
def update_info(platform: Literal["android", "ios", "web"] = "android", version: str = Query("0.0.0", max_length=20), db: Session = Depends(get_db)):
    a = live(db)["apps"].get("vibeloop") or {}
    p = a.get(platform) or {}
    latest, minimum = p.get("latestVersion") or "", p.get("minVersion") or ""
    url = p.get("url") if p.get("enabled", True) else ""
    avail = bool(latest) and _ver(version) < _ver(latest)
    return {"updateAvailable": avail, "required": bool(minimum) and _ver(version) < _ver(minimum), "latest": latest or None, "minimum": minimum or None,
            "url": url or None, "kind": store_kind(url or ""), "message": a.get("updateMessage") or "A new version of LoopVib is available."}


# ---------- admin: maker-checker ----------
class LinkIn(BaseModel):
    url: str = Field(default="", max_length=400); enabled: bool = True
    appUrl: str = Field(default="", max_length=300)   # opens the app if installed, e.g. myapp://home or an Android intent:// link
    latestVersion: str = Field(default="", pattern=r"^(\d+(\.\d+){0,3})?$"); minVersion: str = Field(default="", pattern=r"^(\d+(\.\d+){0,3})?$")

class WhereIn(BaseModel):
    scope: Literal["global", "regions"] = "global"
    states: list[str] = Field(default_factory=list, max_length=40); cities: list[str] = Field(default_factory=list, max_length=200)

OWNERSHIP = ("platform", "partner", "external")      # R170: platform-owned / authorised partner / external advertiser product
CAMPAIGN_TYPES = ("awareness", "traffic", "app_installs", "registrations", "leads", "engagement")
PKG = r"^[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z0-9_]+)+$"
Lang = Annotated[str, Field(pattern=r"^[a-z]{2,3}$")]
Shot = Annotated[str, Field(max_length=400, pattern=r"^(https://[^\s<>\"']{4,390}|/media/[\w.-]+)$")]
class ProductIn(BaseModel):
    """R170 ProductRegistry: what VibeReach needs to promote this app. Ownership and ad authorisation are kept apart on purpose:
    a product being registered says nothing about who owns it or whether it may be advertised."""
    ownership: Literal["platform", "partner", "external"] = "platform"
    adAuthorised: bool = False; advertiserId: str | None = Field(default=None, max_length=40)
    description: str = Field(default="", max_length=600); owner: str = Field(default="", max_length=120); category: str = Field(default="", max_length=40)
    androidPackage: str | None = Field(default=None, max_length=150, pattern=PKG); iosAppId: str | None = Field(default=None, max_length=20, pattern=r"^\d{6,12}$")
    countries: list[str] = Field(default_factory=lambda: ["IN"], max_length=50); zones: list[str] = Field(default_factory=list, max_length=500)
    placements: list[str] = Field(default_factory=list, max_length=50); campaignTypes: list[Literal["awareness", "traffic", "app_installs", "registrations", "leads", "engagement"]] = Field(default_factory=list)
    langs: list[Lang] = Field(default_factory=list, max_length=23); screenshots: list[Shot] = Field(default_factory=list, max_length=8)      # none named = every language
    installTracking: bool = False; registrationTracking: bool = False
    status: Literal["active", "inactive", "archived"] = "inactive"; paused: bool = False

PRODUCT_DEFAULT = ProductIn().model_dump()

class AppIn(BaseModel):
    name: str = Field(min_length=2, max_length=60); tagline: str = Field(default="", max_length=120)
    iconUrl: str = Field(default="", max_length=400); enabled: bool = False; order: int = Field(default=10, ge=0, le=999)
    android: LinkIn = LinkIn(); ios: LinkIn = LinkIn(); web: LinkIn = LinkIn(enabled=False)
    people: Literal["everyone", "stores", "drivers"] = "everyone"      # who gets it: partner apps go to stores or to drivers
    where: WhereIn = WhereIn(); updateMessage: str = Field(default="", max_length=160)
    hosts: list[Annotated[str, Field(max_length=100, pattern=r"^[a-z0-9-]+(\.[a-z0-9-]+)+$")]] | None = Field(default=None, max_length=10)      # the app's own addresses (sign-in, shared tracking links): own_apps.ours. None: as before
    product: ProductIn | None = None      # R170: None keeps an app out of advertising (as every app was before)
    reason: str = Field(min_length=3, max_length=300)

class SectionIn(BaseModel):
    """placement: home = section in the feed · top = icon button in the top bar (opens a sheet) · both.
    style: cards (logo + name + tagline + button) · icons (logo grid with names)."""
    enabled: bool; title: str = Field(min_length=2, max_length=40); subtitle: str = Field(default="", max_length=120)
    placement: Literal["home", "top", "both"] = "home"; style: Literal["cards", "icons"] = "cards"
    topIcon: str = Field(default="library", max_length=20); topImageUrl: str = Field(default="", max_length=400); topLabel: str = Field(default="Our apps", max_length=30)
    showTagline: bool = True; openLabel: str = Field(default="", max_length=30)
    reason: str = Field(min_length=3, max_length=300)

APP_URL = r"^(?!(javascript|data|file|vbscript):)[a-zA-Z][a-zA-Z0-9+.-]{1,30}://[^\s<>\"']{0,260}$"

def _logo(db: Session, url: str, proposer_id: str) -> M.MediaFile | None:
    """The uploaded logo a change names: an image, and the proposer's own upload unless it is already public (an edit that keeps
    a colleague's live logo). None for an empty or https address."""
    if not url or not url.startswith("/media/"): return None
    mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
    if not mf or mf.kind != "image" or mf.view_once: raise HTTPException(400, "Logo must be an uploaded image")
    if not mf.public and mf.owner_id != proposer_id: raise HTTPException(400, "Use a logo you uploaded yourself")
    return mf

def _publish(db: Session, url: str, proposer_id: str):
    """On approval only. Nothing is marked public for a change that is pending or rejected."""
    mf = _logo(db, url, proposer_id)
    if mf is None: return
    if mf.scan_status != "clean": raise HTTPException(409, "The logo is still held for a safety check")
    from .media_publish import publish_for_review
    publish_for_review(db, mf, proposer_id, "This picture")

def _check_links(b: AppIn):
    for name in ("android", "ios", "web"):
        l = getattr(b, name)
        if l.url and not re.match(HTTPS, l.url): raise HTTPException(400, f"{name} link must start with https://")
        if l.appUrl and not re.match(APP_URL, l.appUrl): raise HTTPException(400, f"{name} app link must look like myapp://… or intent://…")
    if b.iconUrl and not (re.match(HTTPS, b.iconUrl) or re.match(r"^/media/[\w.-]+$", b.iconUrl)): raise HTTPException(400, "Icon must be an https link or an uploaded image")
    _check_where(b.where)

def _check_where(w: WhereIn):
    if w.scope == "regions" and not (w.states or w.cities): raise HTTPException(400, "Pick at least one state or city, or show it everywhere")
    from .geo_india import STATES
    codes = []
    for v in w.states:
        c = next((code for code, name, *_ in STATES if v.strip().upper() == code or v.strip().lower() == name.lower()), None)
        if not c: raise HTTPException(400, f"Unknown state: {v}")
        codes.append(c)
    w.states = codes

def _propose(db: Session, a: M.User, kind: str, target: str, payload: dict | None, reason: str, always_second: bool = False) -> dict:
    cid = "afc_" + secrets.token_hex(5)
    ch = {"id": cid, "kind": kind, "target": target, "payload": payload, "reason": reason, "by": a.handle, "byId": a.id, "at": M.now_ms(), "status": "pending",
          "needsSecond": True if kind in ("shop", "shop_remove") or always_second else second_person(db)}      # a shop's address always needs the second person
    db.add(M.KV(ns=NS, key=f"change:{cid}", value=ch))
    audit(db, a.handle, "app_family.propose", f"{kind} {target} {cid} · {reason[:120]}"); db.commit()
    return ch

@router.get("/admin/app-family")
def admin_view(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS)).all()
    changes = sorted([r.value for r in rows if r.key.startswith("change:")], key=lambda c: -c["at"])
    taps = {r.key[5:]: (r.value or {}).get("n", 0) for r in rows if r.key.startswith("taps:")}
    import copy
    cfg = copy.deepcopy(live(db))
    for aid, x in cfg["apps"].items():
        for p in ("android", "ios", "web"): (x.get(p) or {}).update({"kind": store_kind((x.get(p) or {}).get("url", ""))}) if x.get(p) else None
    return {"live": cfg, "pending": [c for c in changes if c["status"] == "pending"], "history": [c for c in changes if c["status"] != "pending"][:50], "taps": taps,
            "secondPerson": second_person(db), "canSwitchSecondPerson": a.role == "owner", "confirmOff": CONFIRM_OFF, "me": a.id}

@router.put("/admin/app-family/section")
def propose_section(b: SectionIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if b.topIcon not in TOP_ICONS: raise HTTPException(400, f"Top icon: one of {', '.join(TOP_ICONS)}")
    if b.topImageUrl and not (re.match(HTTPS, b.topImageUrl) or re.match(r"^/media/[\w.-]+$", b.topImageUrl)): raise HTTPException(400, "Top image must be https or an upload")
    _logo(db, b.topImageUrl, a.id)
    return _propose(db, a, "section", "section", b.model_dump(exclude={"reason"}), b.reason)

@router.put("/admin/app-family/apps/{aid}")
def propose_app(aid: str, b: AppIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if not re.match(r"^[a-z][a-z0-9]{1,30}$", aid): raise HTTPException(400, "App id: lowercase letters and digits")
    _check_links(b)
    _logo(db, b.iconUrl, a.id)
    payload = b.model_dump(exclude={"reason"})
    if aid == "vibeloop": payload["selfApp"] = True
    if b.hosts is None: payload["hosts"] = (live(db)["apps"].get(aid) or {}).get("hosts") or []
    return _propose(db, a, "app", aid, payload, b.reason, always_second=_ad_rights_change(db, aid, payload))


def _ad_rights_change(db: Session, aid: str, payload: dict) -> bool:
    """R170 (vibeloop2 review): who owns a product and whether it may be advertised always needs a second person, also when the owner
    switched the second person off for Our Apps (as a shop's address)."""
    new = payload.get("product") or {}
    old = (live(db)["apps"].get(aid) or {}).get("product") or {}
    keys = ("adAuthorised", "ownership", "advertiserId")
    if not old: return bool(new) and (new.get("adAuthorised") is True or new.get("advertiserId") is not None or new.get("ownership", "platform") != "platform")
    if not new: return any(old.get(k, PRODUCT_DEFAULT[k]) != PRODUCT_DEFAULT[k] for k in keys)      # dropping a non-default record (vibeloop2 LOW)
    return any(new.get(k, PRODUCT_DEFAULT[k]) != old.get(k, PRODUCT_DEFAULT[k]) for k in keys)

@router.get("/admin/app-family/apps/{aid}/links")
def check_links(aid: str, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Does each address answer right now? Asked only when staff press the button, through the same guarded reader as link previews (no inside address, few redirects, short wait)."""
    from .link_preview import fetch
    from .ratelimit import enforce_write
    app = live(db)["apps"].get(aid)
    if not app: raise HTTPException(404, "Unknown app")
    enforce_write("report", a.id, ""); out = []
    for k in ("android", "ios", "web"):
        url = (app.get(k) or {}).get("url") or ""
        if not url: continue
        try: r = fetch(db, url); out.append({"platform": k, "url": url, "ok": True, "title": r.get("title") or "", "why": ""})
        except HTTPException as e: out.append({"platform": k, "url": url, "ok": False, "title": "", "why": str(e.detail)})
    return {"items": out, "at": M.now_ms()}

class StopIn(BaseModel): reason: str = Field(min_length=3, max_length=300)

@router.post("/admin/app-family/apps/{aid}/pause")
def pause_product(aid: str, b: StopIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """R170 quick stop: no new ads for this product, at once and without a second person (stopping is always safe). Starting again is
    an ordinary change (product.paused false), which a second person approves. History and money records are untouched."""
    from .kvutil import kv_lock
    row = kv_lock(db, NS, "live", {}); cur = live(db) if not row.value else {**live(db), **row.value}
    app_ = dict(cur["apps"].get(aid) or {})
    if not isinstance(app_.get("product"), dict): raise HTTPException(404, "This app has no product record")
    app_["product"] = {**app_["product"], "paused": True}; cur["apps"] = {**cur["apps"], aid: app_}; row.value = cur
    audit(db, a.handle, "product.pause", f"{aid} · {b.reason[:200]}"); db.commit()
    return {"id": aid, "paused": True}

@router.delete("/admin/app-family/apps/{aid}")
def propose_remove(aid: str, reason: str = Query(min_length=3, max_length=300), a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if aid == "vibeloop": raise HTTPException(400, "The LoopVib entry holds update info — switch its links off instead")
    if aid not in live(db)["apps"]: raise HTTPException(404, "Unknown app")
    return _propose(db, a, "remove", aid, None, reason)

class ShopIn(BaseModel):
    """A shop WorthIt may show for a product's name: its own search page, with {q} once. Nothing is added to it; no partner mark."""
    name: str = Field(min_length=2, max_length=60); search: str = Field(min_length=12, max_length=400); enabled: bool = False; order: int = Field(default=10, ge=0, le=999)
    where: WhereIn = WhereIn(); reason: str = Field(min_length=3, max_length=300)

@router.put("/admin/app-family/shops/{sid}")
def propose_shop(sid: str, b: ShopIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .worthit_shops import search_address
    if not re.fullmatch(r"[a-z][a-z0-9]{1,30}", sid): raise HTTPException(400, "Shop id: lowercase letters and digits")
    search_address(b.search); _check_where(b.where); known = live(db)["shops"]
    if sid not in known and len(known) >= 30: raise HTTPException(400, "At most 30 shops")
    return _propose(db, a, "shop", sid, b.model_dump(exclude={"reason"}), b.reason)

@router.delete("/admin/app-family/shops/{sid}")
def propose_shop_remove(sid: str, reason: str = Query(min_length=3, max_length=300), a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if sid not in live(db)["shops"]: raise HTTPException(404, "Unknown shop")
    return _propose(db, a, "shop_remove", sid, None, reason)

class SecondPersonIn(BaseModel):
    on: bool; reason: str = Field(min_length=3, max_length=300); confirm: str = Field(default="", max_length=60)

@router.put("/admin/app-family/second-person")
def set_second_person(b: SecondPersonIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if a.role != "owner": raise HTTPException(403, "Only the owner can change this")
    from .kvutil import kv_lock
    row = kv_lock(db, NS, "policy", {})
    old = (row.value or {}).get("secondPerson") is not False
    if old and not b.on and b.confirm != CONFIRM_OFF: raise HTTPException(400, f"Type {CONFIRM_OFF} to turn this off")
    if old != b.on:
        row.value = {**(row.value or {}), "secondPerson": b.on}
        word = lambda v: "on" if v else "off"  # noqa: E731
        audit(db, a.handle, "app_family.second_person", f"old={word(old)} new={word(b.on)} · {b.reason[:120]}")
    db.commit(); return admin_view(a, db)

class DecideIn(BaseModel): note: str = Field(default="", max_length=300)

@router.post("/admin/app-family/changes/{cid}/withdraw")   # before {decision}: that path would swallow it
def withdraw(cid: str, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, f"change:{cid}"), with_for_update=True)
    if not r or r.value.get("status") != "pending": raise HTTPException(404, "No pending change")
    if r.value["byId"] != a.id: raise HTTPException(403, "Only the person who proposed it can withdraw it")
    r.value = {**r.value, "status": "withdrawn", "decidedBy": a.handle, "decidedAt": M.now_ms(), "selfApproved": False}
    audit(db, a.handle, "app_family.withdraw", f"{cid} {r.value['kind']} {r.value['target']}"); db.commit()
    return admin_view(a, db)

@router.post("/admin/app-family/changes/{cid}/{decision}")
def decide(cid: str, decision: Literal["approve", "reject"], b: DecideIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, f"change:{cid}"), with_for_update=True)
    if not r or r.value.get("status") != "pending": raise HTTPException(404, "No pending change")
    ch = dict(r.value)
    own = ch["byId"] == a.id
    if own:
        # Both must be off: the rule when it was proposed (a change without the field predates the switch) and the rule now, read
        # under a lock so the switch can't turn on in between.
        from .kvutil import kv_lock
        kv_lock(db, NS, "policy", {})
        if decision != "approve" or ch.get("needsSecond") is not False or second_person(db):
            raise HTTPException(403, "Another staff member must approve your change")
    if decision == "approve":
        for f in ("iconUrl", "topImageUrl"): _publish(db, (ch["payload"] or {}).get(f) or "", ch["byId"])
        from .kvutil import kv_lock
        row = kv_lock(db, NS, "live", {})
        cur = live(db) if not row.value else {"section": {**SEED["section"], **(row.value.get("section") or {})}, "apps": _apps(row.value), "shops": dict(row.value.get("shops") or {}), "gone": list(row.value.get("gone") or [])}
        if ch["kind"] == "section": cur["section"] = ch["payload"]
        elif ch["kind"] == "app": cur["apps"] = {**cur["apps"], ch["target"]: ch["payload"]}
        elif ch["kind"] == "remove": cur["apps"] = {k: v for k, v in cur["apps"].items() if k != ch["target"]}; cur["gone"] = sorted({*cur["gone"], ch["target"]})
        elif ch["kind"] == "shop":
            from .worthit_shops import search_address
            search_address(ch["payload"]["search"]); cur["shops"] = {**cur["shops"], ch["target"]: ch["payload"]}
        elif ch["kind"] == "shop_remove": cur["shops"] = {k: v for k, v in cur["shops"].items() if k != ch["target"]}
        row.value = cur
    ch.update(status="approved" if decision == "approve" else "rejected", decidedBy=a.handle, decidedAt=M.now_ms(), note=b.note, selfApproved=own)
    r.value = ch
    audit(db, a.handle, f"app_family.{'self_approve' if own else decision}", f"{cid} {ch['kind']} {ch['target']} · {b.note[:120]}"); db.commit()
    return admin_view(a, db)
