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
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Literal
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .v2common import user_json, are_friends, can_message, chat_notice, prof
from .routes_chat import get_conv, add_message, publish_msg, conv_json

router = APIRouter()
G = "_g"


def settings(c: M.Conv) -> dict:
    g = dict((c.state or {}).get(G) or {})
    owner = g.get("owner") or (c.created_by if c.created_by in c.members else (c.members[0] if c.members else None))
    admins = [a for a in (g.get("admins") or []) if a in c.members and a != owner]
    return {"owner": owner, "admins": admins, "photo": g.get("photo"), "photoBy": g.get("photoBy"), "purpose": g.get("purpose", ""),
            "onlyAdminsPost": bool(g.get("onlyAdminsPost")), "approval": bool(g.get("approval")), "townId": g.get("townId"),
            "slowModeSec": int(g.get("slowModeSec") or 0), "rules": g.get("rules", ""),
            "onlyAdminsMedia": bool(g.get("onlyAdminsMedia")), "allowDownload": g.get("allowDownload") is not False,
            "posters": [a for a in (g.get("posters") or []) if a in c.members], "adders": [a for a in (g.get("adders") or []) if a in c.members], "noViewOnce": bool(g.get("noViewOnce"))}   # group_perms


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


def closed(c: M.Conv) -> bool:
    """HGV2-12 Wrapup: a temporary group is closed once its end time passes or an admin finishes it."""
    g = ((c.state or {}).get(G) or {})
    return bool(g.get("closedAt") or (g.get("endsAt") and M.now_ms() >= g["endsAt"]))


def can_post(c: M.Conv, uid: str, db: Session | None = None) -> bool:
    """Used by send paths: with onlyAdminsPost on, members read but don't post. Nobody posts in a closed group. With `db`: people the admins picked
    post too (features.groupPermissions)."""
    if c.group and closed(c): return False
    if not c.group or role(c, uid) in ("owner", "admin"): return True
    g = settings(c); return not g["onlyAdminsPost"] or (db is not None and uid in g["posters"] and perms_on(db, uid))


def perms_on(db: Session, uid: str) -> bool:
    from .realtime import feature
    return bool(feature(db, db.get(M.User, uid), "groupPermissions"))


def can_add(db: Session, c: M.Conv, uid: str) -> bool:
    if role(c, uid) in ("owner", "admin"): return True
    g = settings(c); return uid in c.members and (not g["approval"] or (uid in g["adders"] and perms_on(db, uid)))


def once_ok(db: Session, c: M.Conv, uid: str) -> bool:
    """The group's admins may leave view-once messages and Quick Looks out of their group."""
    return not (c.group and settings(c)["noViewOnce"] and perms_on(db, uid))


def need_media(db: Session, c: M.Conv, u: M.User, att) -> None:
    """Team space (R132 screen 55): "only captains can share" photos and videos. Asked by the one writer of messages (add_message), so also for a
    forwarded one. In an end-to-end encrypted group the server can't see what a message holds: there the app keeps the rule."""
    if not c.group or not isinstance(att, dict) or not settings(c)["onlyAdminsMedia"] or role(c, u.id) in ("owner", "admin"): return
    if att.get("kind") not in ("image", "video") and not str(att.get("mime") or "").startswith(("image/", "video/")): return
    from .realtime import feature
    if feature(db, u, "teamSpaces"): raise HTTPException(403, "Only captains can share photos and videos in this team")


SLOW = (0, 10, 30, 60, 300, 900)  # curated #063 slow mode choices (seconds)


