"""Admin promotions for our own products (owner 15 Dec, preview f9c4d54b "OK all"): extends the Promotion Centre, no second ad engine.

Adds, all OFF until an admin switches them on (promo_settings: looks, places, products, ownDirect, notInterested):
  formats   story, carousel, shorts, drift, blink (frames in style.frames: photo or video, own title, text and button each)
  places    search, notifications, header, bottombar, raji, landing, webapp, adsmgr signin (owner 15 Dec: our own promotions only, below the form; R26 keeps every other ad out); every place, old ones too, has its own switch (stories = blinks, short videos = flicks),
            and a higher OFF wins (kill switch > all promotions > place > product > the promotion itself). Never Hush, chats, calls or payments.
  product   style.product: an App Family app id (LoopVib, Hush, Glow, RAJI ...); its own switch; the button falls back to its store link
  who       segment.langs, platforms, gender (only what the person told us for ads, never guessed), newWithinDays / olderThanDays
  when      segment.days (0 = Monday, India time), hours [from, to), totalCap (views in all, server counted)
  how often segment.lifetimeCap (1 = once only), everyHours (rest between two views); "Not interested" (event hide) ends it for that person while notInterested is ON
  report    GET /admin/promotions/{pid}/seen: views, people, repeat viewers, per day, zone, state, district, installed or not, and who saw it when (the list is audited)
  cost      style.billing {mode free|paid, dailyPaise, totalPaise}: paid is recorded for reports only, nothing is ever charged
  publish   POST /admin/promotions/{pid}/publish-own: an own-brand promotion goes live at once, without a second reviewer,
            only while ownDirect is ON; every check of a normal publish still runs, and it is recorded."""
import datetime as dt, re
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import case, select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm
from .ratelimit import IP_LIMITS, ip_limit
from .security import audit

router = APIRouter()
IP_LIMITS.setdefault("site_visit", (120, 60))
MKT = perm("marketing")
NEW_SURFACES = ("search", "notifications", "header", "bottombar", "raji", "landing", "webapp", "adsmgr", "signin", "profile", "business")
OWN_ONLY = ("signin", "profile", "business")      # owner 16 Dec: on a person's or a business's own page only our own promotions, after their content
SHOP_SURFACES = ("shophome", "shopkind", "shopsearch", "shoplist", "shopopen", "shopfoot", "shopside", "driverhome", "shophood", "shopstore", "shopbook", "lifthome", "storedesk")      # = promotions.SHOP_SURFACES; each starts OFF, switched by its places (shop_banners.save_slots)
WEB_SURFACES = ("web", "landing", "adsmgr", "signin")      # public pages: nobody is signed in, so no audience rules apply
NEW_FORMATS = ("story", "carousel", "shorts", "drift", "blink")
FRAMED = ("story", "carousel")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


class Frame(BaseModel):
    url: str = Field(max_length=300, pattern=r"^(https://\S+|/media/[\w.-]+)$"); kind: str = Field(pattern="^(image|video)$")
    title: str = Field(default="", max_length=80); text: str = Field(default="", max_length=200); alt: str = Field(default="", max_length=200)
    ctaLabel: str = Field(default="", max_length=30); ctaUrl: str | None = Field(default=None, max_length=300, pattern=r"^(https://\S+|(?:loopvib|vibeloop)://open/\S+)$")

class Billing(BaseModel):
    mode: str = Field(default="free", pattern="^(free|paid)$"); dailyPaise: int = Field(default=0, ge=0, le=10**10); totalPaise: int = Field(default=0, ge=0, le=10**11)
    per1000Paise: int = Field(default=0, ge=0, le=10**9)      # our own price for 1,000 views, for planning: with it the promotion stops when its views are worth the total. Nothing is charged

class SegPlus(BaseModel):
    langs: list[str] = Field(default_factory=list, max_length=22); platforms: list[str] = Field(default_factory=list, max_length=3)
    people: str = Field(default="everyone", pattern="^(everyone|buyers|stores|drivers|creators)$")      # make_send.py: who they are here
    gender: str = Field(default="all", pattern="^(all|female|male)$"); newWithinDays: int = Field(default=0, ge=0, le=3650); olderThanDays: int = Field(default=0, ge=0, le=3650)
    days: list[int] = Field(default_factory=list, max_length=7); hours: list[int] = Field(default_factory=list, max_length=2); totalCap: int = Field(default=0, ge=0, le=10**9)
    lifetimeCap: int = Field(default=0, ge=0, le=1000); everyHours: int = Field(default=0, ge=0, le=720)      # per person: in all (1 = once only), and the rest between two views
    installed: str = Field(default="all", pattern="^(all|yes|no)$")      # is the promoted app on this phone? The app says so; unknown never matches


