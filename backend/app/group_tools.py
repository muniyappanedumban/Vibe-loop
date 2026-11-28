"""CAT10K M029 Groups (02801-02900) + M030 Moderation (02901-03000) for Hush group chats (Conv.group).
Groups: description, roles (owner = creator, admins), member labels, announcements-only, shared files, invite links with
expiry/max uses, join approval. Moderation: slow mode, keyword filter, member mute, temporary restriction, moderator notes,
moderation log. Meta in kv ns "group_meta" (key = conv id) — no migration. Sending is enforced via check_send() in routes_chat.send."""
import copy, re, secrets, time
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as CAT
from .security import current_user

router = APIRouter()
G = {"description": 1, "roles": 3, "labels": 4, "announce": 5, "files": 8, "invite": 9, "approval": 10}
MOD = {"slow": 1, "keywords": 2, "mute": 4, "restrict": 5, "notes": 6, "log": 10}
now_ms = lambda: int(time.time() * 1000)
def on(db, mod, area, p=1): return CAT.enabled(CAT.state(db), CAT.item_id(mod, area, p), "hush")
def need(db, mod, area, p=1):
    if not on(db, mod, area, p): raise HTTPException(403, f"Feature {CAT.item_id(mod, area, p)} is turned off")

def meta(db, cid) -> dict:
    r = db.get(M.KV, ("group_meta", cid))
    d = copy.deepcopy(r.value) if r else {}
    for k, v in {"description": "", "admins": [], "labels": {}, "announceOnly": False, "invites": [], "requests": [], "approval": False,
                 "slowSec": 0, "keywords": [], "muted": {}, "restricted": {}, "notes": {}, "log": [], "lastSent": {}}.items(): d.setdefault(k, v)
    return d
def save(db, cid, d): db.merge(M.KV(ns="group_meta", key=cid, value=d))
def group(db, cid, u) -> M.Conv:
    c = db.get(M.Conv, cid)
    if not c or not c.group or u.id not in (c.members or []): raise HTTPException(404, "Group not found")
    return c
def is_admin(c, d, uid): return uid == c.created_by or uid in d["admins"]
def admin_only(c, d, u):
    if not is_admin(c, d, u.id): raise HTTPException(403, "Group admins only")
def log(db, d, actor, action, target=None, detail=""):
    if on(db, 30, MOD["log"]): d["log"] = (d["log"] + [{"at": now_ms(), "by": actor, "action": action, "target": target, "detail": detail[:200]}])[-300:]

def check_send(db, c: M.Conv, u: M.User, text: str | None, encrypted: bool):
    """Called by routes_chat.send for group chats. Raises when the group's rules block this message."""
    if not c.group: return
    r = db.get(M.KV, ("group_meta", c.id))
    if not r: return
    d = meta(db, c.id); admin = is_admin(c, d, u.id); t = now_ms()
    if d["announceOnly"] and not admin and on(db, 29, G["announce"]): raise HTTPException(403, "Only admins can send messages in this group")
    if not admin:
        if (until := d["muted"].get(u.id)) and until > t and on(db, 30, MOD["mute"]): raise HTTPException(403, "You are muted in this group")
        if (until := d["restricted"].get(u.id)) and until > t and on(db, 30, MOD["restrict"]): raise HTTPException(403, "You are temporarily restricted in this group")
        if d["slowSec"] and on(db, 30, MOD["slow"]):
            last = d["lastSent"].get(u.id, 0)
            if t - last < d["slowSec"] * 1000: raise HTTPException(429, f"Slow mode: wait {int((d['slowSec'] * 1000 - (t - last)) / 1000) + 1}s")
            d["lastSent"][u.id] = t; save(db, c.id, d)
    if d["keywords"] and text and not encrypted and on(db, 30, MOD["keywords"]):
        low = text.lower()
        if any(re.search(r"\b" + re.escape(k) + r"\b", low) for k in d["keywords"]): raise HTTPException(400, "This message has a word the group doesn't allow")

