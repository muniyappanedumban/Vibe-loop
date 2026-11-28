"""CAT10K M029 Groups (02801-02900) + M030 Moderation (02901-03000) — EXTRAS on top of the existing one group model
(routes_groups.py, HGV2-08: owner/admins, purpose, onlyAdminsPost, approval + requests, add/remove/leave, owner transfer)
and curated slow mode + group reports (PR #428). Nothing here repeats those. Adds: member labels, shared-files list,
expiring invite links (joining respects the existing approval queue), keyword filter, timed mute, temporary restriction,
private moderator notes and a moderation log. Extras live in kv ns "group_meta" (no migration)."""
import copy, re, secrets, time
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as CAT
from .security import current_user

router = APIRouter()
G = {"labels": 4, "files": 8, "invite": 9}
MOD = {"keywords": 2, "mute": 4, "restrict": 5, "notes": 6, "log": 10}
now_ms = lambda: int(time.time() * 1000)
def on(db, mod, area, p=1): return CAT.enabled(CAT.state(db), CAT.item_id(mod, area, p), "hush")
def need(db, mod, area, p=1):
    if not on(db, mod, area, p): raise HTTPException(403, f"Feature {CAT.item_id(mod, area, p)} is turned off")

def meta(db, cid) -> dict:
    r = db.get(M.KV, ("group_meta", cid)); d = copy.deepcopy(r.value) if r else {}
    for k, v in {"labels": {}, "invites": [], "keywords": [], "muted": {}, "restricted": {}, "notes": {}, "log": []}.items(): d.setdefault(k, v)
    return d
def save(db, cid, d): db.merge(M.KV(ns="group_meta", key=cid, value=d))
def _g(): from . import routes_groups as RG; return RG
def admin(db, cid, u):
    RG = _g(); c = RG.group(db, cid, u); RG.need_admin(c, u); return c
def log(db, d, actor, action, target=None, detail=""):
    if on(db, 30, MOD["log"]): d["log"] = (d["log"] + [{"at": now_ms(), "by": actor, "action": action, "target": target, "detail": detail[:200]}])[-300:]

def check_send(db, c: M.Conv, u: M.User, text: str | None, encrypted: bool):
    """routes_chat.send hook for group chats: timed mute, temporary restriction, keyword filter (plaintext only)."""
    if not c.group or not db.get(M.KV, ("group_meta", c.id)): return
    if _g().role(c, u.id) in ("owner", "admin"): return
    d = meta(db, c.id); t = now_ms()
    if (x := d["muted"].get(u.id)) and x > t and on(db, 30, MOD["mute"]): raise HTTPException(403, "You are muted in this group")
    if (x := d["restricted"].get(u.id)) and x > t and on(db, 30, MOD["restrict"]): raise HTTPException(403, "You are temporarily restricted in this group")
    if d["keywords"] and text and not encrypted and on(db, 30, MOD["keywords"]):
        low = text.lower()
        if any(re.search(r"\b" + re.escape(k) + r"\b", low) for k in d["keywords"]): raise HTTPException(400, "This message has a word the group doesn't allow")

