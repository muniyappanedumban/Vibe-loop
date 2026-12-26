"""Special accounts (owner, 17 Dec, modules 34, 35, 36 and 50): ONE system for brand partners, special creators, ambassadors and special editions. specialAccounts, OFF.

A LEVEL is a name with a list of benefits, kept by staff; nothing is fixed in the code, and the seven starter names come without benefits.
An EDITION gives one person one level from a day to a day, with a number, brands, products, a contact person, a monthly goal. Nothing is copied: each benefit is asked at the moment it
is used (gives, badge, contact), so it starts and ends with the edition. A paid plan, the verified tick and the prices stay as they are, and no money moves here: a better share or
free ad money belongs to the income engine, which can ask edition_at().
  A level can cost something (fee: creator | brand, feeDays): the amount, the place, GST, the order and the refund are join_fee.py's (order kind edition_fee, switch joinEditions, OFF). Staff say yes
  first, then the person pays, so a refusal never needs money back. Only a creator level may open without a staff yes (auto), and only while it really costs something. Switch off: nobody is asked for money.

  A person is invited by staff, or asks for a level that is open for it. Before anything starts: their own yes to the words of the level, phone and e-mail proved by code, papers only where
  the level needs them (private files, opened by staff through their case). Nobody decides about themselves; giving what plans are sold for needs the money permission too (access.may_give).
  GET  /me/special                         my editions, what they give, the levels I may ask for, this month's numbers
  POST /me/special/ask {level, kind, words}      POST /me/special/{id}/{yes|no|leave}      PUT /me/special/{id}/papers {files}      PUT /me/special/badge {show}
  POST /me/special/{id}/pay {amount}       the amount the person saw; opens or goes on only when the gateway told the server (join_fee.when_paid)
  GET  /people/{handle}/special            the names of the badges a person shows
  GET|PUT /admin/special/levels            POST /admin/special/levels/starter
  GET|POST /admin/special                  POST /admin/special/{uid}/{id}/{allow|refuse|renew|suspend|back|end|papers|change}      GET /admin/special/{uid}/{id}/month?month=YYYY-MM
KV ("special", "<uid>:<id>") goes with the person (erase_extra) and is in their download; ("speciallevels", "all") = the levels; ("specialme", uid) {hide}."""
import re, secrets, time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, people_groups
from .config_resolver import BASE, resolve
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import STAFF_ROLES, perm
from .security import audit, current_user

KEY, NS, LV, ME, DAY = "specialAccounts", "special", "speciallevels", "specialme", 86_400_000
BASE["features"].setdefault("joinEditions", False); BASE["features"].setdefault(KEY, False); META[KEY] = ("both", "vibeloop2", "high", [])
router = APIRouter(tags=["special-accounts"]); READ, WRITE = perm("users"), perm("users.write")
KINDS = ("brand", "creator", "ambassador", "partner", "customer", "employee", "family", "college")
Kind = Literal[KINDS]      # type: ignore[valid-type]
STARTER = ("Standard", "Verified", "Premium", "Gold", "Platinum", "Exclusive partner", "Custom edition")
MOST_LEVELS, MOST_EACH = 60, 10


# ---------------- the levels ----------------
def levels(db: Session) -> dict[str, dict]: r = db.get(M.KV, (LV, "all")); return {x["id"]: x for x in ((r.value if r else None) or {}).get("items") or []}

def _tools() -> tuple: from .entitlements import keys; return keys()


# ---------------- what others ask ----------------
def state(v: dict, u: M.User | None, now: int | None = None) -> str:
    """invited | asked | refused | no | left | ended | proof (a code or a paper is missing) | soon | paused | on. Only "on" gives anything."""
    now = now or M.now_ms(); s = v["state"]
    if s != "yes": return s
    if v["end"] <= now: return "ended"
    if v.get("pausedUntil") and v["pausedUntil"] > now: return "paused"
    if u is None or missing(v, u): return "proof"
    return "soon" if v["start"] > now else "on"

def missing(v: dict, u: M.User) -> list[str]:
    n = v["needs"]; return [k for k, bad in (("phone", n.get("phone") and not u.phone_verified), ("email", n.get("email") and not u.email_verified), ("papers", n.get("papers") and not v.get("papersOk"))) if bad]

def _fee_mod():
    try: from . import join_fee
    except ImportError: return None      # the joining fee isn't on this server: nothing costs anything
    return join_fee

def _payable(db: Session, u: M.User) -> bool:
    """Is this kind of payment open for the person (money_pauses.shown)? Where it is off nobody is asked for money, so nobody is locked out by a bill they can't pay."""
    from . import money_pauses
    f = getattr(money_pauses, "shown", None); return f is None or f(db, u, "edition_fee")

