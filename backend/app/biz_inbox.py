"""Shared business inbox (41 decisions #31, owner GO 12 Dec). features.bizInbox, OFF.

A business's workspace team answers its customers' chats together. The server has to read such a chat, so it can NOT be end-to-end encrypted:
  - a chat joins only after the business asks AND the customer says yes; the app shows a line in that chat for as long as it is shared;
  - the team sees only what was written after that yes, never earlier messages, and never an encrypted, view-once, Zap, faded or planned one;
  - while it is shared nothing is sealed (conv "e2ee" is false, a sealed send is refused); when it stops, encryption is back for new messages;
  - either side stops it at any time, also with the switch off. Off, blocked, suspended or locked: the team sees nothing;
  - a block ends it for good (end_for): after an unblock the business has to ask again. After a customer's no, stop or block: 30 days' wait;
  - an under-18 customer is only ever seen by the business itself and by teammates of their own age group or friends (adult.may_meet).
Team = the business's own workspace (routes_org, by accepted invitation). Reading and answering need the role's leads.write (owner, admin,
campaign support, lead operator: biz_access.GRANTS); giving a chat to somebody else and the log are the owner's and admins'; anybody who
answers may take a free chat or hand back their own. A reply goes out in the business's name, marked as written by its team; the customer
isn't told which person. Every step is in the chat's log (who, what, when; no words) and in the audit table.
  GET    /conv/{cid}/team-inbox                 where this chat stands, for the two people in it
  POST   /conv/{cid}/team-inbox                 the business asks         POST .../answer {yes}   the customer
  DELETE /conv/{cid}/team-inbox                 either side stops it
  GET    /biz-inbox?filter=all|mine|free        the team's list           GET  /biz-inbox/{cid}?before=ms
  POST   /biz-inbox/{cid}/reply {text}          POST /biz-inbox/{cid}/assign {userId|null}        GET /biz-inbox/{cid}/log
KV ns "bizinbox", key = "<person>:<person>" (sorted; two people have one chat; the row goes with either of them, erase_extra.BY_PERSON): {conv, owner, customer, status asked|on|no|off, since, assignee, log}."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("bizInbox", False); META["bizInbox"] = ("hush", "vibeloop3", "normal", [])
router = APIRouter(tags=["business-chat"])
NS, LOG_MAX, PAGE, LIST_MAX = "bizinbox", 200, 50, 200
AGAIN_MS = 30 * 86_400_000      # after the customer's no, stop or block the business can't ask again for 30 days
PERM = "leads.write"


def key(c: M.Conv) -> str: return ":".join(sorted(c.members)) if not c.group and len(c.members) == 2 else "-"      # two people have one chat (R44)


def _feature(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return bool(u) and feature(db, u, "bizInbox") is True


def _live(db: Session, v: dict, conv: M.Conv | None) -> bool:
    """Shared right now: said yes, the switch still on for both (so the customer always sees the line in the chat), nobody blocked, suspended, and neither side locked the chat."""
    from .leaving import blocked_between
    if v.get("status") != "on" or not conv or conv.group: return False
    own, cus = db.get(M.User, v.get("owner") or ""), db.get(M.User, v.get("customer") or "")
    if not own or not cus or own.suspended or cus.suspended or {own.id, cus.id} != set(conv.members): return False
    if any(((conv.state or {}).get(i) or {}).get("locked") for i in conv.members): return False
    return _feature(db, own) and _feature(db, cus) and not blocked_between(db, own.id, cus.id)


def shared_ids(db: Session, convs: list) -> set[str]:
    """Which of these chats the server may read for a team now: they are not end-to-end encrypted. One query for a whole list."""
    two = {key(c): c for c in convs if not c.group and len(c.members) == 2}
    if not two: return set()
    return {two[r.key].id for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(two), M.KV.value["status"].as_string() == "on")) if _live(db, r.value or {}, two[r.key])}


def is_shared(db: Session, c: M.Conv) -> bool: return c.id in shared_ids(db, [c])


def _step(v: dict, who: str, act: str, **more) -> dict:
    return {**v, "log": [*(v.get("log") or []), {"at": M.now_ms(), "by": who, "act": act, **more}][-LOG_MAX:]}


def _may(db: Session, uid: str, customer: str) -> bool:
    """A teammate and this customer: not the same person, no block between them, and never an adult and a child who aren't friends."""
    from .adult import may_meet
    from .leaving import blocked_between
    return uid != customer and not blocked_between(db, uid, customer) and may_meet(db, db.get(M.User, uid), db.get(M.User, customer))