@router.get("/conv/{cid}/group/extras")
def extras(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    RG = _g(); c = RG.group(db, cid, u); d = meta(db, cid); t = now_ms(); adm = RG.role(c, u.id) in ("owner", "admin")
    out = {"labels": d["labels"] if on(db, 29, G["labels"]) else {}, "muted": {k: v for k, v in d["muted"].items() if v > t},
           "restricted": {k: v for k, v in d["restricted"].items() if v > t}}
    if adm: out |= {"keywords": d["keywords"], "invites": [i for i in d["invites"] if i["expires"] > t], "notes": d["notes"] if on(db, 30, MOD["notes"]) else {}}
    return out

@router.put("/conv/{cid}/group/keywords")
def keywords(cid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    admin(db, cid, u); need(db, 30, MOD["keywords"]); v = b.get("keywords")
    if not isinstance(v, list) or len(v) > 100: raise HTTPException(400, "up to 100 keywords")
    d = meta(db, cid); d["keywords"] = sorted({str(x).strip().lower()[:40] for x in v if str(x).strip()})
    log(db, d, u.id, "keywords", detail=f"{len(d['keywords'])} words"); save(db, cid, d); db.commit(); return {"keywords": d["keywords"]}

@router.put("/conv/{cid}/group/members/{uid}")
def member(cid: str, uid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{"label": str|null}, {"muteMin": int}, {"restrictMin": int}, {"note": str|null} — admins; the owner can't be moderated."""
    RG = _g(); c = admin(db, cid, u)
    if uid not in c.members: raise HTTPException(404, "Not a member")
    if RG.role(c, uid) == "owner": raise HTTPException(403, "The owner can't be moderated")
    d = meta(db, cid); t = now_ms()
    if "label" in b:
        need(db, 29, G["labels"]); v = b["label"]
        if v is None: d["labels"].pop(uid, None)
        elif not isinstance(v, str) or not 0 < len(v) <= 24: raise HTTPException(400, "label up to 24 chars")
        else: d["labels"][uid] = v
    for key, field, area in (("muteMin", "muted", "mute"), ("restrictMin", "restricted", "restrict")):
        if key in b:
            need(db, 30, MOD[area]); m = b[key]
            if not isinstance(m, int) or not 0 <= m <= 43200: raise HTTPException(400, f"{key} 0-43200")
            if m: d[field][uid] = t + m * 60000
            else: d[field].pop(uid, None)
            log(db, d, u.id, field, uid, f"{m} min")
    if "note" in b:
        need(db, 30, MOD["notes"]); v = b["note"]
        if v is None: d["notes"].pop(uid, None)
        elif not isinstance(v, str) or len(v) > 500: raise HTTPException(400, "note up to 500 chars")
        else: d["notes"][uid] = v
    save(db, cid, d); db.commit(); return extras(cid, u, db)

@router.get("/conv/{cid}/group/files")
def files(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _g().group(db, cid, u); need(db, 29, G["files"])
    from .routes_media import signed_attachment
    rows = db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.deleted == False, M.ChatMsg.attachment.is_not(None))  # noqa: E712
                      .order_by(M.ChatMsg.at.desc()).limit(200)).all()
    return {"items": [{"messageId": m.id, "sender": m.sender, "at": m.at, "attachment": signed_attachment(m.attachment)} for m in rows if m.kind != "viewonce"]}

@router.post("/conv/{cid}/group/invites")
def make_invite(cid: str, b: dict = Body(default={}), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    admin(db, cid, u); need(db, 29, G["invite"]); hours, uses = b.get("hours", 24), b.get("maxUses")
    if hours not in (1, 24, 168, 720): raise HTTPException(400, "hours 1|24|168|720")
    if uses is not None and (not isinstance(uses, int) or not 1 <= uses <= 1000): raise HTTPException(400, "maxUses 1-1000")
    d = meta(db, cid); inv = {"code": secrets.token_urlsafe(9), "by": u.id, "expires": now_ms() + hours * 3600000, "maxUses": uses, "uses": 0}
    d["invites"] = [i for i in d["invites"] if i["expires"] > now_ms()][-19:] + [inv]; log(db, d, u.id, "invite", detail=f"{hours}h")
    save(db, cid, d); db.commit(); return inv

@router.delete("/conv/{cid}/group/invites/{code}")
def revoke_invite(cid: str, code: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    admin(db, cid, u); d = meta(db, cid); d["invites"] = [i for i in d["invites"] if i["code"] != code]
    log(db, d, u.id, "revokeInvite"); save(db, cid, d); db.commit(); return {"ok": True}

@router.post("/groups/join")
def join(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Join with an invite code. With the group's approval switch on, this files a request in the existing approval queue."""
    need(db, 29, G["invite"]); cid, code = b.get("groupId"), b.get("code")
    if not isinstance(cid, str) or not isinstance(code, str): raise HTTPException(400, "groupId + code")
    c = db.get(M.Conv, cid)
    if not c or not c.group: raise HTTPException(404, "Invite not valid")
    if u.id in c.members: return {"status": "member"}
    d = meta(db, cid); t = now_ms()
    inv = next((i for i in d["invites"] if secrets.compare_digest(i["code"], code)), None)
    if not inv or inv["expires"] <= t or (inv["maxUses"] and inv["uses"] >= inv["maxUses"]): raise HTTPException(403, "Invite not valid")
    RG = _g(); g = {**((c.state or {}).get(RG.G) or {}), **RG.settings(c)}; inv["uses"] += 1
    if g["approval"]:
        reqs = g.get("requests") or []
        if not any(r.get("uid") == u.id for r in reqs): g["requests"] = (reqs + [{"uid": u.id, "by": inv["by"], "at": t, "via": "invite"}])[-200:]; RG.save(c, g)
        log(db, d, u.id, "joinRequest", u.id); save(db, cid, d); db.commit(); return {"status": "requested"}
    from .user_app import setting as ua_setting
    if len(c.members) + 1 > ua_setting(db, "limits.maxGroupSize", u): raise HTTPException(400, "Group is full")
    st = {k: dict(v) for k, v in (c.state or {}).items()}; st[u.id] = {}; c.state = st; c.members = [*c.members, u.id]
    log(db, d, u.id, "join", u.id, "invite"); save(db, cid, d); RG.changed(db, c, u, f"{u.name} joined with an invite link"); return {"status": "joined"}

@router.get("/conv/{cid}/group/modlog")
def modlog(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    admin(db, cid, u); need(db, 30, MOD["log"]); return {"items": list(reversed(meta(db, cid)["log"]))}
