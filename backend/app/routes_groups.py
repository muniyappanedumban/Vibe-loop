"""HGV2-08 one group model (vlq #158) — Hush group chats get settings, roles and membership; a group can link one Hoods
community. No new table: group settings live in Conv.state["_g"] (Conv.state is keyed by user id; "_g" can never be one).

  GET    /conv/{cid}/group                   settings, my role, roles of everyone, linked community
  PATCH  /conv/{cid}/group                   admins: title, photo, purpose, onlyAdminsPost, approval (members' adds need an admin)
  POST   /conv/{cid}/members  {ids}          admins add (members too when approval is off); same rules as creating a group
  DELETE /conv/{cid}/members/{uid}           admins remove a member (never the owner; admins only by the owner)
  POST   /conv/{cid}/leave                   leave; an owner who leaves hands ownership to the longest-serving admin, else member
  PUT    /conv/{cid}/admins/{uid} {admin}    owner promotes / demotes admins
  POST   /conv/{cid}/owner {uid}             owner hands ownership to another member
  PUT    /conv/{cid}/community {townId|null} owner/admin links (or unlinks) a Hoods community they own or administer

Linking is a pointer only: community membership NEVER grants the private chat, and chat membership never joins the
community. Every change posts a system message and a realtime `conv.updated` to members.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .v2common import user_json, are_friends, can_message, prof
from .routes_chat import get_conv, add_message, publish_msg, conv_json

router = APIRouter()
G = "_g"


def settings(c: M.Conv) -> dict:
    g = dict((c.state or {}).get(G) or {})
    owner = g.get("owner") or (c.created_by if c.created_by in c.members else (c.members[0] if c.members else None))
    admins = [a for a in (g.get("admins") or []) if a in c.members and a != owner]
    return {"owner": owner, "admins": admins, "photo": g.get("photo"), "purpose": g.get("purpose", ""),
            "onlyAdminsPost": bool(g.get("onlyAdminsPost")), "approval": bool(g.get("approval")), "townId": g.get("townId"),
            "slowModeSec": int(g.get("slowModeSec") or 0), "rules": g.get("rules", "")}


def save(c: M.Conv, g: dict):
    st = {k: dict(v) for k, v in (c.state or {}).items()}; st[G] = g; c.state = st


def role(c: M.Conv, uid: str) -> str:
    g = settings(c)
    return "owner" if uid == g["owner"] else "admin" if uid in g["admins"] else "member" if uid in c.members else "none"


def group(db: Session, cid: str, u: M.User) -> M.Conv:
    c = get_conv(db, cid, u)
    if not c.group: raise HTTPException(400, "That's a one-to-one chat, not a group")
    return c


def need_admin(c: M.Conv, u: M.User):
    if role(c, u.id) not in ("owner", "admin"): raise HTTPException(403, "Only group admins can do that")


def can_post(c: M.Conv, uid: str) -> bool:
    """Used by send paths: with onlyAdminsPost on, members read but don't post."""
    return not (c.group and settings(c)["onlyAdminsPost"] and role(c, uid) not in ("owner", "admin"))


SLOW = (0, 10, 30, 60, 300, 900)  # curated #063 slow mode choices (seconds)


