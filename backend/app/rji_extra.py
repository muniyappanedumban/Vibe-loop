"""Three parts the owner approved on 16 Dec (preview "LoopVib before we build"), release 23, all OFF: Catch me up, Talk to RAJI, RAJI marketing helper.
This file holds what they need from the server; each extends a part that was there:
  rajiCatchUp    the summary of unread group messages is made ON THE PHONE (mobile chat/catchUpRules.ts). The server never sees a word of it: it only
                 says whether it is on and the admin's two limits (uses a day, smallest number of unread), in /app-config.
  rajiTalk       the call-like page (mobile screens/RajiTalk.tsx). Here: the admin's minutes a day, counted from the turns themselves, and "ask first":
                 a reminder or a memory heard in a talk is only proposed; the person's own yes saves it.
  rajiMarketing  ideas for the shop from its OWN records of the last 30 days (posts' real views, real orders, public comments on its posts) and words for
                 an ad. Too few records give no idea, and the page says so. Nothing is posted, sent or spent: "Use it" opens the ad draft page.
  rajiMapWords   the first draft of the words on a map video's points (vibeloop5's Map video maker asks for it): POST /raji/map/points
  GET/PUT /admin/raji/extra {catchPerDay, catchMin, talkMinutes, ideasPerDay, notAllowed}      · GET /raji/marketing · POST /raji/marketing/words"""
import datetime as dt
import re
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import is_staff, perm
from .ratelimit import write_limit
from .security import audit, current_user

for _k, _needs in (("rajiCatchUp", ["rji", "hushCatchUp"]), ("rajiMarketing", ["rji", "rajiBusiness"]), ("rajiMapWords", ["rji"])):
    BASE["features"].setdefault(_k, False); META[_k] = ("rji", "vibeloop10", "normal", _needs)
router = APIRouter(tags=["raji"])
NS, KEY = "rji", "rajiExtra"
STAFF = perm("config"); DAY = 86_400_000; IST = dt.timezone(dt.timedelta(minutes=330))
DEFAULTS = {"catchPerDay": 5, "catchMin": 30, "talkMinutes": 10, "ideasPerDay": 3, "papersPerDay": 10, "folders": 20, "foldersBy": {}, "screenPerDay": 20, "screenMinutes": 10, "notAllowed": ["guaranteed", "100%", "number one", "no. 1", "cure", "lifetime", "risk free"]}      # words a marketing idea may NOT use: the opposite of a promise (NO_PROMISE)

def config(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY)); return {**DEFAULTS, **{k: v for k, v in dict((r.value if r else None) or {}).items() if k in DEFAULTS}}

def public(db: Session, features: dict) -> dict:
    """For /app-config: the on-phone part and its limits."""
    c = config(db); return {"on": features.get("rji") is True and features.get("rajiCatchUp") is True and features.get("hushCatchUp") is not False, "perDay": c["catchPerDay"], "min": c["catchMin"]}


# ---------------- talk: minutes a day, and ask first ----------------
def talk_use(db: Session, u: M.User) -> int | None:
    """Counts one turn of a talk: the time since the last turn, at most a minute for one turn. Returns the seconds left today; None for staff. 429 when used up."""
    if is_staff(u): return None
    cap = int(config(db)["talkMinutes"]) * 60; now = M.now_ms(); day = dt.datetime.now(IST).strftime("%Y-%m-%d")
    row = kv_lock(db, NS, f"talk:{u.id}", {}); v = dict(row.value or {})
    if v.get("day") != day: v = {"day": day, "sec": 0, "last": 0}
    if v["sec"] >= cap: raise HTTPException(429, f"You have used today's {cap // 60} minutes of talking. You can still type to RAJI.")
    gap = (now - int(v["last"] or 0)) // 1000; v["sec"] += gap if 0 < gap < 60 else 10; v["last"] = now; row.value = v
    return max(0, cap - v["sec"])

def proposal(text: str, when: str | None, m=None) -> dict:
    """What RAJI will save only after the person's yes: the words, the time it understood (m: raji_said.Moment, when it was read before), and how it repeats."""
    from . import raji_said as S
    now = M.now_ms(); own = None
    if not m:
        try: own, m = S.moment(text, now), S.time_of(text, when, now)
        except S.HourlyRepeat: pass
    words = (S.trim(own.rest) if own else "") or text      # a time that stood in the words is on its own line of the card
    return {"do": "remind", "text": words, "when": (when or "").strip() or (S.when_words(m.due, now, "en", m.trigger) if m else None), "dueAt": m.due if m else None, "trigger": m.trigger if m else "at"}