def validate(db: Session, b) -> None:
    """Called from promotions._validate for the new parts only; the old rules stay as they were."""
    st = b.style.model_dump(); frames = b.style.frames
    if b.format in FRAMED and not 2 <= len(frames) <= 10: raise HTTPException(400, f"A {b.format} needs 2 to 10 frames")
    if b.format in ("shorts", "drift") and not (b.media and b.media.kind == "video") and not frames: raise HTTPException(400, f"A {b.format} promotion needs a video")
    if b.format == "blink" and not b.media: raise HTTPException(400, "A blink needs a picture or a short video")
    seg = b.segment
    if any(not 0 <= d <= 6 for d in seg.days) or (seg.hours and (len(seg.hours) != 2 or not 0 <= seg.hours[0] < seg.hours[1] <= 24)): raise HTTPException(400, "days are 0-6 (Monday first); hours are [from, to) within 0-24")
    if set(b.surfaces) & {"profile", "business"} and (b.klass not in ("essential", "official", "internal") or not b.skippable): raise HTTPException(400, "Profile and business pages take our own promotions only, and people can always close them")
    if "signin" in b.surfaces and (b.klass not in ("essential", "official", "internal") or not b.skippable): raise HTTPException(400, "Sign-in takes our own promotions only, and people can always close them")
    if any(p not in ("android", "ios", "web") for p in seg.platforms): raise HTTPException(400, "platforms: android, ios, web")
    if (p := st.get("product")) is not None:
        from .routes_app_family import live
        if p not in live(db)["apps"]: raise HTTPException(400, "Pick a product from App Family")
    if set(b.style.pages) - set(SITE_PAGES): raise HTTPException(400, "Website pages: " + ", ".join(SITE_PAGES))
    subs(b.style.subs)
    for w in b.style.words.values(): subs(w.subs)
    if b.style.yearly and (not b.startAt or not b.endAt or b.endAt - b.startAt > MOST_DAYS * 86_400_000): raise HTTPException(400, f"Every year needs a start and an end, at most {MOST_DAYS} days apart")
    from .promo_report import validate as more, rules
    more(b)
    if set(b.surfaces) & set(WEB_SURFACES) and (rules(seg.model_dump()) or seg.langs or seg.platforms or seg.gender != "all" or seg.newWithinDays or seg.olderThanDays):
        raise HTTPException(400, "Website places show to visitors who aren't signed in: no audience rules there")


SITE_PAGES = ("home", "hush", "glow", "raji", "features", "products", "creators", "business", "advertisers", "about", "local")      # local: idea 12, the monthly "Made in Dharmapuri" story (features.madeInDharmapuri)      # pages of the public website with a place for one promotion
MOST_DAYS = 60      # a yearly promotion is a festival or a season, not the whole year

def window(p, now: int) -> tuple[int | None, int | None]:
    """Start and end. A yearly one moves to its next year, same day and hour in India, once this year's has ended. For fixed dates: a festival whose date moves needs its own dates each year."""
    a, z = p.start_at, p.end_at
    if not ((p.style or {}).get("yearly") is True and a and z) or z > now: return a, z
    s = dt.datetime.fromtimestamp(a / 1000, IST); y = max(s.year, dt.datetime.fromtimestamp(now / 1000, IST).year - 1)
    while True:
        try: n = int(s.replace(year=y).timestamp() * 1000)
        except ValueError: n = int(s.replace(year=y, day=28).timestamp() * 1000)      # 29 February
        if n + (z - a) > now: return n, n + (z - a)
        y += 1

def subs(text: str) -> list[dict]:
    """"0:03 words", one line each, later than the line before. Raises on a line that can't be read."""
    out: list[dict] = []
    for i, line in enumerate([x.strip() for x in (text or "").splitlines() if x.strip()], 1):
        m = re.match(r"^(\d{1,2}):([0-5]\d)\s+(\S.{0,119})$", line)
        if not m: raise HTTPException(400, f"Subtitle line {i}: write it like 0:03 Hello (up to 120 letters)")
        at = int(m[1]) * 60 + int(m[2])
        if out and at <= out[-1]["at"]: raise HTTPException(400, f"Subtitle line {i}: its time must be after the line before")
        out.append({"at": at, "text": m[3].strip()})
    if len(out) > 60: raise HTTPException(400, "Up to 60 subtitle lines")
    return out

