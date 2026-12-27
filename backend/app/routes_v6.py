"""v6: E2EE key directory, Blink (spark) viewers + replies, follow requests for private profiles, admin E2EE stats."""
import base64
from typing import Literal
from .perms import perm
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, func, delete
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_sid, current_user, require
from .v2common import user_json, blocked_between, prof, chat_notice
from .realtime import feature

router = APIRouter()
MAX_DEVICES = 5

def need(db: Session, u: M.User, flag: str):
    if not feature(db, u, flag): raise HTTPException(403, "Not enabled")

# ---------- E2EE key directory ----------
class KeyIn(BaseModel):
    publicKey: str = Field(min_length=44, max_length=44); deviceId: str = Field(pattern=r"^[\w-]{1,64}$")
@router.put("/keys")
def put_key(b: KeyIn, u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    need(db, u, "e2ee")
    from .ratelimit import enforce_write; enforce_write("ping", u.id, "", db, u)      # sweep: no key churn
    try: raw = base64.b64decode(b.publicKey, validate=True)
    except Exception: raise HTTPException(400, "publicKey must be base64")
    if len(raw) != 32: raise HTTPException(400, "publicKey must be 32 bytes (X25519)")
    from .e2ee_ready import make_room, name_of
    dev = name_of(db, u.id, sid, b.deviceId); k = db.get(M.DeviceKey, (u.id, dev))
    if k:
        if k.public_key != b.publicKey:                                    # sweep: a device's key replaced is written down (who, which device, when)
            from .security import audit; audit(db, u.handle, "e2ee.key_replaced", dev)
        k.public_key, k.at = b.publicKey, M.now_ms()
    else:
        for old in db.scalars(select(M.DeviceKey).where(M.DeviceKey.user_id == u.id, M.DeviceKey.public_key == b.publicKey)): db.delete(old)      # the same phone under its earlier name ("android-…", shared by all of a person's Android phones)
        db.flush()
        from .user_app import setting
        mx = int(setting(db, "limits.maxDevices", u) or MAX_DEVICES)   # R96: admin value (default 5)
        if not make_room(db, u.id, mx): raise HTTPException(409, f"At most {mx} devices — remove one first")
        db.add(M.DeviceKey(user_id=u.id, device_id=dev, public_key=b.publicKey))
    db.flush(); from .e2ee_devices import keep_root; keep_root(db, u.id)      # R164: the first device is written down as the root while the device check is on
    db.commit(); from .engine_chat import choir_pairs; choir_pairs(db, u.id)      # a chat of two that is encrypted from now on keeps no voices for a choir
    return {"ok": True, "deviceId": dev}

@router.delete("/keys/{device_id}")
def del_key(device_id: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(M.DeviceKey).where(M.DeviceKey.user_id == u.id, M.DeviceKey.device_id == device_id[:64])); db.commit(); return {"ok": True}

@router.get("/users/{uid}/keys")
def get_keys(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "e2ee")
    t = db.get(M.User, uid[:40])
    if not t or t.suspended or (t.id != u.id and blocked_between(db, u.id, t.id)): raise HTTPException(404, "Unknown user")
    from .leaving import gone_for
    if gone_for(u, t):      # a chat partner needs them; a stranger doesn't
        from .v2common import are_friends
        if not are_friends(db, u.id, t.id) and db.scalar(select(M.Conv.id).where(M.has_member(M.Conv.members, u.id), M.has_member(M.Conv.members, t.id)).limit(1)) is None: raise HTTPException(404, "Unknown user")
    from . import e2ee_devices as ED
    extra = ED.key_rows(db, t.id) if ED.on(db) else {}      # R164: each device's signing key and whether it is confirmed
    return [{"deviceId": k.device_id, "publicKey": k.public_key, "at": k.at, **({"signKey": extra.get(k.device_id, {}).get("signKey"), "trusted": extra.get(k.device_id, {}).get("trusted", False)} if extra or ED.on(db) else {})}
            for k in db.scalars(select(M.DeviceKey).where(M.DeviceKey.user_id == t.id).order_by(M.DeviceKey.at.desc()))]

@router.get("/admin/e2ee")
def admin_e2ee(a: M.User = Depends(perm("security")), db: Session = Depends(get_db)):
    users = db.scalar(select(func.count(func.distinct(M.DeviceKey.user_id)))) or 0
    if db.bind.dialect.name == "postgresql":      # scale: counted in SQL, never every 1:1 chat and every keyed id in Python
        from sqlalchemy import text
        convs = db.scalar(text("SELECT count(*) FROM convs c WHERE c.\"group\" = false AND jsonb_array_length(c.members::jsonb) = 2 AND NOT EXISTS "
                               "(SELECT 1 FROM jsonb_array_elements_text(c.members::jsonb) m(uid) WHERE NOT EXISTS (SELECT 1 FROM device_keys k WHERE k.user_id = m.uid))")) or 0
    else: keyed = set(db.scalars(select(M.DeviceKey.user_id).distinct())); convs = sum(1 for c in db.scalars(select(M.Conv).where(M.Conv.group == False)) if len(c.members) == 2 and set(c.members) <= keyed)  # noqa: E712
    return {"usersWithKeys": users, "devices": db.scalar(select(func.count()).select_from(M.DeviceKey)) or 0, "e2eeConvs": convs,
            "encryptedMessages": db.scalar(select(func.count()).select_from(M.ChatMsg).where(M.ChatMsg.enc.is_not(None))) or 0,
            "note": "Staff cannot read, search or check encrypted messages. Who wrote to whom, when, and how large a message was can still be seen. "
                    "A chat is only encrypted while every phone and browser of both people has a key; the number above counts chats where both have at least one. "
                    "Not there yet: if somebody steals a phone's key, older messages encrypted with it can be read. "
                    "When an old key is replaced it is written in the action log, but the other person is not told; sealed chats do tell them."}

# ---------- Blink (spark) viewers + replies ----------
def live_spark(db: Session, sid: str, u: M.User) -> M.Spark:
    from .blink_rule import Viewer
    s = db.get(M.Spark, sid[:40])
    if not s or not Viewer(db, u).sees(s): raise HTTPException(404, "Blink not found")
    from .reposts import drop_orphans
    if not drop_orphans(db, u, [s]): raise HTTPException(404, "Blink not found")   # R187 s21: a repost opened by id never shows without its original
    return s

def looks_unseen(u: M.User) -> bool:
    """Hush, Privacy: "Look at Blinks unseen". What can't be read counts as on (user_json)."""
    return ((u.settings or {}).get("hush") or {}).get("blinkUnseen") is True

@router.post("/sparks/{sid}/view")
def view_spark(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db), req: Request = None):      # type: ignore[assignment]  # tests call this as a function
    need(db, u, "storyViewers"); s = live_spark(db, sid, u)
    if looks_unseen(u): return {"ok": True}   # nothing is kept, also not for later
    if s.author_id != u.id and not db.get(M.SparkView, (s.id, u.id)): db.add(M.SparkView(spark_id=s.id, viewer_id=u.id))
    from .view_quality import story_seen; from .ratelimit import client_ip; story_seen(db, s, u, client_ip(req) if req is not None else ""); db.commit()      # which Blink views count for income (qualifiedViews, OFF)
    return {"ok": True}