# ---------------- marketing helper: only what was counted ----------------
TOPICS = {"delivery": r"\b(deliver\w*|home delivery|parcel|shipping|courier)\b", "price": r"\b(price|cost|rate|how much|kitna|evlo|evvalavu)\b", "opening hours": r"\b(open|close|timing|timings|hours)\b", "address": r"\b(address|location|where (is|are)|shop kaha|enga)\b"}
SLOTS = ((6, 11, "morning", "8 to 10 am"), (11, 16, "afternoon", "12 to 3 pm"), (16, 19, "late afternoon", "4 to 6 pm"), (19, 23, "evening", "7 to 9 pm"))
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

def _door(db: Session, u: M.User) -> None:
    from .realtime import feature
    from .rji_biz import _door as biz
    biz(db, u)
    if feature(db, u, "rajiMarketing") is not True: raise HTTPException(404, "Not available")
    from .rji_content import _ads_access
    _ads_access(db, u, "campaigns.read")      # a team member without that right gets nothing; a shop without Ads Manager still gets ideas from its own page

def ideas(db: Session, uid: str, now: int, n: int) -> list[dict]:
    since = now - 30 * DAY; out = []
    posts = list(db.scalars(select(M.Post).where(M.Post.author_id == uid, M.Post.at >= since, M.Post.hidden.is_(False), M.Post.publish_at.is_(None), M.Post.audience == "public").order_by(M.Post.views.desc()).limit(200)))
    if len(posts) >= 3 and posts[0].views >= 50 and posts[0].views >= 1.5 * (sum(p.views for p in posts[1:]) / (len(posts) - 1)):
        p = posts[0]; what = "video" if p.media_kind == "video" or p.kind in ("reel", "video") else "post"
        out.append({"id": f"best:{p.id}", "kind": "best", "title": f"Your {what} “{(p.text or '').strip()[:40] or what}” did best", "text": f"{p.views} views in the last 30 days. Make it an ad for people near you.", "postId": p.id, "about": (p.text or "").strip()[:200], "proof": {"views": p.views, "posts": len(posts)}})
    slots: dict = {}; total = 0
    for at in db.scalars(select(M.KV.value["at"].as_float()).where(M.KV.ns == "bizorder", M.KV.value["shop"].as_string() == uid)):
        if not at or at < since: continue
        t = dt.datetime.fromtimestamp(at / 1000, IST); s = next((i for i, x in enumerate(SLOTS) if x[0] <= t.hour < x[1]), None)
        if s is not None: slots[(t.weekday(), s)] = slots.get((t.weekday(), s), 0) + 1; total += 1
    if total >= 30:      # fewer orders say nothing about a quiet hour
        used = sorted({s for _, s in slots}); cells = [(slots.get((d, s), 0), d, s) for d in range(7) for s in used]; low = min(cells)
        if low[0] * 3 <= total / len(cells): out.append({"id": f"quiet:{low[1]}:{low[2]}", "kind": "quiet", "title": f"{DAYS[low[1]]} {SLOTS[low[2]][2]} is quiet", "text": f"{low[0]} of your last {total} orders came then. Try an offer from {SLOTS[low[2]][3]}.", "about": f"An offer on {DAYS[low[1]]}, {SLOTS[low[2]][3]}", "proof": {"orders": total, "then": low[0]}})
    if posts:
        said = list(db.execute(select(M.Comment.by, M.Comment.text).where(M.Comment.post_id.in_([p.id for p in posts]), M.Comment.by != uid, M.Comment.held.is_(False), M.Comment.at >= since).limit(2000)))
        who = {k: {by for by, t in said if re.search(rx, t or "", re.I)} for k, rx in TOPICS.items()}; k = max(who, key=lambda x: len(who[x]))
        if len(who[k]) >= 3: out.append({"id": f"asked:{k}", "kind": "asked", "title": f"{len(who[k])} people asked about {k}", "text": "Add the answer to your page, so RAJI can offer it as a reply.", "topic": k, "proof": {"people": len(who[k])}})
    out += more_ideas(db, uid, now, posts)
    return out[:n]