def view(db, c, d, u):
    admin = is_admin(c, d, u.id); t = now_ms()
    out = {"id": c.id, "owner": c.created_by, "admins": d["admins"], "description": d["description"], "labels": d["labels"] if on(db, 29, G["labels"]) else {},
           "announceOnly": d["announceOnly"], "approval": d["approval"], "slowSec": d["slowSec"], "youAreAdmin": admin,
           "muted": {k: v for k, v in d["muted"].items() if v > t}, "restricted": {k: v for k, v in d["restricted"].items() if v > t}}
    if admin: out |= {"keywords": d["keywords"], "invites": d["invites"], "requests": d["requests"], "notes": d["notes"] if on(db, 30, MOD["notes"]) else {}}
    return out

@router.get("/groups/{cid}")
def get_group(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); return view(db, c, meta(db, cid), u)

@router.patch("/groups/{cid}")
def patch_group(cid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); d = meta(db, cid); admin_only(c, d, u)
    if "description" in b:
        need(db, 29, G["description"]); v = b["description"]
        if not isinstance(v, str) or len(v) > 500: raise HTTPException(400, "description up to 500 chars")
        d["description"] = v; log(db, d, u.id, "description")
    if "announceOnly" in b: need(db, 29, G["announce"]); d["announceOnly"] = bool(b["announceOnly"]); log(db, d, u.id, "announceOnly", detail=str(d["announceOnly"]))
    if "approval" in b: need(db, 29, G["approval"]); d["approval"] = bool(b["approval"]); log(db, d, u.id, "approval", detail=str(d["approval"]))
    if "slowSec" in b:
        need(db, 30, MOD["slow"])
        if b["slowSec"] not in (0, 10, 30, 60, 300, 900, 3600): raise HTTPException(400, "slowSec 0|10|30|60|300|900|3600")
        d["slowSec"] = b["slowSec"]; log(db, d, u.id, "slowMode", detail=str(d["slowSec"]))
    if "keywords" in b:
        need(db, 30, MOD["keywords"]); v = b["keywords"]
        if not isinstance(v, list) or len(v) > 100: raise HTTPException(400, "up to 100 keywords")
        d["keywords"] = sorted({str(x).strip().lower()[:40] for x in v if str(x).strip()}); log(db, d, u.id, "keywords", detail=f"{len(d['keywords'])} words")
    save(db, cid, d); db.commit(); return view(db, c, d, u)

