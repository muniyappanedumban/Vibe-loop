"""One watermark service (owner spec 28 Nov §5). Paid files (#174) and Glow media downloads use the same label.

The label is a visible overlay text the app draws (and the render worker burns in once §4 variants land). It
discourages re-sharing; it cannot stop a determined copier, and the app says so. Never contains private data:
public handles + a short reference only."""

KEYS = ("burnedWatermark", "mediaDownloads")


def _plain_for_everyone(db) -> bool:
    """No layer but the base, no person, hold, mode, rollout or per-person toggle mentions either key: then every downloader gets the
    burned copy (wm_copy.py asks per downloader). Anything narrower, even an ON, keeps the watermark-free SKU closed."""
    from sqlalchemy import select, or_
    from . import models as M, feature_registry as F
    from .config_resolver import layers, USER_NS
    for name, layer in layers(db).items():
        if name != "base" and any(k in ((layer or {}).get("features") or {}) for k in KEYS): return False
    for d in (F.holds(db), F.rollouts(db), F.modes(db), F.user_toggles(db)):
        if any(k in (d or {}) for k in KEYS): return False
    has = or_(*[M.KV.value[("features", k)].as_string().is_not(None) for k in KEYS])
    return db.scalar(select(M.KV.key).where(M.KV.ns == USER_NS, has).limit(1)) is None


def burned_in(db=None) -> bool:
    """True only while burnedWatermark (and its parent mediaDownloads) is plainly ON for everyone: wm_copy.py then burns the mark into
    every free download. Otherwise the "watermark" is, for someone, only a label the app draws, so a watermark-free unlock would sell
    them the same file: its SKU cannot go live. Going live still needs payments on, which only the owner can switch."""
    from .realtime import feature
    def ask(s): return feature(s, None, "burnedWatermark") is True and _plain_for_everyone(s)
    if db is not None: return ask(db)
    from .db import SessionLocal
    with SessionLocal() as s: return ask(s)

NOTE = "Shown on the file to discourage re-sharing; it can't stop a determined copier."

def label(mark: str, viewer_handle: str, ref: str) -> str:
    """mark: Mark text of the author (look_of)."""
    return f"{mark} · saved by {viewer_handle} · {ref}"[:160]


# ---------------- what the mark says and how it looks (owner 16 Dec: name, designs, date or time, place, days, each creator's own choice) ----------------
import re
from datetime import datetime, timedelta, timezone
IST = timezone(timedelta(hours=5, minutes=30))
DESIGNS = ("pill", "light", "brand", "outline", "plain", "stamp")
DATES, PLACES = ("off", "date", "time"), ("off", "admin", "poster")
_INDIA = "\u0900-\u0D7F\u1C50-\u1C7F\uABC0-\uABFF\uAAE0-\uAAFF"      # the Indian scripts whose fonts we ship
_WORDS = re.compile(rf"[A-Za-z0-9{_INDIA}][A-Za-z0-9 .,&'@+_()\-{_INDIA}\u200C\u200D]*")
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
OWN = {"on": True, "person": True, "date": True, "place": False, "design": ""}      # a creator's own choices; their place only if they say so


def _day(s: str) -> bool:
    try: return bool(_DAY.fullmatch(s)) and bool(datetime.strptime(s, "%Y-%m-%d"))
    except ValueError: return False

def problem(w: dict) -> str | None:
    """Why the admin's words, design, days or place can't be saved."""
    if "name" in w and (not isinstance(w["name"], str) or len(w["name"]) > 30 or not _WORDS.fullmatch(w["name"])): return "The watermark name is 1 to 30 letters, numbers, spaces or . , & ' @ + _ - ( )"
    if w.get("placeText") and (not isinstance(w["placeText"], str) or len(w["placeText"]) > 40 or not _WORDS.fullmatch(w["placeText"])): return "The watermark place is up to 40 letters, numbers, spaces or . , & ' @ + _ - ( )"
    for k, known in (("design", DESIGNS), ("date", DATES), ("place", PLACES)):
        if k in w and w[k] not in known: return f"watermark.{k}: {', '.join(known)}"
    for k in ("from", "to"):
        if w.get(k) not in (None, "") and not (isinstance(w[k], str) and _day(w[k])): return "The watermark's first and last day are dates like 2026-12-25"
    if w.get("from") and w.get("to") and w["to"] < w["from"]: return "The watermark's last day is before its first day"
    return None

