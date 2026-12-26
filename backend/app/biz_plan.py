"""A message plan of a business (Growth Suite 07, owner's yes 16 Dec; extends biz_tools.py). features.bizMessagePlan, OFF (needs bizBroadcast: the same lists, the same yes).

One message for one of the business's own lists (only people who said yes), at a time. Before it goes out the page says how many get it and how many are left out, and a SECOND
person says yes to exactly what they read: somebody else of the business's team, or LoopVib's staff when nobody else is there. A change after the yes takes the yes away.
The customer's side holds at the moment of sending, not only when planned: no yes any more, "mute for a month", blocked, left, their own quiet hours (they get it when those end,
within a day), and at most so many plan messages in a week from one business and from all (admin). India's quiet time is the admin's too. Nothing goes out while the switch is off.
"Try it" sends the words only to the one who pressed it. Each message goes into the customer's own chat through the one send path (biz_tools.cast does the same).
KV "msgplan" {owner}:{id} = one plan; "msgplan_got" {person} = {items: [{biz, at}]}; "bizmute" {person}:{business} = {until}; settings/msgplan = the admin's rules.
  GET /me/message-plans            GET|PUT|DELETE /me/message-plans/{id}        POST /me/message-plans/{id}/{ask|back|try|yes|no|stop}
  GET /me/business-messages        the customer: who may write to me        PUT /businesses/{biz}/mute {on}
  GET|PUT /admin/message-plans     POST /admin/message-plans/{owner}/{id}/{yes|no|stop}"""
import datetime as dt, hashlib, json, re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import cast, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from . import models as M
from .biz_tools import DAY, IST, OPTIN, _on, is_business, opted
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("bizMessagePlan", False); META["bizMessagePlan"] = ("chat", "vibeloop3", "normal", ["bizBroadcast"])
router = APIRouter(tags=["business-chat"])
NS, GOT, MUTE, WEEK, MONTH, MOST, HOUR = "msgplan", "msgplan_got", "bizmute", 7 * DAY, 30 * DAY, 30, 3_600_000
RULES = {"perWeek": 1, "perWeekAll": 3, "quietFrom": 21, "quietTo": 9}      # messages in 7 days from one business, from all together; India's quiet hours
DONE = ("sent", "stopped", "refused")


def rules(db: Session) -> dict:
    r = db.get(M.KV, ("settings", NS)); v = r.value if r and isinstance(r.value, dict) else {}; return {**RULES, **{k: v[k] for k in RULES if isinstance(v.get(k), int)}}

def muted(db: Session, uid: str, biz: str) -> bool:
    """Asked by every way a business sends to many (biz_tools.cast, biz_winback.people too)."""
    r = db.get(M.KV, (MUTE, f"{uid}:{biz}")); return bool(r and (r.value or {}).get("until", 0) > M.now_ms())

def _seat(db: Session, u: M.User) -> tuple[M.User, str]:
    """(the business's owner, my role). Asked each time: somebody who left the team is out at once."""
    from .biz_access import GRANTS, role_in
    a, role = role_in(db, u); own = db.get(M.User, a.owner_id) if a and a.status not in ("suspended", "rejected") else None
    if not own or not all(_on(db, x, k) for x in (own, u) for k in ("bizMessagePlan", "bizBroadcast")): raise HTTPException(404, "Not available")
    if "campaigns.write" not in GRANTS.get(role, set()): raise HTTPException(403, "Your role can't write to customers. Ask the business owner")
    return own, role

def _others(db: Session, own: M.User, but: str) -> bool:
    """Is there somebody else in the team who can say yes?"""
    from .biz_access import GRANTS
    from .models_ads import Advertiser
    a = db.scalar(select(Advertiser).where(Advertiser.owner_id == own.id)); org = db.get(M.KV, ("org", a.id)) if a else None
    ids = {own.id, *(k for k, m in (((org.value or {}).get("members") or {}) if org else {}).items() if "campaigns.write" in GRANTS.get(m.get("role"), set()))} - {but}
    return any((p := db.get(M.User, i)) and not p.suspended and not (p.settings or {}).get("deletedAt") for i in ids)

def seen(p: dict) -> str: return hashlib.sha256(json.dumps([p["text"], p["list"], p["at"], p.get("members")], sort_keys=True).encode()).hexdigest()[:16]
def _few(n: int) -> int | str: return n if n >= 5 or n == 0 else "<5"      # a number never points at one person