def subs_of(p, lang: str) -> dict:
    """This person's language when that version is checked and has its own lines, else the promotion's."""
    st = p.style or {}; w = (st.get("words") or {}).get(lang) or {}
    try: got = subs((w.get("subs") if w.get("on") is True else "") or st.get("subs") or "")
    except HTTPException: got = []
    return {"subs": got} if got else {}


def place_on(s: dict, surface: str | None) -> bool:
    return surface is None or bool((s.get("places") or {}).get(surface, surface not in NEW_SURFACES + SHOP_SURFACES))

def product_on(s: dict, p) -> bool:
    prod = (p.style or {}).get("product")
    return prod is None or (s.get("products") or {}).get(prod) is True

def product_here(db: Session, p, u: M.User) -> bool:
    """A product sold only in some states, cities or languages (App Family) is promoted only there. What we don't know never matches."""
    if not (prod := (p.style or {}).get("product")): return True
    from .routes_app_family import live, _shown_here
    a = live(db)["apps"].get(prod) or {}; langs = (a.get("product") or {}).get("langs") or []
    return (prod == "vibeloop" or _shown_here(a, u)) and (not langs or ((u.profile or {}).get("lang") or "en") in langs)

def time_ok(p, now: int) -> bool:
    seg = p.segment or {}; t = dt.datetime.fromtimestamp(now / 1000, IST); h = seg.get("hours")
    return not (seg.get("days") and t.weekday() not in seg["days"]) and not (h and not h[0] <= t.hour < h[1])

def phone_apps(db: Session, u: M.User, has: str, lacks: str) -> dict | None:
    """Which of OUR OWN apps this phone says it has. Used only while appCheck is ON and the person allows personal ads; names we don't know are dropped; nothing is kept but the promotion's own count."""
    from .promo_settings import settings
    from .ads_auction import personalized
    if not (has or lacks) or settings(db)["appCheck"] is not True or not personalized(u, db): return None
    from .routes_app_family import live
    ours = set(live(db)["apps"]); return {**{k: "no" for k in lacks.split(",") if k in ours}, **{k: "yes" for k in has.split(",") if k in ours}}

def tapped(db: Session, pid: str) -> dict:
    """After a tap: how many people stayed at what it opened (the app says so), how many opened a business account within 7 days, and the website's own anonymous counts."""
    from .models_ads import Advertiser
    from .promotions import PromotionEvent as E
    tap = select(E.user_id, func.min(E.at).label("at")).where(E.promotion_id == pid, E.type == "click").group_by(E.user_id).subquery()
    came = db.scalar(select(func.count(func.distinct(E.user_id))).join(tap, tap.c.user_id == E.user_id).where(E.promotion_id == pid, E.type == "visit")) or 0
    biz = db.scalar(select(func.count()).select_from(tap).join(Advertiser, Advertiser.owner_id == tap.c.user_id).where(Advertiser.at >= tap.c.at, Advertiser.at <= tap.c.at + 7 * 86_400_000)) or 0
    r = db.get(M.KV, (SITE, pid)); v = (r.value if r else None) or {}
    return {"visited": came, "businessAfter": biz, "siteTaps": int(v.get("tap") or 0), "siteSignups": int(v.get("signup") or 0), "siteViews": int(v.get("view") or 0)}

SITE = "promoSite"      # KV promoSite/<promotion> = {view, tap, signup}: plain numbers, nothing about the visitor

class SiteIn(BaseModel):
    id: str = Field(max_length=40, pattern=r"^[A-Za-z0-9_]+$"); what: str = Field(pattern="^(tap|signup|view)$")

@router.post("/public/promos/count", status_code=204, dependencies=[Depends(ip_limit("site_visit"))])
def site_count(b: SiteIn, db: Session = Depends(get_db)):
    """A tap on our own website's promotion, and an account made there afterwards. Counted only while tapResults is ON and the promotion is live on a website place. No cookie, no id, no address is kept."""
    from .help_center import _bump
    from .promo_settings import live, settings
    from .promotions import Promotion, effective
    p = db.get(Promotion, b.id)
    if p and live(db) and settings(db)["tapResults"] is True and effective(p) == "live" and set(p.surfaces or []) & set(WEB_SURFACES): _bump(db, SITE, b.id, b.what); db.commit()
    return Response(status_code=204)

def look_on(s: dict, p) -> bool: return p.format not in NEW_FORMATS or (s.get("looks") or {}).get(p.format) is True

