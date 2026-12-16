"""RAJI for the owner's own apps (16 Dec, release 23; .coord/OWN_APPS_PLAN.md), a lunch plan for the week, and a store's one list. Four switches, all OFF, all under ownApps:
  ownRaji   POST /own-apps/ask {text} and /own-apps/ask/voice {url}: "dinner and an auto, home by 8", "where is my food", "what did I spend". RAJI gets it ready; the person presses and pays in the app itself.
            Nothing is ordered, cancelled or paid back from here, and nothing is guessed: what the other app has not told us is said to be unknown.
  ownWeek   GET, PUT /me/lunch-week and POST /me/lunch-week/today {do}: five lunches with a limit. It asks in the morning; yes opens the app. KV lunchweek/<person>
  ownStore  GET /shop/stores/{id}/one-list: orders of LoopVib and of the joined apps in one list, what waits for an answer first. Steps go to each one's own address.
  ownGrow   GET /shop/stores/{id}/grow: how the store's own videos did and the hour people look, counted, never guessed."""
import logging, re, time
from datetime import datetime, timedelta
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import feature_center as _FC, models as M, models_shop as S, own_apps as OA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_ms, kv_put
from .models_onetap import OneTapOrder as O
from .ratelimit import write_limit
from .security import current_user
from .shop_help import clock, has, rupees, sales

SWITCHES = {"ownRaji": ("glow", "normal", ["ownApps"]), "ownWeek": ("glow", "normal", ["ownApps"]), "ownStore": ("glow", "normal", ["ownApps"]), "ownGrow": ("glow", "normal", ["ownApps"])}
for _k, (_side, _risk, _need) in SWITCHES.items(): BASE["features"].setdefault(_k, False); META[_k] = (_side, "vibeloop10", _risk, _need)
_FC.USER_OFF |= set(SWITCHES)
router = APIRouter(tags=["own apps"]); log = logging.getLogger("vibeloop"); NS = "lunchweek"; DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

def on(db: Session, u: M.User, part: str) -> bool:
    from .realtime import feature
    return OA.on(db, u) and feature(db, u, part) is True
def need(db: Session, u: M.User, part: str) -> None:
    if not on(db, u, part): raise HTTPException(404, "Not available")

# ---------------------------------------------------------------- what a person asks
FOOD = ("food", "dinner", "lunch", "breakfast", "tiffin", "biryani", "dosa", "idli", "meal", "hungry", "eat", "khana", "saapadu", "sapadu", "खाना", "சாப்பாடு", "உணவு")
RIDE = ("auto", "cab", "taxi", "ride", "bike taxi", "scooter", "pick me", "drop me", "savari", "gaadi", "ऑटो", "टैक्सी", "ஆட்டோ", "சவாரி", "டாக்சி")
WHERE = ("where is", "where's", "when will", "how long", "not come", "not arrived", "kahan", "enga", "eppo", "कहाँ", "कहां", "எங்கே", "எப்போ")
LATE, MISSING = ("late", "delay", "der ho", "देर", "தாமத"), ("missing", "forgot to", "not in the", "wrong", "spoilt", "cold food", "कम है", "காணோம்")
PAID, SPENT = ("too much", "overcharged", "charged", "refund", "money back", "paisa wapas", "पैसे वापस", "பணம் திரும்ப"), ("spend", "spent", "how much did i", "kharcha", "selavu", "खर्च", "செலவு")
LOST, UNSAFE = ("cannot find me", "can't find me", "wrong place", "wrong gate"), ("not safe", "unsafe", "danger", "scared", "following me", "help me", "bachao", "kaapathu", "बचाओ", "காப்பாத்து")

def time_in(t: str, now: datetime) -> datetime | None:
    """"at 8", "by 8:30 pm", "20:00": the next time the clock shows it. Without am or pm: the next one of the two that is still to come."""
    m = re.search(r"(?:\b(?:at|by|before|around)\s+)(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?\b|\b(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)\b|\b([01]?\d|2[0-3]):([0-5]\d)\b", t)
    if not m: return None
    h, mi, ap = (int(m[1]), int(m[2] or 0), m[3]) if m[1] else (int(m[4]), int(m[5] or 0), m[6]) if m[4] else (int(m[7]), int(m[8]), None)
    if h > 23 or mi > 59 or (ap and not 1 <= h <= 12): return None
    hs = [h % 12 + (12 if ap == "pm" else 0)] if ap else [h] if h > 12 or h == 0 else [h % 12, h % 12 + 12]
    at = [now.replace(hour=x, minute=mi, second=0, microsecond=0) + timedelta(days=d) for d in (0, 1) for x in hs]; return min(x for x in at if x > now)

