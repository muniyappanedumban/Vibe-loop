"""CAT10K M029 Groups (02801-02900) + M030 Moderation (02901-03000) — EXTRAS on top of the existing one group model
(routes_groups.py, HGV2-08: owner/admins, purpose, onlyAdminsPost, approval + requests, add/remove/leave, owner transfer)
and curated slow mode + group reports (PR #428). Nothing here repeats those. Adds: member labels, shared-files list,
keyword filter, timed mute, temporary restriction,
private moderator notes and a moderation log. Extras live in kv ns "group_meta" (no migration)."""
import copy, re, time
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as CAT
from .security import current_user

router = APIRouter()
G = {"labels": 4, "files": 8}  # invite links = routes_qr (HGV2-09 QR/join tokens), not repeated
MOD = {"keywords": 2, "mute": 4, "restrict": 5, "notes": 6, "log": 10}
now_ms = lambda: int(time.time() * 1000)
def on(db, mod, area, p=1): return CAT.enabled(CAT.state(db), CAT.item_id(mod, area, p), "hush")
def need(db, mod, area, p=1):
    if not on(db, mod, area, p): raise HTTPException(403, f"Feature {CAT.item_id(mod, area, p)} is turned off")

def meta(db, cid) -> dict:
    r = db.get(M.KV, ("group_meta", cid)); d = copy.deepcopy(r.value) if r else {}
    for k, v in {"labels": {}, "keywords": [], "muted": {}, "restricted": {}, "notes": {}, "log": []}.items(): d.setdefault(k, v)
    return d
def save(db, cid, d): db.merge(M.KV(ns="group_meta", key=cid, value=d))
def _g(): from . import routes_groups as RG; return RG
def admin(db, cid, u, perm: str | None = None):
    """Owner and admins; with features.groupRoles a member whose role gives `perm` too (group_roles)."""
    RG = _g(); c = RG.group(db, cid, u)
    if perm and RG.role(c, u.id) == "member":
        from .group_roles import may
        if may(db, c, u, perm): return c
    RG.need_admin(c, u); return c
def log(db, d, actor, action, target=None, detail=""):
    if on(db, 30, MOD["log"]): d["log"] = (d["log"] + [{"at": now_ms(), "by": actor, "action": action, "target": target, "detail": detail[:200]}])[-300:]

def check_send(db, c: M.Conv, u: M.User, text: str | None, encrypted: bool, attachment: bool = False):
    """routes_chat.send hook for group chats: timed mute, temporary restriction, keyword filter (plaintext only)."""
    if not c.group or not db.get(M.KV, ("group_meta", c.id)): return
    if _g().role(c, u.id) in ("owner", "admin"): return
    d = meta(db, c.id); t = now_ms()
    if (x := d["muted"].get(u.id)) and x > t and on(db, 30, MOD["mute"]): raise HTTPException(403, "You are muted in this group")
    if (x := d["restricted"].get(u.id)) and x > t and on(db, 30, MOD["restrict"]): raise HTTPException(403, "You are temporarily restricted in this group")
    if d["keywords"] and text and not encrypted and on(db, 30, MOD["keywords"]):
        low = text.lower()
        if any(re.search(r"\b" + re.escape(k) + r"\b", low) for k in d["keywords"]): raise HTTPException(400, "This message has a word the group doesn't allow")
    from .group_roles import check      # R164: roles that limit posting, links and media; links / flood automod with a review queue
    check(db, c, u, text, encrypted, d, attachment)

@router.get("/conv/{cid}/group/extras")
def extras(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_chats import reading
    RG = _g(); c = RG.group(db, cid, u); reading(db, u, c); d = meta(db, cid); t = now_ms(); adm = RG.role(c, u.id) in ("owner", "admin")
    out = {"labels": d["labels"] if on(db, 29, G["labels"]) else {}, "muted": {k: v for k, v in d["muted"].items() if v > t},
           "restricted": {k: v for k, v in d["restricted"].items() if v > t}}
    if adm: out |= {"keywords": d["keywords"], "notes": d["notes"] if on(db, 30, MOD["notes"]) else {}}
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
    RG = _g(); c = admin(db, cid, u, "mute")
    if uid not in c.members: raise HTTPException(404, "Not a member")
    if RG.role(c, uid) == "owner": raise HTTPException(403, "The owner can't be moderated")
    if RG.role(c, u.id) == "member" and RG.role(c, uid) != "member": raise HTTPException(403, "Only the owner or admins can moderate an admin")
    d = meta(db, cid); t = now_ms()
    if "label" in b:
        need(db, 29, G["labels"]); v = b["label"]
        if v is None: d["labels"].pop(uid, None)
        elif not isinstance(v, str) or not 0 < len(v) <= 24: raise HTTPException(400, "A label can be up to 24 characters")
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
        elif not isinstance(v, str) or len(v) > 500: raise HTTPException(400, "A note can be up to 500 characters")
        else: d["notes"][uid] = v
    save(db, cid, d); db.commit(); return extras(cid, u, db)

@router.get("/conv/{cid}/group/files")
def files(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _g().group(db, cid, u); need(db, 29, G["files"])
    from .chat_story_extras import since
    from .routes_chat import live_filter
    from .private_chats import reading; reading(db, u, c)
    from .routes_media import signed_attachment
    # As the chat's own media list: nothing that is opened once (Zaps too), has faded, isn't sent yet, is encrypted, or was hidden by this person. Each of these links opens the file.
    hidden = set(((c.state or {}).get(u.id) or {}).get("hidden") or [])
    rows = db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.deleted == False, M.ChatMsg.attachment.is_not(None), M.ChatMsg.enc.is_(None),  # noqa: E712
                                              M.ChatMsg.kind.not_in(("snap", "viewonce")), live_filter(now_ms()), M.ChatMsg.at >= since(db, c, u.id))
                      .order_by(M.ChatMsg.at.desc()).limit(200)).all()
    return {"items": [{"messageId": m.id, "sender": m.sender, "at": m.at, "attachment": signed_attachment(m.attachment, db=db, viewer=u.id, conv=c)} for m in rows
                      if m.id not in hidden and not (m.attachment or {}).get("viewOnce")]}

@router.get("/conv/{cid}/group/modlog")
def modlog(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    admin(db, cid, u); need(db, 30, MOD["log"]); return {"items": list(reversed(meta(db, cid)["log"]))}
