"""Repost with credit by our official accounts (ideas26 #16, features.creditRepost, OFF; extends reposts.py).
  GET|PUT /admin/credit-reposts {accounts, reason}      which of our own accounts may do it
  POST /admin/credit-reposts/ask {postId, account, line} · GET /admin/credit-reposts/asks
  GET /me/credit-asks · POST /me/credit-asks/{pid} {yes}      the author's answer; the yes can be taken back at any time, also with the switch off, and the repost goes at once
The repost is an ordinary one (canvas.repostOf): the original is never copied, its author's name is part of the card and can't be taken off. A yes here is for this one account and post only;
it does not open the post to reposts by others. KV credrepost {post id} {by, account, author, line, state asked|yes|no|back, repost, at}."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .kvutil import kv_lock, kv_ms, kv_put
from .perms import perm
from .security import audit, current_user

KEY, NS, CFG = "creditRepost", "credrepost", ("appcfg", "creditRepost")
router = APIRouter(tags=["credit-repost"]); MOD = perm("moderation")

def _on(db: Session, u: M.User) -> None: N.need(db, u, "reposts"); N.need(db, u, KEY)
def accounts(db: Session) -> list[str]: return N.get(db, *CFG).get("accounts") or []

def said_yes(db: Session, p: M.Post, by: str) -> bool:
    """reposts.showable asks: may this account's repost show the original although the author keeps reposts closed for others?"""
    v = N.get(db, NS, p.id); return v.get("state") == "yes" and v.get("account") == by and v.get("author") == p.author_id and by in accounts(db)

class CfgIn(BaseModel): accounts: list[str] = Field(max_length=20); reason: str = Field(min_length=3, max_length=300)

@router.get("/admin/credit-reposts")
def admin_get(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return {"accounts": [N.person(db, i) for i in accounts(db)]}

@router.put("/admin/credit-reposts")
def admin_put(b: CfgIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .v2common import find_by_handle
    ids = []
    for h in b.accounts:
        o = db.get(M.User, h) or find_by_handle(db, h)
        if not o or o.suspended: raise HTTPException(422, f"{h[:40]} was not found")
        if o.id not in ids: ids.append(o.id)
    kv_put(db, *CFG, {"accounts": ids}); audit(db, a.handle, "creditrepost.accounts", f"{len(ids)}: {b.reason}"[:300]); db.commit(); return admin_get(a, db)

class AskIn(BaseModel): postId: str = Field(max_length=40); account: str = Field(max_length=40); line: str = Field("", max_length=300)

@router.post("/admin/credit-reposts/ask")
def ask(b: AskIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    p = db.get(M.Post, b.postId); o = db.get(M.User, p.author_id) if p else None; acc = db.get(M.User, b.account)
    from .leaving import gone_for
    from .private_account import is_private
    if not acc or acc.id not in accounts(db): raise HTTPException(422, "Pick one of the official accounts")
    if not p or p.hidden or p.audience != "public" or p.publish_at is not None or not o or gone_for(acc, o) or is_private(o) or (p.canvas or {}).get("repostOf") or o.id == acc.id: raise HTTPException(404, "This post can't be reposted")
    _on(db, o); r = kv_lock(db, NS, p.id, {})
    if r.value.get("state") in ("asked", "yes"): db.rollback(); raise HTTPException(409, "The author was asked already")
    if r.value.get("state") == "no": db.rollback(); raise HTTPException(409, "The author said no")
    r.value = {"by": a.id, "account": acc.id, "author": o.id, "line": b.line.strip(), "state": "asked", "repost": None, "at": M.now_ms()}; audit(db, a.handle, "creditrepost.ask", p.id); db.commit()
    N.tell(o.id, f"{acc.name} would like to repost your post", "With your name on it. You decide.", "CreditAsks", {}); return _row(db, r)

def _row(db: Session, r: M.KV) -> dict:
    p = db.get(M.Post, r.key); v = r.value
    return {"postId": r.key, "text": " ".join((p.text or "").split())[:120] if p else "", "account": N.person(db, v["account"]), "author": N.person(db, v["author"]), "line": v["line"], "state": v["state"], "at": v["at"], "repost": v.get("repost")}

@router.get("/admin/credit-reposts/asks")
def admin_asks(a: M.User = Depends(MOD), db: Session = Depends(get_db)): return {"items": [_row(db, r) for r in db.scalars(select(M.KV).where(M.KV.ns == NS).order_by(kv_ms("at").desc()).limit(200))]}

@router.get("/me/credit-asks")
def my_asks(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); return {"items": [_row(db, r) for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["author"].as_string() == u.id).order_by(kv_ms("at").desc()).limit(100))]}

class YesIn(BaseModel): yes: bool

@router.post("/me/credit-asks/{pid}")
def answer(pid: str, b: YesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, pid[:40], {}); v = r.value
    if not v or v["author"] != u.id: db.rollback(); raise HTTPException(404, "Nobody asked for this post")
    if not b.yes:      # a no, or the yes taken back
        if v.get("repost") and (x := db.get(M.Post, v["repost"])): x.hidden = True
        r.value = {**v, "state": "back" if v["state"] in ("yes", "back") else "no", "repost": None}; audit(db, u.handle, "creditrepost.no", pid); db.commit(); return _row(db, r)
    _on(db, u); p, acc = db.get(M.Post, pid), db.get(M.User, v["account"])
    if v["state"] == "yes": db.rollback(); return _row(db, r)
    if v["state"] == "back" or not p or p.hidden or p.audience != "public" or not acc or acc.id not in accounts(db): db.rollback(); raise HTTPException(409, "This can't be reposted any more")
    from .main import PostIn, create_post
    pin = PostIn(kind="thought", text=v["line"], interest=p.interest or "Life", audience="public"); pin._content = True
    r.value = {**v, "state": "yes"}; db.commit()      # written first: a second tap finds a yes and makes no second repost
    try: out = create_post(pin, acc, db)
    except Exception:
        db.rollback(); r = kv_lock(db, NS, pid[:40]); r.value = {**r.value, "state": "asked"}; db.commit(); raise
    x = db.get(M.Post, out["id"]); x.canvas = {**(x.canvas or {}), "repostOf": p.id}
    r = kv_lock(db, NS, pid[:40]); r.value = {**r.value, "state": "yes", "repost": x.id}; audit(db, u.handle, "creditrepost.yes", pid); db.commit(); return _row(db, r)