def _quiet(r: dict, now: int) -> bool:
    h = dt.datetime.fromtimestamp(now / 1000, IST).hour; a, z = r["quietFrom"], r["quietTo"]; return a != z and (a <= h < z if a < z else h >= a or h < z)

def _whys(db: Session, own: M.User, ids: list[str], r: dict, now: int) -> dict[str, str | None]:
    """Each person: None = gets it | no = not any more (no yes, muted, blocked, gone, switched off: never told apart) | week = had enough this week | later = their quiet hours."""
    from .leaving import gone_for
    from .push import in_quiet_hours
    from .v2common import blocked_with
    ids = list(dict.fromkeys(ids))
    if not ids: return {}
    yes, t = opted(db, own.id), dt.datetime.fromtimestamp(now / 1000, dt.timezone.utc); ps = {p.id: p for p in db.scalars(select(M.User).where(M.User.id.in_(ids)).execution_options(populate_existing=True))}; bad = blocked_with(db, own.id, set(ids))
    quiet = {k.key.split(":")[0] for k in db.scalars(select(M.KV).where(M.KV.ns == MUTE, M.KV.key.in_([f"{i}:{own.id}" for i in ids]))) if (k.value or {}).get("until", 0) > now}; got = {k.key: [x for x in (k.value or {}).get("items") or [] if x["at"] > now - WEEK] for k in db.scalars(select(M.KV).where(M.KV.ns == GOT, M.KV.key.in_(ids)))}
    def one(i: str) -> str | None:
        p, had = ps.get(i), got.get(i, [])
        if not p or i not in yes or i == own.id or p.suspended or i in bad or i in quiet or gone_for(own, p) or not _on(db, p, "bizBroadcast"): return "no"
        if len(had) >= r["perWeekAll"] or sum(x["biz"] == own.id for x in had) >= r["perWeek"]: return "week"
        return "later" if in_quiet_hours(p.settings or {}, t) else None
    return {i: one(i) for i in ids}

def _lists(db: Session, own: str) -> list: r = db.get(M.KV, ("bizlists", own)); return (r.value if r else None) or []
def _list(db: Session, own: str, lid: str) -> dict | None: return next((x for x in _lists(db, own) if x["id"] == lid), None)

def who(db: Session, own: M.User, p: dict) -> dict:
    """How many get it if it went out now. Numbers only."""
    n = {"now": 0, "no": 0, "week": 0, "later": 0}; ls = _list(db, own.id, p["list"])
    for w in _whys(db, own, (ls or {}).get("members") or [], rules(db), M.now_ms()).values(): n[w or "now"] += 1
    return {"list": (ls or {}).get("name"), "total": sum(n.values()), **{k: _few(v) for k, v in n.items()}}

def _out(db: Session, own: M.User, pid: str, p: dict, u: M.User | None, full: bool = True) -> dict:
    return {"id": pid, "name": p["name"], "text": p["text"], "list": p["list"], "at": p["at"], "state": p["state"], "why": p.get("why"), "sent": _few(len(p.get("done") or [])) if p["state"] in ("sending", *DONE) else None, "left": _few(p.get("left") or 0), "sentAt": p.get("sentAt"),
            "seen": seen(p), "who": who(db, own, p) if full and p["state"] in ("draft", "asked", "yes") else None, "mine": bool(u and p["by"] == u.id), "mayYes": bool(u and p["state"] == "asked" and p["askedBy"] != u.id and p["by"] != u.id), "waitsFor": ("team" if _others(db, own, p["askedBy"]) else "staff") if p["state"] == "asked" else None}

def _rows(db: Session, own: str) -> list[M.KV]: return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{own}:", autoescape=True))))
def _get(db: Session, own: str, pid: str) -> M.KV:
    if not re.fullmatch(r"[a-z0-9]{6,20}", pid) or not db.get(M.KV, (NS, f"{own}:{pid}")): raise HTTPException(404, "This plan isn't there any more")
    return kv_lock(db, NS, f"{own}:{pid}", {})


