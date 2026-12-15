"""Admin promotions for our own products (owner 15 Dec, preview f9c4d54b "OK all"): extends the Promotion Centre, no second ad engine.

Adds, all OFF until an admin switches them on (promo_settings: places, products, ownDirect):
  formats   story, carousel, shorts, drift, blink (frames in style.frames: photo or video, own title, text and button each)
  places    stories, shorts, search, notifications, header, bottombar, raji, landing, signin, webapp, adsmgr; each has its own switch,
            and a higher OFF wins (kill switch > all promotions > place > product > the promotion itself). Never Hush, chats, calls or payments.
  product   style.product: an App Family app id (LoopVib, Hush, Glow, RAJI ...); its own switch; the button falls back to its store link
  who       segment.langs, platforms, gender (only what the person told us for ads, never guessed), newWithinDays / olderThanDays
  when      segment.days (0 = Monday, India time), hours [from, to), totalCap (views in all, server counted)
  cost      style.billing {mode free|paid, dailyPaise, totalPaise}: paid is recorded for reports only, nothing is ever charged
  publish   POST /admin/promotions/{pid}/publish-own: an own-brand promotion goes live at once, without a second reviewer,
            only while ownDirect is ON; every check of a normal publish still runs, and it is recorded."""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm

router = APIRouter()
MKT = perm("marketing")
NEW_SURFACES = ("stories", "shorts", "search", "notifications", "header", "bottombar", "raji", "landing", "signin", "webapp", "adsmgr")
WEB_SURFACES = ("web", "landing", "signin", "webapp", "adsmgr")      # public pages: nobody is signed in, so no audience rules apply
NEW_FORMATS = ("story", "carousel", "shorts", "drift", "blink")
FRAMED = ("story", "carousel")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


class Frame(BaseModel):
    url: str = Field(max_length=300, pattern=r"^(https://\S+|/media/[\w.-]+)$"); kind: str = Field(pattern="^(image|video)$")
    title: str = Field(default="", max_length=80); text: str = Field(default="", max_length=200); alt: str = Field(default="", max_length=200)
    ctaLabel: str = Field(default="", max_length=30); ctaUrl: str | None = Field(default=None, max_length=300, pattern=r"^(https://\S+|(?:loopvib|vibeloop)://open/\S+)$")

class Billing(BaseModel):
    mode: str = Field(default="free", pattern="^(free|paid)$"); dailyPaise: int = Field(default=0, ge=0, le=10**10); totalPaise: int = Field(default=0, ge=0, le=10**11)

class SegPlus(BaseModel):
    langs: list[str] = Field(default_factory=list, max_length=22); platforms: list[str] = Field(default_factory=list, max_length=3)
    gender: str = Field(default="all", pattern="^(all|female|male)$"); newWithinDays: int = Field(default=0, ge=0, le=3650); olderThanDays: int = Field(default=0, ge=0, le=3650)
    days: list[int] = Field(default_factory=list, max_length=7); hours: list[int] = Field(default_factory=list, max_length=2); totalCap: int = Field(default=0, ge=0, le=10**9)