def public_ok(s: dict, p, now: int) -> bool: return product_on(s, p) and look_on(s, p) and time_ok(p, now)

def audience_ok(db: Session, s: dict, p, u: M.User, platform: str, now: int, served_total: dict, installed: str = "") -> bool:
    seg = p.segment or {}
    if isinstance(installed, dict): installed = installed.get((p.style or {}).get("product") or "", "")
    if not public_ok(s, p, now) or not product_here(db, p, u): return False
    if (p.style or {}).get("product") == "vibeloop" and platform in ("android", "ios"): installed = "yes"      # LoopVib itself is asking
    if seg.get("platforms") and platform not in seg["platforms"]: return False
    if seg.get("langs") and ((u.profile or {}).get("lang") or "en") not in seg["langs"]: return False
    age = (now - (u.created_at or now)) / 86_400_000
    if seg.get("newWithinDays") and age > seg["newWithinDays"]: return False
    if seg.get("olderThanDays") and age < seg["olderThanDays"]: return False
    if seg.get("gender", "all") != "all":
        from .ad_people import about
        if about(db, u).get("gender") != seg["gender"]: return False      # only what the person told us; unknown never matches
    if seg.get("installed", "all") != "all" and installed != seg["installed"]: return False
    if not often_ok(db, s, p, u, now): return False
    if (cap := most_views(p)):
        if p.id not in served_total:
            from .promotions import PromotionEvent
            served_total[p.id] = db.scalar(select(func.count()).select_from(PromotionEvent).where(PromotionEvent.promotion_id == p.id, PromotionEvent.type == "serve")) or 0
        if served_total[p.id] >= cap: return False
    return True

def most_views(p) -> int:
    """The smaller of the limit on views and what the planned total pays for at our own price; 0 = no limit."""
    b = (p.style or {}).get("billing") or {}; n = (p.segment or {}).get("totalCap") or 0
    planned = b["totalPaise"] * 1000 // b["per1000Paise"] if b.get("mode") == "paid" and b.get("totalPaise") and b.get("per1000Paise") else None
    return n if planned is None else max(1, min(n or planned, planned))

def often_ok(db: Session, s: dict, p, u: M.User, now: int) -> bool:
    from .promotions import PromotionEvent as E
    seg = p.segment or {}; cap, gap = seg.get("lifetimeCap"), seg.get("everyHours")
    mine = (E.promotion_id == p.id, E.user_id == u.id)
    if s.get("notInterested") is True and p.klass != "essential" and db.scalar(select(E.event_id).where(*mine, E.type == "hide").limit(1)): return False
    if not cap and not gap: return True
    n, last = db.execute(select(func.count(), func.max(E.at)).where(*mine, E.type == seen_type(p))).one()
    return not (cap and n >= cap) and not (gap and last and now - last < gap * 3_600_000)

def seen_type(p) -> str: return "serve" if p.channel == "card" else "render"      # the same view the daily cap counts

def card_extra(db: Session, p) -> dict:
    st = p.style or {}; out = {}
    if st.get("frames"): out["frames"] = st["frames"]
    if (prod := st.get("product")):
        from .routes_app_family import live
        a = live(db)["apps"].get(prod)
        if a: out["product"] = {"id": prod, "name": a.get("name", prod), **{k: (a.get(k) or {}).get("url", "") for k in ("android", "ios", "web")}}
    return out