@router.get("/me/message-plans")
def plans(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    own, role = _seat(db, u); ls = _lists(db, own.id)
    rows = sorted(_rows(db, own.id), key=lambda r: -(r.value.get("changedAt") or 0))
    return {"business": own.name or own.handle, "lists": [{"id": x["id"], "name": x["name"], "people": len(x["members"])} for x in ls], "items": [_out(db, own, r.key.split(":")[1], r.value, u, False) for r in rows], "rules": rules(db)}

@router.get("/me/message-plans/{pid}")
def one(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    own, _ = _seat(db, u); r = db.get(M.KV, (NS, f"{own.id}:{pid[:20]}"))
    if not r: raise HTTPException(404, "This plan isn't there any more")
    return _out(db, own, pid, r.value, u)

class PlanIn(BaseModel):
    name: str = Field("", max_length=60); text: str = Field(min_length=1, max_length=1000); list: str = Field(min_length=1, max_length=20); at: int | None = Field(None, ge=0)

@router.put("/me/message-plans/{pid}")
def write(pid: str, b: PlanIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    """A new one (the app makes the id) or a change. A change takes the yes away."""
    from .routes_meetings import check_words
    from .routes_trust import assert_not_restricted
    own, _ = _seat(db, u); assert_not_restricted(u); now = M.now_ms()
    if not re.fullmatch(r"[a-z0-9]{6,20}", pid): raise HTTPException(422, "That id doesn't work")
    if not b.text.strip(): raise HTTPException(422, "Write the message")
    check_words(loose=(b.text, b.name)); ls = _list(db, own.id, b.list)
    if not ls: raise HTTPException(404, "List not found")
    if b.at and not now - HOUR <= b.at <= now + 90 * DAY: raise HTTPException(422, "Choose a time in the next 90 days")
    new = db.get(M.KV, (NS, f"{own.id}:{pid}")) is None; r = kv_lock(db, NS, f"{own.id}:{pid}", {}); old = r.value or {}
    if old.get("state") in ("sending", *DONE): raise HTTPException(409, "This plan went out already or was stopped. Make a new one")
    if new:
        have = sorted((x for x in _rows(db, own.id) if x.key != r.key), key=lambda x: x.value.get("changedAt") or 0); over = [x for x in have if x.value.get("state") in DONE]
        if len(have) >= MOST and not over: raise HTTPException(409, f"At most {MOST} plans. Delete one first")
        if len(have) >= MOST: db.delete(over[0])
    r.value = {"name": b.name.strip() or ls["name"], "text": b.text.strip(), "list": b.list, "at": b.at or None, "state": "draft", "by": u.id, "changedAt": now}
    audit(db, u.handle, "biz.plan.write", pid); db.commit(); return _out(db, own, pid, r.value, u)

@router.delete("/me/message-plans/{pid}")
def drop(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    own, _ = _seat(db, u); r = _get(db, own.id, pid)
    if r.value["state"] == "sending": raise HTTPException(409, "It is going out now. Stop it first")
    db.delete(r); audit(db, u.handle, "biz.plan.delete", pid); db.commit(); return {"ok": True}

class StepIn(BaseModel): seen: str = Field("", max_length=40); why: str = Field("", max_length=300)

def _step(db: Session, own: M.User, pid: str, r: M.KV, what: str, b: StepIn, by: M.User, staff: bool) -> None:
    v = dict(r.value); now = M.now_ms()
    if what in ("yes", "no"):
        if v["state"] != "asked": raise HTTPException(409, "It isn't waiting for a yes")
        if by.id in (v["askedBy"], v["by"], own.id if staff else ""): raise HTTPException(403, "Somebody else must say yes")
        if what == "yes" and b.seen != seen(v): raise HTTPException(409, "It changed. Look again, then decide")
        v |= {"state": "yes" if what == "yes" else "refused", "yesBy": by.id, "why": b.why.strip() or None, "at": max(v["at"] or 0, now) if what == "yes" else v["at"]}
    elif what == "stop":
        if v["state"] not in ("asked", "yes", "sending"): raise HTTPException(409, "There is nothing to stop")
        v |= {"state": "stopped", "why": b.why.strip() or None}
    r.value = {**v, "changedAt": now}; audit(db, by.handle, f"biz.plan.{what}", f"{own.id} {pid}" + (f": {b.why.strip()}" if b.why.strip() else ""))
    if staff or what in ("yes", "no"): db.add(M.Notice(user_id=v["askedBy"] if v.get("askedBy") else own.id, kind="business", title={"yes": "Your message plan has its yes", "no": "Your message plan got a no", "stop": "Your message plan was stopped"}[what], body=(b.why.strip() or v["name"])[:200], route="MessagePlans", params={}, module="chat"))

@router.post("/me/message-plans/{pid}/{what}")
def step(pid: str, what: Literal["ask", "back", "try", "yes", "no", "stop"], b: StepIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    own, _ = _seat(db, u); r = _get(db, own.id, pid); v = r.value
    if what == "try": db.add(M.Notice(user_id=u.id, kind="business", title=f"Only you see this: {v['name']}"[:120], body=v["text"][:500], route="MessagePlans", params={}, module="chat"))
    elif what == "ask":
        if v["state"] != "draft": raise HTTPException(409, "It was asked already")
        n = who(db, own, v)
        if n["now"] == 0 and n["later"] == 0: raise HTTPException(409, "Nobody on this list can get it now")
        r.value = {**v, "state": "asked", "askedBy": u.id, "why": None, "changedAt": M.now_ms()}; audit(db, u.handle, "biz.plan.ask", pid)
    elif what == "back":
        if v["state"] not in ("asked", "yes", "refused"): raise HTTPException(409, "It can't be changed any more")
        r.value = {**v, "state": "draft", "changedAt": M.now_ms()}; audit(db, u.handle, "biz.plan.back", pid)
    else: _step(db, own, pid, r, what, b, u, False)
    db.commit(); return _out(db, own, pid, db.get(M.KV, (NS, f"{own.id}:{pid}")).value, u)


# ---------------------------------------------------------------- going out (routes_schedule's clock, every half minute)
def send_due(db: Session, most: int = 20) -> int:
    now, r, n = M.now_ms(), rules(db), 0
    if _quiet(r, now): return 0
    for key in list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.value["state"].as_string().in_(("yes", "sending"))).limit(most))): n += _send(db, key, r, now)
    return n

def _send(db: Session, key: str, r: dict, now: int) -> int:
    from .routes_chat import MsgIn, open_dm, send_into
    own_id, _, pid = key.partition(":"); n = 0; row = kv_lock(db, NS, key, {}); v = dict(row.value or {}); own = db.get(M.User, own_id)
    if v.get("state") not in ("yes", "sending") or (v.get("at") or 0) > now: db.rollback(); return 0
    if not own or own.suspended or not is_business(db, own_id) or not (_on(db, own, "bizMessagePlan") and _on(db, own, "bizBroadcast")): db.rollback(); return 0      # waits; off means nothing goes out
    if v["state"] == "yes": v |= {"state": "sending", "members": list((_list(db, own_id, v["list"]) or {}).get("members") or []), "done": [], "sentAt": now, "left": 0}
    over = now > v["sentAt"] + DAY; todo = [i for i in v["members"] if i not in v["done"]]; row.value = v; db.commit(); left = 0
    for uid in todo:
        row = kv_lock(db, NS, key, {}); v = dict(row.value or {})
        if v.get("state") != "sending" or uid in v["done"]: db.rollback(); break      # stopped, or another server is at it
        g = kv_lock(db, GOT, uid, {"items": []}); why = _whys(db, own, [uid], r, now)[uid]; p = db.get(M.User, uid)
        if why == "later" and not over: db.rollback(); continue
        if why: left += 1; v["members"] = [i for i in v["members"] if i != uid]; row.value = {**v, "left": v["left"] + 1}; db.commit(); continue
        row.value = {**v, "done": [*v["done"], uid]}; g.value = {"items": [*[x for x in (g.value or {}).get("items") or [] if x["at"] > now - WEEK], {"biz": own_id, "at": now}]}; db.commit()      # noted first: never twice, rather once too few
        try: send_into(db, open_dm(db, own, p), MsgIn(text=v["text"]), own, ref={"broadcast": pid}, broadcast=True); n += 1
        except HTTPException:      # their own chat rules say no
            db.rollback(); row = kv_lock(db, NS, key, {}); v = dict(row.value); row.value = {**v, "done": [i for i in v["done"] if i != uid], "members": [i for i in v["members"] if i != uid], "left": v["left"] + 1}; db.commit()
    row = kv_lock(db, NS, key, {}); v = dict(row.value or {})
    if v.get("state") == "sending" and not [i for i in v["members"] if i not in v["done"]]: row.value = {**v, "state": "sent", "changedAt": now}; audit(db, own.handle, "biz.plan.sent", f"{pid} to {len(v['done'])}")
    db.commit(); return n


# ---------------------------------------------------------------- the customer
@router.get("/me/business-messages")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Every business I said yes to, and for how long it is quiet. Always there: a no is always possible."""
    from .leaving import gone_for
    out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == OPTIN, cast(M.KV.value, JSONB).contains([u.id])).limit(300)):
        b = db.get(M.User, r.key)
        if u.id not in (r.value or []) or not b or b.suspended or gone_for(u, b): continue
        m = db.get(M.KV, (MUTE, f"{u.id}:{b.id}")); t = (m.value or {}).get("until", 0) if m else 0; out.append({"id": b.id, "name": b.name or b.handle, "quietUntil": t if t > M.now_ms() else None})
    return {"items": sorted(out, key=lambda x: x["name"].lower()), "perWeek": rules(db)["perWeek"], "perWeekAll": rules(db)["perWeekAll"]}

class MuteIn(BaseModel): on: bool

@router.put("/businesses/{biz}/mute")
def mute(biz: str, b: MuteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Quiet for a month; the yes stays. Their chat with each other is untouched."""
    if b.on and not db.get(M.User, biz[:40]): raise HTTPException(404, "Business not found")
    if b.on: kv_lock(db, MUTE, f"{u.id}:{biz[:40]}", {}).value = {"until": M.now_ms() + MONTH}
    elif r := db.get(M.KV, (MUTE, f"{u.id}:{biz[:40]}")): db.delete(r)
    db.commit(); return mine(u, db)


# ---------------------------------------------------------------- staff
class RulesIn(BaseModel):
    perWeek: int = Field(ge=1, le=7); perWeekAll: int = Field(ge=1, le=21); quietFrom: int = Field(ge=0, le=23); quietTo: int = Field(ge=0, le=23)

@router.get("/admin/message-plans")
def desk(db: Session = Depends(get_db), _=Depends(perm("adreview.read"))):
    out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string().in_(("asked", "yes", "sending"))).limit(200)):
        own = db.get(M.User, r.key.split(":")[0])
        if own: out.append({"owner": {"id": own.id, "name": own.name or own.handle}, **_out(db, own, r.key.split(":")[1], r.value, None, False), "askedAt": r.value.get("changedAt") if r.value["state"] == "asked" else None})
    return {"rules": rules(db), "items": sorted(out, key=lambda x: (x["waitsFor"] != "staff", x["at"] or 0)), "note": "Only people who said yes to that business get a message. This can't be switched off."}