def slow_wait(db: Session, c: M.Conv, uid: str) -> int:
    """Seconds this member must still wait before posting again (0 = may post). Admins are never slowed."""
    sec = settings(c)["slowModeSec"] if c.group else 0
    if not sec or role(c, uid) in ("owner", "admin"): return 0
    last = db.scalar(select(func.max(M.ChatMsg.at)).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.sender == uid, M.ChatMsg.kind != "system", M.ChatMsg.at <= M.now_ms()))  # scheduled (future) messages don't count
    return max(0, int((last + sec * 1000 - M.now_ms() + 999) // 1000)) if last else 0


def out(db: Session, c: M.Conv, u: M.User) -> dict:
    g = settings(c); town = db.get(M.Town, g["townId"]) if g["townId"] else None
    return {**conv_json(db, c, u), "group": True, "myRole": role(c, u.id), "visibility": c.visibility, "category": c.category, "owner": g["owner"], "admins": g["admins"], "photo": g["photo"], "photoView": __import__("app.media_links", fromlist=["link"]).link(db, g["photo"], g["photoBy"]) if g["photoBy"] in c.members else g["photo"],
            "purpose": g["purpose"], "onlyAdminsPost": g["onlyAdminsPost"], "approval": g["approval"], "slowModeSec": g["slowModeSec"], "rules": g["rules"],
            "slowWaitSec": slow_wait(db, c, u.id), "ownerOffer": o if (o := offer(c)) and u.id in (o["to"], o["by"]) else None, "onlyAdminsMedia": g["onlyAdminsMedia"], "allowDownload": g["allowDownload"],
            "openReports": len([r for r in ((c.state or {}).get(G) or {}).get("reports") or [] if not r.get("done")]) if role(c, u.id) in ("owner", "admin") else 0,
            "roles": {i: role(c, i) for i in c.members}, "canPost": can_post(c, u.id, db), "canAdd": can_add(db, c, u.id), "viewOnce": once_ok(db, c, u.id),
            **({"posters": g["posters"], "adders": g["adders"]} if role(c, u.id) in ("owner", "admin") and perms_on(db, u.id) else {}),
            "theme": ((c.state or {}).get(G) or {}).get("theme"),      # R167.14 VibeRooms: the theme's id (vibe_rooms)
            "parent": parent_of(c), "rooms": len(((c.state or {}).get(G) or {}).get("rooms") or []),
            "community": {"id": town.id, "name": town.name} if town and not town.suspended else None,
            "requests": len(((c.state or {}).get(G) or {}).get("requests") or []) if role(c, u.id) in ("owner", "admin") else 0,
            "endsAt": ((c.state or {}).get(G) or {}).get("endsAt"), "closedAt": ((c.state or {}).get(G) or {}).get("closedAt"), "closed": closed(c),
            "historyDays": __import__("app.routes_retention", fromlist=["days"]).days(db, "tempGroupsDays")}      # 0: the messages of a wrapped-up group are kept


def changed(db: Session, c: M.Conv, u: M.User, text: str):
    m = add_message(db, c, u, "system", text); db.commit(); publish_msg(db, c, m)
    from .realtime import publish
    publish(c.members, {"type": "conv.updated", "convId": c.id})


@router.get("/conv/{cid}/group")
def get_group(cid: str, memberLimit: int | None = Query(None, ge=1, le=200), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """?memberLimit (membersTable on, R164): at most that many members with memberCount, and the roles of those and of every admin; the rest from GET /conv/{id}/members?cards=1."""
    from .conv_members import table_on
    if memberLimit and table_on(db, u): db.info["vl_member_cap"] = memberLimit
    r = out(db, group(db, cid, u), u)
    if db.info.get("vl_member_cap"):
        keep = {m["id"] for m in r["members"]} | {u.id, r["owner"], *r["admins"]}; r["roles"] = {i: v for i, v in r["roles"].items() if i in keep}
    return r


class GroupPatch(BaseModel):
    kind: Literal["", "family", "team", "brand", "support", "college"] | None = None      # what the group is (group_kinds.py, OFF); "" takes it off
    title: str | None = Field(default=None, min_length=1, max_length=80); photo: str | None = Field(default=None, max_length=300)
    purpose: str | None = Field(default=None, max_length=300); onlyAdminsPost: bool | None = None; approval: bool | None = None
    slowModeSec: int | None = None
    onlyAdminsMedia: bool | None = None; allowDownload: bool | None = None   # team space (features.teamSpaces, OFF). allowDownload: the app hides Save; it can't stop a screenshot
    rules: str | None = Field(default=None, max_length=1000)  # curated #064: house rules shown to newcomers
    posters: list[str] | None = Field(default=None, max_length=1024); adders: list[str] | None = Field(default=None, max_length=1024); viewOnce: bool | None = None   # group_perms: picked people; view once on or off here

@router.patch("/conv/{cid}/group")
def patch_group(cid: str, b: GroupPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); need_admin(c, u); d = b.model_dump(exclude_unset=True)
    from .media_links import plain
    if d.get("photo"): d["photo"] = plain(d["photo"])
    if {"onlyAdminsMedia", "allowDownload"} & set(d):
        from .realtime import feature
        if not feature(db, u, "teamSpaces"): raise HTTPException(403, "Team spaces are switched off")
    if d.get("kind"):
        from .group_kinds import on as kinds_on
        if not kinds_on(db, u): raise HTTPException(403, "Not enabled")
    if d.get("posters") or d.get("adders") or d.get("viewOnce") is False:      # taking them back always works
        if not perms_on(db, u.id): raise HTTPException(403, "Not enabled")
    for k in ("posters", "adders"):
        if k in d:
            d[k] = list(dict.fromkeys(d[k] or []))
            if any(i not in c.members for i in d[k]): raise HTTPException(400, "Pick people who are in the group")
    if (vo := d.pop("viewOnce", None)) is not None: d["noViewOnce"] = not vo
    if "slowModeSec" in d and d["slowModeSec"] not in SLOW: raise HTTPException(400, f"Slow mode must be one of {', '.join(map(str, SLOW))} seconds")
    # An outside address would tell its server who opens the group, and when. One saved before this rule may stay as it is.
    if d.get("photo") and not d["photo"].startswith("/media/") and d["photo"] != ((c.state or {}).get(G) or {}).get("photo"): raise HTTPException(400, "Photo must be an uploaded image")
    if (d.get("photo") or "").startswith("/media/"):
        from .routes_uploads import media_for
        mf = media_for(db, d["photo"].split("?")[0])
        if not mf or mf.kind != "image" or (mf.owner_id != u.id and not mf.public) or mf.view_once or "?" in d["photo"]: raise HTTPException(400, "Use a picture you uploaded yourself")
    if "photo" in d: d["photoBy"] = u.id if d.get("photo") else None      # who set it: its link is signed only for that person's own file
    g = {**((c.state or {}).get(G) or {}), **settings(c)}
    if "title" in d: c.title = " ".join((d.pop("title") or "").split()) or c.title
    g.update({k: v for k, v in d.items()}); save(c, g)
    changed(db, c, u, f"{u.name} updated the group settings"); return out(db, c, u)


class AddIn(BaseModel): ids: list[str] = Field(min_length=1, max_length=256)

@router.post("/conv/{cid}/members")
def add_members(cid: str, b: AddIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u)
    if closed(c): raise HTTPException(409, "This group has been wrapped up")
    if not can_add(db, c, u.id): need_admin(c, u)
    ids = [i for i in dict.fromkeys(b.ids) if i not in c.members and len(i) <= 40]
    from .public_groups import banned
    if any(banned(db, c.id, i) for i in ids): raise HTTPException(403, "Someone you picked was removed from this group by its admins")   # R44 bans
    if any(not may_join(db, c, i) for i in ids): raise HTTPException(400, "Add them to the group first")
    if not ids: raise HTTPException(400, "They're already in the group")
    from .user_app import setting as ua_setting
    if len(c.members) + len(ids) > (mx := ua_setting(db, "limits.maxGroupSize", u)): raise HTTPException(400, f"Groups can have at most {mx} people")
    if parent_of(c) and (rm := int(ua_setting(db, "limits.roomMembersMax", u) or 0)) and len(c.members) + len(ids) > rm: raise HTTPException(400, f"A room can have at most {rm} people")   # gap register: room quota (0 = only the group size)
    users = [db.get(M.User, i) for i in ids]
    if any(x is None or x.suspended for x in users): raise HTTPException(404, "Unknown member")
    st = {k: dict(v) for k, v in (c.state or {}).items()}
    from .v2common import blocked_between
    for t in users:
        can_message(db, u, t)
        if any(blocked_between(db, t.id, m) for m in c.members): raise HTTPException(403, f"{t.handle} can't be added to this group")   # sweep 4: never into a chat with someone who blocked them, or whom they blocked
        if prof(t)["who_can_message"] == "friends" and not are_friends(db, u.id, t.id): raise HTTPException(403, f"{t.handle} only accepts messages from friends")
        from .group_perms import adding
        st[t.id] = {"request": adding(db, u, t) or not are_friends(db, u.id, t.id)}      # their own choice (Who can add me to groups)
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
    for k in ("admins", "posters", "adders"): g[k] = [a for a in g[k] if a != uid]
    if g["owner"] == uid:
        rest = [i for i in c.members if i != uid]
        g["owner"] = next((a for a in g["admins"] if a in rest), rest[0] if rest else None)
        g["admins"] = [a for a in g["admins"] if a != g["owner"]]
    st = {k: dict(v) for k, v in (c.state or {}).items() if k != uid}; st[G] = g
    c.state = st; c.members = [i for i in c.members if i != uid]
    db = Session.object_session(c)
    if db:
        from .group_calls import left_group
        left_group(db, c.id, uid)      # V2 audit B/15: out of the group is out of its live call
        from .chat_games import left_chat
        left_chat(db, c.id, uid)       # and out of its games, with everything of theirs in them
    for rid in (g.get("rooms") or []):  # HGV2-11: leaving a group also leaves its rooms
        r = db.get(M.Conv, rid) if db else None
        if r and uid in r.members: _drop(r, uid)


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
def transfer(cid: str, b: OwnerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db), authorization: str = Header(default=""), x_step_up: str = Header(default="")):
    c = group(db, cid, u)
    if role(c, u.id) != "owner": raise HTTPException(403, "Only the owner can hand over the group")
    if b.uid not in c.members or b.uid == u.id: raise HTTPException(400, "Pick another member")
    from .realtime import feature
    if feature(db, u, "groupOwnerAccept"):      # audit B/16: the owner proves who they are, and nothing changes until the new owner says yes
        from .stepup import require_step_up
        require_step_up("owner_transfer")(authorization, x_step_up, u, db)
        c = _held(db, c); g = {**((c.state or {}).get(G) or {}), **settings(c)}
        if g["owner"] != u.id or b.uid not in c.members: raise HTTPException(409, "The group changed. Please look again")
        g["ownerOffer"] = {"to": b.uid, "by": u.id, "until": M.now_ms() + OFFER_MS}; save(c, g)
        chat_notice(db, b.uid, "system", "You were asked to own a group", "Open the group to accept or say no.", "GroupInfo", {"id": c.id}); db.commit()
        return {**out(db, c, u), "pending": True}
    return _hand_over(db, c, u, u.id, b.uid)


OFFER_MS = 7 * 86_400_000

def _held(db: Session, c: M.Conv) -> M.Conv: return db.get(M.Conv, c.id, with_for_update=True, populate_existing=True)

def offer(c: M.Conv) -> dict | None:
    """The open offer to own this group: gone when it ended, when its maker is no longer the owner, or when the person asked left."""
    o = ((c.state or {}).get(G) or {}).get("ownerOffer")
    return o if isinstance(o, dict) and o["until"] > M.now_ms() and o["by"] == settings(c)["owner"] and o["to"] in c.members else None


def _hand_over(db: Session, c: M.Conv, u: M.User, old: str, new: str) -> dict:
    g = {**((c.state or {}).get(G) or {}), **settings(c)}; g.pop("ownerOffer", None)
    g["owner"] = new; g["admins"] = [a for a in g["admins"] if a != new] + [old]; save(c, g)
    t = db.get(M.User, new); changed(db, c, u, f"{t.name.split()[0] if t else 'A member'} now owns the group"); return out(db, c, u)


class OfferIn(BaseModel): accept: bool

@router.post("/conv/{cid}/owner/answer")
def answer_offer(cid: str, b: OfferIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The person asked accepts or says no; the owner can take the offer back (accept: false)."""
    c = _held(db, group(db, cid, u)); o = offer(c)
    if not o or u.id not in ((o["to"],) if b.accept else (o["to"], o["by"])): raise HTTPException(404, "There is no open offer for you")
    if b.accept: return _hand_over(db, c, u, o["by"], o["to"])
    g = {**((c.state or {}).get(G) or {})}; g.pop("ownerOffer", None); save(c, g); db.commit(); return out(db, c, u)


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


# HGV2-12 Wrapup: temporary groups. Set an end time, or finish now. Closing stops messages and joins, turns off the
# group's QR codes and admission codes, and keeps the history readable. The owner can reopen.
class WrapIn(BaseModel): endsAt: int | None = None

@router.put("/conv/{cid}/wrapup")
def set_end(cid: str, b: WrapIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); need_admin(c, u)
    if b.endsAt is not None and not (M.now_ms() < b.endsAt <= M.now_ms() + 365 * 86_400_000): raise HTTPException(400, "End time must be in the next year")
    g = {**((c.state or {}).get(G) or {}), **settings(c), "endsAt": b.endsAt}; save(c, g)
    changed(db, c, u, f"{u.name} set this group to wrap up" if b.endsAt else f"{u.name} removed the wrap-up time"); return out(db, c, u)


def _revoke_invites(db: Session, c: M.Conv):
    try:
        from .routes_qr import QrToken
        from sqlalchemy import update as _upd
        db.execute(_upd(QrToken).where(QrToken.target_kind == "group", QrToken.target_id == c.id, QrToken.revoked_at.is_(None)).values(revoked_at=M.now_ms()))
    except ImportError: pass
    from sqlalchemy import select as _sel
    for r in db.scalars(_sel(M.KV).where(M.KV.ns == "scoped_code", M.KV.value["target"].as_string() == c.id)):      # sweep 4: this group's codes only, never the whole namespace
        v = r.value or {}
        if v.get("scope") == "group_admission" and v.get("target") == c.id and not v.get("revoked"): r.value = {**v, "revoked": True}


@router.post("/conv/{cid}/close")
def close_now(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u); need_admin(c, u)
    if closed(c): raise HTTPException(409, "Already wrapped up")
    g = {**((c.state or {}).get(G) or {}), **settings(c), "closedAt": M.now_ms(), "requests": []}; save(c, g); _revoke_invites(db, c)
    from .security import audit
    audit(db, u.handle, "group.close", c.id)
    m = add_message(db, c, u, "system", f"{u.name} wrapped up this group — no new messages or members")
    db.commit(); publish_msg(db, c, m)
    from .realtime import publish
    publish(c.members, {"type": "conv.updated", "convId": c.id}); return out(db, c, u)


@router.post("/conv/{cid}/reopen")
def reopen(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = group(db, cid, u)
    if role(c, u.id) != "owner": raise HTTPException(403, "Only the owner can reopen the group")
    g = {**((c.state or {}).get(G) or {}), **settings(c), "closedAt": None, "endsAt": None}; save(c, g)
    changed(db, c, u, f"{u.name} reopened the group"); return out(db, c, u)
# HGV2-05 scoped six-digit codes (task 01's stepup.py): "group_admission" — an admin reads a code out (or texts it);
# the person enters it with the group id from the invite. Redeeming adds them, under the same rules as a QR join.
def _can_issue_admission(db: Session, u: M.User, cid: str) -> bool:
    c = db.get(M.Conv, cid)
    return bool(c and c.group and role(c, u.id) in ("owner", "admin"))


def _admit(db: Session, u: M.User, cid: str) -> dict:
    from .v2common import blocked_between
    from .user_app import setting as ua_setting
    c = db.get(M.Conv, cid)
    if not c or not c.group or not c.members: raise HTTPException(410, "This group is no longer available")
    if u.id in c.members: raise HTTPException(409, "Already a member")
    if closed(c): raise HTTPException(409, "This group has been wrapped up")             # sweep 4: an ended group takes nobody in
    from .public_groups import banned
    if banned(db, c.id, u.id): raise HTTPException(403, "You can't join this group")      # R44 bans: an admission code doesn't undo a ban
    need_parent(db, c, u.id)
    if any(blocked_between(db, u.id, m) for m in c.members): raise HTTPException(403, "You can't join this group")
    if len(c.members) + 1 > ua_setting(db, "limits.maxGroupSize", u): raise HTTPException(409, "This group is full")
    st = {k: dict(v) for k, v in (c.state or {}).items()}; st[u.id] = {}; c.state = st; c.members = [*c.members, u.id]
    from .join_alerts import came; came(db, c, u)
    add_message(db, c, u, "system", f"{u.name} joined with a code")
    db.flush()
    from .realtime import publish
    publish(c.members, {"type": "conv.updated", "convId": c.id})
    return {"convId": c.id, "title": c.title}


try:
    from . import stepup as _stepup
    _stepup.register_scope("group_admission", _can_issue_admission, _admit)
except ImportError:  # stepup not on this build yet
    pass


# HGV2-11 Rooms: a group can hold rooms — each room is itself a group chat (same model, same roles and settings) whose
# members must be members of the parent group. Rooms are listed in the parent's settings; a room points to its parent.
# Leaving or being removed from the parent removes you from every room in it (live revoke).
class RoomIn(BaseModel):
    title: str = Field(default="", max_length=80); members: list[str] = Field(default_factory=list, max_length=1024)   # R61: a room without a name is named for you
    onlyAdminsPost: bool = False


def rooms_max(db: Session, u: M.User) -> int:
    """Gap register (owner OK all, 15 Dec): rooms per group is an admin setting; 50 as before."""
    from .user_app import setting as ua_setting
    return int(ua_setting(db, "limits.groupRoomsMax", u) or 50)


def parent_of(c: M.Conv) -> str | None: return ((c.state or {}).get(G) or {}).get("parent")


def may_join(db: Session, c: M.Conv, uid: str) -> bool:
    """Every way into a group asks this. Nobody the admins banned (R44: QR codes, invites, lead forms, requests, codes alike); a room takes
    only members of its group; if that group is gone, nobody new."""
    from .public_groups import banned
    if banned(db, c.id, uid): return False
    pid = parent_of(c)
    if not pid: return True
    p = db.get(M.Conv, pid); return bool(p and uid in p.members)


def need_parent(db: Session, c: M.Conv, uid: str):
    from .public_groups import banned
    if banned(db, c.id, uid): raise HTTPException(403, "You can't join this group")
    if not may_join(db, c, uid): raise HTTPException(403, "This room is only for members of its group. Join the group first.")


@router.post("/conv/{cid}/rooms")
def create_room(cid: str, b: RoomIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = group(db, cid, u); need_admin(p, u)
    if parent_of(p): raise HTTPException(400, "Rooms can't hold rooms")
    pg = {**((p.state or {}).get(G) or {}), **settings(p)}
    if len(pg.get("rooms") or []) >= (rmx := rooms_max(db, u)): raise HTTPException(400, f"A group can have up to {rmx} rooms")
    ids = [i for i in dict.fromkeys(b.members) if i != u.id]
    if any(i not in p.members for i in ids): raise HTTPException(400, "Everyone in a room must be in the group")
    from .group_perms import wants_asking
    r = M.Conv(title=(" ".join(b.title.split()) or "Room")[:80], group=True, members=[u.id, *ids], created_by=u.id,
               state={u.id: {}, **{i: ({"request": True} if wants_asking(db.get(M.User, i)) else {}) for i in ids}, G: {"owner": u.id, "admins": [a for a in pg["admins"] + [pg["owner"]] if a in ids],
                                                            "parent": p.id, "onlyAdminsPost": b.onlyAdminsPost}})
    db.add(r); db.flush()
    pg["rooms"] = [*(pg.get("rooms") or []), r.id]; save(p, pg)
    changed(db, p, u, f"{u.name} made the room {r.title}"); return out(db, r, u)


# audit B/13 (features.roomTemplates OFF): several rooms at once. (name, only admins post). Members join the rooms they want, as today.
ROOM_TEMPLATES = {"class": (("Announcements", True), ("Homework", False), ("Doubts", False)), "club": (("Announcements", True), ("Practice", False), ("Matches", False), ("Photos", False)),
                  "event": (("Announcements", True), ("Planning", False), ("Travel", False)), "work": (("Announcements", True), ("Tasks", False), ("Help", False))}

class TemplateIn(BaseModel): template: Literal["class", "club", "event", "work"]

@router.post("/conv/{cid}/rooms/template")
def rooms_from_template(cid: str, b: TemplateIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "roomTemplates"): raise HTTPException(404, "Not found")
    p = group(db, cid, u); need_admin(p, u)
    if parent_of(p): raise HTTPException(400, "Rooms can't hold rooms")
    p = _held(db, p); pg = {**((p.state or {}).get(G) or {}), **settings(p)}; have = list(pg.get("rooms") or [])
    names = {r.title for r in db.scalars(select(M.Conv).where(M.Conv.id.in_(have or [""])))}
    todo = [x for x in ROOM_TEMPLATES[b.template] if x[0] not in names]      # a second tap makes nothing twice
    if len(have) + len(todo) > (rmx := rooms_max(db, u)): raise HTTPException(400, f"A group can have up to {rmx} rooms")
    made = [M.Conv(title=n, group=True, members=[u.id], created_by=u.id, state={u.id: {}, G: {"owner": u.id, "admins": [], "parent": p.id, "onlyAdminsPost": only}}) for n, only in todo]
    if made:
        db.add_all(made); db.flush(); pg["rooms"] = [*have, *(r.id for r in made)]; save(p, pg)
        changed(db, p, u, f"{u.name} made the rooms {', '.join(r.title for r in made)}")
    return {"rooms": [{"id": r.id, "title": r.title} for r in made]}


@router.get("/conv/{cid}/rooms")
def list_rooms(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = group(db, cid, u); adm = role(p, u.id) in ("owner", "admin")
    rows = []
    for rid in (((p.state or {}).get(G) or {}).get("rooms") or []):
        r = db.get(M.Conv, rid)
        if not r: continue
        if u.id in r.members or adm: rows.append({"id": r.id, "title": r.title, "members": len(r.members), "joined": u.id in r.members, "myRole": role(r, u.id)})
        if adm: rows[-1]["outsiders"] = [i for i in r.members if i not in p.members]   # got in before may_join existed: shown to group admins, not removed
    if adm:
        ids = {i for x in rows for i in x["outsiders"]}
        who = {t.id: user_json(t) for t in db.scalars(select(M.User).where(M.User.id.in_(ids)))} if ids else {}
        for x in rows: x["outsiders"] = [who[i] for i in x["outsiders"] if i in who]
    return rows


@router.post("/conv/{cid}/rooms/{rid}/join")
def join_room(cid: str, rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Group admins can step into any room of their group (to moderate); others are added by a room admin."""
    p = group(db, cid, u); r = db.get(M.Conv, rid)
    if not r or parent_of(r) != p.id: raise HTTPException(404, "Room not found")
    if role(p, u.id) not in ("owner", "admin"): raise HTTPException(403, "Ask a room admin to add you")
    if u.id not in r.members:
        st = {k: dict(v) for k, v in (r.state or {}).items()}; st[u.id] = {}; r.state = st; r.members = [*r.members, u.id]
        changed(db, r, u, f"{u.name} (group admin) joined")
    return out(db, r, u)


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
    if b.approve and not may_join(db, c, uid): raise HTTPException(403, "Add them to the group first")
    from .public_groups import banned
    if b.approve and banned(db, c.id, uid): raise HTTPException(403, "That person was removed from this group by its admins")
    if b.approve and closed(c): raise HTTPException(409, "This group has been wrapped up")
    from .v2common import blocked_between
    if b.approve and any(blocked_between(db, uid, m) for m in c.members): raise HTTPException(403, "They can't join this group")   # a block made after the request
    from .user_app import setting as ua_setting
    if b.approve and uid not in c.members and len(c.members) + 1 > ua_setting(db, "limits.maxGroupSize", u): raise HTTPException(409, "This group is full")
    g["requests"] = [r for r in reqs if r.get("uid") != uid]; save(c, g)
    t = db.get(M.User, uid)
    from .leaving import gone_for
    if b.approve and not gone_for(u, t) and uid not in c.members:
        st = {k: dict(v) for k, v in (c.state or {}).items()}; st[uid] = {}; c.state = st; c.members = [*c.members, uid]
        changed(db, c, u, f"{u.name} let {t.name.split()[0]} in")
    else: db.commit()
    return out(db, c, u)


# Speak Up report target (#386 registry): "group" covers Hush groups and their rooms (a room is a group conv).
# visible() is the IDOR guard — only members can report; remove closes the group (Wrapup closedAt), so it goes read-only.
def _report_info(db: Session, cid: str):
    c = db.get(M.Conv, cid)
    return {"label": c.title or "Group", "userId": settings(c)["owner"]} if c and c.group else None

def _report_visible(db: Session, u: M.User, cid: str) -> bool:
    c = db.get(M.Conv, cid); return bool(c and c.group and u.id in (c.members or []))

def _report_remove(db: Session, cid: str):
    c = db.get(M.Conv, cid)
    if not c or not c.group: return None
    g = dict((c.state or {}).get(G) or {}); g["closedAt"] = M.now_ms(); save(c, g); return f"closed group:{cid}"

try:
    from .routes_speakup import register_target
    register_target("group", info=_report_info, visible=_report_visible, remove=_report_remove)
except ImportError:  # registry not merged yet (#386)
    pass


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
    from .private_chats import reading
    c = group(db, cid, u); need_admin(c, u); reading(db, u, c)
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
            m.deleted, m.text, m.poll, m.ref, m.enc, m.meta = True, "", None, None, None, None      # as when its sender takes it back
            from .taken_back import take_back; take_back(db, c.id, [m.attachment])
            changed(db, c, u, f"{u.name} (admin) removed a reported message"); publish_msg(db, c, m, "message.updated"); return {"ok": True, "removed": True}
    db.commit(); return {"ok": True, "removed": False}


# R164 L1286 Guest Window (features.guestWindow, OFF): an admin lets somebody into a group for a while (15 minutes to 7 days). The guest is a
# member with an end time (state[uid].guestUntil); with every rule of adding a member (blocks, "who can message", bans, size, rooms). From the
# end time on the group is gone for them (routes_chat.get_conv asks), and the next look takes them out, with a system message.
from .config_resolver import BASE as _GB  # noqa: E402
from .feature_registry import META as _GM  # noqa: E402
_GB["features"].setdefault("guestWindow", False); _GM["guestWindow"] = ("hush", "vibeloop2", "normal", [])


class GuestIn(BaseModel): uid: str = Field(min_length=1, max_length=40); minutes: int = Field(ge=15, le=7 * 24 * 60)


@router.post("/conv/{cid}/guests")
def add_guest(cid: str, b: GuestIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import section_on; section_on(db, u, "guestWindow")
    c = group(db, cid, u); need_admin(c, u)
    if b.uid in c.members: raise HTTPException(409, "They're already in the group")
    add_members(cid, AddIn(ids=[b.uid]), u, db)      # every rule of adding somebody; commits
    try: c = _held(db, c); set_guest_until(c, b.uid, M.now_ms() + b.minutes * 60_000); db.commit()
    except Exception:      # the end time couldn't be written: no guest stays a member for good
        db.rollback(); c = _held(db, c); _drop(c, b.uid); db.commit(); raise
    return out(db, c, u)


def set_guest_until(c: M.Conv, uid: str, until: int):
    st = {k: dict(v) for k, v in (c.state or {}).items()}; st[uid] = {**st.get(uid, {}), "guestUntil": until}; c.state = st


def guest_over(c: M.Conv, uid: str) -> bool:
    until = ((c.state or {}).get(uid) or {}).get("guestUntil")
    return bool(until) and until <= M.now_ms()


def expire_guests(db: Session, c: M.Conv) -> list[str]:
    """Before anything new goes into a group: guests whose time is over are out first, so nothing new reaches them (no commit here)."""
    gone = [i for i in list(c.members or []) if guest_over(c, i)]
    for i in gone: _drop(c, i)
    if gone:
        from .session_end import after_commit
        from .realtime import publish
        after_commit(db, publish, gone, {"type": "conv.removed", "convId": c.id})      # their app hears it at once, after the commit
    return gone


def end_guest(db: Session, c: M.Conv, uid: str):
    """The window has closed: out of the group (and its rooms and call), as removing a member does."""
    if uid not in c.members: return
    _drop(c, uid); t = db.get(M.User, uid)
    m = add_message(db, c, db.get(M.User, settings(c)["owner"] or uid) or t, "system", f"{t.name.split()[0] if t else 'A guest'}'s guest time ended"); db.commit()
    from .realtime import publish
    publish([uid], {"type": "conv.removed", "convId": c.id}); publish_msg(db, c, m)