def slow_wait(db: Session, c: M.Conv, uid: str) -> int:
    """Seconds this member must still wait before posting again (0 = may post). Admins are never slowed."""
    sec = settings(c)["slowModeSec"] if c.group else 0
    if not sec or role(c, uid) in ("owner", "admin"): return 0
    last = db.scalar(select(func.max(M.ChatMsg.at)).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.sender == uid, M.ChatMsg.kind != "system", M.ChatMsg.at <= M.now_ms()))  # scheduled (future) messages don't count
    return max(0, int((last + sec * 1000 - M.now_ms() + 999) // 1000)) if last else 0


def out(db: Session, c: M.Conv, u: M.User) -> dict:
    g = settings(c); town = db.get(M.Town, g["townId"]) if g["townId"] else None
    return {**conv_json(db, c, u), "group": True, "myRole": role(c, u.id), "owner": g["owner"], "admins": g["admins"], "photo": g["photo"],
            "purpose": g["purpose"], "onlyAdminsPost": g["onlyAdminsPost"], "approval": g["approval"], "slowModeSec": g["slowModeSec"], "rules": g["rules"],
            "slowWaitSec": slow_wait(db, c, u.id),
            "openReports": len([r for r in ((c.state or {}).get(G) or {}).get("reports") or [] if not r.get("done")]) if role(c, u.id) in ("owner", "admin") else 0,
            "roles": {i: role(c, i) for i in c.members},
            "community": {"id": town.id, "name": town.name} if town and not town.suspended else None,
            "requests": len(((c.state or {}).get(G) or {}).get("requests") or []) if role(c, u.id) in ("owner", "admin") else 0}


def changed(db: Session, c: M.Conv, u: M.User, text: str):
    m = add_message(db, c, u, "system", text); db.commit(); publish_msg(db, c, m)
    from .realtime import publish
    publish(c.members, {"type": "conv.updated", "convId": c.id})


@router.get("/conv/{cid}/group")
def get_group(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return out(db, group(db, cid, u), u)


class GroupPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=80); photo: str | None = Field(default=None, max_length=300)
    purpose: str | None = Field(default=None, max_length=300); onlyAdminsPost: bool | None = None; approval: bool | None = None
    slowModeSec: int | None = None
    rules: str | None = Field(default=None, max_length=1000)  # curated #064: house rules shown to newcomers

@router.patch("/conv/{cid}/group")
def patch_group(cid: str, b: GroupPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); need_admin(c, u); d = b.model_dump(exclude_unset=True)
    if "slowModeSec" in d and d["slowModeSec"] not in SLOW: raise HTTPException(400, f"Slow mode must be one of {', '.join(map(str, SLOW))} seconds")
    if d.get("photo") and not (d["photo"].startswith("/media/") or d["photo"].startswith("https://")): raise HTTPException(400, "Photo must be an uploaded image")
    g = {**((c.state or {}).get(G) or {}), **settings(c)}
    if "title" in d: c.title = " ".join(d.pop("title").split())
    g.update({k: v for k, v in d.items()}); save(c, g)
    changed(db, c, u, f"{u.name} updated the group settings"); return out(db, c, u)


class AddIn(BaseModel): ids: list[str] = Field(min_length=1, max_length=256)

@router.post("/conv/{cid}/members")
def add_members(cid: str, b: AddIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); g = settings(c)
    if g["approval"]: need_admin(c, u)
    ids = [i for i in dict.fromkeys(b.ids) if i not in c.members and len(i) <= 40]
    if not ids: raise HTTPException(400, "They're already in the group")
    from .user_app import setting as ua_setting
    if len(c.members) + len(ids) > (mx := ua_setting(db, "limits.maxGroupSize", u)): raise HTTPException(400, f"Groups can have at most {mx} people")
    users = [db.get(M.User, i) for i in ids]
    if any(x is None or x.suspended for x in users): raise HTTPException(404, "Unknown member")
    st = {k: dict(v) for k, v in (c.state or {}).items()}
    for t in users:
        can_message(db, u, t)
        if prof(t)["who_can_message"] == "friends" and not are_friends(db, u.id, t.id): raise HTTPException(403, f"{t.handle} only accepts messages from friends")
        st[t.id] = {"request": not are_friends(db, u.id, t.id)}
    c.state = st; c.members = [*c.members, *ids]
    changed(db, c, u, f"{u.name} added {', '.join(x.name.split()[0] for x in users)}"); return out(db, c, u)


@router.delete("/conv/{cid}/members/{uid}")
def remove_member(cid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); need_admin(c, u)
    if uid == u.id: raise HTTPException(400, "Use Leave to leave the group")
    r = role(c, uid)
    if r == "none": raise HTTPException(404, "That person isn't in this group")
    if r == "owner": raise HTTPException(403, "The owner can't be removed")
    if r == "admin" and role(c, u.id) != "owner": raise HTTPException(403, "Only the owner can remove an admin")
    _drop(c, uid); t = db.get(M.User, uid)
    changed(db, c, u, f"{u.name} removed {t.name.split()[0] if t else 'a member'}")
    from .realtime import publish
    publish([uid], {"type": "conv.removed", "convId": c.id}); return out(db, c, u)


def _drop(c: M.Conv, uid: str):
    g = {**((c.state or {}).get(G) or {}), **settings(c)}
    g["admins"] = [a for a in g["admins"] if a != uid]
    if g["owner"] == uid:
        rest = [i for i in c.members if i != uid]
        g["owner"] = next((a for a in g["admins"] if a in rest), rest[0] if rest else None)
        g["admins"] = [a for a in g["admins"] if a != g["owner"]]
    st = {k: dict(v) for k, v in (c.state or {}).items() if k != uid}; st[G] = g
    c.state = st; c.members = [i for i in c.members if i != uid]


@router.post("/conv/{cid}/leave")
def leave(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); _drop(c, u.id)
    if c.members: changed(db, c, u, f"{u.name} left")
    else: db.commit()
    from .realtime import publish
    publish([u.id], {"type": "conv.removed", "convId": c.id}); return {"ok": True}


class AdminIn(BaseModel): admin: bool

@router.put("/conv/{cid}/admins/{uid}")
def set_admin(cid: str, uid: str, b: AdminIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u)
    if role(c, u.id) != "owner": raise HTTPException(403, "Only the owner can change admins")
    if uid not in c.members or uid == u.id: raise HTTPException(400, "Pick another member")
    g = {**((c.state or {}).get(G) or {}), **settings(c)}
    g["admins"] = [a for a in g["admins"] if a != uid] + ([uid] if b.admin else []); save(c, g)
    t = db.get(M.User, uid); changed(db, c, u, f"{t.name.split()[0] if t else 'A member'} is {'now an admin' if b.admin else 'no longer an admin'}")
    return out(db, c, u)


class OwnerIn(BaseModel): uid: str = Field(max_length=40)

@router.post("/conv/{cid}/owner")
def transfer(cid: str, b: OwnerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u)
    if role(c, u.id) != "owner": raise HTTPException(403, "Only the owner can hand over the group")
    if b.uid not in c.members or b.uid == u.id: raise HTTPException(400, "Pick another member")
    g = {**((c.state or {}).get(G) or {}), **settings(c)}
    g["owner"] = b.uid; g["admins"] = [a for a in g["admins"] if a != b.uid] + [u.id]; save(c, g)
    t = db.get(M.User, b.uid); changed(db, c, u, f"{t.name.split()[0] if t else 'A member'} now owns the group"); return out(db, c, u)


class CommunityIn(BaseModel): townId: str | None = Field(default=None, max_length=40)

@router.put("/conv/{cid}/community")
def link_community(cid: str, b: CommunityIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); need_admin(c, u)
    g = {**((c.state or {}).get(G) or {}), **settings(c)}
    if b.townId:
        t = db.get(M.Town, b.townId); mem = db.get(M.TownMember, (b.townId, u.id)) if t else None
        if not t or t.suspended: raise HTTPException(404, "Community not found")
        if t.owner_id != u.id and not (mem and mem.role in ("owner", "admin")): raise HTTPException(403, "You can only link a community you run")
        g["townId"] = t.id; save(c, g); changed(db, c, u, f"{u.name} linked the community {t.name}")
    else:
        g["townId"] = None; save(c, g); changed(db, c, u, f"{u.name} unlinked the community")
    return out(db, c, u)


# HGV2-10: join requests from "request" QR codes (routes_qr._use_group) — admins approve or decline.
@router.get("/conv/{cid}/requests")
def list_requests(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); need_admin(c, u)
    out_ = []
    for r in (((c.state or {}).get(G) or {}).get("requests") or []):
        t = db.get(M.User, r["uid"])
        if t and not t.suspended: out_.append({"user": user_json(t), "note": r.get("note", ""), "at": r.get("at")})
    return out_


class DecideIn(BaseModel): approve: bool

@router.post("/conv/{cid}/requests/{uid}")
def decide_request(cid: str, uid: str, b: DecideIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); need_admin(c, u)
    g = {**((c.state or {}).get(G) or {}), **settings(c)}
    reqs = g.get("requests") or []
    if not any(r.get("uid") == uid for r in reqs): raise HTTPException(404, "No request from that person")
    g["requests"] = [r for r in reqs if r.get("uid") != uid]; save(c, g)
    t = db.get(M.User, uid)
    if b.approve and t and not t.suspended and uid not in c.members:
        st = {k: dict(v) for k, v in (c.state or {}).items()}; st[uid] = {}; c.state = st; c.members = [*c.members, uid]
        changed(db, c, u, f"{u.name} let {t.name.split()[0]} in")
    else: db.commit()
    return out(db, c, u)


# ---------- curated #062: members report a message to the group's admins ----------
# Kept in the group's own state (newest 200), so no new table. Admins see the message and the reason, never who reported.
class GroupReportIn(BaseModel):
    messageId: str = Field(min_length=1, max_length=40); reason: str = Field(pattern="^(spam|abuse|off_topic|other)$")


@router.post("/conv/{cid}/group/reports")
def report_to_admins(cid: str, b: GroupReportIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); m = db.get(M.ChatMsg, b.messageId)
    if not m or m.conv_id != c.id or m.deleted: raise HTTPException(404, "Message not found")
    if m.sender == u.id: raise HTTPException(400, "You can't report your own message")
    g = {**((c.state or {}).get(G) or {})}; reps = list(g.get("reports") or [])
    import hashlib
    who = hashlib.sha256(f"{c.id}:{u.id}".encode()).hexdigest()[:16]
    if any(r["messageId"] == m.id and r["by"] == who for r in reps): return {"ok": True, "duplicate": True}
    reps.append({"id": M.nid("grp"), "messageId": m.id, "reason": b.reason, "by": who, "at": M.now_ms(), "done": None}); g["reports"] = reps[-200:]
    save(c, g); db.commit()
    from .realtime import publish
    publish([i for i in c.members if role(c, i) in ("owner", "admin")], {"type": "conv.updated", "convId": c.id})
    return {"ok": True}


@router.get("/conv/{cid}/group/reports")
def admin_reports(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); need_admin(c, u)
    rows = [r for r in reversed(((c.state or {}).get(G) or {}).get("reports") or []) if not r.get("done")]
    msgs = {m.id: m for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.id.in_([r["messageId"] for r in rows])))} if rows else {}
    out_rows = []
    for r in rows:
        m = msgs.get(r["messageId"])
        out_rows.append({"id": r["id"], "reason": r["reason"], "at": r["at"], "messageId": r["messageId"], "count": sum(1 for x in rows if x["messageId"] == r["messageId"]),
                         "message": None if not m else {"from": m.sender, "text": "" if m.deleted else ("(end-to-end encrypted)" if getattr(m, "enc", None) else m.text[:500]), "at": m.at, "deleted": m.deleted}})
    return {"reports": out_rows}


class ResolveIn(BaseModel): action: str = Field(pattern="^(dismiss|remove)$")


@router.post("/conv/{cid}/group/reports/{rid}/resolve")
def resolve(cid: str, rid: str, b: ResolveIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); need_admin(c, u)
    g = {**((c.state or {}).get(G) or {})}; reps = [dict(x) for x in g.get("reports") or []]  # copies: in-place edits wouldn't be saved
    r = next((x for x in reps if x["id"] == rid), None)
    if not r: raise HTTPException(404, "Report not found")
    for x in reps:  # resolve every open report about the same message at once
        if x["messageId"] == r["messageId"] and not x.get("done"): x["done"] = {"action": b.action, "by": u.id, "at": M.now_ms()}
    g["reports"] = reps; save(c, g)
    if b.action == "remove":
        m = db.get(M.ChatMsg, r["messageId"])
        if m and m.conv_id == c.id and not m.deleted:
            m.deleted, m.text = True, ""
            changed(db, c, u, f"{u.name} (admin) removed a reported message"); return {"ok": True, "removed": True}
    db.commit(); return {"ok": True, "removed": False}