@router.put("/admin/message-plans")
def set_rules(b: RulesIn, db: Session = Depends(get_db), a=Depends(perm("config"))):
    kv_lock(db, "settings", NS, {}).value = b.model_dump(); audit(db, a.handle, "biz.plan.rules", json.dumps(b.model_dump())); db.commit(); return desk(db)

@router.post("/admin/message-plans/{owner}/{pid}/{what}")
def decide(owner: str, pid: str, what: Literal["yes", "no", "stop"], b: StepIn, db: Session = Depends(get_db), a: M.User = Depends(perm("adreview.write"))):
    own = db.get(M.User, owner[:40])
    if not own: raise HTTPException(404, "Not found")
    if what != "yes" and len(b.why.strip()) < 5: raise HTTPException(422, "Write why, 5 characters or more")
    r = _get(db, own.id, pid); _step(db, own, pid, r, what, b, a, True); db.commit(); return desk(db)

def erase(db: Session, uid: str) -> None:
    """Leaving: their own plans, what they got and muted, and their id in other businesses' plans."""
    v = cast(M.KV.value, JSONB)
    for r in list(db.scalars(select(M.KV).where(M.KV.ns == NS, or_(M.KV.key.startswith(f"{uid}:", autoescape=True), v.contains({"members": [uid]}), *(v[k].astext == uid for k in ("by", "askedBy", "yesBy")))).with_for_update())):
        if r.key.startswith(f"{uid}:"): db.delete(r)
        else: r.value = {**r.value, **{k: [i for i in r.value[k] if i != uid] for k in ("members", "done") if k in r.value}, **{k: "" for k in ("by", "askedBy", "yesBy") if r.value.get(k) == uid}}
    db.flush()