@router.post("/admin/promotions/{pid}/publish-own")
def publish_own(pid: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    from .promo_settings import settings
    from . import promotions as P
    if settings(db)["ownDirect"] is not True: raise HTTPException(403, "Direct publishing of our own promotions is switched off")
    p = P._get(db, pid)
    if p.klass not in P.OWN_CLASSES: raise HTTPException(400, "Only our own promotions (From LoopVib) can go live directly")
    if p.status not in ("draft", "changes_requested", "approved", "paused"): raise HTTPException(409, f"Can't publish from {p.status}")
    from .make_send import may, second_person; may(db, a, "publish_own", p.zone); second_person(p, a)
    P._validate(db, P._as_input(p)); P._recheck(db, p)
    p.status, p.reviewer, p.updated_at = "live", a.handle, M.now_ms()
    P._log(db, p, "publish_own", a, "own promotion, published directly"); db.commit()
    return P.pj(p, a)


@router.get("/admin/promotions/{pid}/seen")
def seen(pid: str, offset: int = Query(0, ge=0, le=100_000), limit: int = Query(50, ge=1, le=100), a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    """Counted from recorded events only. State and district are the person's own today, "" when they never said."""
    from .promotions import PromotionEvent as E, _get
    from .geo_india import GeoPin
    from .promo_report import split
    p = _get(db, pid); w = (E.promotion_id == pid, E.type == seen_type(p))
    per = select(E.user_id, func.count().label("n"), func.min(E.at).label("first"), func.max(E.at).label("last")).where(*w).group_by(E.user_id).subquery()
    views, people, again = db.execute(
        select(func.coalesce(func.sum(per.c.n), 0), func.count(per.c.user_id), func.count(per.c.user_id).filter(per.c.n > 1))).one()
    num = lambda t: db.scalar(select(func.count(func.distinct(E.user_id))).where(E.promotion_id == pid, E.type == t)) or 0      # noqa: E731
    tap, inst, before = (select(E.user_id, func.min(E.at).label("at")).where(E.promotion_id == pid, E.type == t).group_by(E.user_id).subquery() for t in ("click", "inst_yes", "inst_no"))
    later = db.scalar(select(func.count()).select_from(tap).join(before, before.c.user_id == tap.c.user_id).join(inst, inst.c.user_id == tap.c.user_id).where(before.c.at <= tap.c.at, inst.c.at > tap.c.at)) or 0      # the phone said no, the person tapped, then the phone said yes
    days = db.execute(select(E.day, func.count(), func.count(func.distinct(E.user_id))).where(*w).group_by(E.day).order_by(E.day.desc()).limit(31)).all()
    by = lambda col, q: [{"name": k or "", "views": int(v), "people": n} for k, v, n in db.execute(q.group_by(col).order_by(func.sum(per.c.n).desc()).limit(50))]      # noqa: E731
    st = func.upper(func.coalesce(M.User.state, "")); di = func.coalesce(GeoPin.district_id, "")
    from . import config_resolver as R
    zs = R.zones(db); pin = func.coalesce(M.User.profile["pin"].as_string(), ""); own = {x for z in zs.values() for x in z.get("pins") or []}
    di2 = func.coalesce(M.User.profile["district"].as_string(), GeoPin.district_id, ""); st2 = func.upper(func.coalesce(func.nullif(M.User.state, ""), GeoPin.state_code, "")); pi = case((pin.in_(own), pin), else_="")
    zone: dict[str, list[int]] = {}      # one zone each, the one the app settings use, so the rows add up to the whole; only PINs a zone names are split out
    for s1, d1, p1, v, n in db.execute(select(st2, di2, pi, func.sum(per.c.n), func.count()).select_from(per).join(M.User, M.User.id == per.c.user_id)
                                       .outerjoin(GeoPin, GeoPin.pin == M.User.profile["pin"].as_string()).group_by(st2, di2, pi)):
        k = R.zone_for("IN", zs, s1, d1, p1) if s1 or d1 or p1 else ""; t = zone.setdefault(k, [0, 0]); t[0] += int(v); t[1] += n
    rows = db.execute(select(M.User.handle, per.c.n, per.c.first, per.c.last).join(M.User, M.User.id == per.c.user_id).order_by(per.c.last.desc(), M.User.id).offset(offset).limit(limit)).all()
    audit(db, a.handle, "promotion.seen", f"{pid} from {offset}"); db.commit()
    return {"promotionId": pid, "views": int(views), "people": people, "repeatPeople": again, "notInterested": num("hide"), "swiped": num("swipe"), "swipes": db.scalar(select(func.count()).select_from(E).where(E.promotion_id == pid, E.type == "swipe")) or 0,
            "installedAfter": later, **tapped(db, pid), "installed": num("inst_yes"), "notInstalled": num("inst_no"),
            "perDay": [{"day": d, "views": v, "people": n, "perPerson": round(v / n, 2)} for d, v, n in days],
            "byState": by(st, select(st, func.sum(per.c.n), func.count()).select_from(per).join(M.User, M.User.id == per.c.user_id)),
            "byDistrict": by(di, select(di, func.sum(per.c.n), func.count()).select_from(per).join(M.User, M.User.id == per.c.user_id).outerjoin(GeoPin, GeoPin.pin == M.User.profile["pin"].as_string())),
            "byPlace": split(db, w, E.place), "byPlatform": split(db, w, E.platform),
            "byZone": [{"name": (zs.get(k) or {}).get("name", k), "views": v, "people": n} for k, (v, n) in sorted(zone.items(), key=lambda x: -x[1][0])[:50]],
            "history": [{"handle": h, "views": n, "firstAt": f, "lastAt": l} for h, n, f, l in rows]}
