"""Trusted contacts (owner 21 Dec "all ok", preview Safety ideas; features.trustedContacts OFF). A person names up to 5 people they follow
who also follow them back. If the person loses their account, support staff can ask those contacts "Is this really them?". Each answer is
recorded for staff; it never unlocks anything by itself (staff decide, as in every recovery). Kept in KV "trusted" (list) and "vouch".
  GET/PUT /me/trusted-contacts {ids}         POST /admin/recovery/{uid}/ask-trusted {note}   (staff, perm "support")
  GET /me/vouch-asks                         POST /me/vouch-asks/{rid} {yes}                  GET /admin/recovery/{uid}/vouches (staff)"""
import time, uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import audit, current_user
from .perms import perm
from .config_resolver import BASE as _BASE
from .feature_registry import META as _META

router = APIRouter(tags=["trusted-contacts"])
_BASE["features"].setdefault("trustedContacts", False); _META["trustedContacts"] = ("both", "vibeloop3", "safety", [])
MOST = 5; STAFF = perm("support")


def _on(db, u):
    from .realtime import feature
    if feature(db, u, "trustedContacts") is not True: raise HTTPException(404, "Not available")


def _kv(db, ns, key, default):
    r = db.get(M.KV, (ns, key)); return (r, r.value if r else default)


def _put(db, ns, key, value):
    r = db.get(M.KV, (ns, key))
    if r: r.value = value
    else: db.add(M.KV(ns=ns, key=key, value=value))


def mutual(db, a: str, b: str) -> bool:
    """Both said yes to each other: friends (whom the page offers), or each follows the other."""
    from .v2common import are_friends
    if are_friends(db, a, b): return True
    got = set(db.execute(select(M.Edge.user_id, M.Edge.target).where(M.Edge.kind == "follow", ((M.Edge.user_id == a) & (M.Edge.target == b)) | ((M.Edge.user_id == b) & (M.Edge.target == a)))).all())
    return (a, b) in got and (b, a) in got


def trusted_of(db: Session, u: M.User) -> list[str]:
    """Whom the person chose, without those blocked since (either way), suspended, leaving or gone."""
    from .loop_sessions import hidden_from
    ids = _kv(db, "trusted", u.id, {"ids": []})[1].get("ids") or []; gone = hidden_from(db, u, ids) if ids else set()
    return [i for i in ids if i not in gone]


@router.get("/me/trusted-contacts")
def mine(db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u); _, v = _kv(db, "trusted", u.id, {"ids": []})
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(v["ids"] or [""]))).all()}
    return {"most": MOST, "contacts": [{"id": i, "name": getattr(users.get(i), "name", None), "handle": getattr(users.get(i), "handle", None)} for i in v["ids"] if i in users]}


class IdsIn(BaseModel):
    ids: list[str] = Field(default_factory=list, max_length=MOST)


@router.put("/me/trusted-contacts")
def set_mine(b: IdsIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u); ids = list(dict.fromkeys(i for i in b.ids if i != u.id))
    had = _kv(db, "trusted", u.id, {"ids": []})[1].get("ids") or []
    bad = [i for i in ids if i not in had and not mutual(db, u.id, i)]      # somebody chosen before who isn't a friend any more doesn't stop the others from being saved
    if bad: raise HTTPException(400, "A trusted contact must be your friend, or follow you as you follow them")
    _put(db, "trusted", u.id, {"ids": ids, "at": int(time.time() * 1000)}); db.commit(); return mine(db, u)


class AskIn(BaseModel):
    note: str = Field(default="", max_length=200)


@router.post("/admin/recovery/{uid}/ask-trusted")
def ask(uid: str, b: AskIn, db: Session = Depends(get_db), a=Depends(STAFF)):
    owner = db.get(M.User, uid)
    if not owner: raise HTTPException(404, "No such account")
    ids = trusted_of(db, owner)
    if not ids: raise HTTPException(409, "This person named no trusted contacts")
    rid = uuid.uuid4().hex[:12]
    _put(db, "vouch", rid, {"uid": uid, "by": a.id, "note": b.note.strip(), "at": int(time.time() * 1000), "asked": ids, "answers": {}})
    for c in ids:
        db.add(M.Notice(user_id=c, kind="account", title="Is this really your friend?", body=f"LoopVib support is helping @{owner.handle} get back into their account. Only answer if you are sure.",
                        route="VouchAsk", params={"rid": rid}))
    audit(db, a.handle, "recovery.ask_trusted", f"{uid}: {len(ids)} asked", ref=uid); db.commit(); return {"rid": rid, "asked": len(ids)}


@router.get("/me/vouch-asks")
def my_asks(db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u)
    rows = db.scalars(select(M.KV).where(M.KV.ns == "vouch").order_by(M.KV.key).limit(500)).all()
    out = []
    for r in rows:
        v = r.value
        if u.id in v["asked"] and u.id not in v["answers"] and v["at"] > time.time() * 1000 - 7 * 86_400_000:
            who = db.get(M.User, v["uid"]); out.append({"rid": r.key, "handle": who.handle if who else None, "name": who.name if who else None, "at": v["at"]})
    return {"asks": out}


class VouchIn(BaseModel):
    yes: bool


@router.post("/me/vouch-asks/{rid}")
def answer(rid: str, b: VouchIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u); r, v = _kv(db, "vouch", rid, None)
    if not r or u.id not in v["asked"]: raise HTTPException(404, "Nothing to answer")
    v = {**v, "answers": {**v["answers"], u.id: {"yes": b.yes, "at": int(time.time() * 1000)}}}; r.value = v; db.commit()
    return {"ok": True}


@router.get("/admin/recovery/{uid}/vouches")
def vouches(uid: str, db: Session = Depends(get_db), a=Depends(STAFF)):
    rows = [r.value | {"rid": r.key} for r in db.scalars(select(M.KV).where(M.KV.ns == "vouch").limit(2000)).all() if r.value.get("uid") == uid]
    return {"asks": [{"rid": x["rid"], "at": x["at"], "asked": len(x["asked"]), "yes": sum(1 for y in x["answers"].values() if y["yes"]), "no": sum(1 for y in x["answers"].values() if not y["yes"])} for x in rows]}
