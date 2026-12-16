"""RAJI fills the form "Make and send" from one sentence (owner 16 Dec 2026; .coord/SHOP_PLAN.md 13:00). The form, the sending and its rules are the Promotion Centre's; nothing is saved or sent here: a person reads, changes and sends.

  POST /admin/rji/make {text}   "Pongal offer banner for buyers in Tamil Nadu, 12 to 15 January, 10% off, morning and evening"
   -> {what, forWhom, where, when, opens, ideas: [{title, words, picture}] x 3, asks}
What the sentence says is taken as it stands: the place from our list of India, the days from the calendar. What it doesn't say stays empty and is named in `asks`. Never a price, a percent or a date that was not written.
Three ideas: our own patterns; the free model on our server (staff first in the queue) may write them nicer, and its words are dropped when a number in them was not in the sentence."""
import json, re
from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .rji_plans import NO_PROMISE

router = APIRouter(tags=["rji"]); IST = timezone(timedelta(hours=5, minutes=30)); MKT = perm("marketing")
WHAT = (("moving_banner", ("moving banner", "animated banner")), ("banner", ("banner",)), ("video", ("video", "film", "clip")), ("poster", ("poster",)), ("notice", ("notification", "notice", "push")), ("post", ("post",)), ("picture", ("picture", "photo", "image")))
WHOM = (("buyers", ("buyer", "customer", "shopper")), ("stores", ("store owner", "stores", "shops", "seller", "vendor")), ("drivers", ("driver", "delivery people", "delivery partner", "rider")), ("creators", ("creator", "influencer")), ("everyone", ("everyone", "everybody", "all people", "all users")))
OPENS = (("shop", ("open the shop", "opens the shop", "shop home")), ("offers", ("offer", "discount", "% off", "sale", "coupon")), ("print", ("xerox", "print")), ("plans", ("plan", "upgrade")), ("food", ("food", "kitchen", "meals")))
HOURS = (("morning", ("07:00", "10:00")), ("afternoon", ("12:00", "15:00")), ("evening", ("17:00", "20:00")), ("night", ("20:00", "22:00")))
MON = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"); MO = "|".join(m + r"[a-z]*" for m in MON)
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

def _first(t: str, table) -> str | None: return next((k for k, ws in table if any(re.search(rf"(?<![a-z]){re.escape(w)}", t) for w in ws)), None)

def _day(d: int, mon: str, year: str | None, today: date) -> date | None:
    try: x = date(int(year) if year else today.year, MON.index(mon[:3]) + 1, d)
    except ValueError: return None
    return x if year or x >= today else x.replace(year=today.year + 1) if (d, mon[:3]) != (29, "feb") else None

def when(t: str, today: date) -> dict:
    """{from, until, hours, every, perDay}: only what the sentence says."""
    a = b = None
    if m := re.search(rf"(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:to|until|till|-|–|and)\s*(\d{{1,2}})(?:st|nd|rd|th)?\s+({MO})\s*(\d{{4}})?", t): a, b = _day(int(m[1]), m[3], m[4], today), _day(int(m[2]), m[3], m[4], today)
    elif ms := list(re.finditer(rf"(\d{{1,2}})(?:st|nd|rd|th)?\s+({MO})\b\s*(\d{{4}})?", t))[:2]: ds = [_day(int(m[1]), m[2], m[3], today) for m in ms]; a, b = ds[0], ds[-1]
    elif "tomorrow" in t: a = b = today + timedelta(1)
    elif re.search(r"\b(today|now)\b", t): a = today; b = None if "from today" in t else today
    elif "this week" in t: a, b = today, today + timedelta(6 - today.weekday())
    elif "next week" in t: a = today + timedelta(7 - today.weekday()); b = a + timedelta(6)
    if m := re.search(r"for (\d{1,3}) (day|week)s?", t): a = a or today; b = a + timedelta(int(m[1]) * (7 if m[2] == "week" else 1) - 1)
    if a and b and b < a: b = b.replace(year=b.year + 1) if not (b.month == 2 and b.day == 29) else None
    n = re.search(r"(\d{1,2}|once|twice) (?:times )?(?:a|per|every) day", t); every = "week" if "every week" in t or "weekly" in t else "day" if re.search(r"every day|daily", t) else None
    on = [x for x in DAYS if re.search(rf"\b(?:on|every) (?:\w+ and )?{x}", t)]
    return {"from": a.isoformat() if a else None, "until": b.isoformat() if b else None, "hours": [h for w, h in HOURS if re.search(rf"\b{w}", t)], "every": every or ("week" if on else None), "days": on, "perDay": {"once": 1, "twice": 2}.get(n[1], None) or int(n[1]) if n else None}

