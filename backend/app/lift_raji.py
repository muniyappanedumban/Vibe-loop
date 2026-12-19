"""RAJI in Lift (owner yes 16 Dec 2026; .coord/LIFT_PLAN.md, LIFT_API.md). features.liftRaji, OFF. Orders read aloud: read_aloud.py.

  POST /lift/raji/ask {text, side, at?}       at = where the phone is, used for this answer only and not kept
  POST /lift/raji/voice {url, side, at?}      the same, spoken; the clip is deleted once it is read
  GET  /lift/raji/sorted                      the driver's open requests, the best first, and a lift and a parcel that fit on one own way
  GET  /admin/lift/raji {on}, POST {text or url}             staff: what runs, what is late, what waits. Counts only, no person is named

RAJI looks and explains. It never books, pays, says yes to a price, cancels, refunds, stops somebody or calls 112, and it never speaks of a tip by itself.
Nothing is guessed: a place it can't find is asked for, and "about" is said when the way was only estimated."""
import re
from datetime import datetime, timedelta
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import lift as F, models as M, models_lift as L, shop_base as B
from .db import get_db
from .own_raji import UNSAFE, time_in
from .perms import perm
from .ratelimit import write_limit
from .security import current_user
from .shop_help import clock, has, rupees

router = APIRouter(tags=["lift"]); O, V = L.LiftOrder, L.LiftVehicle
WHERE = ("where is", "where's", "how long", "when will", "my lift", "my parcel", "kahan", "enga", "कहाँ", "कहां", "எங்கே")
ABSENT = ("did not come", "didn't come", "not come", "no show", "never came", "nahi aaya", "varala", "नहीं आया", "வரல")
PRICE, TIP, CANCEL = ("too much", "overcharged", "charged", "refund", "money back", "wrong price", "पैसे वापस", "பணம் திரும்ப"), ("tip", "thank you money", "टिप", "டிப்"), ("cancel", "रद्द", "ரத்து")
EARN, NEXT, WHYNOT, NEW = ("earn", "income", "how much did i", "kamai", "कमाई", "வருமானம்"), ("next", "what now", "அடுத்து", "अगला"), ("why can't i", "why no", "not online", "no request", "not getting"), ("new", "request", "waiting", "order", "asked", "read", "புது", "नया")
CHEAP = ("cheap", "less money", "low price", "sasta", "सस्ता", "மலிவு")
# The words that end the name of a place, and those that come before one. Read word by word: one long line never makes the server slow.
STOP = {"at", "by", "before", "around", "from", "today", "tomorrow", "tonight", "now", "please", "find", "and", "with", "for", "this", "something", "cheap", "quick"}
GO, AFTER_GO, AFTER_TO = {"go", "going", "get", "reach", "lift", "ride", "travel", "be", "send", "parcel"}, {"to", "in", "at"}, {"go", "be", "get", "reach", "send", "find"}
GOES = ("jana", "jaana", "जाना", "poganum", "போகணும்", "போக")
LATE_MIN = 15

def need(db: Session, u: M.User, at: "F.Pt | None" = None) -> None:
    F.need(db, u, "liftRaji")
    if at and not F.open_at(db, "liftRaji", *F.where(db, at.lat, at.lng)): raise HTTPException(404, "Not available")