def validate(db: Session, b) -> None:
    """Called from promotions._validate for the new parts only; the old rules stay as they were."""
    st = b.style.model_dump() if hasattr(b.style, "model_dump") else dict(b.style or {})
    extra = getattr(b.style, "model_extra", None) or {}
    st.update(extra)
    frames = [Frame(**f) for f in st.get("frames") or []]
    if b.format in FRAMED and not 2 <= len(frames) <= 10: raise HTTPException(400, f"A {b.format} needs 2 to 10 frames")
    if b.format in ("shorts", "drift") and not (b.media and b.media.kind == "video") and not frames: raise HTTPException(400, f"A {b.format} promotion needs a video")
    if b.format == "blink" and not b.media: raise HTTPException(400, "A blink needs a picture or a short video")
    if st.get("billing"): Billing(**st["billing"])
    seg = SegPlus(**{k: v for k, v in (b.segment.model_dump() if hasattr(b.segment, "model_dump") else {}).items() if k in SegPlus.model_fields})
    if any(not 0 <= d <= 6 for d in seg.days) or (seg.hours and (len(seg.hours) != 2 or not 0 <= seg.hours[0] < seg.hours[1] <= 24)): raise HTTPException(400, "days are 0-6 (Monday first); hours are [from, to) within 0-24")
    if any(p not in ("android", "ios", "web") for p in seg.platforms): raise HTTPException(400, "platforms: android, ios, web")
    if (p := st.get("product")) is not None:
        from .app_family import apps
        if p not in {a.get("id") for a in apps(db)}: raise HTTPException(400, "Pick a product from App Family")
    if set(b.surfaces) & set(WEB_SURFACES) and (seg.langs or seg.platforms or seg.gender != "all" or seg.newWithinDays or seg.olderThanDays):
        raise HTTPException(400, "Website places show to visitors who aren't signed in: no audience rules there")


def place_on(s: dict, surface: str | None) -> bool:
    return surface is None or bool((s.get("places") or {}).get(surface, surface not in NEW_SURFACES))

def product_on(s: dict, p) -> bool:
    prod = (p.style or {}).get("product")
    return prod is None or (s.get("products") or {}).get(prod) is True

def audience_ok(db: Session, s: dict, p, u: M.User, platform: str, now: int, served_total: dict) -> bool:
    seg = p.segment or {}
    if not product_on(s, p): return False
    t = dt.datetime.fromtimestamp(now / 1000, IST)
    if seg.get("days") and t.weekday() not in seg["days"]: return False
    if (h := seg.get("hours")) and not h[0] <= t.hour < h[1]: return False
    if seg.get("platforms") and platform not in seg["platforms"]: return False
    if seg.get("langs") and ((u.profile or {}).get("lang") or "en") not in seg["langs"]: return False
    age = (now - (u.created_at or now)) / 86_400_000
    if seg.get("newWithinDays") and age > seg["newWithinDays"]: return False
    if seg.get("olderThanDays") and age < seg["olderThanDays"]: return False
    if seg.get("gender", "all") != "all":
        from .ad_people import about
        if about(db, u).get("gender") != seg["gender"]: return False      # only what the person told us; unknown never matches
    if (cap := seg.get("totalCap")):
        if p.id not in served_total:
            from .promotions import PromotionEvent
            served_total[p.id] = db.scalar(select(func.count()).select_from(PromotionEvent).where(PromotionEvent.promotion_id == p.id, PromotionEvent.type == "serve")) or 0
        if served_total[p.id] >= cap: return False
    return True

def card_extra(db: Session, p) -> dict:
    st = p.style or {}; out = {}
    if st.get("frames"): out["frames"] = st["frames"]
    if (prod := st.get("product")):
        from .app_family import apps
        a = next((x for x in apps(db) if x.get("id") == prod), None)
        if a: out["product"] = {"id": prod, "name": a.get("name"), "android": a.get("android"), "ios": a.get("ios"), "web": a.get("web")}
    return out


@router.post("/admin/promotions/{pid}/publish-own")
def publish_own(pid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    from .promo_settings import settings
    from . import promotions as P
    if settings(db)["ownDirect"] is not True: raise HTTPException(403, "Direct publishing of our own promotions is switched off")
    p = P._get(db, pid)
    if p.klass not in P.OWN_CLASSES: raise HTTPException(400, "Only our own promotions (From LoopVib) can go live directly")
    if p.status not in ("draft", "changes_requested", "approved", "paused"): raise HTTPException(409, f"Can't publish from {p.status}")
    P._validate(db, P._as_input(p)); P._recheck(db, p)
    p.status, p.reviewer, p.updated_at = "live", a.handle, M.now_ms()
    P._log(db, p, "publish_own", a, "own promotion, published directly"); db.commit()
    return P.pj(p, a)