def end_for(db: Session, by: str, other: str) -> None:
    """by has blocked other: what they shared ends, in the block's own transaction."""
    from .kvutil import kv_lock
    k = ":".join(sorted((by, other)))
    if not db.get(M.KV, (NS, k)): return
    r = kv_lock(db, NS, k); v = dict(r.value or {})
    if v.get("status") in ("asked", "on"): r.value = _step({**v, "status": "off", "since": None, "assignee": None, "at": M.now_ms(), "endedBy": by}, by, "blocked")


def _tell(c: M.Conv) -> None:
    from .realtime import publish
    publish(list(c.members), {"type": "conv.updated", "convId": c.id})


def _state(v: dict, u: M.User, live: bool) -> dict:
    st = v.get("status") or "none"
    return {"status": "paused" if st == "on" and not live else st, "side": "business" if v.get("owner") == u.id else "customer" if v.get("customer") == u.id else None,
            "since": v.get("since") if st == "on" else None}


@router.get("/conv/{cid}/team-inbox")
def where(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_chat import get_conv
    from .biz_tools import is_business
    c = get_conv(db, cid, u); r = db.get(M.KV, (NS, key(c))); v = (r.value or {}) if r else {}
    if not v and not _feature(db, u): raise HTTPException(404, "Not available")
    return {**_state(v, u, _live(db, v, c)), "canAsk": bool(not c.group and len(c.members) == 2 and v.get("status") not in ("asked", "on") and _feature(db, u) and is_business(db, u.id))}


@router.post("/conv/{cid}/team-inbox")
def ask(cid: str, u: M.User = Depends(write_limit("conv_create")), db: Session = Depends(get_db)):
    from .routes_chat import get_conv
    from .biz_tools import is_business
    from .kvutil import kv_lock
    from .leaving import blocked_between
    if not _feature(db, u): raise HTTPException(404, "Not available")
    c = get_conv(db, cid, u)
    if c.group or len(c.members) != 2 or len(set(c.members)) != 2: raise HTTPException(409, "Only a one-to-one chat with a customer can be shared with your team")
    if not is_business(db, u.id): raise HTTPException(403, "The team inbox is for business accounts")
    other = next(i for i in c.members if i != u.id)
    if blocked_between(db, u.id, other): raise HTTPException(403, "You can't message this person")
    if not _feature(db, db.get(M.User, other)): raise HTTPException(409, "This customer can't use the team inbox yet")
    if any((s or {}).get("request") for k, s in (c.state or {}).items() if k in c.members): raise HTTPException(409, "Wait until the message request is accepted")
    if not db.scalar(select(M.ChatMsg.id).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.sender == other).limit(1)): raise HTTPException(409, "Ask once the customer has written to you")
    r = kv_lock(db, NS, key(c)); v = dict(r.value or {})
    if v.get("status") in ("asked", "on"): raise HTTPException(409, "Already asked" if v["status"] == "asked" else "This chat is already shared")
    if v.get("owner") == u.id and (v.get("status") == "no" or (v.get("status") == "off" and v.get("endedBy") == other)) and M.now_ms() - (v.get("at") or 0) < AGAIN_MS:
        raise HTTPException(409, "They said no. You can ask again after 30 days" if v["status"] == "no" else "They stopped sharing. You can ask again after 30 days")
    if v.get("owner") != u.id: v = {}      # the other person's business had asked before: its log is not this one's
    r.value = _step({**v, "endedBy": None, "conv": c.id, "owner": u.id, "customer": other, "status": "asked", "since": None, "assignee": None, "at": M.now_ms()}, u.id, "asked")
    audit(db, u.handle, "bizinbox.ask", c.id); db.commit(); _tell(c); return _state(r.value, u, False)


class AnswerIn(BaseModel): yes: bool


