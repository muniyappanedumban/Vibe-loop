"""Small-shop ads, steps C and D (owner, 14 Dec): who an ad is for. Age, gender, device, language and small map areas, each behind its own switch (OFF).

  GET/PUT /me/ads-about     what a person tells us for ads: gender (they may leave it unsaid) and the languages they read. Asked once, adults only,
                            never shown to anybody, deleted with the account, in their own download (export_kv).

Rules: age and gender reach only people known to be 18 or more who switched personalised ads on; so does a place measured from the phone. A place matched by the PIN code in an adult's own
profile works like an ad by PIN code: personalised ads are not needed, and count() counts it the same way. A person we know too little about never matches.
Jobs, property, loan and risky finance ads can't choose age or gender. An ad for women or men never hands the business a named person (a chat, a form, a call, an order). With age or gender an ad needs at least policy shop.minPeople people (never under 1,000).
A switch that goes OFF refuses new choices; an ad that was approved keeps its limits: it is never shown to more people than was chosen."""
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, cast, func, or_, select
from sqlalchemy.orm import Session, aliased
from . import models as M, models_ads as A, shop_ads as SHOP
from .adult import is_known_adult
from .db import get_db
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["ads-people"])
NS = "ad_about"
KEYS = ("age", "gender", "devices", "areas")
OLDEST = 65      # 65 means 65 and over
FORMS, PLATFORMS = ("mobile", "tablet", "computer"), {"android": "android", "iphone": "ios", "web": "web"}
MAX_AREAS = 5
GENDERS = {"women": "woman", "men": "man"}
NAMELESS, NAMED_BUTTONS = ("image", "video", "carousel", "blink", "flick", "audio", "text", "banner_ad"), ("Call now", "Message us", "Join group")      # with gender: only ads that hand over nobody's name
NAMED_SITES = ("wa.me", "whatsapp.com", "m.me", "messenger.com", "t.me", "telegram.me", "telegram.org", "ig.me", "signal.me", "line.me", "viber.com", "forms.gle", "wa.link", "wa.openinapp.co", "forms.office.com", "forms.microsoft.com", "typeform.com", "jotform.com", "tally.so", "telegram.dog", "discord.gg")      # an address that opens a chat or a form; a short link can't be seen through, staff open it at the review
NAMED_GOALS = ("leads", "enquiries", "followers")
LANGS = ("en", "hi", "ta", "te", "kn", "ml", "mr", "bn", "gu", "pa", "or", "as", "ur")


# ---------------- what a person tells us ----------------
def about(db: Session, u: M.User | None) -> dict:
    """{gender, readLangs}, or {} for anybody not known to be an adult."""
    if u is None or not is_known_adult(u): return {}
    r = db.get(M.KV, (NS, u.id)); return dict(r.value) if r and isinstance(r.value, dict) else {}

def erase(db: Session, uid: str) -> None:
    if (r := db.get(M.KV, (NS, uid))): db.delete(r)

class AboutIn(BaseModel):
    gender: Literal["woman", "man", "other", "unsaid"] | None = None
    readLangs: list[Literal[LANGS]] | None = Field(default=None, max_length=13)  # type: ignore[valid-type]

def _may_ask(db: Session, u: M.User) -> tuple[bool, bool]:
    return SHOP.feature(db, u, "adsGender") is True, SHOP.feature(db, u, "adsReadLang") is True