@router.post("/sparks/{sid}/screenshot")
def spark_screenshot(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """B5 (features.blinkShots, OFF): the app says it noticed a screenshot; the author is told once per person and Blink. A server can't detect one, and
    many phones can't either. Somebody who looks at Blinks unseen isn't named: the alert would say that they looked."""
    need(db, u, "blinkShots"); s = live_spark(db, sid, u)
    if s.author_id == u.id or looks_unseen(u): return {"ok": True}
    import hashlib
    from .search_v3 import _insert_ignore
    if _insert_ignore(db, "shot_notice", hashlib.sha256(f"spark:{s.id}:{u.id}".encode()).hexdigest(), {"at": M.now_ms()}):
        db.add(M.Notice(user_id=s.author_id, kind="blink", title=f"{u.name} took a screenshot of your story", body="", route="BlinkArchive"))
    db.commit(); return {"ok": True}

@router.get("/sparks/{sid}/viewers")
def spark_viewers(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "storyViewers")
    s = db.get(M.Spark, sid[:40])
    if not s or s.author_id != u.id: raise HTTPException(404, "Blink not found")
    rows = db.execute(select(M.SparkView, M.User).join(M.User, M.User.id == M.SparkView.viewer_id).where(M.SparkView.spark_id == s.id).order_by(M.SparkView.at.desc()).limit(500)).all()
    from .leaving import Away   # the erasure wait and blocks, visible to the door check (leaving_doors RULES)
    hide = Away(db, u).load(usr.id for _, usr in rows)   # blocked since, by either: neither is shown to the other
    from . import more_glow as MG
    find = MG.on(db, u, "storyFinder"); said = MG.replied(db, u, s.id, [usr.id for _, usr in rows]) if find else set()
    return [{"user": user_json(usr), "viewedAt": v.at, **({"replied": usr.id in said} if find else {})} for v, usr in rows if usr.id not in hide]

def view_counts(db: Session, ids: list[str]) -> dict:
    return dict(db.execute(select(M.SparkView.spark_id, func.count()).where(M.SparkView.spark_id.in_(ids)).group_by(M.SparkView.spark_id)).all()) if ids else {}

class AttIn(BaseModel): url: str = Field(pattern=r"^/media/[A-Za-z0-9]+\.[a-z0-9]+$")
# vlq #372 reply templates (Blink replies): fixed, translatable openers — never user-supplied HTML
TEMPLATES = {"love_this": "Love this! 😍", "where": "Where is this? 📍", "same": "Same here 🙌", "congrats": "Congrats! 🎉", "lol": "Haha 😂", "need_this": "I need this 🔥"}
class SparkReplyIn(BaseModel):
    text: str = Field(default="", max_length=1000); attachment: AttIn | None = None
    # vlq #372 rich replies (features.blinkRichReplies, OFF): the same kinds as a chat message, through the chat send path
    kind: Literal["snap", "text", "file", "voice"] | None = None; durationSec: int | None = Field(default=None, ge=1, le=300)
    template: str | None = Field(default=None, max_length=40)
    module: Literal["hush", "glow"] = "hush"   # simple mode: where a NEW chat belongs; a chat these two already have stays where it is
    # CALLS_15DEC #15 (features.blinkQuickReplies, OFF): one tap sends one of our drawn stickers as a picture
    sticker: str | None = Field(default=None, pattern=r"^[a-z]{2,20}$")
from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_BASE["features"].setdefault("blinkQuickReplies", False)
_META.setdefault("blinkQuickReplies", ("glow", "vibeloop3", "normal", ["storyViewers"]))
def _sticker_reply(db: Session, u: M.User, b: "SparkReplyIn") -> "SparkReplyIn":
    """One of our own drawn stickers (assets/stickers/art-*.png) as a new private picture of the sender's, sent like a photo reply."""
    import os, shutil, tempfile
    from .layer_export import STICKER_DIR
    from .render import _new_media
    have = next((n for n in os.listdir(STICKER_DIR) if n == f"art-{b.sticker}.png"), None)      # a name from our own folder, never the sent text
    if not have: raise HTTPException(400, "Unknown sticker")
    src = os.path.join(STICKER_DIR, have)
    fd, tmp = tempfile.mkstemp(suffix=".png"); os.close(fd); shutil.copyfile(src, tmp)
    mf, url = _new_media(db, u.id, tmp, "image", "image/png", "png", None); mf.public = False; mf.scan_status = "clean"; db.flush()
    return b.model_copy(update={"kind": "file", "attachment": AttIn(url=url), "sticker": None})


@router.post("/sparks/{sid}/reply")
def reply_spark(sid: str, b: SparkReplyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import enforce_write; enforce_write("message", u.id, "", db, u)   # sweep: replies are messages, limited like them (guardian consent unchanged)
    from .routes_chat import open_dm, check_can_send, add_message, msg_json, conv_json, publish_msg, make_snap
    need(db, u, "storyViewers"); s = live_spark(db, sid, u)
    if s.author_id == u.id: raise HTTPException(400, "That's your own Blink")
    text = b.text.strip()
    if b.sticker: need(db, u, "blinkQuickReplies"); b = _sticker_reply(db, u, b)
    if not text and not b.attachment and not b.template: raise HTTPException(400, "Write something or add a photo or video")
    c = open_dm(db, u, db.get(M.User, s.author_id), b.module); check_can_send(db, c, u)
    ref = {"type": "spark", "id": s.id, "title": s.text[:80], "hue": s.hue}
    if b.kind in ("file", "voice") or (b.kind == "text" and b.template):
        # Rich reply: photo/video/file/GIF (kind file), voice note, or a caption template as text — via the chat send path,
        # so owner, size, type, duration, privacy/blocks, trust and switch checks are the same as any chat message.
        need(db, u, "blinkRichReplies")
        from .routes_chat import MsgIn, AttachIn, send_into
        if b.template:
            t = TEMPLATES.get(b.template)
            if not t: raise HTTPException(400, "Unknown template")
            text = (t + (" " + text if text else "")).strip()
        mb = MsgIn(kind=b.kind, text=text, attachment=AttachIn(url=b.attachment.url) if b.attachment else None, durationSec=b.durationSec)
        out = send_into(db, c, mb, u, ref=ref)
        return {"conv": conv_json(db, c, u), "message": out}
    if b.attachment:
        need(db, u, "snaps")
        mf = db.get(M.MediaFile, b.attachment.url.split("/")[-1].split(".")[0])
        if not mf or mf.owner_id != u.id: raise HTTPException(400, "Upload the file first")
        m = add_message(db, c, u, "snap", text, ref=ref, attachment=make_snap(db, mf, b.attachment.url), expires_at=M.now_ms() + 86_400_000)
    else: m = add_message(db, c, u, "text", f"Replied to your story “{s.text[:60]}”: {text}", ref=ref)
    db.commit(); publish_msg(db, c, m)
    return {"conv": conv_json(db, c, u), "message": msg_json(db, m, u)}

# ---------- follow requests ----------
from .private_account import is_private  # noqa: E402

def follow_toggle(db: Session, u: M.User, target: str) -> dict | None:
    """Handles /edges/follow/{id} when the target is private. None → normal toggle. followRequests off: no new requests, and never a follow without one."""
    t = db.get(M.User, target)
    if not t or db.get(M.Edge, (u.id, "follow", target)) or not is_private(t): return None
    from .ratelimit import enforce_write; enforce_write("friend_request", u.id, "", db, u)   # sweep: no request/cancel loop to spam a private account
    pend = db.scalar(select(M.FollowRequest).where(M.FollowRequest.from_id == u.id, M.FollowRequest.to_id == t.id, M.FollowRequest.status == "pending"))
    if pend:
        db.execute(delete(M.Notice).where(M.Notice.user_id == t.id, M.Notice.kind == "follow_request", M.Notice.params["requestId"].as_string() == pend.id))   # the notice goes with it
        db.delete(pend); db.commit(); return {"on": False, "state": "none"}
    if not feature(db, u, "followRequests"): raise HTTPException(403, "This account is private and isn't taking follow requests right now")
    if blocked_between(db, u.id, t.id): raise HTTPException(403, "You can't follow this person")
    r = M.FollowRequest(from_id=u.id, to_id=t.id); db.add(r); db.flush()
    db.add(M.Notice(user_id=t.id, module="social", kind="follow_request", title=f"{u.name} wants to follow you", body=u.handle, route="FollowRequests", params={"requestId": r.id}))
    db.commit(); return {"on": False, "state": "requested"}

@router.get("/follow/requests")
def follow_requests(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "followRequests")
    from .leaving import gone_for
    q = lambda col: db.scalars(select(M.FollowRequest).where(col == u.id, M.FollowRequest.status == "pending").order_by(M.FollowRequest.at.desc()).limit(200)).all()
    inc, out = q(M.FollowRequest.to_id), q(M.FollowRequest.from_id)
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({r.from_id for r in inc} | {r.to_id for r in out})))} if (inc or out) else {}
    return {"incoming": [{"id": r.id, "user": user_json(users[r.from_id]), "at": r.at} for r in inc if r.from_id in users and not gone_for(u, users[r.from_id])],
            "outgoing": [{"id": r.id, "user": user_json(users[r.to_id]), "at": r.at} for r in out if r.to_id in users]}