def price(db: Session, u: M.User, v: dict) -> dict | None:
    """What this edition costs this person for one period, or None = nothing (switch off, no amount, 0 for their place)."""
    if not v.get("fee") or u is None or resolve(db)["features"].get("joinEditions") is not True: return None
    j = _fee_mod(); return j.quote(db, u, v["fee"]["kind"]) if j and _payable(db, u) else None

def _times(db: Session) -> dict:
    """Days a person is told before the end, and days of grace, as finance set them for edition_fee (money_limits.times)."""
    from . import money_limits
    t = getattr(money_limits, "times", None); return t(db, "edition_fee") if t else {"notice": 3, "grace": 0}

def owed(db: Session, v: dict, u: M.User, now: int | None = None) -> bool:
    if not v.get("fee") or price(db, u, v) is None: return False
    p = v.get("paidUntil") or 0; return (p + (0 if v.get("wentBack") else _times(db)["grace"]) * DAY if p else 0) <= (now or M.now_ms())

def stand(db: Session, v: dict, u: M.User | None, now: int | None = None) -> str:
    """state(), and "proof" while the period isn't paid."""
    s = state(v, u, now); return "proof" if s in ("on", "soon") and owed(db, v, u, now) else s

def _of(db: Session, uid: str) -> list[M.KV]: return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"{uid}:%")).limit(50)))

def running(db: Session, u: M.User | None) -> list[tuple[dict, dict]]:
    """(edition, its level) of everything that counts for this person now."""
    if u is None or u.suspended or resolve(db, u)["features"].get(KEY) is not True: return []
    rows = [r.value for r in _of(db, u.id) if stand(db, r.value, u) == "on"]
    if not rows: return []
    lv = levels(db); return [(v, lv[v["level"]]) for v in rows if v["level"] in lv and lv[v["level"]]["on"]]

def gives(db: Session, u: M.User | None, key: str) -> bool: return any(key in l["tools"] for _, l in running(db, u))      # asked by routes_subs.has_feature and entitlements.has

def holds(db: Session, u: M.User, want: list[str]) -> bool:
    """For a campaign that only some levels may see: True when the person has one of them now."""
    return not want or any(l["id"] in want for _, l in running(db, u))

def _group(db: Session, uid: str) -> list[str]:
    """The levels a person has now, as groups (people_groups, "special:<level>"). The switch is read without a person: a rule on a switch may itself ask for this group, and would go round for ever."""
    u = db.get(M.User, uid)
    if u is None or u.suspended or resolve(db)["features"].get(KEY) is not True: return []
    on = {k for k, l in levels(db).items() if l["on"]}; return sorted({r.value["level"] for r in _of(db, uid) if r.value["level"] in on and stand(db, r.value, u) == "on"})

def _group_names(db: Session, q: str) -> list[dict]: return [{"id": k, "name": l["name"]} for k, l in levels(db).items() if q.replace("\\_", "_").lower() in l["name"].lower()]

people_groups.register("special", "Special accounts", _group, _group_names)


def edition_at(db: Session, uid: str, at: int) -> list[dict]:
    """For the income engine: which editions a person had at that moment (a pause counts from its own start)."""
    u = db.get(M.User, uid); out = []
    for r in _of(db, uid):
        v = r.value; yes = v.get("yesAt")
        if u and yes and max(yes, v["start"]) <= at < min(v["end"], v.get("stoppedAt") or v["end"]) and not any(a <= at < b for a, b in v.get("pauses") or []) and not missing(v, u) and not (at >= (v.get("paidUntil") or 0) and owed(db, v, u)): out.append({"id": r.key.split(":", 1)[1], "level": v["level"], "kind": v["kind"], "brands": v["brands"]})
    return out


