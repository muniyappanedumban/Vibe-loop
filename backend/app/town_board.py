"""L1025/L1329 Tribe Board (features.townBoard, OFF; limits.townBoardPosts 20, 1-100): the Hood Board grown into a pinned board of announcements and notes.
The Hood Board rows are the existing town_board table (routes_chat POST /towns/{tid}/board, routes_social2 DELETE /towns/{tid}/board/{bid}: unchanged while OFF).
  GET    /towns/{tid}/board/posts                    members: pinned first (newest pin first), then newest; {items, comments, max, canPost}
  POST   /towns/{tid}/board/posts {text, pinned?}     owner and admins; at most limits.townBoardPosts on a Hood's board (409 when full)
  PATCH  /towns/{tid}/board/posts/{bid} {text?, pinned?}   owner and admins
  DELETE /towns/{tid}/board/posts/{bid}              owner and admins: the post with its comments
  PUT    /towns/{tid}/board/settings {comments}       owner and admins: members' comments, OFF until turned on
  GET    /towns/{tid}/board/posts/{bid}/comments     members, while comments are on; people in a block with me are left out (not for moderators)
  POST   /towns/{tid}/board/posts/{bid}/comments {text}   members, while comments are on
  DELETE /towns/{tid}/board/posts/{bid}/comments/{cid}  my own, or owner, admins and moderators
Storage is KV (no migration): townboard "<bid>" {town, pinned, pinnedAt, editedAt} (no person in it), townboardcfg "<tid>" {comments},
townboardc "<bid>:<cid>" {town, by, text, at}: erased with the person (erase_extra.BY_OWNER by) and given in their download (export_kv)."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .ratelimit import write_limit
from . import town_common as C

router = APIRouter(tags=["towns"])
NS, CFG, CMT = "townboard", "townboardcfg", "townboardc"
DEF = {"comments": False}


def _on(db: Session, u: M.User) -> None: C.on(db, u, "townBoard", "The Tribe Board")

def cap(db: Session, u: M.User) -> int: return C.limit(db, u, "limits.townBoardPosts", 20, 1, 100)

def check_room(db: Session, u: M.User, t: M.Town) -> None:
    """Also asked by the older POST /towns/{tid}/board while the switch is on (nothing while off)."""
    from .realtime import feature
    if not feature(db, u, "townBoard"): return
    n = db.scalar(select(func.count()).select_from(M.TownBoard).where(M.TownBoard.town_id == t.id)) or 0
    if n >= (mx := cap(db, u)): raise HTTPException(409, f"The board holds {mx} posts. Remove one first")

def _post(db: Session, t: M.Town, bid: str) -> M.TownBoard:
    x = db.get(M.TownBoard, bid[:40])
    if not x or x.town_id != t.id: raise HTTPException(404, "Board post not found")
    return x

def _meta(db: Session, bid: str) -> dict:
    r = db.get(M.KV, (NS, bid)); return dict(r.value) if r and isinstance(r.value, dict) else {}

def _comments_of(db: Session, bid: str) -> list[M.KV]:
    return list(db.scalars(select(M.KV).where(M.KV.ns == CMT, M.KV.key.startswith(f"{bid}:", autoescape=True))))

def forget_post(db: Session, bid: str) -> None:
    for r in _comments_of(db, bid): db.delete(r)
    if (r := db.get(M.KV, (NS, bid))): db.delete(r)

def forget_town(db: Session, tid: str) -> None:
    for bid in db.scalars(select(M.TownBoard.id).where(M.TownBoard.town_id == tid)): forget_post(db, bid)
    for ns in (CFG, "townboardshop"):      # the second: products and paid posts of this Hood (shop_hoods)
        if (r := db.get(M.KV, (ns, tid))): db.delete(r)


@router.get("/towns/{tid}/board/posts")
def list_posts(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u); cfg = C.cfg(db, CFG, t.id, DEF)
    rows = db.scalars(select(M.TownBoard).where(M.TownBoard.town_id == t.id).order_by(M.TownBoard.at.desc())).all()
    metas = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_([x.id for x in rows])))} if rows else {}
    counts: dict = {}
    if cfg["comments"] and rows:
        for k in db.scalars(select(M.KV.key).where(M.KV.ns == CMT, M.KV.value["town"].as_string() == t.id)): counts[k.split(":")[0]] = counts.get(k.split(":")[0], 0) + 1
    from .shop_hoods import board as shop_board      # products on the board (shop + shopHoods, OFF)
    out = []; cards, shop = shop_board(db, u, t, mem.role, metas)
    for x in rows:
        m = metas.get(x.id) or {}
        if m.get("product") and x.id not in cards: continue
        out.append({"id": x.id, "text": x.text, "at": x.at, "pinned": bool(m.get("pinned")), "pinnedAt": m.get("pinnedAt"), "editedAt": m.get("editedAt"), "comments": counts.get(x.id, 0), **({"official": True} if m.get("official") else {}), **({"product": cards[x.id]} if x.id in cards else {})})
    out.sort(key=lambda p: (not p["pinned"], -(p["pinnedAt"] or 0) if p["pinned"] else 0, -p["at"]))
    return {"items": out, "comments": cfg["comments"], "official": C.cfg(db, CFG, t.id, {**DEF, "official": True})["official"], "max": cap(db, u), "canPost": mem.role in C.STAFF, **({"shop": shop} if shop else {})}


class PostIn(BaseModel): text: str = Field(min_length=1, max_length=1000); pinned: bool = False

@router.post("/towns/{tid}/board/posts")
def add_post(tid: str, b: PostIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u); db.get(M.Town, tid, with_for_update=True); t, _ = C.staff(db, tid, u)
    check_room(db, u, t)
    text = b.text.strip()
    if not text: raise HTTPException(400, "Write something first")
    x = M.TownBoard(town_id=t.id, text=text); db.add(x); db.flush()
    if t.open and not t.approval:      # a public Hood: its text is looked at as a channel message is (routes_chat.channel_send)
        from . import safety_words; safety_words.look(db, u, "hush", text, f"hood:{t.id}:{x.id}")
    if b.pinned: db.merge(M.KV(ns=NS, key=x.id, value={"town": t.id, "pinned": True, "pinnedAt": M.now_ms()}))
    audit(db, u.handle, "town.board_post", f"{t.id} {x.id}"); db.commit()
    return {"id": x.id, "text": x.text, "at": x.at, "pinned": b.pinned}


class EditIn(BaseModel): text: str | None = Field(default=None, min_length=1, max_length=1000); pinned: bool | None = None

@router.patch("/towns/{tid}/board/posts/{bid}")
def edit_post(tid: str, bid: str, b: EditIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, _ = C.staff(db, tid, u); x = _post(db, t, bid); m = {**_meta(db, x.id), "town": t.id}
    if b.text is not None:
        if not b.text.strip(): raise HTTPException(400, "Write something first")
        x.text = b.text.strip(); m["editedAt"] = M.now_ms()
    if b.pinned is not None: m["pinned"] = b.pinned; m["pinnedAt"] = M.now_ms() if b.pinned else None
    db.merge(M.KV(ns=NS, key=x.id, value=m)); audit(db, u.handle, "town.board_edit", f"{t.id} {x.id}"); db.commit()
    return {"id": x.id, "text": x.text, "at": x.at, "pinned": bool(m.get("pinned")), "editedAt": m.get("editedAt")}


@router.delete("/towns/{tid}/board/posts/{bid}")
def remove_post(tid: str, bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, _ = C.staff(db, tid, u); x = _post(db, t, bid)
    forget_post(db, x.id); db.delete(x); audit(db, u.handle, "town.board_delete", f"{t.id} {x.id}"); db.commit(); return {"ok": True}


class CfgIn(BaseModel): comments: bool; official: bool | None = None      # official false: no posts of LoopVib itself on this board (make_send.py)

@router.put("/towns/{tid}/board/settings")
def settings(tid: str, b: CfgIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, _ = C.staff(db, tid, u)
    had = C.cfg(db, CFG, t.id, {**DEF, "official": True}); off = b.official if b.official is not None else had["official"]
    db.merge(M.KV(ns=CFG, key=t.id, value={"comments": b.comments, **({"official": False} if off is False else {})})); audit(db, u.handle, "town.board_settings", f"{t.id} comments={b.comments}"); db.commit()
    return {"comments": b.comments, "official": off}


def _comments_open(db: Session, tid: str, u: M.User, bid: str):
    t, mem = C.member(db, tid, u); x = _post(db, t, bid)
    if not C.cfg(db, CFG, t.id, DEF)["comments"]: raise HTTPException(403, "Comments are off on this board")
    return t, mem, x


@router.get("/towns/{tid}/board/posts/{bid}/comments")
def comments(tid: str, bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, mem, x = _comments_open(db, tid, u, bid)
    rows = [r for r in _comments_of(db, x.id) if isinstance(r.value, dict)]
    away = C.hidden_from(db, u, mem, {r.value.get("by") for r in rows})
    people = {p.id: p for p in db.scalars(select(M.User).where(M.User.id.in_({r.value.get("by") for r in rows})))} if rows else {}
    out = [{"id": r.key.split(":", 1)[1], "text": r.value.get("text"), "at": r.value.get("at"), "mine": r.value.get("by") == u.id,
            "user": {"id": p.id, "name": p.name, "hue": p.hue} if (p := people.get(r.value.get("by"))) else None} for r in rows if r.value.get("by") not in away]
    return sorted(out, key=lambda c: c["at"] or 0)


class CommentIn(BaseModel): text: str = Field(min_length=1, max_length=500)

@router.post("/towns/{tid}/board/posts/{bid}/comments")
def add_comment(tid: str, bid: str, b: CommentIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    _on(db, u); t, _, x = _comments_open(db, tid, u, bid)
    if not b.text.strip(): raise HTTPException(400, "Write something first")
    cid = "c" + secrets.token_hex(6); now = M.now_ms()
    db.add(M.KV(ns=CMT, key=f"{x.id}:{cid}", value={"town": t.id, "by": u.id, "text": b.text.strip(), "at": now}))
    if t.open and not t.approval:      # a public Hood: its text is looked at as a channel message is (routes_chat.channel_send)
        from . import safety_words; safety_words.look(db, u, "hush", b.text.strip(), f"hood:{t.id}:{cid}")
    db.commit()
    return {"id": cid, "text": b.text.strip(), "at": now, "mine": True}


@router.delete("/towns/{tid}/board/posts/{bid}/comments/{cid}")
def remove_comment(tid: str, bid: str, cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u); x = _post(db, t, bid)
    r = db.get(M.KV, (CMT, f"{x.id}:{cid[:20]}"))
    if not r: raise HTTPException(404, "Comment not found")
    if (r.value or {}).get("by") != u.id and mem.role not in C.MODS: raise HTTPException(403, "You can remove only your own comments")
    db.delete(r); audit(db, u.handle, "town.board_comment_delete", f"{t.id} {x.id} {cid}"); db.commit(); return {"ok": True}