@router.put("/groups/{cid}/members/{uid}")
def member(cid: str, uid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{"role": "admin"|"member"} (owner only), {"label": str|null}, {"muteMin": int|0}, {"restrictMin": int|0}, {"note": str|null}, {"remove": true}"""
    c = group(db, cid, u); d = meta(db, cid); admin_only(c, d, u)
    if uid not in c.members: raise HTTPException(404, "Not a member")
    if uid == c.created_by and uid != u.id: raise HTTPException(403, "The owner can't be moderated")
    t = now_ms()
    if "role" in b:
        need(db, 29, G["roles"])
        if u.id != c.created_by: raise HTTPException(403, "Only the owner can change roles")
        if b["role"] == "admin": d["admins"] = list(dict.fromkeys(d["admins"] + [uid]))
        elif b["role"] == "member": d["admins"] = [a for a in d["admins"] if a != uid]
        else: raise HTTPException(400, "role admin|member")
        log(db, d, u.id, "role", uid, b["role"])
    if "label" in b:
        need(db, 29, G["labels"]); v = b["label"]
        if v is None: d["labels"].pop(uid, None)
        elif not isinstance(v, str) or len(v) > 24: raise HTTPException(400, "label up to 24 chars")
        else: d["labels"][uid] = v
    for key, field, area in (("muteMin", "muted", "mute"), ("restrictMin", "restricted", "restrict")):
        if key in b:
            need(db, 30, MOD[area]); m = b[key]
            if not isinstance(m, int) or not 0 <= m <= 30 * 24 * 60: raise HTTPException(400, f"{key} 0-43200")
            if m: d[field][uid] = t + m * 60000
            else: d[field].pop(uid, None)
            log(db, d, u.id, field, uid, f"{m} min")
    if "note" in b:
        need(db, 30, MOD["notes"]); v = b["note"]
        if v is None: d["notes"].pop(uid, None)
        elif not isinstance(v, str) or len(v) > 500: raise HTTPException(400, "note up to 500 chars")
        else: d["notes"][uid] = v
    if b.get("remove"):
        need(db, 29, G["roles"])
        if uid == c.created_by: raise HTTPException(400, "The owner can't be removed")
        c.members = [m for m in c.members if m != uid]; st = dict(c.state or {}); st.pop(uid, None); c.state = st
        d["admins"] = [a for a in d["admins"] if a != uid]; log(db, d, u.id, "remove", uid)
    save(db, cid, d); db.commit(); return view(db, c, d, u)

@router.get("/groups/{cid}/files")
def files(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); need(db, 29, G["files"])
    from .routes_media import signed_attachment
    rows = db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.deleted == False, M.ChatMsg.attachment.is_not(None))  # noqa: E712
                      .order_by(M.ChatMsg.at.desc()).limit(200)).all()
    return {"items": [{"messageId": m.id, "sender": m.sender, "at": m.at, "attachment": signed_attachment(m.attachment)} for m in rows if m.kind != "viewonce"]}

@router.post("/groups/{cid}/invites")
def make_invite(cid: str, b: dict = Body(default={}), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); d = meta(db, cid); admin_only(c, d, u); need(db, 29, G["invite"])
    hours, uses = b.get("hours", 24), b.get("maxUses")
    if hours not in (1, 24, 168, 720): raise HTTPException(400, "hours 1|24|168|720")
    if uses is not None and (not isinstance(uses, int) or not 1 <= uses <= 1000): raise HTTPException(400, "maxUses 1-1000")
    inv = {"code": secrets.token_urlsafe(9), "by": u.id, "expires": now_ms() + hours * 3600000, "maxUses": uses, "uses": 0}
    d["invites"] = [i for i in d["invites"] if i["expires"] > now_ms()][-19:] + [inv]; log(db, d, u.id, "invite", detail=f"{hours}h")
    save(db, cid, d); db.commit(); return inv

@router.delete("/groups/{cid}/invites/{code}")
def revoke_invite(cid: str, code: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); d = meta(db, cid); admin_only(c, d, u)
    d["invites"] = [i for i in d["invites"] if i["code"] != code]; log(db, d, u.id, "revokeInvite"); save(db, cid, d); db.commit(); return {"ok": True}

def _add(db, c, uid):
    from .user_app import setting as ua_setting
    if uid in c.members: return
    if len(c.members) + 1 > ua_setting(db, "limits.maxGroupSize", db.get(M.User, c.created_by)): raise HTTPException(400, "Group is full")
    c.members = [*c.members, uid]; st = dict(c.state or {}); st[uid] = {}; c.state = st

@router.post("/groups/join")
def join(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    cid, code = b.get("groupId"), b.get("code")
    if not isinstance(cid, str) or not isinstance(code, str): raise HTTPException(400, "groupId + code")
    need(db, 29, G["invite"])
    c = db.get(M.Conv, cid)
    if not c or not c.group: raise HTTPException(404, "Invite not valid")
    d = meta(db, cid); t = now_ms()
    if u.id in c.members: return {"status": "member"}
    inv = next((i for i in d["invites"] if secrets.compare_digest(i["code"], code)), None)
    if not inv or inv["expires"] <= t or (inv["maxUses"] and inv["uses"] >= inv["maxUses"]): raise HTTPException(403, "Invite not valid")
    inv["uses"] += 1
    if d["approval"] and on(db, 29, G["approval"]):
        if not any(r["user"] == u.id for r in d["requests"]): d["requests"] = (d["requests"] + [{"user": u.id, "at": t}])[-200:]
        save(db, cid, d); db.commit(); return {"status": "requested"}
    _add(db, c, u.id); log(db, d, u.id, "join", u.id, "invite"); save(db, cid, d); db.commit(); return {"status": "joined"}

@router.post("/groups/{cid}/requests/{uid}")
def decide(cid: str, uid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); d = meta(db, cid); admin_only(c, d, u); need(db, 29, G["approval"])
    if not any(r["user"] == uid for r in d["requests"]): raise HTTPException(404, "No such request")
    d["requests"] = [r for r in d["requests"] if r["user"] != uid]
    if b.get("approve"): _add(db, c, uid)
    log(db, d, u.id, "approve" if b.get("approve") else "decline", uid); save(db, cid, d); db.commit(); return view(db, c, d, u)

@router.get("/groups/{cid}/modlog")
def modlog(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); d = meta(db, cid); admin_only(c, d, u); need(db, 30, MOD["log"]); return {"items": list(reversed(d["log"]))}