def places(text: str) -> tuple[str, str]:
    """(from, to) as the person said them; empty = not said. "be in Erode at 7", "from Salem to Erode", "Salem se Erode jana hai", "Erode poganum"."""
    w = re.sub(r"([,.;!?])", r" \1 ", text[:2000]).split(); k = [x.lower().strip("'\"()") or x for x in w]; n = len(w); end = [x[0] in ",.;!?" for x in w]

    def name(i: int, stop) -> str:
        j = i + 1
        while j < n and not end[j] and not stop(j): j += 1
        while j > i + 1 and k[j - 1] in ("please", "now", "today", "tomorrow"): j -= 1
        return " ".join(w[i:j])[:60]
    ends = lambda j: k[j] in STOP or k[j][0].isdigit() or k[j:j + 2] == ["in", "the"]      # noqa: E731
    ok = lambda i: i < n and not end[i]      # noqa: E731
    a = next((name(i + 1, lambda j: k[j] in ("to", "at", "by", "today", "tomorrow", "now")) for i in range(n) if k[i] == "from" and ok(i + 1)), "")
    for i in range(n - 2):
        if k[i + 1] in ("se", "से") and any(x.startswith(GOES[:3]) for x in (k[i + 3:i + 5] if k[i + 3:i + 4] == ["tak"] else k[i + 3:i + 4])): return w[i], w[i + 2]
    going = False
    for i in range(n):                                                      # "go to Erode", "be in Erode", "a parcel to Salem"
        if going and k[i] in AFTER_GO and ok(i + 1) and not k[i + 1][0].isdigit():
            i += 2 if k[i + 1] == "the" and ok(i + 2) else 1
            return a, name(i, ends)
        going = k[i] not in (".", "!", "?") and (going or k[i] in GO or k[i:i + 2] in (["drop", "me"], ["take", "me"]))
    for word, never in (("reach", AFTER_GO - {"to"}), ("to", AFTER_TO)):
        for i in range(n):
            if k[i] == word and ok(i + 1) and k[i + 1] not in never: return a, name(i + 1, ends)
    return a, next((re.sub(r"(?<=.)(?:ku|க்கு)$", "", w[i], flags=re.I)[:60] for i in range(n - 1) if ok(i) and k[i + 1].startswith(GOES)), "")

def find(db: Session, u: M.User, q: str, at: "F.Pt | None") -> "F.Pt | None":
    """The place in our own map data: an area or a town of that name first, else the nearest place that starts like it. None: not found."""
    from .travel_search import lookup, villages
    if len(q) < 2: return None
    near = (at.lat, at.lng) if at else None; rows = lookup(db, u, q, near, "glow", 6) + villages(db, u, q, near, "glow", 3); same = [r for r in rows if r["name"].lower() == q.lower()]
    r = next((x for x in same if x["kind"] == "area"), None) or next(iter(same or rows), None)
    if not r: return None
    try: return F.Pt(lat=r["lat"], lng=r["lng"], name=", ".join(x for x in (r["name"], (r.get("where") or "").split(",")[0].strip()) if x and x.lower() not in ("india",))[:120])
    except ValueError: return None

def when(t: str, now: datetime) -> datetime | None:
    """A day said as "tomorrow" counts from its own morning."""
    if not has(t, "tomorrow", "kal ", "naalai", "nalaiku", "कल", "நாளை"): return time_in(t, now)
    return time_in(t, (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0))

def _r(say: str, rows=(), person: bool = False, chips=()) -> dict: return {"say": say, "rows": list(rows), "chips": list(chips), "from": None, "person": person}
def _row(title: str, sub: str, page: str, /, **params) -> dict: return {"title": title, "sub": sub, "to": page, "params": params}
def _order(o: O, sub: str, to: str = "LiftOrder") -> dict: return _row(f"{o.number}: {o.from_name} to {o.to_name}", sub, to, id=o.id)
KIND = {"bike": "Bike lift", "auto": "Auto lift", "car": "Car lift", "way": "Own-way drop", "parcel": "Parcel"}
STATE = {"asking": "We are asking drivers now. Choose one when somebody says yes.", "paying": "Your seat is held. Pay the fee to keep it.", "booked": "It is booked.", "here": "The driver is at the pick up. Say your code there.", "riding": "It is on the way."}