@router.post("/conv/{cid}/team-inbox/answer")
def answer(cid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_chat import get_conv
    from .kvutil import kv_lock
    c = get_conv(db, cid, u)
    if not db.get(M.KV, (NS, key(c))): raise HTTPException(404, "Nothing to answer")
    r = kv_lock(db, NS, key(c)); v = dict(r.value or {})
    if v.get("status") != "asked" or v.get("customer") != u.id: raise HTTPException(409, "Nothing to answer")
    if b.yes and not _feature(db, db.get(M.User, v["owner"])): raise HTTPException(409, "The team inbox is switched off right now")
    now = M.now_ms()
    r.value = _step({**v, "status": "on" if b.yes else "no", "since": now if b.yes else None, "at": now}, u.id, "agreed" if b.yes else "refused")
    audit(db, u.handle, "bizinbox.answer", f"{c.id} {'yes' if b.yes else 'no'}"); db.commit(); _tell(c); return _state(r.value, u, _live(db, r.value, c))


@router.delete("/conv/{cid}/team-inbox")
def stop(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Either person, at any time, also with the switch off. The team loses the whole chat at once."""
    from .routes_chat import get_conv
    from .kvutil import kv_lock
    c = get_conv(db, cid, u)
    if not db.get(M.KV, (NS, key(c))): raise HTTPException(404, "Not shared")
    r = kv_lock(db, NS, key(c)); v = dict(r.value or {})
    if v.get("status") not in ("asked", "on"): raise HTTPException(404, "Not shared")
    r.value = _step({**v, "status": "off", "since": None, "assignee": None, "at": M.now_ms(), "endedBy": u.id}, u.id, "stopped")
    audit(db, u.handle, "bizinbox.stop", c.id); db.commit(); _tell(c); return _state(r.value, u, False)


# ---------- the team ----------
def _seat(db: Session, u: M.User) -> tuple[M.User, str]:
    """(the business's owner, my role there). Checked at every request: a removed member is out at once."""
    from .biz_access import GRANTS, role_in
    a, role = role_in(db, u)
    own = db.get(M.User, a.owner_id) if a and a.status not in ("suspended", "rejected") else None
    if not own or not _feature(db, own): raise HTTPException(404, "Not available")
    if PERM not in GRANTS.get(role, set()): raise HTTPException(403, "Your role can't answer customers. Ask the business owner")
    return own, role


def _chat(db: Session, u: M.User, own: M.User, cid: str, lock: bool = False) -> tuple[M.KV, M.Conv]:
    from .kvutil import kv_lock
    nope = HTTPException(404, "Chat not found"); c = db.get(M.Conv, cid[:40]); r = db.get(M.KV, (NS, key(c))) if c else None
    if not c or not r: raise nope
    if lock: r = kv_lock(db, NS, key(c))
    v = r.value or {}
    if v.get("owner") != own.id or not _live(db, v, c) or (u.id != own.id and not _may(db, u.id, v["customer"])): raise nope
    return r, c


def _readable(v: dict, c: M.Conv):
    from .routes_chat import live_filter
    return select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.at >= v["since"], M.ChatMsg.enc.is_(None), M.ChatMsg.kind.in_(("text", "file", "voice")),
                                   M.ChatMsg.deleted == False, live_filter(M.now_ms()))  # noqa: E712


def _json(db: Session, m: M.ChatMsg, own: M.User, conv: M.Conv) -> dict:
    """Only what is needed to answer: no quote of an earlier message, no reactions. A file is named, its content stays in the chat."""
    return {"id": m.id, "from": "business" if m.sender == own.id else "customer", "team": isinstance(m.ref, dict) and m.ref.get("type") == "teamReply",
            "text": m.text if m.kind == "text" else "", "file": ((m.attachment or {}).get("name") or "File") if m.kind == "file" else "Voice note" if m.kind == "voice" else None, "at": m.at}


def _name(db: Session, uid: str | None) -> dict | None:
    x = db.get(M.User, uid) if uid else None
    return {"id": x.id, "name": x.name, "handle": x.handle} if x else None


def _team(db: Session, own: M.User) -> dict[str, str]:
    """Who can answer now: id -> role."""
    from .biz_access import GRANTS
    from .models_ads import Advertiser
    a = db.scalar(select(Advertiser).where(Advertiser.owner_id == own.id)); org = db.get(M.KV, ("org", a.id)) if a else None
    return {own.id: "owner", **{k: m.get("role") for k, m in (((org.value or {}).get("members") or {}) if org else {}).items() if PERM in GRANTS.get(m.get("role"), set())}}


@router.get("/biz-inbox")
def inbox(filter: Literal["all", "mine", "free"] = "all", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    own, role = _seat(db, u); out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["owner"].as_string() == own.id, M.KV.value["status"].as_string() == "on").limit(LIST_MAX)):
        v = r.value or {}; who = v.get("assignee")
        if (filter == "mine" and who != u.id) or (filter == "free" and who): continue
        try: _, c = _chat(db, u, own, v["conv"])
        except HTTPException: continue
        last = db.scalar(_readable(v, c).order_by(M.ChatMsg.at.desc(), M.ChatMsg.id.desc()).limit(1))
        out.append({"id": c.id, "customer": _name(db, v["customer"]), "assignee": _name(db, who), "last": _json(db, last, own, c) if last else None,
                    "waiting": bool(last and last.sender != own.id), "since": v["since"]})
    out.sort(key=lambda x: -((x["last"] or {}).get("at") or x["since"]))
    return {"business": own.name, "role": role, "canAssign": role in ("owner", "admin"), "me": u.id, "items": out, "team": [{**n, "role": ro} for i, ro in _team(db, own).items() if (n := _name(db, i))]}


@router.get("/biz-inbox/{cid}")
def read(cid: str, before: int | None = Query(None, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    own, _ = _seat(db, u); r, c = _chat(db, u, own, cid); v = r.value; q = _readable(v, c)
    if before is not None: q = q.where(M.ChatMsg.at < before)
    rows = db.scalars(q.order_by(M.ChatMsg.at.desc(), M.ChatMsg.id.desc()).limit(PAGE)).all()
    return {"id": c.id, "customer": _name(db, v["customer"]), "assignee": _name(db, v.get("assignee")), "since": v["since"],
            "messages": [_json(db, m, own, c) for m in reversed(rows)], "more": len(rows) == PAGE}


class ReplyIn(BaseModel): text: str = Field(min_length=1, max_length=4000)


@router.post("/biz-inbox/{cid}/reply")
def reply(cid: str, b: ReplyIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    """An ordinary message of the business in the ordinary chat: every send rule (blocks, filters, limits) applies to it."""
    own, _ = _seat(db, u); r, c = _chat(db, u, own, cid)
    if not b.text.strip(): raise HTTPException(400, "Empty message")
    who = (r.value or {}).get("assignee")
    if who and who != u.id and who in _team(db, own): raise HTTPException(409, "Someone else is answering this chat. Ask them, or the owner, to hand it over")
    from .routes_chat import MsgIn, send_into
    out = send_into(db, c, MsgIn(text=b.text), own, ref={"type": "teamReply"})
    r, c = _chat(db, u, own, cid, lock=True)
    v = _step(r.value, u.id, "replied", msg=out["id"]); r.value = {**v, "assignee": who if who == u.id else u.id}      # whoever answers a free chat takes it
    audit(db, u.handle, "bizinbox.reply", f"{c.id} {out['id']}"); db.commit()
    return _json(db, db.get(M.ChatMsg, out["id"]), own, c)


class AssignIn(BaseModel): userId: str | None = Field(default=None, max_length=40)


@router.post("/biz-inbox/{cid}/assign")
def assign(cid: str, b: AssignIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    own, role = _seat(db, u); r, c = _chat(db, u, own, cid, lock=True); v = r.value; now_ = v.get("assignee"); team = _team(db, own)
    if b.userId and b.userId not in team: raise HTTPException(400, "Pick someone on the team who answers customers")
    if role not in ("owner", "admin") and not (b.userId == u.id and (not now_ or now_ == u.id or now_ not in team)) and not (b.userId is None and now_ == u.id):
        raise HTTPException(403, "Only the owner or an admin gives a chat to someone else")
    if b.userId and b.userId != own.id and not _may(db, b.userId, v["customer"]): raise HTTPException(400, "This person can't answer this customer")
    if b.userId != now_:
        r.value = {**_step(v, u.id, "assigned" if b.userId else "freed", **({"to": b.userId} if b.userId else {})), "assignee": b.userId}
        audit(db, u.handle, "bizinbox.assign", f"{c.id} {b.userId or '-'}")
    db.commit(); return {"assignee": _name(db, b.userId)}


@router.get("/biz-inbox/{cid}/log")
def log(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    own, role = _seat(db, u); r, _ = _chat(db, u, own, cid)
    if role not in ("owner", "admin"): raise HTTPException(403, "The log is for the owner and admins")
    return {"items": [{"at": x["at"], "act": x["act"], "by": _name(db, x.get("by")), "to": _name(db, x.get("to"))} for x in reversed((r.value or {}).get("log") or [])]}