def apps(db: Session, u: M.User) -> dict[str, dict]: return {x["id"]: x for x in OA.listed(db, u, "android")["items"] if x["on"] and x["here"]}
def _kind(aid: str) -> str: return OA.CODE.get(aid, aid)
def _open(a: dict, title: str, sub: str) -> dict: return {"title": title, "sub": sub, "to": "", "params": {}, "app": a["id"]}
SAYS = {"placed": "waits for an answer", "accepted": "is being made ready", "on_the_way": "is on the way", "done": "is finished", "delivered": "has arrived", "cancelled": "was cancelled", "refused": "was not accepted", "unknown": "has no answer yet"}

def answer(db: Session, u: M.User, text: str, now: datetime | None = None) -> dict:
    from .routes_onetap_orders import out
    t = " ".join(text.lower().split()); now = now or datetime.now(B.IST); A = apps(db, u); by = {_kind(k): a for k, a in A.items()}; food, ride = by.get("food"), by.get("ride")
    r = lambda say, rows=(), person=False, chips=(): {"say": say, "rows": list(rows), "chips": list(chips), "from": None, "person": person}  # noqa: E731
    safe = {"title": "Stay safe", "sub": "Trusted people, and 112 by your own press", "to": "SafetyCentre", "params": {}}
    if has(t, *UNSAFE): return r("If you are in danger now, call 112 yourself. I can't call for you.", [safe], True)
    if not A: return r("These apps are not open here for you right now.", (), True)
    which = "ride" if has(t, *RIDE, "driver") and not has(t, *FOOD) else "food" if has(t, *FOOD) and not has(t, *RIDE) else None
    mine = [o for o in db.scalars(select(O).where(O.user_id == u.id, O.state != "link").order_by(O.at.desc()).limit(200)) if not which or _kind(o.app) == which]; names = {k: a["name"] for k, a in by.items()}
    live = [o for o in mine if o.state in ("placed", "accepted", "on_the_way")]
    if has(t, *PAID):
        a = by.get(which or (_kind(mine[0].app) if mine else "food")) or next(iter(A.values())); last = mine[0] if mine else None
        return r((f"Your last bill in {names.get(_kind(last.app), last.app)} was {rupees(last.total_minor)}. " if last and last.total_minor is not None else "") + f"A person in {a['name']} decides about money back. I can't do that.", [_open(a, f"Open {a['name']}", "Its help is in the order")], True)
    if has(t, *SPENT):
        a0 = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000; done = [o for o in mine if o.at >= a0 and o.state in ("done", "delivered") and o.total_minor is not None and (o.currency or "INR") == "INR"]
        if not done: return r("I see no finished order this month. I only know what the apps have told LoopVib.")
        parts = [(names.get(k, k), sum(o.total_minor for o in done if _kind(o.app) == k)) for k in dict.fromkeys(_kind(o.app) for o in done)]
        return r(f"This month: {rupees(sum(n for _, n in parts))} for {len(done)} order{'s' if len(done) > 1 else ''}. " + (", ".join(f"{n} {rupees(x)}" for n, x in parts) + "." if len(parts) > 1 else ""))
    if has(t, *LOST) and (a := by.get(which or "ride") or food): return r("Send your place again in the app, with the right gate. The driver sees it there.", [_open(a, f"Open {a['name']}", "Change the place")])
    if has(t, *WHERE, *LATE, *MISSING):
        if not live and not (has(t, *MISSING) and mine):
            a = by.get(which) if which else None; return r("I see no order that is running. It may be in the app only.", [_open(x, f"Open {x['name']}", "Look there") for x in ([a] if a else A.values())])
        o = (live or mine)[0]; name = names.get(_kind(o.app), o.app); j = out(o, True); more = (j.get("text") or "").strip()
        say = f"Your order in {name} {SAYS.get(o.state, 'is running')}." + (f" {more[:200]}" if more else "") + f" Last news: {clock(o.updated_at)}."
        rows = [_open(by[_kind(o.app)], f"Open {name}", "The driver and the time are there")] if _kind(o.app) in by else []
        if has(t, *MISSING): return r(say + " Take a photo of what came and report it in the order. A person there decides.", rows, True)
        return r(say, rows, has(t, *LATE))
    f, d = has(t, *FOOD), has(t, *RIDE)
    if f or d:
        at = time_in(t, now); w = f" by {clock(int(at.timestamp() * 1000))}" if at and has(t, "by", "reach", "home at", "before") else f" at {clock(int(at.timestamp() * 1000))}" if at else ""; rows, no = [], []
        for yes, a, what, sub in ((d, ride, "A ride", "You choose the place and the price there"), (f, food, "Food", "You choose the dish and pay there")):
            if yes: rows.append(_open(a, what + w, sub)) if a else no.append(what.lower())
        if not rows: return r(f"{' and '.join(no).capitalize()}: that app is not open here for you right now.")
        return r(("Here is a plan. " if len(rows) > 1 else "") + "I open the app, you press and pay." + (f" {' and '.join(no).capitalize()} is not open here right now." if no else ""), rows)
    return None