def search(db: Session, u: M.User, text: str, at: "F.Pt | None", now: datetime) -> dict:
    t = " ".join(text.lower().split()); said_from, said_to = places(text)
    if not said_to: return _r("Where do you want to go? Say the place and the time.", [_row("Choose on the map", "From, to and the time", "LiftFind")])
    to = find(db, u, said_to, at); start = find(db, u, said_from, at) if said_from else at
    if not to: return _r(f"I can't find {said_to} on our map. Please choose it yourself.", [_row("Choose on the map", "From, to and the time", "LiftFind")])
    if not start: return _r((f"I can't find {said_from} on our map. " if said_from else "Where do you start? ") + "Please choose it yourself.", [_row("Choose the start", f"To {to.name}", "LiftFind", to=to.model_dump())])
    parcel = has(t, "parcel", "send ", "courier", "पार्सल", "பார்சல்"); w = when(t, now); arrive = bool(w) and has(t, "by", "be in", "be at", "reach", "before"); m = re.search(r"\b([1-6])\s*(?:seats?|people|persons|of us)\b", t); seats = int(m[1]) if m else 2 if has(t, "two of us", "both of us") else 1
    ms = int(w.timestamp() * 1000) if w else None; ride = max(1, round(F.metres(start.lat, start.lng, to.lat, to.lng) * 1.3 / 1000 / 40 * 60)) * F.MIN; go = ms - ride if ms and arrive else ms; later = go if go and go > M.now_ms() + 15 * F.MIN else None
    door = {"from": start.model_dump(), "to": to.model_dump(), "seats": seats, **({"at": later} if later else {})}; way = f"{start.name or 'here'} to {to.name}"
    try: f = F.search(F.SearchIn(**{"from": start, "to": to, "seats": seats, "laterAt": later, "service": "parcel" if parcel else None}), u, db)
    except HTTPException as e: return _r(f"{way}: {e.detail if isinstance(e.detail, str) else 'not possible now'}.", [_row("Change it", way, "LiftFind", **door)])
    rows = []; people = [p | {"there": p["leaveAt"] + max(1, round(p["km"] / 40 * 60)) * F.MIN} for p in f["people"]]; people.sort(key=(lambda p: (p["price"], p["leaveAt"])) if has(t, *CHEAP) else (lambda p: (p["leaveAt"], p["price"]))); late = 0
    for p in people[:3]:
        bad = bool(ms and arrive and p["there"] > ms); late += bad
        rows.append(_row(f"{p['name']}, {clock(p['leaveAt'])}", f"{KIND[p['service']]}, {rupees(p['price'])}, there about {clock(p['there'])}" + (", later than you want" if bad else ""), "LiftFind", **door, tripId=p["tripId"]))
    for s in sorted((s for s in f["services"] if s["freeNow"] is None or s["freeNow"]), key=lambda s: s["least"])[:4 - len(rows)]:
        cost = rupees(s["least"]) if s["least"] == s["most"] else f"{rupees(s['least'])} to {rupees(s['most'])}"; rows.append(_row(KIND[s["service"]], f"{cost}, about {s['minutes']} min", "LiftFind", **door, service=s["service"]))
    if not rows: return _r(f"{way}: nobody goes there" + (" at that time." if later else " right now.") + " You can try another time.", [_row("Change the time", way, "LiftFind", **door)])
    n = len(people); head = f"{way}. " + (f"{'One goes' if n == 1 else f'{n} go'} your way. " if n else ""); fee = " The fee to LoopVib is added on the next page." if any((x.get("fee") or {}).get("amount") for x in (*people, *f["services"])) else ""
    return _r(head + ("None of them is there in time. " if late and late == min(n, 3) else "") + "Open one and you choose and book." + fee, rows)