def more_ideas(db: Session, uid: str, now: int, posts: list) -> list[dict]:
    """Owner 21 Dec (keyword algorithm): three more ideas, each only from what LoopVib itself counted. Never a guess about other apps.
    findable  a recent public post scored low by the keyword engine (content_keywords; only while it has scored the post)
    topic     the main topic of the posts that got the most views, from the same engine
    drop      views of the last 7 days fell by 40% or more against the 7 days before (both weeks need 100+ views)"""
    out = []; from .content_keywords import NS as KWNS
    kws = {k: (v or {}).get("kw") for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == KWNS, M.KV.key.in_([p.id for p in posts]))).all()} if posts else {}
    low = [p for p in posts if ((p.canvas or {}).get("signals") or {}).get("keyword", 1) < 0.5]
    if low:
        p = low[0]; out.append({"id": f"findable:{p.id}", "kind": "findable", "title": "Help people find a post", "text": f"“{(p.text or '').strip()[:40]}” is hard to find in search. Open it and tap How people find this.", "open": {"screen": "PostDetail", "id": p.id}})
    by_topic: dict = {}
    for p in posts:
        t = (kws.get(p.id) or {}).get("primary")
        if t: by_topic[t] = by_topic.get(t, 0) + int(p.views or 0)
    if len(by_topic) >= 2:
        t = max(by_topic, key=by_topic.get)
        if by_topic[t] >= 100: out.append({"id": f"topic:{t}", "kind": "topic", "title": f"People watch your posts about {t}", "text": f"{by_topic[t]} views in 30 days. Another post about {t} may do well too."})
    from sqlalchemy import func
    from .models_signals import PostView as PV
    d = lambda k: dt.datetime.fromtimestamp((now - k * DAY) / 1000, dt.timezone.utc).strftime("%Y-%m-%d")  # noqa: E731
    q = lambda lo, hi: int(db.scalar(select(func.count()).select_from(PV).join(M.Post, M.Post.id == PV.post_id).where(M.Post.author_id == uid, PV.day >= lo, PV.day < hi)) or 0)  # noqa: E731
    a, b = q(d(7), d(-1)), q(d(14), d(7))
    if a >= 100 and b >= 100 and a <= 0.6 * b: out.append({"id": f"drop:{now // DAY}", "kind": "drop", "title": "Fewer views this week", "text": f"{a} views this week against {b} the week before. Posting at your usual times and answering comments often helps."})
    return out