@router.post("/follow/requests/{rid}/{action}")
def follow_decide(rid: str, action: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "followRequests")
    if action not in ("accept", "decline"): raise HTTPException(404, "Unknown action")
    r = db.get(M.FollowRequest, rid[:40])
    if not r or r.to_id != u.id or r.status != "pending": raise HTTPException(404, "Request not found")
    if action == "accept" and blocked_between(db, u.id, r.from_id): raise HTTPException(403, "Unblock first")
    from .leaving import gone_for
    if action == "accept" and gone_for(u, db.get(M.User, r.from_id)): raise HTTPException(404, "Request not found")
    r.status = "accepted" if action == "accept" else "declined"
    if action == "accept":
        if not db.get(M.Edge, (r.from_id, "follow", u.id)): db.add(M.Edge(user_id=r.from_id, kind="follow", target=u.id))
        db.add(M.Notice(user_id=r.from_id, module="social", kind="follow_accepted", title=f"{u.name} accepted your follow request", body=u.handle, route="CreatorProfile", params={"id": u.id}))
    db.commit(); return {"ok": True, "status": r.status}

class HiddenAuthors:
    """Private authors whose Drops I may not see (not me, not followed), and anyone leaving. No feature switch opens a private account.
    The same answer as the old whole-platform set, asked only about the authors in hand (scale: never every private or leaving account
    on the platform per request). load(ids) answers a page of authors in three bounded queries; `in` on an author not loaded loads it alone
    (correct, only slower), so a caller that forgets load() is never wrong."""
    def __init__(self, db: Session, me: M.User): self.db, self.me, self.known = db, me, {}

    def load(self, ids) -> "HiddenAuthors":
        ids = {i for i in ids if i and i not in self.known}
        if not ids: return self
        from .private_account import private_rows
        from .leaving import LIST
        from .db import among
        db, me = self.db, self.me
        going = set(db.scalars(select(M.KV.key).where(M.KV.ns == LIST, among(M.KV.key, ids)))) - {me.id}      # somebody leaving is hidden from followers too
        priv = set(db.scalars(select(M.User.id).where(among(M.User.id, ids), private_rows()))) - {me.id}
        if priv: priv -= set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == me.id, M.Edge.kind == "follow", M.Edge.target.in_(priv))))
        for i in ids: self.known[i] = i in going or i in priv
        from .v2common import pending
        pending(db).load(ids)          # can_see asks pending(db) about the same authors next: warmed here, no query per post
        return self

    def __contains__(self, i) -> bool:
        if i not in self.known: self.load({i})
        return self.known.get(i, False)

    def _no(self, *a): raise TypeError("HiddenAuthors answers `author in hid` only (it is not the whole set)")
    __bool__ = __len__ = __iter__ = __or__ = __ror__ = __and__ = __rand__ = __sub__ = __rsub__ = _no


def hidden_private(db: Session, me: M.User) -> HiddenAuthors: return HiddenAuthors(db, me)