def person(db: Session, u: M.User, text: str, at: "F.Pt | None", now: datetime) -> dict | None:
    t = " ".join(text.lower().split()); live = list(db.scalars(select(O).where(O.person_id == u.id, O.state.not_in(L.OVER)).order_by(O.begin_at).limit(5))); last = live[0] if live else db.scalar(select(O).where(O.person_id == u.id).order_by(O.at.desc()).limit(1))
    if has(t, *UNSAFE): return _r("If you are in danger now, call 112 yourself. I can't call for you.", [_row("Stay safe", "Trusted people, and 112 by your own press", "SafetyCentre"), *([_order(live[0], "Who drives, and the number plate")] if live else [])], True)
    if has(t, *ABSENT):
        o = next((o for o in live if o.state == "booked"), None)
        if not o: return _r("I see no booked lift that is waiting for a driver.", [_row("My lifts", "All of them", "LiftMine")], True)
        mins = F.rule(db, "liftWaitMin", place={"state": o.state_code, "district": o.district}); return _r(f"I am sorry. Open it and press \"The driver didn't come\". That works {mins} minutes after the time. What you paid to LoopVib then comes back by the rule. I can't press it for you.", [_order(o, clock(o.later_at or o.at))], True)
    if has(t, "fake location", "mock location", "how long wait", "waiting time", "free wait") and (F.on(db, u, "mapGuard") or F.on(db, u, "liftNoShow")):      # vibeloop6 gap 6/7
        free = B.setting(db, "liftFreeWaitMin"); return _r(f"At the pick up the driver waits; the first {free} minutes are free and the lift page shows a timer. A driver's place from a fake location app is never used.", [_row("My lifts", "See the timer", "LiftMine")], True)
    if has(t, *PRICE): return _r((f"{last.number}: the price was {rupees(last.price)}, agreed before it began. " if last and last.price is not None else "") + "A person decides about money back. I write down what you say in your report.", [_order(last, "See the price and report it")] if last else (), True)
    if has(t, *TIP): return _r("A tip is never needed and changes nothing. After a lift you can give one if you want, straight to the driver.") if F.on(db, u, "liftTips") else _r("No tip is needed.")
    if has(t, *CANCEL): return _r("Open it and press Cancel. It says there if the fee comes back, before you press. I can't cancel for you.", [_order(o, STATE.get(o.state, "")) for o in live if o.state in ("asking", "paying", "booked", "here")][:3] or [_row("My lifts", "Nothing is running", "LiftMine")])
    going = places(text)[1]
    if has(t, *WHERE) and not (going and has(t, "go ", "find", "need", "reach", "lift to", "ride to")):
        own = [o for o in live if (o.service == "parcel") == has(t, "parcel", "पार्सल", "பார்சல்")] or live
        if not own: return _r("Nothing is running now.", [_row("My lifts", "Earlier ones", "LiftMine")])
        o = own[0]; v = db.get(V, o.vehicle_id) if o.vehicle_id else None; seen = f" The driver's place was last seen at {clock(o.live['at'])}; it is on the map." if o.live and o.state in ("booked", "here", "riding") and o.live.get("at") else ""
        say = f"{o.number}, {o.from_name} to {o.to_name}. " + (("It is on the way to the door. " if o.service == "parcel" else "You are on the way. ") if o.state == "riding" else STATE[o.state] + " ") + (f"Pick up at {clock(o.later_at)}." if o.later_at and o.state == "booked" else "") + seen
        return _r(say.strip(), [_order(x, f"{KIND[x.service]}{', ' + v.name if v and x is o and v.name and x.state not in ('asking', 'paying') else ''}") for x in own[:3]])
    return search(db, u, text, at, now) if going or has(t, "lift", "ride", "go ", "parcel", "bike", "auto", "car") else None

# ---------------------------------------------------------------- the driver
def words(a: dict) -> str:
    """One request as it is read aloud. No name and no door."""
    n = a["seats"]; what = f"{KIND[a['service']]}, " + (f"{a['parcel'].get('size') or ''} {a['parcel'].get('kg') or ''} kg".strip() if a.get("parcel") else f"{n} seat{'s' if n > 1 else ''}")
    return f"{what}. {a['from']} to {a['to']}, {a['km']} kilometres. " + (f"They offer {rupees(a['offer'])}." if a["offer"] is not None else f"Your price is {rupees(a['suggest'])}.") + (f" At {clock(a['laterAt'])}." if a["laterAt"] else "")
def best(asked: list[dict]) -> tuple[list[dict], list[str] | None]:
    """The most money for a kilometre first. A pair only on the same own way: there both fit at the same time."""
    worth = lambda a: -((a["offer"] if a["offer"] is not None else a["suggest"]) or 0) / max(1, a["km"]); rows = sorted((a for a in asked if a["answer"] == "rang"), key=worth)      # noqa: E731
    for a in rows:
        if a["service"] == "way" and a["tripId"] and (p := next((x for x in rows if x["service"] == "parcel" and x["tripId"] == a["tripId"]), None)): return rows, [a["id"], p["id"]]
    return rows, None