def settings_for(db, u) -> dict:
    """The admin's watermark settings for this person (everyone, then their zone and plan)."""
    from .config_resolver import resolve
    from .entitlements import WATERMARK
    return {**WATERMARK, **(resolve(db, u).get("watermark") or {})}

def own(u) -> dict:
    v = (u.settings or {}).get("watermark"); v = v if isinstance(v, dict) else {}
    return {**OWN, **{k: v[k] for k in ("on", "person", "date", "place") if isinstance(v.get(k), bool)}, **({"design": v["design"]} if v.get("design") in DESIGNS else {})}

def closed(w: dict, u, now: datetime | None = None) -> str | None:
    """Why this person's photos and videos carry no mark today; None: they do."""
    today = (now or datetime.now(IST)).strftime("%Y-%m-%d")
    if not w["enabled"] or not w["brand"]: return "watermarks are off"
    if (w["from"] and today < w["from"]) or (w["to"] and today > w["to"]): return "watermarks don't run today"
    return "the creator switched it off" if w["choice"] and not own(u)["on"] else None

def look_of(db, u, post=None, at: int | None = None) -> dict | None:
    """Everything the mark needs: its parts in order, the design, where, how big and how strong. None: no mark. post: its day and its place."""
    w = settings_for(db, u); me = own(u)
    if closed(w, u): return None
    mine = w["choice"]; parts = [u.handle] if w["person"] and (me["person"] or not mine) else []
    parts.append(w["name"])
    when = at or (post.at if post is not None else None)
    if w["date"] != "off" and when and (me["date"] or not mine):
        d = datetime.fromtimestamp(when / 1000, IST); day = f"{d.day} {d:%b %Y}"
        parts.append(day if w["date"] == "date" else f"{day}, {d.hour % 12 or 12}:{d:%M} {'am' if d.hour < 12 else 'pm'}")
    if w["place"] == "admin" and w["placeText"]: parts.append(w["placeText"])
    elif w["place"] == "poster" and me["place"] and post is not None:
        at_place = " ".join((post.place or "").split())[:40]      # what the creator wrote on the post, never where the phone is
        if _WORDS.fullmatch(at_place): parts.append(at_place)
    return {"parts": parts, "design": (me["design"] if mine else "") or w["design"], "position": w["position"], "size": w["size"], "opacity": w["opacity"]}

def text_of(look: dict) -> str: return " · ".join(look["parts"])


def _two(look: dict) -> bool: return len(look["parts"]) > 1 and (look.get("design") == "stamp" or len(text_of(look)) > 34)

def share(look: dict) -> float:
    """Part of the picture's width: the admin's size, never so small that it can't be read; more when there are details on a second line."""
    return max(0.6 if _two(look) and len(look["parts"]) > 2 else 0.25, look["size"])