@router.get("/me/ads-about")
def get_about(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import ad_location as AL
    g, r = _may_ask(db, u); kept = db.get(M.KV, (NS, u.id)); v = about(db, u); loc = SHOP.feature(db, u, "location_consent") is True and is_known_adult(u)
    if not (g or r or kept): raise HTTPException(404, "Not found")      # what was answered can be seen and taken back also while both are OFF
    return {"ask": bool((g or r) and is_known_adult(u) and not kept), "gender": v.get("gender"), "readLangs": v.get("readLangs") or [], "askGender": g, "askLangs": r,
            "areaConsent": AL.consent(db, u.id)["choice"] if loc else None, "areaNotice": AL.NOTICE_VERSION if loc else None}

@router.put("/me/ads-about")
def put_about(b: AboutIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .kvutil import kv_put
    if not is_known_adult(u) and (b.gender not in (None, "unsaid") or b.readLangs): raise HTTPException(403, "This is only for people known to be 18 or more")      # taking an answer back always works
    g, r = _may_ask(db, u); v = about(db, u)
    if b.gender not in (None, "unsaid") and not g or b.readLangs and not r: raise HTTPException(404, "Not found")
    if b.gender is not None: v["gender"] = b.gender
    if b.readLangs is not None: v["readLangs"] = list(dict.fromkeys(b.readLangs))
    v.setdefault("gender", "unsaid"); v["at"] = M.now_ms(); kv_put(db, NS, u.id, v); db.commit(); return get_about(u, db)


# ---------------- what a business chooses ----------------
def clean(db: Session | None, who: M.User | None, t: dict) -> None:
    """Checked in place, with the words the business reads. db None: checked without the admin's settings, so none of these."""
    from .routes_advertisers import check_polygon, norm_cat
    for k in KEYS:
        if t.get(k) in (None, [], {}, ""): t.pop(k, None)
    if not any(k in t for k in KEYS): return
    if db is None: raise HTTPException(400, "Age, gender, devices and small areas can't be used here")
    for k, part, word in (("age", "age", "Choosing an age"), ("gender", "gender", "Choosing women or men"), ("devices", "device", "Choosing devices"), ("areas", "smallZones", "Drawing small areas")):
        if k in t and not SHOP.on(db, who, part): raise HTTPException(400, f"{word} is turned off by LoopVib")
    if "age" in t:
        a = t["age"]
        if not isinstance(a, dict) or set(a) - {"min", "max"} or any(isinstance(x, bool) or not isinstance(x, int) for x in a.values()): raise HTTPException(400, "age: {min, max}")
        lo, hi = a.get("min", 18), a.get("max", OLDEST)
        if not 18 <= lo <= hi <= OLDEST: raise HTTPException(400, f"Choose an age from 18 to {OLDEST}. {OLDEST} means {OLDEST} and over")
        if (lo, hi) == (18, OLDEST): t.pop("age")
        else: t["age"] = {"min": lo, "max": hi}
    if "gender" in t and t["gender"] not in GENDERS: raise HTTPException(400, "gender: women or men. Leave it out for everybody")
    if norm_cat(t.get("category")) in SHOP.NO_AGE_GENDER and ("age" in t or "gender" in t): raise HTTPException(400, "Ads for jobs, property and loans can't choose an age or a gender")
    if "devices" in t:
        d = t["devices"]
        if not isinstance(d, list) or any(x not in (*FORMS, *PLATFORMS) for x in d): raise HTTPException(400, f"devices: {', '.join((*FORMS, *PLATFORMS))}")
        t["devices"] = list(dict.fromkeys(d))
    if "areas" in t:
        g = t["areas"]
        if "radius" in t or "polygon" in t: raise HTTPException(400, "Use small areas, or one circle or map area, not both")
        if not isinstance(g, list) or len(g) > MAX_AREAS or any(not isinstance(x, dict) or set(x) - {"name", "points"} for x in g): raise HTTPException(400, f"At most {MAX_AREAS} areas, each with a name and its corners")
        t["areas"] = [{"name": str(x.get("name") or f"Area {i}").strip()[:40], "points": check_polygon(db, {"points": x.get("points")})["points"]} for i, x in enumerate(g, 1)]


# ---------------- may this person see it ----------------
def _near(t: dict, at: tuple[float, float] | None) -> bool:
    """The circle, the map area and the small areas, against a coarse point."""
    from .routes_advertisers import in_polygon, km_between
    if (r := t.get("radius")):
        if not at: return False
        d = km_between(at, (r["lat"], r["lng"]))
        if d > r["km"] or d < float(r.get("minKm") or 0): return False
    if (g := t.get("polygon")) and (not at or not in_polygon(at, g["points"])): return False
    if (z := t.get("areas")) and (not at or not any(in_polygon(at, x["points"]) for x in z if x.get("points"))): return False
    return True

SHAPES = ("radius", "polygon", "areas")
def has_place(t: dict) -> bool: return any(t.get(k) for k in SHAPES)

_PINS: dict = {}      # shape -> (when, pins); asked for every viewer, so kept for ten minutes
def pins_of(db: Session, t: dict) -> frozenset:
    """The PIN codes of the places an ad chose: every post office inside, or the nearest one (within 15 km) when a place holds none."""
    import json, time
    from .geo_india import GeoPin
    from .routes_advertisers import km_between
    parts = [[{k: t[k]}] for k in ("radius", "polygon") if t.get(k)] + ([[{"areas": [z]} for z in t["areas"] if z.get("points")]] if t.get("areas") else [])
    if not parts: return frozenset()
    key = (str(db.get_bind().engine.url), json.dumps(parts, sort_keys=True, default=str))
    if (k := _PINS.get(key)) and time.time() - k[0] < 600: return k[1]
    la0, la1, lo0, lo1 = _box(t)
    rows = [(p, (la, lo)) for p, la, lo in db.execute(select(GeoPin.pin, GeoPin.lat, GeoPin.lng).where(GeoPin.lat.between(la0 - .15, la1 + .15), GeoPin.lng.between(lo0 - .17, lo1 + .17)))]
    def one(x: dict) -> set:
        inside = {p for p, at in rows if _near(x, at)}
        if inside or not rows or (x.get("radius") or {}).get("minKm"): return inside
        if (c := x.get("radius")): mid = (c["lat"], c["lng"])
        else: pts = (x.get("polygon") or x["areas"][0])["points"]; mid = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        p, at = min(rows, key=lambda y: km_between(y[1], mid)); return {p} if km_between(at, mid) <= 15 else set()
    v = frozenset(set.intersection(*(set().union(*(one(x) for x in part)) for part in parts)))      # a circle and a map area together: both must hold
    if len(_PINS) > 2000: _PINS.clear()
    if rows: _PINS[key] = (time.time(), v)      # an empty list of places may be filled by staff any minute
    return v

def _pin_near(db: Session, u: M.User, t: dict) -> bool:
    """The PIN code a known adult wrote in their own profile, as ads by PIN code use it. Not for someone who said no to their place for ads."""
    from . import ad_location as AL
    pin = str((u.profile or {}).get("pin") or "")
    return bool(pin) and has_place(t) and is_known_adult(u) and pin in pins_of(db, t) and AL.consent(db, u.id).get("choice") != "none"

def _age_gender(db: Session, u: M.User, t: dict, told: dict | None = None) -> bool:
    if not (t.get("age") or t.get("gender")): return True
    from .ads_auction import personalized
    from .adult import birth_of
    from .routes_trust import age_of
    if not personalized(u, db): return False      # a known adult who switched personalised ads on, while the admin has them on
    if (a := t.get("age")):
        n = age_of(birth_of(u))
        lo, hi = a.get("min", 18), a.get("max", OLDEST)
        if n < lo or (hi < OLDEST and n > hi): return False
    if not t.get("gender") or db.info.get("gender_untold"): return True      # staff's preview and "why": never what a person answered
    return t["gender"] in GENDERS and (about(db, u) if told is None else told).get("gender") == GENDERS[t["gender"]]

def device() -> str | None:
    from .feature_registry import CLIENT
    return (CLIENT.get() or {}).get("platform")

def _device_ok(db: Session, t: dict) -> bool:
    """The kind of device and the system are asked apart: "tablet" and "android" is an Android tablet. Not told: no match."""
    d = t.get("devices") or []; forms = [x for x in d if x in FORMS]; plats = [PLATFORMS[x] for x in d if x in PLATFORMS]
    return (not forms or db.info.get("ad_form") in forms) and (not plats or device() in plats)

def reads(db: Session, u: M.User) -> list[str]:
    """The languages a person said they read, while that is switched on."""
    return (about(db, u).get("readLangs") or []) if SHOP.feature(db, u, "adsReadLang") is True else []

def allowed(db: Session, u: M.User, t: dict, at: tuple[float, float] | None) -> bool:
    return _device_ok(db, t) and (_near(t, at) or _pin_near(db, u, t)) and _age_gender(db, u, t)


# ---------------- is the audience large enough ----------------
def _box(t: dict) -> tuple[float, float, float, float]:
    """(south, north, west, east) around every place the ad chose, a little wider for the rounding of a point."""
    import math
    pts = [p for x in [t.get("polygon") or {}, *(t.get("areas") or [])] for p in x.get("points") or []]
    if (r := t.get("radius")): d = r["km"] / 110; e = d / max(.2, math.cos(math.radians(r["lat"]))); pts += [(r["lat"] - d, r["lng"] - e), (r["lat"] + d, r["lng"] + e)]
    la, lo = [p[0] for p in pts] or [0], [p[1] for p in pts] or [0]; return min(la) - .02, max(la) + .02, min(lo) - .02, max(lo) + .02

FULL, GIVE_UP = 1000, 300      # GIVE_UP: none of the first 300 near the place may be reached: the place part is off, so nobody counts

def count(db: Session, t: dict, stop_at: int) -> int:
    """With a place: the people whose PIN code is there, then those whose kept point is there and who were not counted yet."""
    if not (pins := pins_of(db, t)): return _count(db, t, stop_at)
    n = _count(db, {k: v for k, v in t.items() if k not in SHAPES}, stop_at, pins=pins)
    return n if n >= stop_at else n + _count(db, t, stop_at - n, but=pins)

def _count(db: Session, t: dict, stop_at: int, pins: frozenset = frozenset(), but: frozenset = frozenset()) -> int:
    """How many people match today, counted as strictly as an ad is shown; stops at stop_at. One person's own switches take
    milliseconds to work out, so near a place the first FULL people are asked everything and the rest only what the query asks. Device, time and app version are not counted (nothing is kept about them)."""
    from . import ad_location as AL, ad_zones as ZN
    from .ads_auction import admin_personalization_on
    from .interests import for_ads
    from .perms import STAFF_ROLES
    place = has_place(t); strict = bool(t.get("age") or t.get("gender") or place)
    if strict and not admin_personalization_on(db): return 0
    held = db.get(M.KV, ("ads", "policy"))      # kept in memory for the count, or it is read again for every person
    ints = {str(x).lower() for x in t.get("interests") or []}; n = 0
    q = select(M.User).where(M.User.suspended.is_(False), M.User.role.not_in(STAFF_ROLES))
    if strict: q = q.where(M.User.social["adPrefs"]["personalized"].as_string() == "true")
    if pins:
        no = aliased(M.KV); q = q.where(M.User.profile["pin"].as_string().in_(pins), ~select(no.key).where(no.ns == AL.NS_CONSENT, no.key == M.User.id, no.value["choice"].as_string() == "none").exists())
    if (a := t.get("age")):      # by the year first, so that fewer rows are read; the exact age is asked below
        year = dt.datetime.now(dt.timezone.utc).year; born = M.User.profile["birthDate"].as_string()
        q = q.where(born < str(year - a.get("min", 18) + 1), *([born >= str(year - a["max"] - 2)] if a.get("max", OLDEST) < OLDEST else []))
    if t.get("gender"): q = q.join(M.KV, (M.KV.ns == NS) & (M.KV.key == M.User.id)).where(M.KV.value["gender"].as_string() == GENDERS[t["gender"]])
    if place:      # the box around the places first, so that only people near them are read
        pt = aliased(M.KV); la0, la1, lo0, lo1 = _box(t); la, lo = pt.value["lat"].as_float(), pt.value["lng"].as_float()
        from .user_app import setting
        co = aliased(M.KV); old = M.now_ms() - int(setting(db, "limits.adLocationDays") or AL.KEEP_DAYS) * 86_400_000
        q = q.join(co, (co.ns == AL.NS_CONSENT) & (co.key == M.User.id)).where(co.value["choice"].as_string().in_(("approx", "precise")), cast(pt.value["at"].as_string(), BigInteger) >= old)
        q = q.add_columns(pt.value).join(pt, (pt.ns == AL.NS_POINT) & (pt.key == M.User.id)).where(la.between(la0, la1), lo.between(lo0, lo1))
    if t.get("cities"): q = q.where(func.lower(func.trim(M.User.city)).in_([c.lower() for c in t["cities"]]))
    reading = None; asked = passed = 0
    told = {"gender": GENDERS[t["gender"]]} if t.get("gender") else None      # the query asked it already
    if t.get("langs"):
        ab = aliased(M.KV); q = q.add_columns(ab.value).outerjoin(ab, (ab.ns == NS) & (ab.key == M.User.id)).where(or_(func.lower(M.User.profile["lang"].as_string()).in_(t["langs"]), ab.key.is_not(None)))
    for x, *kept in db.execute(q.execution_options(yield_per=1000)):
        if place and not _near(t, (round(kept[0]["lat"], 2), round(kept[0]["lng"], 2))): continue      # the cheap question first; consent and age of the point below
        if not is_known_adult(x): continue
        p = x.profile or {}
        if but and str(p.get("pin") or "") in but: continue      # counted by the PIN code
        if t.get("countries") and (p.get("country") or "").upper() not in {c.upper() for c in t["countries"]}: continue
        if not ZN.allowed(x, t): continue
        if t.get("cities") and (x.city or "").strip().title() not in t["cities"]: continue
        if t.get("langs") and str(p.get("lang") or "").lower() not in t["langs"]:
            if not set((kept[-1] or {}).get("readLangs") or []) & set(t["langs"]): continue
            if reading is None: reading = SHOP.feature(db, x, "adsReadLang") is True      # asked once for the count
            if not reading: continue
        if ints and not for_ads(x) & ints: continue
        if not _age_gender(db, x, t, told): continue
        if place and passed < FULL:
            asked += 1
            if not _near(t, AL.for_ads(db, x)):
                if not passed and asked >= GIVE_UP: break
                continue
            passed += 1
        n += 1
        if n >= stop_at: break
    del held; return n

def _named_site(url) -> bool:
    from urllib.parse import urlsplit
    try: p = urlsplit(str(url or "").strip().lower()); host = (p.hostname or "").rstrip(".")
    except ValueError: return True
    return any(host == h or host.endswith("." + h) for h in NAMED_SITES) or (host == "docs.google.com" and p.path.startswith("/forms")) or (host.endswith(("instagram.com", "facebook.com")) and p.path.startswith(("/direct", "/messages")))

def nameless(t: dict, fmt: str, cta: str | None, urls: list = ()) -> None:
    """An ad only for women (or men) with a chat, a form, a call or an order would tell the business that this named person said so."""
    if t.get("gender") and (fmt not in NAMELESS or cta in NAMED_BUTTONS or any(_named_site(x) for x in urls)):
        raise HTTPException(400, "An ad that chooses a gender can't open a chat, a form, a call, a group or an order, because the business would learn that person's gender. Use a photo, video or text ad that opens your website, or leave out the gender")

def check_submit(db: Session, c: A.Campaign) -> None:
    """Asked when an ad is sent for review and again when staff approve it."""
    t = c.targeting or {}
    if not (t.get("age") or t.get("gender")): return
    from .ad_zones import MIN_SHOWN
    from .routes_ad_creatives import AdCreative
    from .routes_advertisers import norm_cat, policy
    if not t.get("category"): raise HTTPException(400, "Say what this ad is about. An ad that chooses an age or a gender needs it")
    if norm_cat(t.get("category")) in SHOP.NO_AGE_GENDER or db.scalar(select(AdCreative.id).where(AdCreative.campaign_id == c.id, AdCreative.format == "job_ad").limit(1)):
        raise HTTPException(400, "Ads for jobs, property and loans can't choose an age or a gender")
    if t.get("gender"):
        if c.post_id or c.objective in NAMED_GOALS: raise HTTPException(400, "An ad that chooses a gender can't promote a post or ask for leads, enquiries or followers, because likes, comments, follows and answers carry names. Make a photo, video or text ad, or leave out the gender")
        old = c.creative or {}; nameless(t, "image", old.get("cta"), [old.get("url")])
        for x in db.scalars(select(AdCreative).where(AdCreative.campaign_id == c.id)): nameless(t, x.format, x.cta, [x.url, *((m or {}).get("url") for m in x.media or [])])
    least = max(MIN_SHOWN, int(SHOP.settings(policy(db))["minPeople"]))
    if count(db, t, least) < least: raise HTTPException(400, f"Fewer than {least:,} people match this age, gender and place. Choose a wider age or a larger place, or leave out the gender")


# ---------------- why this ad ----------------
LANG_NAMES = {"en": "English", "hi": "Hindi", "ta": "Tamil", "te": "Telugu", "kn": "Kannada", "ml": "Malayalam", "mr": "Marathi", "bn": "Bangla", "gu": "Gujarati", "pa": "Punjabi", "or": "Odia", "as": "Assamese", "ur": "Urdu"}

def why(db: Session, u: M.User, t: dict) -> list[str]:
    """Plain sentences for the one person who sees this ad. The business never learns that this person matched."""
    out = []; z = t.get("zone") or {}
    if has_place(t): out.append("The PIN code in your profile is near a place this business chose" if _pin_near(db, u, t) else "You are near a place this business chose")
    if any(z.get(k) for k in ("pins", "districts", "states")) or t.get("cities"): out.append("The place in your profile is one this business chose")
    if t.get("age"): out.append("Your age is in the range this business chose")
    if t.get("gender"): out.append(f"This business chose {t['gender']}, and you told us for ads that you are a {GENDERS[t['gender']]}")
    if t.get("langs"):
        mine = [x for x in (str((u.profile or {}).get("lang") or "").lower(), *reads(db, u)) if x in t["langs"]]
        if mine: out.append(f"You use or read {LANG_NAMES.get(mine[0], mine[0])}")
    if t.get("interests"): out.append("It is about a topic you chose")
    if t.get("devices"): out.append("This business chose the kind of device you are using")
    if t.get("slots") or t.get("hours"): out.append("This business chose this time of day")
    return out or ["This business shows its ad to people all over India"]