@router.get("/lift/raji/sorted")
def in_order(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); asked = F.work(u, db)["asked"]; rows, pair = best(asked); two = [a for a in rows if a["id"] in (pair or ())]; money = sum((a["offer"] if a["offer"] is not None else a["suggest"]) or 0 for a in two)
    return {"ids": [a["id"] for a in rows], "pair": pair, "say": f"The lift and the parcel go the same way: {rupees(money)} for both." if pair else None}

def driver(db: Session, u: M.User, text: str, now: datetime) -> dict | None:
    t = " ".join(text.lower().split())
    if has(t, *UNSAFE): return _r("If you are in danger now, call 112 yourself. I can't call for you.", [_row("Stay safe", "Trusted people, and 112 by your own press", "SafetyCentre")], True)
    w = F.work(u, db); run = w["running"]; a0 = int(now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
    if has(t, *EARN):
        n, total, fee = db.execute(select(func.count(), func.coalesce(func.sum(O.price), 0), func.coalesce(func.sum(O.driver_fee), 0)).where(O.driver_id == u.id, O.state == "done", O.state_at >= a0)).one()
        return _r(f"Today: {n} finished, {rupees(int(total))}." + (f" LoopVib's fee was {rupees(int(fee))}, so {rupees(int(total) - int(fee))} stays with you." if fee else "") if n else "Nothing is finished today yet.", [_row("My work", "", "LiftWork")])
    if has(t, *TIP): return _r("Please don't ask people for a tip. If somebody gives one, all of it is yours.")
    if has(t, *CANCEL, *ABSENT): return _r("Open the order. If nobody is there after the waiting time, press \"Nobody was there\". To cancel you write the reason, and the fee goes back to the person.", [_row(f"{o['number']}: {o['from']['name']} to {o['to']['name']}", "", "LiftWork", id=o["id"]) for o in run[:3]])
    if has(t, *WHYNOT):
        vs = list(db.scalars(select(V).where(V.user_id == u.id, V.state != "ended").limit(5))); why = next((f"{v.name or KIND.get(v.kind, v.kind)}: {x}" for v in vs if (x := F.cannot(db, u, v, v.kind if v.kind in L.VEHICLES else "way"))), None)
        return _r(why + "." if why else "You have no vehicle for lifts yet." if not vs else "Everything is right. Nobody near you is asking just now.", [_row("My vehicles", "", "LiftVehicles")])
    if has(t, *NEXT) and run:
        o = run[0]; do = {"booked": f"drive to {o['from']['name']}" + (f", be there at {clock(o['laterAt'])}" if o["laterAt"] else ""), "here": "ask for the code and start", "riding": f"drive to {o['to']['name']}"}[o["state"]]
        return _r(f"Next: {do}.", [_row(f"{o['number']}: {o['from']['name']} to {o['to']['name']}", "", "LiftWork", id=o["id"])])
    if has(t, *NEW, *NEXT):
        rows, pair = best(w["asked"])
        if not rows: return _r("No request is waiting.", [_row("My work", "", "LiftWork")])
        return _r(f"{len(rows)} waiting. " + " ".join(words(a) for a in rows[:3]) + (" The lift and the parcel go the same way." if pair else "") + " You say yes or no yourself.", [_row(f"{a['from']} to {a['to']}", f"{KIND[a['service']]}, {rupees(a['offer'] if a['offer'] is not None else a['suggest'])}", "LiftWork", id=a["id"]) for a in rows[:3]])
    return None

class AskIn(BaseModel): text: str = Field(min_length=2, max_length=300); side: Literal["person", "driver"] = "person"; at: F.Pt | None = None
class VoiceIn(BaseModel): url: str = Field(max_length=300); side: Literal["person", "driver"] = "person"; at: F.Pt | None = None
def _ask(db: Session, u: M.User, b: AskIn, now: datetime | None = None) -> dict:
    now = now or datetime.now(B.IST); r = driver(db, u, b.text, now) if b.side == "driver" else person(db, u, b.text, b.at, now)
    if r: return r
    from .rji_lang import detect
    from .rji_support import answer_for
    h = answer_for(db, u, b.text, detect(b.text, "en"), None); good = h.get("answer") if not h.get("escalate") else None
    return {**_r(good or "I don't know that. A person from our team can help.", (), not good), "from": h["source"]["title"] if good and h.get("source") else None}
@router.post("/lift/raji/ask")
def ask(b: AskIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)): need(db, u, b.at); return _ask(db, u, b)
@router.post("/lift/raji/voice")
def voice(b: VoiceIn, u: M.User = Depends(write_limit("rji_voice")), db: Session = Depends(get_db)):
    from .rji_voice import config, speech_for
    from .speech import clip_to_text
    need(db, u, b.at); text, _ = clip_to_text(db, u, b.url, "auto", config(db)["maxClipSec"])
    if not text or len(text.strip()) < 2: return {"heard": "", **_r("I didn't hear that well. Please say it again, or type.")}
    r = _ask(db, u, AskIn(text=text.strip()[:300], side=b.side, at=b.at)); return {"heard": text[:300], **r, "speak": speech_for(db, u, r["say"][:800], "en", 1.0)}