@router.get("/raji/marketing")
def marketing(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _door(db, u); c = config(db); got = ideas(db, u.id, M.now_ms(), int(c["ideasPerDay"]))
    return {"ideas": got, "note": "From your last 30 days." if got else "Not enough results in the last 30 days for an honest idea yet. Keep posting; ideas appear when there is something to learn from."}

class WordsIn(BaseModel):
    about: str = Field(min_length=4, max_length=300); lang: Literal["en", "ta", "hi"] = "en"

def allowed(text: str, banned: list[str]) -> bool: return not any(w and w.lower() in text.lower() for w in banned)

@router.post("/raji/marketing/words")
def words(b: WordsIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """Three lines for an ad from the owner's own words. A line with a number or a claim that the owner did not write, or a word the admin does not allow, is dropped."""
    _door(db, u)
    from . import rji_models
    from .assistant import mask
    from .rji_ai import count_use, usage
    from .rji_biz import keeps_to_facts
    from .rji_plans import tier_of
    c = config(db); about = mask(" ".join(b.about.split()))[0]
    if not allowed(about, c["notAllowed"]): raise HTTPException(422, "These words are not allowed in an ad. Say it another way.")
    if not is_staff(u) and int(usage(db, u.id).get("mk:words") or 0) >= 10 * int(c["ideasPerDay"]): raise HTTPException(429, "Today's uses are finished. Come back tomorrow.")
    name = {"en": "English", "ta": "Tamil in Tamil script", "hi": "Hindi in Devanagari"}[b.lang]
    rule = f"Write three different short lines for a small shop's ad, in {name}, one on each line, at most ten words each. Use only the facts given. Do not add any price, number, offer, place or promise that is not written there. Only the three lines."
    try: got = rji_models.generate(db, u, tier_of(db, u), [{"from": "system", "text": rule}, {"from": "user", "text": about}], prefer="server")
    except Exception: got = None
    lines = [x.strip(" -•*0123456789.)\"“”") for x in ((got or {}).get("text") or "").splitlines()]
    lines = [x for x in lines if 4 <= len(x) <= 120 and keeps_to_facts(x, about) and allowed(x, c["notAllowed"])][:3]
    count_use(db, u.id, "mk:words"); db.commit()
    return {"lines": lines or [about], "byRaji": bool(lines), "note": "You can change them. Nothing is shown to anyone until you approve the ad." if lines else "RAJI can't write new lines right now. These are your own words."}



# ---------------- map video: the first draft of the words on each point (owner's yes 16 Dec, 03:35) ----------------
class StopIn(BaseModel):
    name: str = Field(min_length=1, max_length=80); note: str = Field("", max_length=160)      # what the person typed about it; the only facts RAJI has

class PointsIn(BaseModel):
    title: str = Field("", max_length=80); stops: list[StopIn] = Field(min_length=1, max_length=12); lang: Literal["en", "ta", "hi"] = "en"

PLAIN = {"en": ("Start: {p}", "Next: {p}", "Last stop: {p}"), "ta": ("தொடக்கம்: {p}", "அடுத்து: {p}", "கடைசி இடம்: {p}"), "hi": ("शुरुआत: {p}", "आगे: {p}", "आखिरी जगह: {p}")}
def plain_point(i: int, n: int, s: StopIn, lang: str) -> str:
    t = PLAIN[lang][0 if i == 0 else 2 if i == n - 1 else 1].format(p=s.name.strip()); return f"{t}. {s.note.strip()}" if s.note.strip() else t

def only_given(line: str, given: str) -> bool:
    """No number, name or place that the person did not write: RAJI does not know these places."""
    from .rji_biz import keeps_to_facts
    known = {w.lower() for w in re.findall(r"[^\W\d_]+", given)}; names = re.findall(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-z]+", line)
    return keeps_to_facts(line, given) and all(w.lower() in known for w in names)

@router.post("/raji/map/points")
def map_points(b: PointsIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """{points: [{name, text}], byRaji, note}, one for each stop in the same order. Always answers: without our own model the plain words are used."""
    from . import rji_models
    from .assistant import mask
    from .realtime import feature
    from .rji_ai import count_use, on_for, usage
    from .rji_plans import tier_of
    if not on_for(db, u) or feature(db, u, "rajiMapWords") is not True: raise HTTPException(404, "Not available")
    stops = [StopIn(name=mask(" ".join(s.name.split()))[0][:80] or "-", note=mask(" ".join(s.note.split()))[0][:160]) for s in b.stops]; n = len(stops)
    base = [plain_point(i, n, s, b.lang) for i, s in enumerate(stops)]; out = list(base); mine = 0; lines: list[str] = []
    if is_staff(u) or int(usage(db, u.id).get("map:points") or 0) < 20:
        name = {"en": "English", "ta": "Tamil in Tamil script", "hi": "Hindi in Devanagari"}[b.lang]
        rule = f"Write one short line for each stop of a map video, in {name}, at most ten words, one on each line, in the same order, and nothing else. Use only the words given. You do not know these places: add no fact, number, date, history or name."
        ask = "\n".join(f"{s.name}: {s.note}" if s.note else s.name for s in stops)
        try: lines = [x.strip(" -•*\"“”") for x in (((rji_models.generate(db, u, tier_of(db, u), [{"from": "system", "text": rule}, {"from": "user", "text": ask}], prefer="server") or {}).get("text")) or "").splitlines() if x.strip()]
        except Exception: lines = []
        count_use(db, u.id, "map:points"); db.commit()
    if len(lines) == n:      # another number of lines can't be matched to the stops
        bad = config(db)["notAllowed"]
        for i, (x, s) in enumerate(zip(lines, stops)):
            x = re.sub(r"^\d{1,2}[.)]\s*", "", x)
            if 3 <= len(x) <= 120 and only_given(x, f"{s.name} {s.note}") and allowed(x, bad): out[i] = x; mine += 1
    return {"points": [{"name": s.name, "text": t} for s, t in zip(stops, out)], "byRaji": mine > 0, "note": "A first draft. Please check it: RAJI doesn't know these places."}


# ---------------- admin ----------------
class ExtraIn(BaseModel):
    catchPerDay: int | None = Field(default=None, ge=0, le=100); catchMin: int | None = Field(default=None, ge=5, le=1000); talkMinutes: int | None = Field(default=None, ge=0, le=600)
    folders: int | None = Field(default=None, ge=1, le=500); foldersBy: dict[Literal["free", "plus", "pro", "business", "enterprise"], Annotated[int, Field(ge=1, le=500)]] | None = None      # how many folders one person may have; foldersBy: another number for a plan, {} = the same for all
    papersPerDay: int | None = Field(default=None, ge=0, le=200); screenPerDay: int | None = Field(default=None, ge=0, le=200); screenMinutes: int | None = Field(default=None, ge=1, le=60); ideasPerDay: int | None = Field(default=None, ge=1, le=10); notAllowed: list[str] | None = Field(default=None, max_length=100)

@router.get("/admin/raji/extra")
def admin_get(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return _admin(db)

def _admin(db: Session) -> dict:
    from .ratelimit import reached
    return {**config(db), "addressLimit": reached(db, "assistant")}      # how often "too many from one address" was said, by day; no address, no person

@router.put("/admin/raji/extra")
def admin_put(b: ExtraIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    row = kv_lock(db, NS, KEY, {}); v = {**dict(row.value or {}), **b.model_dump(exclude_none=True)}
    if b.notAllowed is not None: v["notAllowed"] = [w.strip()[:40] for w in b.notAllowed if w.strip()]
    row.value = v; audit(db, a.handle, "raji.extra", ",".join(sorted(b.model_dump(exclude_none=True)))); db.commit(); return _admin(db)