def _ask(db: Session, u: M.User, text: str) -> dict:
    r = answer(db, u, text)
    if r: return r
    from .rji_lang import detect
    from .rji_support import answer_for
    h = answer_for(db, u, text, detect(text, "en"), None); good = h.get("answer") if not h.get("escalate") else None
    return {"say": good or "I don't know that. A person from our team can help.", "rows": [], "chips": [], "from": h["source"]["title"] if good and h.get("source") else None, "person": not good}

class AskIn(BaseModel): text: str = Field(min_length=2, max_length=300)
@router.post("/own-apps/ask")
def ask(b: AskIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)): need(db, u, "ownRaji"); return _ask(db, u, b.text)
class VoiceIn(BaseModel): url: str = Field(max_length=300)
@router.post("/own-apps/ask/voice")
def voice(b: VoiceIn, u: M.User = Depends(write_limit("rji_voice")), db: Session = Depends(get_db)):
    from .rji_voice import config, speech_for
    from .speech import clip_to_text
    need(db, u, "ownRaji"); text, _ = clip_to_text(db, u, b.url, "auto", config(db)["maxClipSec"])
    if not text or len(text.strip()) < 2: return {"heard": "", "say": "I didn't hear that well. Please say it again, or type.", "rows": [], "chips": [], "from": None, "person": False}
    r = _ask(db, u, text.strip()[:300]); return {"heard": text[:300], **r, "speak": speech_for(db, u, r["say"][:800], "en", 1.0)}

# ---------------------------------------------------------------- my lunch week
class Lunch(BaseModel): what: str = Field("", max_length=80); price: int | None = Field(None, ge=0, le=1_000_000); skip: bool = False
class WeekIn(BaseModel):
    days: dict[Literal[DAYS], Lunch] = Field(default_factory=dict); limit: int | None = Field(None, ge=100, le=10_000_000); ask: bool = True; askAt: str = Field("09:00", pattern=r"^(0[5-9]|1[0-3]):[0-5]\d$"); lunchAt: str = Field("13:00", pattern=r"^(1[0-6]):[0-5]\d$")
    @model_validator(mode="after")
    def order(self):
        if self.lunchAt <= self.askAt: raise ValueError("Lunch is after the question")
        return self

def next_ask(v: dict, now: datetime) -> int | None:
    """The next morning that has a lunch, or nothing."""
    if not v.get("ask"): return None
    h, m = map(int, v["askAt"].split(":"))
    for i in range(8):
        d = (now + timedelta(days=i)).replace(hour=h, minute=m, second=0, microsecond=0); x = v["days"].get(DAYS[d.weekday()]) or {}
        if d > now and x.get("what") and not x.get("skip"): return int(d.timestamp() * 1000)
    return None
def _week(v: dict | None, a: dict | None, now: datetime) -> dict:
    v = v or {}; ds = v.get("days") or {}; today = DAYS[now.weekday()]; key = f"{now:%Y-%m-%d}"
    return {"days": {k: ds.get(k) or {"what": "", "price": None, "skip": False} for k in DAYS}, "limit": v.get("limit"), "ask": v.get("ask", True), "askAt": v.get("askAt", "09:00"), "lunchAt": v.get("lunchAt", "13:00"),
            "sum": sum((x.get("price") or 0) for x in ds.values() if x.get("what") and not x.get("skip")), "today": today, "said": (v.get("said") or {}).get(key), "app": a and {"id": a["id"], "name": a["name"]}}
def _food(db: Session, u: M.User) -> dict | None: return next((a for k, a in apps(db, u).items() if _kind(k) == "food"), None)