# ---------------------------------------------------------------- staff
def facts(db: Session, now: datetime) -> dict:
    ms = int(now.timestamp() * 1000); a0 = int(now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000); n = lambda *w: int(db.scalar(select(func.count()).select_from(O).where(*w)) or 0)      # noqa: E731
    return {"running": n(O.state.in_(L.HOLDS[1:])), "asking": n(O.state == "asking"), "late": n(O.state == "booked", O.begin_at < ms - LATE_MIN * F.MIN), "done": n(O.state == "done", O.state_at >= a0), "missed": n(O.state == "not_there", O.state_at >= a0), "cancelled": n(O.state == "cancelled", O.state_at >= a0), "ended": n(O.state == "ended", O.state_at >= a0),
            "vehicles": int(db.scalar(select(func.count()).select_from(V).where(V.state == "waiting")) or 0)}
def staff_say(db: Session, text: str, now: datetime) -> dict:
    t = text.lower(); f = facts(db, now); one = {"late": f"{f['late']} booked and more than {LATE_MIN} minutes late.", "vehicles": f"{f['vehicles']} vehicles wait to be checked.", "missed": f"Today {f['missed']} times somebody didn't come, {f['cancelled']} were cancelled."}
    pick = [k for k, ws in (("late", ("late", "delay", "problem")), ("vehicles", ("vehicle", "papers", "check", "waiting", "driver")), ("missed", ("not come", "didn't come", "no show", "cancel", "missed"))) if has(t, *ws)]
    if pick: return {"say": " ".join(one[k] for k in pick), "facts": f}
    return {"say": f"Now {f['running']} running and {f['asking']} looking for a driver. Today {f['done']} finished, {f['ended']} ended with nobody. " + " ".join(one.values()), "facts": f}
class StaffIn(BaseModel): text: str = Field("", max_length=300); url: str = Field("", max_length=300)
def _staff_on(db: Session, a: M.User) -> bool:
    """Asked with the staff member, so an opening for staff first works here too."""
    from .realtime import feature
    return feature(db, a, "rji") is True and feature(db, a, "lift") is True and feature(db, a, "liftRaji") is True
@router.get("/admin/lift/raji")
def staff_on(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return {"on": _staff_on(db, a)}
@router.post("/admin/lift/raji")
def staff(b: StaffIn, a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    if not _staff_on(db, a): raise HTTPException(404, "Not available")
    heard = ""
    if b.url:
        from .rji_voice import config
        from .speech import clip_to_text
        heard = (clip_to_text(db, a, b.url, "auto", config(db)["maxClipSec"])[0] or "").strip()[:300]
    if len(text := heard or b.text.strip()) < 2: raise HTTPException(422, "Say or type a question")
    return {"heard": heard or None, **staff_say(db, text, datetime.now(B.IST))}
