"""APPEAR-3 (owner decision 28 Nov): per-user colour studio + user-made shareable themes. KV only (no migration).

Colour studio (appearance.colorStudio.enabled, off by default)
  GET  /me/theme-colors                       my colours per module (glow / hush kept separate)
  PUT  /me/theme-colors {module, colors, adjust?}
       colors: bg, surface, ink, primary, accent (#RRGGBB). WCAG AA is enforced with config_resolver.contrast():
       ink on bg and on surface ≥ 4.5:1 (text), white on primary ≥ 4.5:1 (button text), accent on bg ≥ 3:1 (icons, UI).
       A failing pair is refused with the reason — or, with adjust=true, fixed (ink → black/white, primary/accent darkened
       or lightened in steps) and the response says what changed.
       keep=false (features.phoneColors, OFF): check the colours and give them back, keep nothing here; an earlier copy is deleted.
  DELETE /me/theme-colors?module=             back to the admin theme
Shared themes (appearance.sharedThemes.enabled, off by default; maxPublished per person)
  POST /me/themes {name ≤40, module, colors, wallpaper?: preset id, font?: system|rounded|serif|mono}
       → {code, path:"/t/<code>"}. Only colours, a preset wallpaper id and a font name — no URLs, code or free text.
  GET  /me/themes · DELETE /me/themes/{code}
  GET  /themes/{code}                         preview data (not hidden); importing = PUT /me/theme-colors with it
  POST /themes/{code}/report {details}        → a Speak Up ticket (target theme) in the moderation queue
  GET  /admin/themes?reported=  · POST /admin/themes/{code}/hide|unhide   moderation perm, audited
Account erasure: erase(db, uid) removes my colours and my published themes (called from routes_trust.purge_user)."""
import re
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .ratelimit import write_limit, ip_limit
from .security import current_user, audit
from .perms import perm

router = APIRouter(tags=["appearance"])
MOD = perm("moderation")
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
KEYS = ("bg", "surface", "ink", "primary", "accent")
FONTS = ("system", "rounded", "serif", "mono")
Module = Literal["glow", "hush"]


def _cfg(db: Session, u: M.User | None) -> dict:
    from . import config_resolver as R
    from .appearance_cfg import DEFAULT
    return (R.resolve(db, u) or {}).get("appearance") or DEFAULT


# CAT10K entries these features belong to (catalog10k.item_id): M005 Color studio · A01; M010 Theme library · A01 browse,
# A09 export (publish), A10 report. The catalogue switch is the admin's kill switch on top of the appearance config.
CAT = {"colorStudio": "00401", "sharedThemes": "00901", "publish": "00981", "report": "00991"}

def _gate(db: Session, u: M.User | None, key: str, app: str = "glow", cat: str | None = None):
    if not (_cfg(db, u).get(key) or {}).get("enabled"): raise HTTPException(403, "This feature is turned off")
    from .catalog10k import require_on
    require_on(db, CAT[cat or key], app)


def _kv(db: Session, ns: str, key: str):
    r = db.get(M.KV, (ns, key)); return r


def _put(db: Session, ns: str, key: str, v):
    r = db.get(M.KV, (ns, key))
    if r: r.value = v
    else: db.add(M.KV(ns=ns, key=key, value=v))