@router.get("/me/lunch-week")
def week(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "ownWeek"); r = db.get(M.KV, (NS, u.id)); return _week(r.value if r else None, _food(db, u), datetime.now(B.IST))
@router.put("/me/lunch-week")
def put_week(b: WeekIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    need(db, u, "ownWeek"); now = datetime.now(B.IST); old = kv_lock(db, NS, u.id).value or {}; v = {**b.model_dump(), "said": old.get("said") or {}}; v["nextAt"] = next_ask(v, now) or 0
    kv_put(db, NS, u.id, v); db.commit(); return _week(v, _food(db, u), now)
@router.delete("/me/lunch-week")
def drop_week(u: M.User = Depends(current_user), db: Session = Depends(get_db)): db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key == u.id)); db.commit(); return {"ok": True}
class SayIn(BaseModel): do: Literal["yes", "skip"]
@router.post("/me/lunch-week/today")
def today(b: SayIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Yes: the app opens and the person orders there. Nothing was ordered by this."""
    need(db, u, "ownWeek"); now = datetime.now(B.IST)
    if not db.get(M.KV, (NS, u.id)): raise HTTPException(404, "Not found")
    r = kv_lock(db, NS, u.id); r.value = {**r.value, "said": {f"{now:%Y-%m-%d}": b.do}}; db.commit(); return _week(r.value, _food(db, u), now)

_last = 0.0
def sweep(db: Session, now: datetime | None = None, force: bool = False) -> int:
    """Once a minute from chat_due: the question of the morning, once a day. More than two hours late (the server was off): not asked any more."""
    global _last
    if not force and time.monotonic() - _last < 60: return 0
    _last = time.monotonic(); now = now or datetime.now(B.IST); ms = int(now.timestamp() * 1000); n = 0
    for k in list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, kv_ms("nextAt") > 0, kv_ms("nextAt") <= ms).limit(2000))):
        r = kv_lock(db, NS, k); v = dict(r.value or {}); at = v.get("nextAt") or 0
        if not at or at > ms: db.rollback(); continue
        u = db.get(M.User, k); x = (v.get("days") or {}).get(DAYS[now.weekday()]) or {}; v["nextAt"] = next_ask(v, now) or 0; r.value = v
        if u and not u.suspended and ms - at < 7_200_000 and x.get("what") and on(db, u, "ownWeek"):
            db.add(M.Notice(user_id=u.id, kind="reminder", title=f"Lunch today: {x['what']}?", body="Nothing is ordered until you press yes.", route="LunchWeek", params={})); n += 1
        db.commit()
    return n

# ---------------------------------------------------------------- a store's one list, and how its videos did
@router.get("/shop/stores/{sid}/one-list")
def one_list(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_shop_store import orders
    s = B.store_of(db, u, sid, "orders"); need(db, u, "ownStore"); P = S.ShopOrderPart; shop = B.on(db, u); out = []
    if shop:
        for st in ("placed", "accepted", "packed"):
            for x in orders(sid, st, "", "", 50, u, db)["items"]: out.append({"key": "s:" + x["id"], "source": "loopvib", "sourceName": "LoopVib", "id": x["id"], "number": x["number"], "state": {"placed": "new", "packed": "ready"}.get(st, st), "title": ", ".join(f"{l['qty']} {l['name']}" for l in x.get("lines") or [])[:200], "total": x["total"], "answerBy": x.get("answerBy"), "at": x["at"], "next": [], "url": None})      # noqa: E741
    for j in OA.jobs_of(db, u, "store", s): out.append({"key": "o:" + j["id"], "at": j.get("at"), **{k: j.get(k) for k in ("id", "source", "sourceName", "number", "state", "title", "total", "answerBy", "next", "url")}})
    out.sort(key=lambda x: (x["state"] not in ("new", "asking"), x["answerBy"] or 9e15, -(x["at"] or 0))); a = int(datetime.now(B.IST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000); J = S.ShopOwnJob; sums = []
    if (boss := B.role_in(db, u, s) in ("owner", "manager")) and shop:
        n, t = sales(db, s, a, M.now_ms()); sums.append({"source": "loopvib", "name": "LoopVib", "orders": n, "total": t})
    if boss:
        nm = {x["source"]: x["sourceName"] for x in OA.jobs_of(db, u, "store", s, True) + OA.jobs_of(db, u, "store", s)}
        for app, n, t in db.execute(select(J.app, func.count(), func.sum(J.total)).where(J.store_id == s.id, J.side == "store", J.at >= a, J.state.not_in(("cancelled", "refused", "elsewhere", "new", "asking"))).group_by(J.app)): sums.append({"source": app, "name": nm.get(app, app), "orders": n, "total": int(t or 0)})
    return {"items": out, "today": sums, "open": B.open_now(s)}

LEAST = 30      # fewer looks than this say nothing about an hour
@router.get("/shop/stores/{sid}/grow")
def grow(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .models_signals import PostView as V
    s = B.store_of(db, u, sid, "products"); need(db, u, "ownGrow"); now = M.now_ms(); a = now - 30 * B.DAY; X = M.Post
    ids = [p.id for p in db.scalars(select(X).where(X.author_id == s.owner_id, X.media_kind == "video").order_by(X.at.desc()).limit(200))]; seen = list(db.scalars(select(V.first_at).where(V.post_id.in_(ids), V.first_at >= a).limit(50_000))) if ids else []
    hours: dict[int, int] = {}
    for t in seen: h = datetime.fromtimestamp(t / 1000, B.IST).hour; hours[h] = hours.get(h, 0) + 1
    best = max(hours, key=lambda h: (hours[h], -h)) if len(seen) >= LEAST else None
    return {"videos": len(ids), "seen": len(seen), "best": best, "postAt": f"{(best - 1) % 24:02d}:30" if best is not None else None, "least": LEAST}

def forget(db: Session, uid: str) -> None: db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key == uid))