# ---------------- the numbers of a month ----------------
def _month(month: str | None) -> tuple[str, int, int]:
    """A month in India, as milliseconds."""
    import calendar
    m = month or time.strftime("%Y-%m", time.gmtime(time.time() + 19800))
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", m): raise HTTPException(400, "Give the month as 2026-12")
    y, n = int(m[:4]), int(m[5:]); a = calendar.timegm((y, n, 1, 0, 0, 0)) - 19800; b = calendar.timegm((y + n // 12, n % 12 + 1, 1, 0, 0, 0)) - 19800; return m, a * 1000, b * 1000

def month_of(db: Session, uid: str, v: dict, month: str | None = None) -> dict:
    """Read from the links and the campaigns themselves; nobody types a number. Only days inside the edition, and only its products when it names some."""
    from . import creator_affiliate as CA, marketplace as MP
    m, a, b = _month(month); a, b = max(a, v["start"]), min(b, v["end"], v.get("stoppedAt") or v["end"]); by = db.get(M.KV, ("aff_by", uid)); c = CA.cfg(db); orders = amount = 0
    if a < b:
        for code in ((by.value if by else {}).get("codes") or []):
            l = db.get(M.KV, ("aff_link", code))
            if l and (not v["products"] or l.value["product"] in v["products"]): n = CA._counts(db, l.value, c, (a, b)); orders += n["paidOrders"]; amount += n["paidAmount"]
    done = db.scalars(select(MP.Application.id).where(MP.Application.creator_id == uid, MP.Application.status.in_(("verified", "paid")), MP.Application.updated_at >= a, MP.Application.updated_at < b)).all() if a < b else []
    g = v.get("goal") or {}; have = {"orders": orders, "campaigns": len(done)}
    return {"month": m, "orders": orders, "amount": amount, "campaigns": len(done), "goal": g or None, "reached": bool(g) and have[g["what"]] >= g["n"]}


def _json(db: Session, r: M.KV, u: M.User, staff: bool = False) -> dict:
    from .leaving import gone_for
    v = r.value; l = levels(db).get(v["level"]) or {}; s = stand(db, v, u); p = price(db, u, v); c = db.get(M.User, v["contact"]) if v.get("contact") else None
    d = {"id": r.key.split(":", 1)[1], "number": v["no"], "level": v["level"], "levelName": v["levelName"], "kind": v["kind"], "state": s, "start": v["start"], "end": v["end"], "brands": v["brands"], "products": v["products"],
         "missing": [*missing(v, u), *(["fee"] if p and owed(db, v, u) else [])], "fee": {"amount": p["amount"], "gst": p.get("gst"), "place": p.get("place"), "days": v["fee"]["days"]} if p else None, "paidUntil": v.get("paidUntil"), "papersSent": len(v.get("evidence") or []), "terms": v["terms"], "yesAt": v.get("yesAt"), "note": v.get("note") or "",
         "pausedUntil": v.get("pausedUntil") if s == "paused" else None, "tools": l.get("tools") or [], "badge": bool(l.get("badge")), "contact": c.name if c and l.get("contact") and c.role in STAFF_ROLES and not gone_for(u, c) else None, "goal": v.get("goal"), "words": v.get("words") or ""}
    if staff: d |= {"userId": u.id, "handle": u.handle, "name": u.name, "evidence": v.get("evidence") or [], "papersOk": bool(v.get("papersOk")), "history": (v.get("history") or [])[-30:], "contactId": c.handle if c else None, "phone": bool(u.phone_verified), "email": bool(u.email_verified)}
    return d


# ---------------- the person ----------------
def _open(db: Session, u: M.User) -> None:
    from .turn_on import is_on
    if not is_on(resolve(db, u), KEY): raise HTTPException(404, "Not available")

def _log(v: dict, what: str, by: str, why: str = "") -> None: v["history"] = [*(v.get("history") or []), {"what": what, "by": by, "at": M.now_ms(), "why": why[:300]}][-60:]

def _adult(u: M.User) -> None:
    from .adult import ADD, birth_of, is_known_adult
    if not is_known_adult(u): raise HTTPException(403, "This opens at 18" if birth_of(u) else ADD)

@router.get("/me/special")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _open(db, u); rows = _of(db, u.id); me = db.get(M.KV, (ME, u.id)); out = []
    for r in rows:
        d = _json(db, r, u)
        if d["state"] == "on" and (d["kind"] in ("ambassador", "creator") or d["goal"]): d["month"] = month_of(db, u.id, r.value)
        out.append(d)
    busy = {r.value["level"] for r in rows if stand(db, r.value, u) in ("invited", "asked", "proof", "soon", "paused", "on")}
    return {"items": sorted(out, key=lambda d: -d["end"]), "hidden": bool(((me.value if me else None) or {}).get("hide")),
            "open": [{"id": l["id"], "name": l["name"], "about": l["about"], "kinds": l["kinds"], "tools": l["tools"], "needs": l["needs"], "terms": l["terms"], **_cost(db, u, l)} for l in levels(db).values() if l["on"] and l["open"] and l["id"] not in busy]}


class AskIn(BaseModel): level: str = Field(max_length=40); kind: Kind; words: str = Field(default="", max_length=1000); agree: bool = False

def _fee_of(l: dict) -> dict | None: return {"kind": l["fee"], "days": l.get("feeDays") or 30} if l.get("fee") else None

def _cost(db: Session, u: M.User, l: dict) -> dict:
    p = price(db, u, {"fee": _fee_of(l)}); return {"fee": {"amount": p["amount"], "gst": p.get("gst"), "place": p.get("place"), "days": l.get("feeDays") or 30} if p else None, "auto": bool(p and l.get("auto"))}

def _new(l: dict, kind: str, **k) -> dict:
    return {"no": f"LV-{kind[:2].upper()}-{secrets.token_hex(4).upper()}", "level": l["id"], "levelName": l["name"], "kind": kind, "needs": l["needs"], "terms": l["terms"], "fee": _fee_of(l), "brands": [], "products": [], "goal": None, "contact": None, "start": 0, "end": 0, "at": M.now_ms(), **k}

def _room(db: Session, uid: str, level: str) -> None:
    """Under the person's own lock: two requests at once don't make two editions of one level."""
    kv_lock(db, ME, uid, {}); u = db.get(M.User, uid); rows = [r.value for r in _of(db, uid)]; live = [v for v in rows if stand(db, v, u) in ("invited", "asked", "proof", "soon", "paused", "on")]
    if any(v["level"] == level for v in live): raise HTTPException(409, "This level is already given or asked for")
    if len(live) >= MOST_EACH or len(rows) >= 50: raise HTTPException(409, "This account has the most special levels it can have")

@router.post("/me/special/ask")
def ask(b: AskIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import client_ip, enforce
    _open(db, u); _adult(u); l = levels(db).get(b.level)
    if not l or not l["on"] or not l["open"] or b.kind not in l["kinds"]: raise HTTPException(404, "You can't ask for this one")
    _room(db, u.id, l["id"]); enforce("appeal", "special:" + u.id, ip=client_ip(req)); auto = _cost(db, u, l)["auto"]
    if not auto and len(b.words.strip()) < 10: raise HTTPException(422, "Tell us in a few words why")
    if auto and l["terms"].strip() and not b.agree: raise HTTPException(409, "Read the agreement first, then say yes to it")
    v = _new(l, b.kind, state="asked", words=b.words.strip()); _log(v, "asked", u.handle)
    if auto: now = M.now_ms(); v.update(state="yes", yesAt=now, start=now, end=now + 30 * DAY, auto=True)      # nothing opens before the payment: 30 days to pay
    r = M.KV(ns=NS, key=f"{u.id}:{M.nid('sp')}", value=v)
    db.add(r); audit(db, u.handle, "special.ask", f"{l['id']} {b.kind}"); db.commit(); return _json(db, r, u)

def _row(db: Session, uid: str, eid: str) -> M.KV:
    r = db.get(M.KV, (NS, f"{uid}:{eid[:40]}"), with_for_update=True, populate_existing=True)
    if not r: raise HTTPException(404, "Not found")
    return r

class PayIn(BaseModel): amount: int = Field(ge=1, le=100_000_000)      # what the person saw, in paise; the server's own price decides

@router.post("/me/special/{eid}/pay")
def pay(eid: str, b: PayIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A payment page for one period. Only when nothing else is missing, or in the last 14 days of a paid one: nobody pays for something that can't open."""
    _open(db, u); _adult(u); r = _row(db, u.id, eid); v = dict(r.value); now = M.now_ms(); s = stand(db, v, u, now)
    if price(db, u, v) is None: raise HTTPException(409, "There is nothing to pay")
    if missing(v, u): raise HTTPException(409, "First finish what is still missing")
    l = levels(db).get(v["level"])
    if not l or not l["on"]: raise HTTPException(409, "This level is off right now. Nothing was charged")
    if not (s == "proof" or s == "on" and v.get("paidUntil") and v["paidUntil"] < now + 14 * DAY): raise HTTPException(409, "There is nothing to pay now")
    if (v.get("paidUntil") or 0) + v["fee"]["days"] * DAY > now + 1100 * DAY: raise HTTPException(409, "It is paid for long enough")
    d = _fee_mod().start(db, u, v["fee"]["kind"], r.key, b.amount)
    r = _row(db, u.id, eid); v = dict(r.value); v["orders"] = {**(v.get("orders") or {}), d["orderId"]: (v.get("orders") or {}).get(d["orderId"]) or "open"}; r.value = v; db.commit(); return d

def _of_order(db: Session, o) -> M.KV | None:
    ref = getattr(o, "ref", None); rows = _of(db, o.user_id); hit = next((r for r in rows if o.id in (r.value.get("orders") or {}) or ref and r.key == ref), None)
    return _row(db, o.user_id, hit.key.split(":", 1)[1]) if hit else None

def paid(db: Session, o) -> None:
    """From mark_paid only, once for each order. The time in between, when it wasn't paid, stays without the edition."""
    r = _of_order(db, o)
    if not r: return
    v = dict(r.value); orders = dict(v.get("orders") or {}); now = M.now_ms()
    if orders.get(o.id) not in (None, "open"): return
    if v["state"] != "yes":      # left or ended while the bank was still working
        v["orders"] = {**orders, o.id: "late"}; _log(v, "paid after it was over: give the money back", "system"); r.value = v
        _notice(db, o.user_id, "Your payment came after this was over", f"{v['levelName']} is not open. Our team looks at it and gives the money back."); return
    had = v.get("paidUntil") or 0; until = max(now, had, v["start"]) + v["fee"]["days"] * DAY
    if had <= now and (a := max(had, v["start"], v.get("yesAt") or 0)) < now: v["pauses"] = [*(v.get("pauses") or []), [a, now]][-50:]
    v.update(paidUntil=until, end=max(v["end"], until + (30 * DAY if v.get("auto") else 0)), orders={**orders, o.id: v["fee"]["days"]}, told=None, wentBack=False); _log(v, "paid", "system"); r.value = v
    _notice(db, o.user_id, f"{v['levelName']} is paid", "Open Special accounts to see until when.")

def back(db: Session, o) -> None:
    """The whole amount went back: the days it paid for go too."""
    r = _of_order(db, o)
    if not r: return
    v = dict(r.value); orders = dict(v.get("orders") or {}); days = orders.get(o.id)
    if days == "back": return
    if isinstance(days, int): v["paidUntil"] = max(0, (v.get("paidUntil") or 0) - days * DAY)
    v["wentBack"] = (v.get("paidUntil") or 0) <= M.now_ms()      # the extra days after the last one are for who paid, not after the money went back
    v["orders"] = {**orders, o.id: "back"}; _log(v, "the money went back", "system"); r.value = v

def remind(db: Session) -> int:
    """Hourly (routes_org.expiry_loop): the days finance chose before a paid period ends, once. It never renews by itself."""
    from .kvutil import kv_ms
    now = M.now_ms(); n = 0; days = _times(db)["notice"]
    if resolve(db)["features"].get(KEY) is not True or resolve(db)["features"].get("joinEditions") is not True: return 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string() == "yes", kv_ms("paidUntil") > now, kv_ms("paidUntil") < now + days * DAY).with_for_update(skip_locked=True)):
        if r.value.get("told") == r.value["paidUntil"]: continue
        r.value = {**r.value, "told": r.value["paidUntil"]}; _notice(db, r.key.split(":", 1)[0], f"{r.value['levelName']} ends soon", "It doesn't renew by itself. Open Special accounts to pay for the next days, or let it end."); n += 1
    db.commit(); return n

class ShowIn(BaseModel): show: bool

@router.put("/me/special/badge")
def badge_shown(b: ShowIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _open(db, u); r = kv_lock(db, ME, u.id, {}); r.value = {**(r.value or {}), "hide": not b.show}; db.commit(); return {"hidden": not b.show}

class PapersIn(BaseModel): files: list[str] = Field(min_length=1, max_length=5)

@router.put("/me/special/{eid}/papers")
def papers(eid: str, b: PapersIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_uploads import media_for
    _open(db, u); r = _row(db, u.id, eid); v = dict(r.value)
    if not v["needs"].get("papers") or v.get("papersOk") or stand(db, v, u) not in ("invited", "asked", "proof"): raise HTTPException(409, "No papers are needed here")
    for url in b.files:
        f = media_for(db, url)
        if not url.startswith("/media/") or not f or f.owner_id != u.id or f.public: raise HTTPException(400, "Papers must be your own private files")
    v["evidence"] = b.files; _log(v, "papers", u.handle); r.value = v; audit(db, u.handle, "special.papers", eid[:40]); db.commit(); return _json(db, r, u)

@router.post("/me/special/{eid}/{what}")
def answer(eid: str, what: Literal["yes", "no", "leave"], u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if what != "leave": _open(db, u)      # leaving is never blocked by a switch
    r = _row(db, u.id, eid); v = dict(r.value); s = stand(db, v, u); now = M.now_ms()
    if what == "leave":
        if s not in ("asked", "proof", "soon", "paused", "on"): raise HTTPException(409, "There is nothing to leave")
        v.update(state="left", stoppedAt=now)
    else:
        if s != "invited": raise HTTPException(409, "This invitation is already answered")
        if what == "yes": _adult(u); v.update(state="yes", yesAt=now)      # the words of the level stand in the edition as they were read
        else: v["state"] = "no"
    _log(v, what, u.handle); r.value = v; audit(db, u.handle, f"special.{what}", v["no"]); db.commit(); return _json(db, r, u)


@router.get("/people/{handle}/special")
def shown(handle: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .creator_cards import _person
    _open(db, u); t = _person(db, u, handle); me = db.get(M.KV, (ME, t.id))
    return {"badges": [] if ((me.value if me else None) or {}).get("hide") else [{"name": l["name"], "kind": v["kind"]} for v, l in running(db, t) if l["badge"]]}


# ---------------- staff ----------------
class NeedsIn(BaseModel): phone: bool = True; email: bool = True; papers: bool = False
class LevelIn(BaseModel):
    id: str | None = Field(default=None, max_length=40); name: str = Field(min_length=2, max_length=40); about: str = Field(default="", max_length=300); kinds: list[Kind] = Field(min_length=1, max_length=len(KINDS)); tools: list[str] = Field(default=[], max_length=40)
    badge: bool = False; contact: bool = False; open: bool = False; on: bool = True; needs: NeedsIn = NeedsIn(); terms: str = Field(default="", max_length=8000)
    fee: Literal["", "creator", "brand"] = ""; feeDays: int = Field(default=30, ge=1, le=366); auto: bool = False      # which price of the book, for how many days, and (creator only) without a staff yes
class LevelsIn(BaseModel): items: list[LevelIn] = Field(max_length=MOST_LEVELS); reason: str = Field(min_length=5, max_length=300)
class WhyIn(BaseModel): reason: str = Field(min_length=5, max_length=300)

def _levels_out(db: Session) -> dict:
    n: dict = {}; now = M.now_ms()
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string() == "yes").limit(20_000)):
        if r.value["end"] > now: n[r.value["level"]] = n.get(r.value["level"], 0) + 1
    return {"items": [{**l, "people": n.get(l["id"], 0)} for l in levels(db).values()], "tools": list(_tools()), "kinds": KINDS, "on": resolve(db)["features"].get(KEY) is True}

@router.get("/admin/special/levels")
def all_levels(a: M.User = Depends(READ), db: Session = Depends(get_db)): return _levels_out(db)

@router.post("/admin/special/levels/starter")
def starter(b: WhyIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    r = kv_lock(db, LV, "all", {"items": []}); xs = list((r.value or {}).get("items") or []); have = {x["name"].lower() for x in xs}
    for n in STARTER:
        if n.lower() not in have: xs.append({"id": "lv" + secrets.token_hex(4), **LevelIn(name=n, kinds=["brand", "creator", "partner"], on=False).model_dump(exclude={"id", "name", "kinds", "on"}), "name": n, "kinds": ["brand", "creator", "partner"], "on": False})
    r.value = {"items": xs}; audit(db, a.handle, "special.starter", b.reason.strip()); db.commit(); return _levels_out(db)

@router.put("/admin/special/levels")
def put_levels(b: LevelsIn, req: Request, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The whole list. A level somebody has can be switched off, not removed. More tools for a level = giving them to everybody who has it: the money permission is asked for each."""
    from .access import may_give
    r = kv_lock(db, LV, "all", {"items": []}); old = {x["id"]: x for x in (r.value or {}).get("items") or []}; out, names = [], set(); mine = {x.value["level"] for x in _of(db, a.id)}
    for i in b.items:
        n = " ".join(i.name.split()); d = i.model_dump(exclude={"id"}) | {"name": n, "tools": sorted(set(i.tools)), "kinds": sorted(set(i.kinds))}; lid = i.id if i.id in old else "lv" + secrets.token_hex(4)
        if n.lower() in names or any(x["id"] == lid for x in out): raise HTTPException(400, f"{n} stands there twice")
        if bad := set(d["tools"]) - set(_tools()): raise HTTPException(400, f"Not a tool: {', '.join(sorted(bad))}")
        if i.on and not d["terms"].strip() and "ambassador" in d["kinds"]: raise HTTPException(400, f"{n}: an ambassador agrees to something. Write the words first")
        if i.auto and (i.fee != "creator" or i.needs.papers or set(i.kinds) != {"creator"}): raise HTTPException(400, f"{n}: only a creator level that costs something and needs no papers can open without a staff yes")
        was = old.get(lid) or {}; new = set(d["tools"]) - set(was.get("tools") or []) if was.get("on") else set(d["tools"]) if i.on else set()
        if lid in mine and new: raise HTTPException(403, f"You have {was.get('name')} yourself: somebody else has to add tools to it")
        for t in sorted(new): may_give(db, a, t, "free", req)
        names.add(n.lower()); out.append({"id": lid, **d})
    used = {x.value["level"] for x in db.scalars(select(M.KV).where(M.KV.ns == NS).limit(20_000))}
    for lid in set(old) - {x["id"] for x in out}:
        if lid in used: raise HTTPException(409, f"{old[lid]['name']} was given to people. Switch it off instead")
    r.value = {"items": out}; audit(db, a.handle, "special.levels", f"{len(out)} levels: {b.reason.strip()}"); db.commit(); return _levels_out(db)


class Plan(BaseModel):
    start: int | None = None; end: int | None = None; brands: list[str] | None = Field(default=None, max_length=10); products: list[str] | None = Field(default=None, max_length=50); contact: str | None = Field(default=None, max_length=60)
    goalWhat: Literal["orders", "campaigns"] | None = None; goalN: int | None = Field(default=None, ge=0, le=1_000_000)
class GiveIn(Plan): who: str = Field(min_length=2, max_length=60); level: str = Field(max_length=40); kind: Kind; reason: str = Field(min_length=5, max_length=300)
class DoIn(Plan): reason: str = Field(min_length=5, max_length=300); days: int | None = Field(default=None, ge=1, le=366)

def _who(db: Session, x: str) -> M.User | None: x = x.strip(); return db.get(M.User, x) or db.scalar(select(M.User).where(M.User.handle == (x if x.startswith("@") else "@" + x)))

def _plan(db: Session, v: dict, b: Plan, l: dict) -> None:
    now = M.now_ms()
    if b.start is not None: v["start"] = b.start
    if b.end is not None: v["end"] = b.end
    v["start"] = v["start"] or now
    if not v["end"] or v["end"] <= max(now, v["start"]): raise HTTPException(400, "Give the last day. It must be after the first day and after today")
    if v["end"] - v["start"] > 1100 * DAY: raise HTTPException(400, "At most three years at a time. It can be renewed")
    if b.brands is not None: v["brands"] = list(dict.fromkeys(" ".join(x.split())[:60] for x in b.brands if x.strip()))
    if b.products is not None:
        for p in b.products:
            if not db.get(M.Product, p[:40]): raise HTTPException(404, f"No product {p[:40]}")
        v["products"] = list(dict.fromkeys(b.products))
    if b.contact is not None:
        c = _who(db, b.contact) if b.contact.strip() else None
        if b.contact.strip() and (not c or c.role not in STAFF_ROLES): raise HTTPException(400, "The contact person must be one of the staff")
        v["contact"] = c.id if c else None
    if b.goalN is not None: v["goal"] = {"what": b.goalWhat or "orders", "n": b.goalN} if b.goalN else None

def _notice(db: Session, uid: str, title: str, body: str) -> None: db.add(M.Notice(user_id=uid, kind="system", title=title, body=body[:300]))

@router.get("/admin/special")
def desk(show: Literal["asked", "invited", "proof", "on", "soon", "paused", "ending", "over", "all"] = "asked", who: str | None = Query(None, max_length=60), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    q = select(M.KV).where(M.KV.ns == NS); now = M.now_ms(); out = []
    if who:
        p = _who(db, who)
        if not p: raise HTTPException(404, "No such person")
        q = q.where(M.KV.key.like(f"{p.id}:%"))
    elif show in ("asked", "invited"): q = q.where(M.KV.value["state"].as_string() == show)
    elif show not in ("over", "all"): q = q.where(M.KV.value["state"].as_string() == "yes")
    rows = db.scalars(q.order_by(M.KV.key).limit(5000)).all(); ids = {r.key.split(":", 1)[0] for r in rows}; ppl = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_(ids or {""})))}
    for r in rows:
        u = ppl.get(r.key.split(":", 1)[0])
        if not u: continue
        s = stand(db, r.value, u, now); ok = who or show == "all" or show == s or (show == "over" and s in ("ended", "refused", "no", "left")) or (show == "ending" and s in ("on", "paused") and r.value["end"] < now + 14 * DAY)
        if ok: out.append((r, u))
        if len(out) >= 300: break
    return {"items": [_json(db, r, u, True) for r, u in out]}

def _may(db: Session, a: M.User, uid: str, l: dict, req: Request) -> None:
    from .access import may_give
    if uid == a.id: raise HTTPException(403, "Somebody else has to decide about your own account")
    for t in l["tools"]: may_give(db, a, t, "free", req)

@router.post("/admin/special")
def give(b: GiveIn, req: Request, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """An invitation: nothing starts before the person said yes and proved what the level needs."""
    if resolve(db)["features"].get(KEY) is not True: raise HTTPException(409, "Switch on specialAccounts first")
    u = _who(db, b.who); l = levels(db).get(b.level)
    if not u or u.suspended: raise HTTPException(404, "No such person")
    if not l or not l["on"]: raise HTTPException(409, "This level is off")
    if b.kind not in l["kinds"]: raise HTTPException(400, "This level isn't for that kind of account")
    from .adult import is_known_adult
    if not is_known_adult(u): raise HTTPException(409, "Only for people whose date of birth says 18 or older")
    _may(db, a, u.id, l, req); _room(db, u.id, l["id"]); v = _new(l, b.kind, state="invited"); _plan(db, v, b, l); _log(v, "invited", a.handle, b.reason)
    r = M.KV(ns=NS, key=f"{u.id}:{M.nid('sp')}", value=v); db.add(r); _notice(db, u.id, f"You are invited: {l['name']}", "Open Special accounts to read what it is and to answer.")
    audit(db, a.handle, "special.give", f"{u.handle} {l['id']} {v['no']}: {b.reason.strip()}"[:500]); db.commit(); return _json(db, r, u, True)

@router.post("/admin/special/{uid}/{eid}/{what}")
def act(uid: str, eid: str, what: Literal["allow", "refuse", "renew", "suspend", "back", "end", "papers", "change"], b: DoIn, req: Request, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "No such person")
    r = _row(db, uid, eid); v = dict(r.value); s = stand(db, v, u); now = M.now_ms(); why = b.reason.strip(); l = levels(db).get(v["level"]); tell = None
    need = lambda *ok: None if s in ok else (_ for _ in ()).throw(HTTPException(409, "This doesn't fit its state now. Look at it again"))      # noqa: E731
    if uid == a.id: raise HTTPException(403, "Somebody else has to decide about your own account")
    if what in ("allow", "renew", "back", "papers"):
        if not l or not l["on"]: raise HTTPException(409, "This level is off")
        _may(db, a, uid, l, req)
    if what == "allow": need("asked"); _plan(db, v, b, l); v.update(state="yes", yesAt=now, levelName=l["name"]); tell = (f"You are in: {l['name']}", "Open Special accounts to see what comes next.")
    elif what == "refuse": need("asked"); v.update(state="refused", note=why); tell = ("Your request was not accepted", why)
    elif what == "renew":
        need("proof", "soon", "paused", "on", "ended")
        if v["state"] != "yes" or not b.end or b.end <= v["end"]: raise HTTPException(409, "Give a last day after the one it has")
        if s == "ended": v["start"] = now      # the days between stay without it
        v.pop("stoppedAt", None); _plan(db, v, b, l); tell = (f"{v['levelName']} goes on", "Open Special accounts to see until when.")
    elif what == "suspend":
        need("proof", "soon", "on")
        if not b.days: raise HTTPException(400, "For how many days?")
        v.update(pausedUntil=now + b.days * DAY, note=why, pauses=[*(v.get("pauses") or []), [now, now + b.days * DAY]][-50:]); tell = (f"{v['levelName']} is paused for {b.days} day{'s' if b.days > 1 else ''}", why)
    elif what == "back": need("paused"); v.update(pausedUntil=None, note="", pauses=[[x, min(y, now)] for x, y in v.get("pauses") or []]); tell = (f"{v['levelName']} is on again", "")
    elif what == "end": need("invited", "proof", "soon", "paused", "on"); v.update(state="ended", stoppedAt=now, note=why); tell = (f"{v['levelName']} has ended", why)
    elif what == "papers":
        if not v.get("evidence") or v.get("papersOk"): raise HTTPException(409, "There are no papers to look at")
        need("invited", "asked", "proof"); v["papersOk"] = {"by": a.handle, "at": now}; tell = ("Your papers were accepted", "")
    else: need("invited", "proof", "soon", "paused", "on"); _plan(db, v, Plan(**b.model_dump(exclude={"reason", "days", "start", "end"})), l or {})
    _log(v, what, a.handle, why); r.value = v
    if tell: _notice(db, uid, *tell)
    audit(db, a.handle, f"special.{what}", f"{u.handle} {v['no']}: {why}"[:500]); db.commit(); return _json(db, r, u, True)

@router.get("/admin/special/{uid}/{eid}/month")
def month(uid: str, eid: str, month: str | None = Query(None, max_length=7), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, f"{uid}:{eid[:40]}"))
    if not r: raise HTTPException(404, "Not found")
    return month_of(db, uid, r.value, month)


if _j := _fee_mod():
    for _k in ("creator", "brand"): _j.when_paid(_k, paid=paid, back=back)