# ---------- contrast ----------
def _mix(h: str, to: str, t: float) -> str:
    a = [int(h[i:i + 2], 16) for i in (1, 3, 5)]; b = [int(to[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(a, b))


def _towards(h: str, against: str, need: float) -> str | None:
    """Darken or lighten h in 5 % steps until it reaches `need` contrast with `against`."""
    from .config_resolver import contrast
    for target in ("#000000", "#FFFFFF"):
        for i in range(1, 21):
            c = _mix(h, target, i / 20)
            if contrast(c, against) >= need: return c
    return None


RULES = (("ink", "bg", 4.5, "text on the background"), ("ink", "surface", 4.5, "text on cards"),
         ("primary", "#FFFFFF", 4.5, "white text on buttons"), ("accent", "bg", 3.0, "icons and highlights on the background"))


def check(colors: dict, adjust: bool) -> tuple[dict, list[str]]:
    from .config_resolver import contrast
    c = {k: colors[k].upper() for k in KEYS}; notes = []
    for fg, bg, need, what in RULES:
        other = bg if bg.startswith("#") else c[bg]
        r = contrast(c[fg], other)
        if r >= need: continue
        if not adjust: raise HTTPException(400, f"{fg} vs {bg if not bg.startswith('#') else 'white'}: contrast {r:.2f}:1 — {what} needs at least {need}:1 (WCAG AA). Pick a darker/lighter colour, or send adjust=true.")
        if fg == "ink": fixed = max(("#000000", "#FFFFFF"), key=lambda x: min(contrast(x, c["bg"]), contrast(x, c["surface"])))
        else: fixed = _towards(c[fg], other, need)
        if not fixed or contrast(fixed, other) < need: raise HTTPException(400, f"Couldn't make {fg} readable on {bg} — choose other colours")
        notes.append(f"{fg} changed {c[fg]} → {fixed} so {what} reaches {need}:1"); c[fg] = fixed
    if contrast(c["ink"], c["surface"]) < 4.5: raise HTTPException(400, "Text can't be readable on both background and cards — bring bg and surface closer")
    return c, notes


class Colors(BaseModel):
    model_config = {"extra": "forbid"}
    bg: str = Field(pattern=HEX.pattern); surface: str = Field(pattern=HEX.pattern); ink: str = Field(pattern=HEX.pattern)
    primary: str = Field(pattern=HEX.pattern); accent: str = Field(pattern=HEX.pattern)


class MyColorsIn(BaseModel):
    module: Module; colors: Colors; adjust: bool = False; keep: bool = True


def studio_on(db: Session, u: M.User | None) -> bool: return bool((_cfg(db, u).get("colorStudio") or {}).get("enabled"))


@router.get("/me/theme-colors")
def my_colors(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import photo_colours as PC
    on = studio_on(db, u); r = _kv(db, "usertheme", u.id); v = (r.value if r else None) or {}
    return {"enabled": on or PC.may(db, u, "app") or PC.may(db, u, "chats"), "colors": PC.mine(db, u, v, on)}      # colours made from a photo (photoColours) ask their own switch


@router.put("/me/theme-colors")
def set_colors(b: MyColorsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u, "colorStudio", "hush" if b.module == "hush" else "glow")
    if not b.keep:
        from .realtime import feature
        if not feature(db, u, "phoneColors"): raise HTTPException(403, "This feature is turned off")
    c, notes = check(b.colors.model_dump(), b.adjust)
    if not b.keep:
        clear_colors(b.module, u, db)
        return {"module": b.module, "colors": c, "adjusted": notes, "kept": False}
    r = _kv(db, "usertheme", u.id); v = dict(r.value) if r else {}
    v[b.module] = c; v = {**v, "photo": [m for m in v.get("photo") or [] if m != b.module]}; _put(db, "usertheme", u.id, v if v["photo"] else {k: x for k, x in v.items() if k != "photo"}); db.commit()
    return {"module": b.module, "colors": c, "adjusted": notes}


@router.delete("/me/theme-colors")
def clear_colors(module: Module, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _kv(db, "usertheme", u.id)
    if r and module in (r.value or {}): v = {k: x for k, x in r.value.items() if k != module}; r.value = {**v, "photo": [m for m in v["photo"] if m != module]} if v.get("photo") else v; db.commit()
    return {"ok": True}


# ---------- shared themes ----------
NAME_BAD = re.compile(r"(https?:|www\.|\.(com|in|net|org|io|app)\b|@|<|>|javascript:|\d{6,})", re.I)


def _name_ok(name: str):
    from .routes_pages import safe_md
    from .v2common import RESERVED
    n = " ".join(name.split())
    if not 2 <= len(n) <= 40: raise HTTPException(400, "Theme names are 2–40 characters")
    if NAME_BAD.search(n): raise HTTPException(400, "Theme names can't contain links, handles or long numbers")
    if any(w.lower() in RESERVED for w in re.findall(r"\w+", n)): raise HTTPException(400, "That name uses a reserved word")
    safe_md(n)
    return n


class ThemeIn(BaseModel):
    model_config = {"extra": "forbid"}  # only colours, a preset wallpaper id and a font — any other field (URL, code, text) is refused
    name: str = Field(max_length=60); module: Module; colors: Colors
    wallpaper: str | None = Field(default=None, pattern=r"^[a-z0-9-]{2,20}$"); font: Literal[FONTS] = "system"  # type: ignore[valid-type]


def _theme_json(t: dict, mine: bool = False) -> dict:
    out = {k: t[k] for k in ("code", "name", "module", "colors", "wallpaper", "font", "at")}
    if mine: out |= {"hidden": t.get("hidden", False), "reports": t.get("reports", 0)}
    return out


@router.post("/me/themes")
def publish(b: ThemeIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _gate(db, u, "sharedThemes", cat="publish")
    cfg = _cfg(db, u); limit = int((cfg.get("sharedThemes") or {}).get("maxPublished", 10))
    db.get(M.User, u.id, with_for_update=True)     # vibeloop2 LOW-2: one publish at a time per person, so two can't both pass the limit
    mine = list((_kv(db, "themesby", u.id).value if _kv(db, "themesby", u.id) else []) or [])
    if len(mine) >= limit: raise HTTPException(409, f"You can publish up to {limit} themes — delete one first")
    name = _name_ok(b.name); c, _ = check(b.colors.model_dump(), False)
    if b.wallpaper and b.wallpaper not in {p["id"] for p in (cfg.get("wallpapers") or {}).get("presets", [])}: raise HTTPException(400, "Unknown wallpaper")
    for _ in range(8):                               # vibeloop2 LOW-1: never overwrite somebody else's theme on a collision
        code = secrets.token_hex(5).upper()
        if not _kv(db, "themes", code): break
    else: raise HTTPException(503, "Please try again")
    t = {"code": code, "owner": u.id, "name": name, "module": b.module, "colors": c, "wallpaper": b.wallpaper, "font": b.font, "at": M.now_ms(), "reports": 0, "hidden": False}
    _put(db, "themes", code, t); _put(db, "themesby", u.id, [*mine, code]); audit(db, u.handle, "theme.publish", f"{code} {name}"); db.commit()
    return {**_theme_json(t, True), "path": f"/t/{code}"}


@router.get("/me/themes")
def my_themes(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    codes = (_kv(db, "themesby", u.id).value if _kv(db, "themesby", u.id) else []) or []
    return [_theme_json(r.value, True) for c in codes if (r := _kv(db, "themes", c))]


@router.delete("/me/themes/{code}")
def unpublish(code: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _kv(db, "themes", code.upper())
    if not r or r.value.get("owner") != u.id: raise HTTPException(404, "Theme not found")
    db.delete(r); idx = _kv(db, "themesby", u.id)
    if idx: idx.value = [c for c in idx.value if c != code.upper()]
    audit(db, u.handle, "theme.delete", code.upper()); db.commit(); return {"ok": True}


@router.get("/themes/{code}")
def preview(code: str, _ip=Depends(ip_limit("theme_preview")), u: M.User = Depends(current_user), db: Session = Depends(get_db)):   # vibeloop5 LOW-b: no bulk code guessing; the IP limit runs before sign-in
    _gate(db, u, "sharedThemes")
    r = _kv(db, "themes", code.upper()[:16])
    if not r or r.value.get("hidden"): raise HTTPException(404, "Theme not found")
    return _theme_json(r.value)


class ReportIn(BaseModel):
    details: str = Field(min_length=3, max_length=500)


@router.post("/themes/{code}/report")
def report(code: str, b: ReportIn, u: M.User = Depends(write_limit("report")), db: Session = Depends(get_db)):
    from .catalog10k import require_on; require_on(db, CAT["report"], "glow")
    r = _kv(db, "themes", code.upper()[:16])
    if not r: raise HTTPException(404, "Theme not found")
    mark = f"{r.key}:{u.id}"                         # vibeloop2 MED-1 / vibeloop5 LOW-a: one report per person per theme; the count is distinct reporters
    if _kv(db, "themereport", mark): raise HTTPException(409, "You already reported this theme")
    from sqlalchemy.exc import IntegrityError
    try:
        with db.begin_nested(): db.add(M.KV(ns="themereport", key=mark, value={"at": M.now_ms()}))
    except IntegrityError: raise HTTPException(409, "You already reported this theme")   # vibeloop2 LOW-b: two at once, the second is a 409, not a 500
    from .routes_speakup import new_code
    now = M.now_ms()
    t = M.Ticket(code=new_code(db), reporter_id=u.id, category="violation", target_type="theme", target_id=r.key, details=b.details.strip(),
                 evidence=[], priority="normal", status="open", at=now, updated_at=now,
                 history=[{"at": now, "by": u.handle, "status": "open", "public": "We got it. Your ticket is in the queue."}])
    db.add(t); r.value = {**r.value, "reports": r.value.get("reports", 0) + 1}
    audit(db, u.handle, "theme.report", f"{r.key} ticket {t.code}"); db.commit()
    return {"ticket": t.code}


@router.get("/admin/themes")
def admin_list(reported: bool = Query(False), a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    from sqlalchemy import Integer, cast, func as F
    n = cast(F.coalesce(M.KV.value["reports"].as_string(), "0"), Integer)
    q = select(M.KV).where(M.KV.ns == "themes")
    if reported: q = q.where(n > 0)                  # vibeloop2 LOW-3: filtered, ordered and capped in SQL, never every theme in memory
    rows = [x.value for x in db.scalars(q.order_by(n.desc(), M.KV.key).limit(500))]
    return [{**_theme_json(x, True), "owner": x["owner"]} for x in rows]


@router.post("/admin/themes/{code}/{action}")
def moderate(code: str, action: Literal["hide", "unhide"], a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    r = _kv(db, "themes", code.upper()[:16])
    if not r: raise HTTPException(404, "Theme not found")
    r.value = {**r.value, "hidden": action == "hide", "hiddenBy": a.handle}
    audit(db, a.handle, f"theme.{action}", r.key); db.commit(); return _theme_json(r.value, True)


def erase(db: Session, uid: str):
    """Account erasure: my colours, my published themes and their index."""
    for ns, key in (("usertheme", uid),):
        if (r := db.get(M.KV, (ns, key))): db.delete(r)
    idx = db.get(M.KV, ("themesby", uid))
    for code in (idx.value if idx else []) or []:
        if (t := db.get(M.KV, ("themes", code))): db.delete(t)
    if idx: db.delete(idx)