def where(db: Session, text: str) -> dict:
    """India, a state, a district or PIN codes, from the list in geo_india. A name that is in two states is asked."""
    from .geo_india import STATES, GeoDistrict
    t = text.lower(); pins = re.findall(r"(?<!\d)[1-9]\d{5}(?!\d)", t)
    if pins: return {"scope": "pin", "pins": pins[:50], "names": pins[:50]}
    words = set(re.findall(r"[a-z]{4,}", t)); ds = [d for d in db.scalars(select(GeoDistrict)) if set(re.findall(r"[a-z]{4,}", d.name.lower())) & words and re.search(rf"(?<![a-z]){re.escape(d.name.lower())}(?![a-z])", t)]
    if ds: return {"scope": "district", "ids": [d.id for d in ds], "names": [d.name for d in ds]}
    ss = [s for s in STATES if re.search(rf"(?<![a-z]){re.escape(s[1].lower())}(?![a-z])", t)]
    return {"scope": "state", "ids": [s[0] for s in ss], "names": [s[1] for s in ss]} if ss else {"scope": "india", "names": ["India"]} if re.search(r"\bindia\b|everywhere", t) else {"scope": None, "names": []}

CUT = re.compile(r"\b(make|create|send|show|please|a|an|the|me|banner|moving|animated|video|poster|picture|photo|post|notification|notice|push|for|to|in|on|from|until|till|with|and|raji|every|day|week|daily|weekly|morning|afternoon|evening|night|times?|once|twice|today|tomorrow|now|this|next|buyers?|stores?|drivers?|creators?|customers?|everyone|everybody|sellers?|shops?|all)\b", re.I)
def about(text: str, places: list[str]) -> tuple[str, str | None]:
    """(what it is about, the gain in the person's own figures: "10% off", "₹50 off", "free delivery")"""
    gain = re.search(r"\d{1,2}\s?% off|(?:₹|rs\.?)\s?\d[\d,]* off|free delivery|buy \d get \d(?: free)?", text, re.I); t = text.replace(gain[0], " ") if gain else text
    for p in places: t = re.sub(re.escape(p), " ", t, flags=re.I)
    t = re.sub(rf"\d{{1,2}}(?:st|nd|rd|th)?\s*(?:to|until|till|-|–|and)?\s*\d{{0,2}}(?:st|nd|rd|th)?\s+(?:{MO})\b\s*(?:\d{{4}})?|\d+", " ", t, flags=re.I); t = " ".join(re.findall(r"[^\W_]+", CUT.sub(" ", t))[:6])
    return (t[:1].upper() + t[1:] if t else ""), gain[0] if gain else None

def patterns(subject: str, gain: str | None, until: str | None) -> list[dict]:
    s = subject or "News from LoopVib"; end = f" Until {date.fromisoformat(until).day} {date.fromisoformat(until).strftime('%B')}." if until else ""
    out = [{"title": f"{s}: {gain}" if gain else s, "words": f"See it in LoopVib.{end}"}, {"title": gain[:1].upper() + gain[1:] if gain else f"{s} is here", "words": f"{s}.{end}" if gain else f"Open LoopVib and look.{end}"}, {"title": f"Ready for {s}?", "words": (f"{gain[:1].upper() + gain[1:]}, shown in LoopVib." if gain else "It starts in LoopVib.") + end}]
    return [{"title": x["title"][:60], "words": x["words"][:140], "picture": f"{s}, no words in the picture"} for x in out]

def _nicer(db: Session, staff: M.User, text: str, base: list[dict]) -> list[dict]:
    """The free model on our own server may only change words. A new number, a link or a promise sends it back to the patterns."""
    from . import rji_models
    try: r = rji_models.generate(db, staff, "staff", [{"from": "system", "text": 'Answer only with JSON: [{"title": up to 50 letters, "words": up to 120 letters}, 3 of them]. Simple words. Use only facts in the request: no new number, price, date, link or promise.'}, {"from": "user", "text": text}], prefer="server", feature="make")
    except Exception: return base
    m = re.search(r"\[.*\]", (r or {}).get("text") or "", re.S)
    try: got = json.loads(m[0]) if m else []
    except ValueError: return base
    nums = set(re.findall(r"\d+", text)); out = []
    for x, b in zip(got if isinstance(got, list) else [], base):
        t, w = (str(x.get(k) or "").strip() for k in ("title", "words")) if isinstance(x, dict) else ("", "")
        out.append({**b, "title": t[:60], "words": w[:140]} if t and w and not set(re.findall(r"\d+", t + " " + w)) - nums and not re.search(r"https?:|www\.|guarantee|best in", t + w, re.I) and not NO_PROMISE.search(t + " " + w) else b)
    return out + base[len(out):]

class MakeIn(BaseModel): text: str = Field(min_length=6, max_length=600)
@router.post("/admin/rji/make")
def make(b: MakeIn, db: Session = Depends(get_db), staff: M.User = Depends(MKT)):
    t = " ".join(b.text.split()); low = t.lower(); w = when(low, datetime.now(IST).date()); p = where(db, t); subject, gain = about(t, p["names"])
    out = {"what": _first(low, WHAT), "forWhom": _first(low, WHOM), "where": p, "when": w, "opens": _first(low, OPENS), "ideas": _nicer(db, staff, t, patterns(subject, gain, w["until"]))}
    out["asks"] = [q for q, miss in (("What is it: a banner, a video, a picture, a post or a notice?", not out["what"]), ("For whom?", not out["forWhom"]), ("Where: India, a state, a city or a PIN code?", not p["scope"]), ("From which day?", not w["from"]), ("Until which day?", bool(w["from"]) and not w["until"])) if miss]; return out