def draw(look: dict, wide: int, path: str) -> None:
    """The mark as a picture with a clear ground, `wide` pixels across. One line; `stamp`, and any long mark, has the details on a second line."""
    from PIL import Image, ImageDraw
    from .layer_export import _font
    px = 160; strong = max(0.2, look["opacity"]); parts = list(look["parts"]); design = look.get("design", "pill")
    two = _two(look)
    head = [parts[0], *([parts[1]] if parts[0].startswith("@") and len(parts) > 2 else [])] if two else parts
    rows = [(head, 1.0)] + ([(parts[len(head):], 0.9)] if two else [])
    def runs(ps):      # each part with a font that can write it
        out = []
        for i, p in enumerate(ps): out += ([(" · ", _font("·"))] if i else []) + [(p, _font(p))]
        return out
    lines = []
    for ps, scale in rows:
        rs = runs(ps); w = int(sum(f.getlength(t) for t, f in rs)) + 8; img = Image.new("L", (max(1, w), int(px * 1.5)), 0); d = ImageDraw.Draw(img); x = 4
        for t, f in rs: d.text((x, int(px * 1.12)), t, font=f, fill=255, anchor="ls"); x += f.getlength(t)
        lines.append(img if scale == 1 else img.resize((max(1, int(img.width * scale)), int(img.height * scale))))
    pad = px // 2; W = max(i.width for i in lines) + 2 * pad; H = sum(i.height for i in lines) + pad
    ink = Image.new("L", (W, H), 0); y = pad // 2
    for i in lines: ink.paste(i, ((W - i.width) // 2, y)); y += i.height
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(out); box = (0, 0, W - 1, H - 1); r = H // 2 if not two else H // 5; a = int(255 * strong)
    if design == "pill": d.rounded_rectangle(box, radius=r, fill=(0, 0, 0, min(255, int(180 * strong))))
    elif design == "light": d.rounded_rectangle(box, radius=r, fill=(255, 255, 255, int(230 * strong)))
    elif design == "outline": d.rounded_rectangle(box, radius=r, fill=(0, 0, 0, int(120 * strong)), outline=(255, 255, 255, a), width=px // 14)
    elif design == "brand":
        g = Image.new("RGBA", (W, 1)); g.putdata([tuple(int(p + (q - p) * x / max(1, W - 1)) for p, q in zip((47, 107, 255), (124, 92, 255))) + (a,) for x in range(W)])
        m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).rounded_rectangle(box, radius=r, fill=255); out.paste(g.resize((W, H)), (0, 0), m)
    elif design == "stamp":
        d.rounded_rectangle(box, radius=r, fill=(0, 0, 0, int(140 * strong)), outline=(255, 255, 255, a), width=px // 12)
        d.rounded_rectangle((px // 6, px // 6, W - 1 - px // 6, H - 1 - px // 6), radius=max(1, r - px // 6), outline=(255, 255, 255, int(150 * strong)), width=px // 28)
    else:      # plain: words with a soft dark edge, so they show on a white wall too
        from PIL import ImageFilter
        edge = ink.filter(ImageFilter.GaussianBlur(px // 16)).point(lambda v: min(255, v * 2)); out.paste((0, 0, 0, int(170 * strong)), (0, 0), edge)
        out.putalpha(edge.point(lambda v: int(v * 0.66 * strong)))
    top = Image.new("RGBA", (W, H), ((14, 28, 68) if design == "light" else (255, 255, 255)) + (0,)); top.putalpha(ink.point(lambda v: int(v * max(0.75, strong))))      # the words stay readable when the admin makes the ground faint
    Image.alpha_composite(out, top).resize((wide, max(1, round(H * wide / W)))).save(path)


# ---------------- the creator's own choices ----------------
from fastapi import APIRouter, Body, Depends, HTTPException
from .db import get_db
from .security import current_user
router = APIRouter(tags=["watermark"])

def _mine(db, u) -> dict:
    """What this person may decide, and what they chose. parts: only what the admin's mark has."""
    w = settings_for(db, u); asks = w["place"] == "poster"; live = w["enabled"] and w["brand"] and (w["choice"] or asks)
    look = look_of(db, u)
    return {"open": live, "choice": live and w["choice"], "parts": [p for p, ok in (("person", w["choice"] and w["person"]), ("date", w["choice"] and w["date"] != "off"), ("place", asks)) if ok and live],
            "designs": list(DESIGNS) if live and w["choice"] else [], **own(u), "design": own(u)["design"] or w["design"], "text": text_of(look) if look else None}

@router.get("/me/watermark/choices")
def my_choices(u=Depends(current_user), db=Depends(get_db)): return _mine(db, u)

@router.put("/me/watermark/choices")
def set_choices(b: dict = Body(...), u=Depends(current_user), db=Depends(get_db)):
    m = _mine(db, u); allowed = {*m["parts"], *(["on", "design"] if m["choice"] else [])}
    if not allowed: raise HTTPException(404, "Not available")
    if not b or set(b) - allowed: raise HTTPException(422, "You can choose: " + ", ".join(sorted(allowed)))
    if any(not isinstance(v, bool) for k, v in b.items() if k != "design") or ("design" in b and b["design"] not in DESIGNS): raise HTTPException(422, "Not a known choice")
    from .private_account import fresh_settings
    u = fresh_settings(db, u); u.settings = {**(u.settings or {}), "watermark": {**own(u), **b}}; db.commit()
    return _mine(db, u)
