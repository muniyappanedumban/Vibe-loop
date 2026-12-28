"""v2 chat module: conversations, messages, search, bridge, vibes (status), towns."""
import hmac, json, re, secrets
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Header, Request, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select, func, or_, and_
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .ratelimit import write_limit
from .e2ee_ready import check as check_boxes, pair_ready, ready as e2ee_ready
from .chat_due import MAX_WAITING, hold, not_sent, shown_at, shown_send_at, waiting_count
from .v2common import user_json, are_friends, blocked_between, can_message, chat_notice, prof, DAY

from .config_resolver import BASE as _BASE
from .feature_registry import META as _META
_BASE["features"].setdefault("e2eeMedia", False); _META["e2eeMedia"] = ("hush", "vibeloop7", "normal", ["e2ee"])      # photos and videos encrypted on the phone (OFF until tried on two phones)
_BASE["features"].setdefault("sealedViewOnce", False); _META["sealedViewOnce"] = ("hush", "vibeloop7", "normal", ["e2ee"])      # view-once inside an end-to-end encrypted 1:1 chat: opened once, then the server copy is deleted (OFF)
def sealed_once(m: M.ChatMsg) -> bool: return m.kind == "viewonce" and isinstance(m.ref, dict) and m.ref.get("type") == "sealedOnce"

router = APIRouter()
from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_BASE["features"].setdefault("priorityCircle", False); _META["priorityCircle"] = ("hush", "vibeloop2", "normal", [])   # R164 L1282 (OFF)
CARD_SWITCH = {"mystery": "mysteryDrop", "timer": "togetherTimer", "place": "placeDrop", "way": "placeWay", "touch": "touchMessages", "bounce": "stickerBounce", "beat": "beatMaker", "kolam": "kolamMaker", "game": "gameMaker", "deck": "deckShare", "swara": "swaraTutor", "relay": "beatRelay", "line": "duetLine"}   # chat cards ([[kind:…]]) and the admin switch that closes each (L1792; the last seven: engines26)
CARD_KIND = re.compile(r"^\[\[(" + "|".join(CARD_SWITCH) + "):")
FOLDERS = ("friends", "family", "work", "groups")
FADES = (None, 3600, 86400, 604800)

def _place_from_map(db: Session, u: M.User) -> bool:
    """A public place picked on the map may be sent as a place card while "Send a place in a chat" is open for this person in Hush (travel.py), even with Place Drop off."""
    from . import travel; return travel.may(db, u, "travelSendPlace", "hush")

def me_id(uid: str, me: M.User) -> str: return "me" if uid == me.id else uid
# reactions marked "priv" (P17 private reaction mode) show as "someone" to everyone but the reactor

# ---------- conversations ----------
from .conv_members import mine, shown, table_on
from .chat_moods import HIDE as _HIDE_FX  # noqa: E402  chatSendFx: the effects that keep the words hidden (never in a list line or a notice)

def get_conv(db: Session, cid: str, u: M.User) -> M.Conv:
    c = db.get(M.Conv, cid)
    from .conv_members import is_member
    if not c or not is_member(db, c, u): raise HTTPException(404, "Conversation not found")
    if c.group and my_state(c, u.id).get("guestUntil"):      # R164 Guest Window: from its end on, the group is gone for the guest
        from .routes_groups import guest_over, end_guest
        if guest_over(c, u.id): end_guest(db, c, u.id); raise HTTPException(404, "Conversation not found")
    if my_state(c, u.id).get("locked"):
        from .duress import decoy
        if decoy(db): raise HTTPException(404, "Conversation not found")   # a decoy session: a locked chat isn't there
    return c

def my_state(c: M.Conv, uid: str) -> dict: return dict((c.state or {}).get(uid) or {})

def is_muted(st: dict) -> bool:
    """Muted for good, or until a time (curated #033: 'mute for 8 hours')."""
    return bool(st.get("muted")) or (st.get("mutedUntil") or 0) > M.now_ms()

def set_state(c: M.Conv, uid: str, **kv):
    st = {k: dict(v) for k, v in (c.state or {}).items()}; st[uid] = {**st.get(uid, {}), **kv}; c.state = st

def visible(m: M.ChatMsg, me: M.User, now: int) -> bool:
    if m.expires_at and m.expires_at <= now: return False
    if m.send_at and m.send_at > now and m.sender != me.id: return False
    return True

def conv_msgs(db: Session, c: M.Conv, me: M.User) -> list[M.ChatMsg]:
    now = M.now_ms()
    from .chat_story_extras import since
    return [m for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.at >= since(db, c, me.id)).order_by(M.ChatMsg.at, M.ChatMsg.id)) if visible(m, me, now)]

def live_filter(now: int):
    """SQL twin of visible() for messages already delivered (not faded, not still scheduled)."""
    return and_(or_(M.ChatMsg.expires_at == None, M.ChatMsg.expires_at > now), or_(M.ChatMsg.send_at == None, M.ChatMsg.send_at <= now), M.ChatMsg.at <= now)  # noqa: E711

def unread_count(db: Session, c: M.Conv, me: M.User) -> int:
    """Counted in SQL (index ix_chat_messages_conv_at) instead of loading every unread row."""
    lr = my_state(c, me.id).get("lastRead", 0)
    return db.scalar(select(func.count()).select_from(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.sender != me.id, M.ChatMsg.at > lr,
                                                                       M.ChatMsg.deleted == False, live_filter(M.now_ms()))) or 0  # noqa: E712

INBOX_MAX = 500   # R104: an inbox answer holds at most this many chats (newest activity first); pinned ones always come on the first page

def my_convs_all(db: Session, u: M.User) -> list[M.Conv]:
    """Only the caller's conversations, filtered in SQL (GIN index on members::jsonb) — never a full-table scan in Python. Every chat."""
    return db.scalars(select(M.Conv).where(mine(db, u))).all()

def inbox_page(db: Session, u: M.User, limit: int, before: str | None) -> tuple[list[M.Conv], str | None]:
    """One inbox page in SQL: newest activity first (last_at, else created), ties by id; cursor "<ms>.<id>" of the last SQL row (taken
    before any session filter, so a page shortened by hidden chats still leads on). Pinned chats: on the first page only."""
    me = mine(db, u); act = func.coalesce(M.Conv.last_at, M.Conv.at)
    pinned = M.Conv.state[u.id]["pinned"].as_string().in_(("true", "1"))
    q = select(M.Conv).where(me)
    if before:
        try: ms, cid = before.split(".", 1); ms = int(ms)
        except ValueError: raise HTTPException(400, "Bad cursor")
        q = q.where(or_(act < ms, and_(act == ms, M.Conv.id < cid)), ~func.coalesce(pinned, False))
    rows = db.scalars(q.order_by(act.desc(), M.Conv.id.desc()).limit(limit)).all()
    nxt = f"{rows[-1].last_at or rows[-1].at}.{rows[-1].id}" if len(rows) == limit else None
    if not before:
        have = {c.id for c in rows}
        rows = [*rows, *[c for c in db.scalars(select(M.Conv).where(me, pinned).limit(50)) if c.id not in have]]
    return rows, nxt

def my_convs(db: Session, u: M.User, cs: list | None = None) -> list[M.Conv]:
    """The caller's conversations as this session may see them: a decoy session (ONE LIST 192) doesn't see locked chats."""
    cs = my_convs_all(db, u) if cs is None else cs
    from .duress import decoy
    return [c for c in cs if not my_state(c, u.id).get("locked")] if decoy(db) else cs

NO_DROP = "This Drop isn't available to you"
NO_MOOD = "This Mood has ended"
def shared_posts(db: Session, msgs, me: M.User) -> set[str]:
    """The Drops shared in these messages that this reader may see: asked once for a whole page."""
    from .routes_feed import viewable_posts
    return viewable_posts(db, {str(m.ref.get("id") or "") for m in msgs if not m.deleted and isinstance(m.ref, dict) and m.ref.get("type") == "post"}, me)

def ref_for(db: Session, m: M.ChatMsg, me: M.User, drops: set | None = None):
    """What a shared Drop says is asked anew for each reader: the words were kept when it was shared, and a chat has people (and times) that may not see the Drop. Old messages too."""
    r = m.ref
    if isinstance(r, dict) and "silent" in r: r = {k: v for k, v in r.items() if k != "silent"} or None   # the flag is msg_json["silent"], not a reference
    if isinstance(r, dict) and r.get("type") == "moment" and "look" in r: r = {k: v for k, v in r.items() if k != "look"}   # given out only by opening the Zap
    if isinstance(r, dict) and r.get("type") == "mood": return mood_ref_for(db, r, me)   # L184: asked anew for each reader
    if isinstance(r, dict) and r.get("type") == "learn":
        from .routes_learn_route_more import ref_now; return ref_now(db, r, me)      # R186: a place taken off, or not for this reader
    if isinstance(r, dict) and r.get("type") == "thing":
        from .chat_things import ref_now as thing; return thing(db, r, m.sender, me)      # made anew for each reader: how it stands now, or nothing
    if isinstance(r, dict) and r.get("type") == "shop":
        from .shop_hush import ref_now as shop; return shop(db, r, m, me)      # shopInHush: products and an order in a store's chat, as they stand now
    if not isinstance(r, dict) or r.get("type") != "post": return r
    return r if str(r.get("id") or "") in (shared_posts(db, [m], me) if drops is None else drops) else {"type": "post", "id": r.get("id"), "title": NO_DROP, "hue": r.get("hue", 200)}

def meta_json(db: Session, m: M.ChatMsg, me: M.User, flags: tuple[bool, bool] | None = None) -> dict:
    """"Forwarded" and "edited n times" (P02/P18): no such fields while their switches are OFF. flags: (forwardLabel, editHistory) already
    decided by the caller (publish_msg decides them once per kind of reader, not once per member)."""
    fwd_on, edit_on = flags if flags is not None else _meta_flags(db, me)
    x = m.meta or {}; n = x.get("fwd") or 0
    from .social_extras import kept_json
    return {**kept_json(m, me.id), **({"forwarded": n > 0, "forwardedMany": n >= 5} if fwd_on else {}), **({"editCount": len(x.get("hist") or [])} if edit_on else {}), **({"automatic": True} if x.get("auto") not in (None, "order", "delivery") else {}), **({"wordLink": x["word"]} if isinstance(x.get("word"), dict) else {}), **({"selfie": True} if x.get("selfie") else {}), **({"round": True} if x.get("round") else {}), **({"noForward": True} if x.get("noFwd") else {}), **({"effect": x["fx"]} if x.get("fx") else {})}      # chatSendFx: the send effect (chat_moods). R163: a business's away or greeting reply


def _meta_flags(db: Session, me: M.User) -> tuple[bool, bool]:
    from .realtime import feature
    return feature(db, me, "forwardLabel"), feature(db, me, "editHistory")


def _reader_kind(u: M.User) -> tuple:
    """What the config layers that can switch these two differ by, read from the row in hand (no query): place, role, city, language."""
    p = u.profile or {}
    return (u.state or "", str(p.get("district") or ""), str(p.get("pin") or ""), u.role or "", (u.city or "").strip().lower(), str(p.get("lang") or ""))

def msg_json(db: Session, m: M.ChatMsg, me: M.User, status: str | None = None, drops: set | None = None, flags: tuple[bool, bool] | None = None) -> dict:
    rep = None
    if m.reply_to and (r := db.get(M.ChatMsg, m.reply_to)):
        gone = r.deleted or r.kind == "viewonce" or not visible(r, me, M.now_ms())     # sweep 3: a faded or not-yet-sent message isn't quoted
        rep = {"id": r.id, "text": "" if gone else r.text[:200], "from": me_id(r.sender, me)}
    poll = None
    if m.poll and not m.deleted:
        from .more_chat import quiz_out
        voters = m.poll.get("voters", {})
        poll = {"q": m.poll["q"], "options": [{"text": o["text"], "votes": o["votes"], **({"pic": _poll_pic(db, m, me, o["pic"])} if o.get("pic") else {})} for o in m.poll["options"]], "myVote": voters.get(me.id)}; poll = quiz_out(m.poll, poll, m.sender == me.id)
    mine = m.sender == me.id
    limit, until = peek_rules(m)
    if m.kind == "snap":
        from .moments import open_limit
        limit = open_limit(db, m.ref if isinstance(m.ref, dict) else None)
    seen = (m.opened_by or []).count(me.id)
    opened = (len(m.opened_by or []) > 0) if mine else (seen >= limit or bool(until and M.now_ms() > until))
    text = "" if m.deleted or (m.kind == "viewonce" and not mine) else m.text
    from .routes_media import signed_attachment, own_snap_link
    att = None if m.deleted else signed_attachment(m.attachment, db=db, viewer=me.id, conv=db.get(M.Conv, m.conv_id))   # R23 (c): a member link in a group
    if m.kind == "snap" and att and mine and (own := own_snap_link((m.attachment or {}).get("url", ""))): att = {**att, "url": own}   # the sender keeps seeing it, without a sign-in header
    if m.kind == "snap" and att and not mine:  # receivers open snaps via POST /messages/{id}/open (60 s link, once)
        att = {"kind": att.get("kind"), "mime": att.get("mime"), "locked": True, "url": None, **({"durationSec": att["durationSec"]} if att.get("durationSec") else {})}
    if status is None and mine and not m.deleted:
        c = db.get(M.Conv, m.conv_id)
        from .realtime import feature
        if c and feature(db, me, "readReceipts"):
            from .receipts import statuses
            status = statuses(db, [m], me, c).get(m.id)
    return {"id": m.id, "convId": m.conv_id, "from": me_id(m.sender, me), "kind": m.kind, "text": text, "replyTo": rep,
            "reactions": [{"moji": r["moji"], **({"tok": r["tok"]} if r.get("tok") else {}), "by": me_id(r["by"], me) if (r["by"] == me.id or not r.get("priv")) else "someone"} for r in (m.reactions or [])], "starred": me.id in (m.starred_by or []), "starLabel": (((me.settings or {}).get("starLabels") or {}).get(m.id)) if me.id in (m.starred_by or []) else None,
            "pinned": m.pinned, "edited": m.edited, **meta_json(db, m, me, flags), "deleted": m.deleted, "at": shown_at(m), "expiresAt": m.expires_at, "sendAt": shown_send_at(m), **({"notSent": True} if not_sent(m) else {}),
            "poll": poll, "ref": None if m.deleted else ref_for(db, m, me, drops), "silent": isinstance(m.ref, dict) and m.ref.get("silent") is True, "opened": opened, "attachment": att,
            "enc": None if m.deleted else m.enc, "status": (status or None) if mine else None,
            **({"threadRoot": m.thread_root} if m.thread_root else {}), **({"topic": m.topic} if m.topic else {}),
            **({"viewsLeft": max(0, limit - seen), "viewUntil": until} if m.kind == "viewonce" and not mine else {}),
            **({"views": len(m.opened_by or [])} if m.kind == "viewonce" and mine else {}), **({"sealedOnce": True} if sealed_once(m) else {})}

def _poll_pic(db: Session, m: M.ChatMsg, me: M.User, url: str) -> str | None:
    from .routes_media import signed_attachment
    return (signed_attachment({"url": url}, db=db, viewer=me.id, conv=db.get(M.Conv, m.conv_id)) or {}).get("url")

def peek_rules(m: M.ChatMsg) -> tuple[int, int | None]:
    r = m.ref if isinstance(m.ref, dict) and m.ref.get("type") == "peek" else {}
    return (int(r.get("limit") or 1), r.get("until"))

def _wall_url(w: str | None) -> str | None:
    """Personal wallpaper photos stay private: the owner gets a short-lived signed link (APPEAR-2)."""
    if not w or not w.startswith(("personal:", "video:")): return None
    from .routes_media import signed_attachment
    return (signed_attachment({"url": w.split(":", 1)[1]}) or {}).get("url")

def last_kind(m: M.ChatMsg) -> str:
    """What a message without words is, for the chat list."""
    if m.deleted: return "deleted"
    if m.kind in ("viewonce", "snap"): return "once"
    if m.enc: return "sealed"
    if m.kind == "file": k = (m.attachment or {}).get("kind"); return k if k in ("image", "video", "audio") else "file"
    return m.kind if m.kind in ("voice", "contact", "ping", "call") else "thing" if (m.ref or {}).get("type") == "thing" else "post" if m.ref else "other"

def conv_json(db: Session, c: M.Conv, me: M.User, pre: dict | None = None) -> dict:
    """`pre` (from prefetch_convs) carries members, last messages, unread counts and key holders for a whole list,
    so the chat list costs a fixed number of queries instead of several per conversation (PERF-2)."""
    st = my_state(c, me.id)
    if pre is None: others = [x for x in (db.get(M.User, i) for i in shown(db, c, me.id)) if x]
    else: others = [pre["users"][i] for i in shown(db, c, me.id) if i in pre["users"]]
    last = pre["last"].get(c.id) if pre is not None else db.scalar(select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, live_filter(M.now_ms())).order_by(M.ChatMsg.at.desc(), M.ChatMsg.id.desc()).limit(1))
    lt = None
    if last and last.id in (gone := st.get("hidden") or []):      # "delete for me": the list doesn't show it either
        last = db.scalar(select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.id.not_in(gone), live_filter(M.now_ms())).order_by(M.ChatMsg.at.desc(), M.ChatMsg.id.desc()).limit(1))
    if last and last.at < int(st.get("clearedAt") or 0): last = None      # "Clear chat": the list shows no older line either
    if last and c.group:
        from .chat_story_extras import since
        if last.at < since(db, c, me.id): last = None      # groupHistory: from before this member joined
    if last: lt = {"text": "" if last.deleted or last.kind in ("viewonce", "snap") or last.enc else (last.text or (last.poll or {}).get("q", "")), "at": last.at, "from": me_id(last.sender, me), **({"kind": "system"} if last.kind == "system" else {})}   # "Priya joined" is not something she wrote
    if last and not lt["text"]: lt["what"] = last_kind(last)      # no words to show: the list names what it is, never what is in it
    if last and isinstance(last.meta, dict) and last.meta.get("fx") in _HIDE_FX and not last.deleted: lt["effect"] = last.meta["fx"]      # chatSendFx: a hidden one, the list says "Hidden message" (chat_moods.HIDE)
    if lt and st.get("locked"):
        from .private_chats import shut
        if shut(db, me, c): lt["text"] = ""      # locked with the PIN: its words need the unlock here too
    title = c.title if c.group else (others[0].name if others else c.title)
    unread = pre["unread"].get(c.id, 0) if pre is not None else unread_count(db, c, me)
    from .trust import add_seals      # R123: a list's seals come with prefetch_convs, in one lookup
    seals_on = (lambda ms: add_seals(db, ms, "hush")) if pre is None else (lambda ms: [{**m, "seals": pre["seals"][m["id"]]} if m["id"] in pre["seals"] else m for m in ms])
    e2ee = (not c.group and c.id not in pre["shared"] and pair_ready(c.members, pre["keys"])) if pre is not None else conv_e2ee(db, c)
    return {"id": c.id, "title": title, "group": c.group, "members": seals_on([user_json(x) for x in others]), "folder": st.get("folder"), **({"moodBubbles": mb} if (mb := __import__("app.mood_bubble", fromlist=["moods_of"]).moods_of(db, c, me)) else {}), "wallpaper": st.get("wallpaper"), "wallpaperUrl": _wall_url(st.get("wallpaper")), **__import__("app.chat_moods", fromlist=["room_mood"]).room_mood(db, st, me),
            "muted": is_muted(st), "mutedUntil": st.get("mutedUntil") if is_muted(st) and not st.get("muted") else None, "pinned": bool(st.get("pinned")), "locked": bool(st.get("locked")), "theme": st.get("theme"),
            "module": getattr(c, "module", None) or "hush", "fadeSec": c.fade_sec, "privacy": __import__("app.chat_privacy", fromlist=["status"]).status(db, c, me), "request": bool(st.get("request")), "awaitingAccept": any((s or {}).get("request") for k, s in (c.state or {}).items() if k != me.id),
            **({"self": True} if not c.group and c.pair_key == pair_key(me.id, me.id) else {}),      # "Message yourself": nobody to call or to encrypt to
            "unread": unread, **({"openedUnread": op["n"]} if c.group and isinstance(op := st.get("opened"), dict) and M.now_ms() - op["at"] < 60_000 else {}), "last": lt, "e2ee": e2ee, "archived": bool(st.get("archived")), **__import__("app.more_chat", fromlist=["private_json"]).private_json(c, me.id), **__import__("app.secret_chat", fromlist=["secret_json"]).secret_json(c, me.id), **__import__("app.engine_chat", fromlist=["vanish_json"]).vanish_json(c, me.id), "parent": room_parent(db, c, me, pre),
            **({"memberCount": len(c.members or [])} if c.group and db.info.get("vl_member_cap") else {}),
            **_group_limits(db, c, me), **({"kind": k} if c.group and (k := ((c.state or {}).get("_g") or {}).get("kind")) and __import__("app.group_kinds", fromlist=["on"]).on(db, me) else {}), **(__import__("app.shop_chat", fromlist=["facts"]).facts(c, me.id) if c.group and str(c.id).startswith("cvs_") else {}),      # the chat of a shop order
            **({"link": {"until": lk.get("until", 0), "files": bool(lk.get("files")), "mine": lk.get("by") == me.id}} if not c.group and isinstance(lk := (c.state or {}).get("_link"), dict) else {})}      # R167.13 VibeLink

def _group_limits(db: Session, c: M.Conv, me: M.User) -> dict:
    """Only when something is closed to me here, so the app can say so instead of a box that fails: {canPost: false}, {noViewOnce: true}."""
    g = ((c.state or {}).get("_g") or {}) if c.group else {}
    if not (g.get("onlyAdminsPost") or g.get("noViewOnce")): return {}
    from .routes_groups import can_post, once_ok
    return {**({} if can_post(c, me.id, db) else {"canPost": False}), **({} if once_ok(db, c, me.id) else {"noViewOnce": True})}

def parent_id(c: M.Conv) -> str | None: return ((c.state or {}).get("_g") or {}).get("parent")

def room_parent(db: Session, c: M.Conv, me: M.User, pre: dict | None = None) -> str | None:
    """The group a room belongs to, only for someone who is in that group (the app hides a hidden group's rooms with it)."""
    pid = parent_id(c)
    if not pid or me.id not in c.members: return None
    if pre is not None: return pid if pid in pre["parents"] else None
    p = db.get(M.Conv, pid); return pid if p and me.id in p.members else None

def prefetch_convs(db: Session, convs: list, me: M.User) -> dict:
    """Four queries for any number of conversations: members, last live message per conv, unread per conv, key holders; one more when there are rooms."""
    from sqlalchemy import values, String as S_, BigInteger as B_, column
    now = M.now_ms(); ids = [c.id for c in convs]
    member_ids = {me.id, *(i for c in convs for i in shown(db, c, me.id))}
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(member_ids or {""})))}
    last = {}
    if ids:
        for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id.in_(ids), live_filter(now))
                            .order_by(M.ChatMsg.conv_id, M.ChatMsg.at.desc(), M.ChatMsg.id.desc()).distinct(M.ChatMsg.conv_id)):
            last[m.conv_id] = m
    unread = {}
    if ids:
        lr = values(column("cid", S_), column("lr", B_), name="lr").data([(c.id, int(my_state(c, me.id).get("lastRead", 0) or 0)) for c in convs])
        q = (select(M.ChatMsg.conv_id, func.count()).join(lr, lr.c.cid == M.ChatMsg.conv_id)
             .where(M.ChatMsg.sender != me.id, M.ChatMsg.at > lr.c.lr, M.ChatMsg.deleted == False, live_filter(now)).group_by(M.ChatMsg.conv_id))  # noqa: E712
        unread = dict(db.execute(q).all())
    pair_members = {i for c in convs if not c.group and len(c.members) == 2 for i in c.members}
    keys = e2ee_ready(db, pair_members)
    from .trust import seals_for
    pids = {p for c in convs if (p := parent_id(c))}
    parents = set(db.scalars(select(M.Conv.id).where(M.Conv.id.in_(pids), mine(db, me)))) if pids else set()
    return {"users": users, "last": last, "unread": unread, "keys": keys, "shared": __import__("app.biz_inbox", fromlist=["shared_ids"]).shared_ids(db, convs), "parents": parents, "seals": seals_for(db, member_ids - {me.id}, "hush")}

def team_shared(db: Session, c: M.Conv) -> bool:
    """A chat the customer agreed to share with the business's team (biz_inbox) is read by the server: never encrypted meanwhile."""
    from .biz_inbox import is_shared
    return is_shared(db, c)

def conv_e2ee(db: Session, c: M.Conv) -> bool:
    return not c.group and not team_shared(db, c) and pair_ready(c.members, e2ee_ready(db, set(c.members)))

def pair_key(a: str, b: str) -> str: return "|".join(sorted((a, b)))


def _found(db: Session, me: M.User, c: M.Conv) -> M.Conv:
    if my_state(c, me.id).get("locked"):
        from .duress import decoy
        if decoy(db): raise HTTPException(403, "You can't message this person")   # a decoy session never sees the locked chat
    return c


def open_dm(db: Session, me: M.User, t: M.User, module: str = "hush") -> M.Conv:
    """Reuse or create THE 1:1 conv of two people (R44 unified chat: one per pair, whichever mode it was started from; the unique
    pair_key makes two at once end in one). Non-friends → Request Gate for the recipient."""
    k = pair_key(me.id, t.id)
    if c := db.scalar(select(M.Conv).where(M.Conv.pair_key == k)): return _found(db, me, c)
    for c in db.scalars(select(M.Conv).where(M.Conv.group == False, mine(db, me), mine(db, me, t.id))):  # noqa: E712
        if sorted(c.members) == sorted([me.id, t.id]): return _found(db, me, c)       # older rows the migration left without a key
    can_message(db, me, t)
    friends = are_friends(db, me.id, t.id)
    if prof(t)["who_can_message"] == "friends" and not friends: raise HTTPException(403, "This person only accepts messages from friends")
    from .more_chat import ask_key; ask_key(db, me, t)      # a key for first messages (features.firstMsgKey OFF)
    from sqlalchemy.exc import IntegrityError
    c = M.Conv(title="", group=False, members=[me.id, t.id], created_by=me.id, state={me.id: {}, t.id: {"request": not friends}}, pair_key=k,
               module=module if module in ("hush", "glow") else "hush")
    try:
        with db.begin_nested(): db.add(c); db.flush()
    except IntegrityError:                     # the other one opened it at the same moment: theirs is the chat
        return _found(db, me, db.scalar(select(M.Conv).where(M.Conv.pair_key == k)))
    return c

class ConvIn(BaseModel):
    members: list[str] = Field(min_length=1, max_length=1024); title: str | None = Field(default=None, max_length=80)
    module: Literal["hush", "glow"] = "hush"   # R44 unified chat: where it was started; one list, a badge per chat
@router.get("/conv")
def list_convs(resp: Response, limit: int | None = Query(None, ge=1, le=INBOX_MAX), before: str | None = Query(None, max_length=60),
               memberLimit: int | None = Query(None, ge=1, le=200), u: M.User = Depends(current_user), db: Session = Depends(get_db), x_private_unlock: str = Header(default="")):
    """No parameters: every chat, as today's app expects. With ?limit (≤ INBOX_MAX) or ?before: one page, newest activity first;
    X-Next-Cursor ("<ms>.<id>") is the `before` of the next page.
    ?memberLimit (membersTable on): a group carries at most that many members, with memberCount; the rest come from GET /conv/{id}/members?cards=1."""
    rows = None
    if memberLimit and table_on(db, u): db.info["vl_member_cap"] = memberLimit
    if limit is not None or before is not None:
        rows, nxt = inbox_page(db, u, limit or INBOX_MAX, before)
        if nxt: resp.headers["X-Next-Cursor"] = nxt
    convs = [c for c in my_convs(db, u, rows) if not (c.group and (my_state(c, u.id).get("guestUntil") or 0) and my_state(c, u.id)["guestUntil"] <= M.now_ms())]      # an ended guest window: not in my list
    from . import private_chats as PCx  # CAT10K M028: hidden entry for locked chats
    if PCx.hide_entry(db, u, x_private_unlock): convs = [c for c in convs if not PCx.is_locked(db, u, c)]
    pre = prefetch_convs(db, convs, u)   # PERF-2: fixed number of queries for the whole list
    out = [conv_json(db, c, u, pre) for c in convs]
    out.sort(key=lambda c: (not c["pinned"], -((c["last"] or {}).get("at") or 0)))
    from .receipts import caught_up; caught_up(db, u, convs, pre)   # last: it commits, or rolls back
    return out

@router.post("/conv")
def create_conv(b: ConvIn, u: M.User = Depends(write_limit("conv_create")), db: Session = Depends(get_db)):
    t0 = M.now_ms()
    ids = list(dict.fromkeys(i for i in b.members if i != u.id))
    if not ids or any(len(i) > 40 for i in ids): raise HTTPException(400, "Pick at least one person")
    from .user_app import setting as ua_setting
    if len(ids) + 1 > (mx := ua_setting(db, "limits.maxGroupSize", u)): raise HTTPException(400, f"Groups can have at most {mx} people")
    users = [db.get(M.User, i) for i in ids]
    if any(x is None or x.suspended for x in users): raise HTTPException(404, "Unknown member")
    if len(users) == 1: c = open_dm(db, u, users[0], b.module)
    else:
        from .group_kinds import may_make; may_make(db, u)      # the admin's rule; everyone is the start
        st = {u.id: {}}
        for t in users:
            can_message(db, u, t)
            if prof(t)["who_can_message"] == "friends" and not are_friends(db, u.id, t.id): raise HTTPException(403, f"{t.handle} only accepts messages from friends")
            from .group_perms import adding
            st[t.id] = {"request": adding(db, u, t) or not are_friends(db, u.id, t.id)}      # their own choice (Who can add me to groups)
        if db.scalar(select(M.Edge.user_id).where(M.Edge.kind == "block", M.Edge.user_id.in_(ids), M.Edge.target.in_(ids)).limit(1)):
            raise HTTPException(403, "Someone you picked can't be added to this group")      # as when adding people later (routes_groups.add_members)
        c = M.Conv(title=(b.title or ", ".join(x.name.split()[0] for x in users))[:80], group=True, members=[u.id, *ids], created_by=u.id, state=st, module=b.module)
        db.add(c); db.flush()
    fade = (((u.settings or {}).get("hush") or {}).get("defaultFadeSec"))
    if fade in (3600, 86400, 604800) and c.fade_sec is None and c.created_by == u.id and (c.at or 0) >= t0:  # Hush default fade (new convs only)
        from . import chat_privacy as CP
        if fade in CP.options(db, u, c): c.fade_sec = fade; CP.started(c, fade, u.id)   # R44 item 4: only while offered, inside the bounds
    db.commit(); return conv_json(db, c, u)

# ---------- curated #023: your own chat lists (beside friends / family / work / groups) ----------
def my_lists(u: M.User) -> list[dict]: return [x for x in (u.settings or {}).get("chatLists") or [] if x.get("id") and x.get("name")]

class ListIn(BaseModel): name: str = Field(min_length=1, max_length=24)

# Part 15 chatFolders (owner 19 Dec): your own lists already shipped, so their switch chatLists starts ON (admin and each person can turn it off).
from .config_resolver import BASE as _B; from .feature_registry import META as _M
_B["features"].setdefault("chatLists", True); _M["chatLists"] = ("hush", "vibeloop3", "normal", [])
def _lists_on(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not feature(db, u, "chatLists"): raise HTTPException(403, "Chat lists are switched off")

@router.get("/me/chat-lists")
def get_lists(u: M.User = Depends(current_user), db: Session = Depends(get_db)): _lists_on(db, u); return {"lists": my_lists(u), "max": 10}

@router.post("/me/chat-lists")
def add_list(b: ListIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _lists_on(db, u)
    from .private_account import fresh_settings; fresh_settings(db, u)
    ls = my_lists(u); name = " ".join(b.name.split())
    if len(ls) >= 10: raise HTTPException(400, "Up to 10 lists")
    if any(x["name"].lower() == name.lower() for x in ls) or name.lower() in FOLDERS: raise HTTPException(409, "You already have that list")
    ls.append({"id": "l_" + M.nid("x")[-8:], "name": name}); st = dict(u.settings or {}); st["chatLists"] = ls; u.settings = st; db.commit()
    return {"lists": ls, "max": 10}

@router.delete("/me/chat-lists/{lid}")
def del_list(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _lists_on(db, u)
    from .private_account import fresh_settings; fresh_settings(db, u)
    ls = [x for x in my_lists(u) if x["id"] != lid]; st = dict(u.settings or {}); st["chatLists"] = ls; u.settings = st
    for c in my_convs(db, u):  # chats in that list go back to no list
        if my_state(c, u.id).get("folder") == lid: set_state(c, u.id, folder=None)
    db.commit(); return {"lists": ls, "max": 10}

class ConvPatch(BaseModel):
    folder: str | None = Field(default=None, max_length=24); muted: bool | None = None; pinned: bool | None = None
    muteForMin: int | None = Field(default=None, ge=1, le=7 * 24 * 60)  # curated #033: mute until now + N minutes (≤ 7 days)
    locked: bool | None = None; theme: str | None = Field(default=None, max_length=30); fadeSec: int | None = None; accept: bool | None = None; vault: bool | None = None
    wallpaper: str | None = Field(default=None, max_length=120)  # APPEAR-2: none | preset:<id> | color:#RRGGBB | personal:/media/… (only you see it)
@router.post("/me/appearance/reset")
def reset_chat_looks(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """CAT10K M002 theme reset: clear my wallpaper and bubble theme in every chat (only my view changes)."""
    from .catalog10k import require_on; require_on(db, "00191", "hush")   # M002 Hush appearance · Theme reset
    n = 0
    for c in db.scalars(select(M.Conv).where(mine(db, u)).limit(5000)).all():   # vibeloop2 LOW-4: bounded
        st = (c.state or {}).get(u.id) or {}
        if st.get("wallpaper") or st.get("theme") or st.get("roomMood"): set_state(c, u.id, wallpaper=None, theme=None, **({"roomMood": None} if st.get("roomMood") else {})); n += 1      # roomMood: chat_moods
    db.commit(); return {"reset": n}

@router.patch("/conv/{cid}")
def patch_conv(cid: str, b: ConvPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = get_conv(db, cid, u); d = b.model_dump(exclude_unset=True)
    from .realtime import feature
    if d.get("locked") is True and not feature(db, u, "chatLock"): raise HTTPException(403, "Vibe Lock is turned off")
    if d.get("locked") is False:
        from .private_chats import reading; reading(db, u, c)      # taking the lock off needs the PIN, as reading does
    if "fadeSec" in d:
        from . import chat_privacy as CP
        CP.check(db, u, d["fadeSec"], c)       # R44 item 4: offered (master AND this chat's mode), inside the bounds; off is always allowed
        c.fade_sec = d.pop("fadeSec"); CP.started(c, c.fade_sec, u.id)
        from .security import audit; audit(db, u.handle, "chat.privacy", f"{c.id} fadeSec={c.fade_sec}")
    if d.pop("accept", None): set_state(c, u.id, request=False)
    if d.get("folder") is not None and d["folder"] not in FOLDERS and d["folder"] not in {x["id"] for x in my_lists(u)}:
        raise HTTPException(400, "Pick one of your chat lists")
    if (mins := d.pop("muteForMin", None)) is not None: set_state(c, u.id, muted=False, mutedUntil=M.now_ms() + mins * 60_000)
    elif d.get("muted") is not None: set_state(c, u.id, mutedUntil=None)  # explicit mute / unmute replaces a timed mute
    if "wallpaper" in d:
        from . import appearance_cfg as AP, config_resolver as R
        w = d["wallpaper"]; own = False
        from .catalog10k import require_on; require_on(db, "00511", "hush")   # CAT10K M006 Wallpaper studio · Chat wallpaper
        if w and w.startswith("personal:"):
            f = db.get(M.MediaFile, w.split("/")[-1].split(".")[0])
            own = bool(f and f.owner_id == u.id and f.kind == "image" and f.scan_status == "clean")
        elif w and w.startswith("video:"):      # movingWallpaper (OFF): my own short film, seen by me only
            from .realtime import feature
            f = db.get(M.MediaFile, w.split("/")[-1].split(".")[0]); own = bool(f and f.owner_id == u.id and f.kind == "video" and f.scan_status == "clean")
            if feature(db, u, "movingWallpaper") is not True: raise HTTPException(404, "Not available")
            if own and (f.duration_sec or 0) > 10.5: raise HTTPException(400, "Choose a video of up to 10 seconds")
        if err := AP.wallpaper_ok(R.resolve(db, u), w, own): raise HTTPException(400, err)
        if w == "none": d["wallpaper"] = None
    upd = {k: v for k, v in d.items() if k in ("folder", "theme", "wallpaper") or v is not None}
    if upd: set_state(c, u.id, **upd)
    if upd.get("vault"):
        from .vault_privacy import moved_in
        moved_in(db, u.id, c.id)
    db.commit()
    if "locked" in upd:
        from .duress import relock; relock(db, u.id)     # open decoy sockets get the new hidden set
    from .realtime import publish
    publish(c.members if b.accept or "fadeSec" in b.model_dump(exclude_unset=True) else [u.id], {"type": "conv.updated", "convId": c.id})
    return conv_json(db, c, u)

@router.get("/conv/{cid}/messages")
def get_messages(cid: str, limit: int = Query(100, ge=1), before: int | None = None, beforeId: str | None = Query(default=None, max_length=40), peek: bool = False, planned: Literal["inline", "apart"] = "inline", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Newest `limit` (≤100) messages, oldest first. Page back with before=<at of the oldest message you have>; add
    beforeId=<its id> to page exactly (messages sharing that millisecond are split by id, matching the sort order).
    peek=1: the same rows, but reading them marks nothing read or delivered and tells nobody (chat backup)."""
    c = get_conv(db, cid, u); limit = min(limit, 100); now = M.now_ms()
    from . import private_chats as PCx; PCx.reading(db, u, c)  # CAT10K M028: locked chat needs an unlock token
    q = select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, or_(M.ChatMsg.expires_at == None, M.ChatMsg.expires_at > now),  # noqa: E711
                                or_(M.ChatMsg.send_at == None, M.ChatMsg.send_at <= now, M.ChatMsg.sender == u.id))  # noqa: E711
    from .chat_story_extras import since
    if (cut := since(db, c, u.id)): q = q.where(M.ChatMsg.at >= cut)      # groupHistory: what this member may read
    if planned == "apart": q = q.where(or_(M.ChatMsg.send_at == None, M.ChatMsg.send_at <= now))   # noqa: E711  (newer apps show them in GET /conv/{cid}/planned)
    if before is not None:
        q = q.where(or_(M.ChatMsg.at < before, and_(M.ChatMsg.at == before, M.ChatMsg.id < beforeId))) if beforeId else q.where(M.ChatMsg.at < before)
    hidden = list(((c.state or {}).get(u.id) or {}).get("hidden") or [])  # V7: "Delete for me"
    if hidden: q = q.where(M.ChatMsg.id.notin_(hidden))   # before the limit: a short page must mean "nothing older"
    msgs = list(reversed(db.scalars(q.order_by(M.ChatMsg.at.desc(), M.ChatMsg.id.desc()).limit(limit)).all()))
    from .realtime import feature, publish
    rr = feature(db, u, "readReceipts")
    newly = {}
    if not peek:
        if rr: newly = mark_delivered_ids(db, u, msgs)
        if before is None:
            n = unread_count(db, c, u) if c.group and feature(db, u, "rajiCatchUp") is True else 0      # Catch me up: opening a chat from a notice marks it read before the list has loaded
            set_state(c, u.id, lastRead=now, **({"opened": {"n": n, "at": now}} if n else {}))
        db.commit()
    for s_, mid in newly.items(): publish([s_], {"type": "receipt", "convId": c.id, "messageId": mid, "userId": u.id, "kind": "delivered", "at": now})
    st = statuses(db, msgs, u, c) if rr else {}
    drops = shared_posts(db, msgs, u)
    return [msg_json(db, m, u, st.get(m.id, ""), drops) for m in msgs]

from .receipts import mark_delivered_ids, statuses

class ReadIn(BaseModel): upTo: str = Field(min_length=1, max_length=40)
@router.post("/conv/{cid}/read")
def read_upto(cid: str, b: ReadIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = get_conv(db, cid, u)                                               # sweep 3: a decoy session can't mark a locked chat read
    from . import private_chats as PCx; PCx.reading(db, u, c)
    from .receipts import mark
    return {"ok": True, "at": mark(db, u, cid, b.upTo, "read")}

def publish_msg(db: Session, c: M.Conv, m: M.ChatMsg, kind: str = "message.new"):
    """After commit: every member gets the message in their own shape (from:"me" on the sender's other devices)."""
    from .realtime import publish, hub
    if m.send_at and m.send_at > M.now_ms(): return
    if kind == "message.new":
        online = hub.online_many(i for i in c.members if i != m.sender)
        sender = db.get(M.User, m.sender)
        from .realtime import feature
        if online and sender and feature(db, sender, "readReceipts"):
            from sqlalchemy.dialects.postgresql import insert
            now = M.now_ms()      # a phone that fetches the chat right now writes the same row (receipts.mark_delivered_ids): that must not stop the message
            db.execute(insert(M.MessageReceipt).values([{"message_id": m.id, "user_id": i, "delivered_at": now} for i in sorted(online)]).on_conflict_do_nothing()); db.commit()
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(c.members or [""])))}; same: dict[str, tuple[dict, list]] = {}
    kinds: dict[tuple, tuple[bool, bool]] = {}      # scale: the two meta switches once per kind of reader (place, role, city, language), not per member
    ended = set()
    if c.group:      # R164 Guest Window: an ended guest gets no frame of any kind (an edit or a reaction too), and is told the group is gone
        from .routes_groups import guest_over
        ended = {i for i in c.members if guest_over(c, i)}
        if ended: publish(list(ended), {"type": "conv.removed", "convId": c.id})
    for i in c.members:
        if i in ended: continue
        if viewer := users.get(i):
            k = _reader_kind(viewer)
            if k not in kinds: kinds[k] = _meta_flags(db, viewer)
            evt = {"type": kind, "convId": c.id, "message": msg_json(db, m, viewer, flags=kinds[k])}; same.setdefault(json.dumps(evt, sort_keys=True, default=str), (evt, []))[1].append(i)
    for evt, who in same.values(): publish(who, evt)      # most members see the same: one event for all of them, not one each

def one_to_one_ok(db: Session, u: M.User, other: str, linked: bool = False):
    """The ONE rule for writing to one person (Hush and the legacy chats): not blocked either way, not gone or leaving
    (suspended, erased, deletion pending: leaving.gone_for), and their "nobody" setting unless friends. Refuses with 403."""
    from .leaving import gone_for
    t = db.get(M.User, other)
    if blocked_between(db, u.id, other) or gone_for(u, t) or (prof(t)["who_can_message"] == "nobody" and not are_friends(db, u.id, t.id) and not linked):      # a live VibeLink is the person's own yes
        raise HTTPException(403, "You can't message this person")

VIBE_REPLY = "Replied to your Vibe "      # the start of a Vibe reply; it does not count against limits.requestMessages

def check_can_send(db: Session, c: M.Conv, u: M.User, but: str = "", attachment: bool = False):
    if my_state(c, u.id).get("request"): set_state(c, u.id, request=False)      # owner 13 Dec: replying accepts the request (it leaves their Requests folder)
    if not c.group and "_link" in (c.state or {}):      # R167.13 VibeLink: until its end, and only what the link allows
        from .vibe_link import link_refuses
        if (why := link_refuses(db, c, u.id, attachment)): raise HTTPException(403, why)
    if c.group:
        from .routes_groups import can_post
        if not can_post(c, u.id, db): raise HTTPException(403, "Only admins can post in this group")
        from .routes_groups import slow_wait  # curated #063 slow mode
        if (wait := slow_wait(db, c, u.id)): raise HTTPException(429, {"code": "slow_mode", "message": f"Slow mode is on — you can post again in {wait} s", "retryAfterSec": wait})
    others = [i for i in c.members if i != u.id]
    linked = not c.group and isinstance((c.state or {}).get("_link"), dict) and (c.state["_link"].get("until") or 0) > M.now_ms()
    if not c.group and others: one_to_one_ok(db, u, others[0], linked)
    if not c.group and not others:      # R164 "Message yourself": written into only while its switch is on
        from .realtime import feature
        if not feature(db, u, "selfChat"): raise HTTPException(403, "Message yourself is switched off")
    if any((c.state or {}).get(i, {}).get("request") for i in others):
        # owner 13 Dec "message anyone": by default no count before the request is accepted (limits.requestMessages 0 = no limit); the receiver's
        # requests folder, friends-only switch, block, report, mute and the under-18 rules still apply (checked above), plus a flood limit per hour.
        # A reply to their Vibe never counts.
        from .user_app import setting as ua_setting
        mine = select(func.count()).select_from(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.sender == u.id, M.ChatMsg.id != but, ~M.ChatMsg.text.startswith(VIBE_REPLY))
        lim = max(0, min(20, int(ua_setting(db, "limits.requestMessages", u) or 0)))
        if lim and db.scalar(mine) >= lim: raise HTTPException(409, f"Wait until they accept your message request: up to {lim} message{'' if lim == 1 else 's'} go before that")
        hr = max(1, min(200, int(ua_setting(db, "limits.requestMessagesPerHour", u) or 20)))
        if db.scalar(mine.where(M.ChatMsg.at > M.now_ms() - 3_600_000)) >= hr: raise HTTPException(429, f"They haven’t replied yet: up to {hr} messages an hour until they do")

def add_message(db: Session, c: M.Conv, u: M.User, kind: str, text: str, **kw) -> M.ChatMsg:
    if c.group and any(isinstance(v, dict) and v.get("guestUntil") for v in (c.state or {}).values()):      # R164 Guest Window: ended guests are out before it is sent
        from .routes_groups import expire_guests; expire_guests(db, c)
    if c.group and kw.get("attachment"): from .routes_groups import need_media; need_media(db, c, u, kw["attachment"])
    urgent = kw.pop("urgent", False)  # P05: notice only; not stored on the message
    held = kw.get("send_at")   # chat_due.hold(): waits, nobody else sees it; the rules are asked again at its time
    base = held or M.now_ms(); exp = kw.pop("expires_at", None)
    m = M.ChatMsg(conv_id=c.id, sender=u.id, kind=kind, text=text, at=base, expires_at=exp if held else fade_at(c, base, exp, db, u), **kw)
    db.add(m); db.flush()
    if not held: announce(db, c, u, m, urgent)
    return m

def fade_at(c: M.Conv, base: int, exp: int | None, db: Session | None = None, u: M.User | None = None) -> int | None:
    """The time a message leaves: its own expiry, or the chat's privacy mode while it is in force (R44 item 4: master AND mode AND chosen)."""
    if db is not None:
        from .chat_privacy import in_force
        sec = in_force(db, c, u)
    else: sec = c.fade_sec
    fade = (base + sec * 1000) if sec else None
    return min(x for x in (exp, fade) if x) if (exp or fade) else None

STICKER_RE = re.compile(r"\[\[(v|b):\d{1,4}\]\]|\[\[s:\d\.\d\.[^\]]+\]\]"); CARD_RE = re.compile(r"\[\[(mystery|timer|place|way|id|touch|bounce|beat|kolam|game|deck|swara|relay|line):[\s\S]*\]\]")
CARD_SAYS = {"way": "Sent you a way", "touch": "Sent you a touch message", "bounce": "Sent bouncing stickers", "beat": "Sent a beat", "kolam": "Sent a kolam", "game": "Sent you a game", "deck": "Sent you study cards", "swara": "Sent you a singing lesson", "relay": "Passed you a beat", "line": "Sent you a line to sing along"}
def notice_words(text: str | None) -> str:
    """What a notice may say about a message: never a sticker's code, a Mystery Drop's secret or a place's coordinates."""
    t = (text or "").strip()
    from .chat_moods import plain as _mood_names      # ":joy-mango-dots:" reads "Sunny"
    card = CARD_RE.fullmatch(t)
    return "Sent a sticker" if STICKER_RE.fullmatch(t) else CARD_SAYS.get(card[1], "Sent a card") if card else _mood_names(text or "New message")[:80]

def priority(db: Session, to: str, frm: str) -> bool:
    """R164 L1282 Priority Circle (features.priorityCircle, OFF): my priority contacts (notifRules.priority) also reach me through a muted chat. Still friends and not blocked, asked now."""
    from .realtime import feature
    t = db.get(M.User, to)
    from .notif_rules import rules      # ONE list of priority people (CAT10K M024 notifRules.priority, which already breaks through quiet hours); no second one
    if not t or frm not in (rules(t).get("priority") or []) or not feature(db, t, "priorityCircle"): return False
    return are_friends(db, to, frm)

def announce(db: Session, c: M.Conv, u: M.User, m: M.ChatMsg, urgent: bool = False):
    """What a message that is delivered now sets off (at once, or at its planned time through chat_due.deliver)."""
    quiet = isinstance(m.ref, dict) and m.ref.get("silent") is True     # audit-A H8: no notice, no push; the chat and its unread count still show it
    c.last_at = max(c.last_at or 0, m.at or 0)      # R104: the inbox is ordered and paged by this in SQL
    kind, text, enc = "voice" if (m.ref or {}).get("type") == "voiceOnce" else m.kind, m.text, m.enc
    if not c.group and kind not in ("system",):
        from .routes_micro import bump_flame
        for t in c.members:
            if t != u.id: bump_flame(db, u.id, t)
    if not c.group:
        for t in c.members:
            if t != u.id and not quiet and (not is_muted(my_state(c, t)) or priority(db, t, u.id)):
                body = {"viewonce": "View-once message", "snap": "Sent you a Quick Look", "voice": "Voice note"}.get(kind) or ("Sent a file" if kind == "file" and not text else "Sent a card" if not text and (m.ref or {}).get("type") == "thing" else notice_words(text))
                if enc: body = "New message"  # E2EE: never put content in notices / pushes
                elif isinstance(m.meta, dict) and m.meta.get("fx") in _HIDE_FX: body = "Hidden message"      # chatSendFx hide group: hidden until opened, so never in a notice
                chat_notice(db, t, "message", f"{'Urgent · ' if urgent else ''}New message from {u.name}", body, "ChatRoom", {"id": c.id, **({"urgent": True} if urgent else {})})
    if c.group and not quiet:
        from . import group_notices; group_notices.track(db, u, m)
    if c.group and "@" in (text or "") and not enc:
        import re as _re
        handles = {"@" + h.lower() for h in _re.findall(r"@([a-z0-9._]{3,20})", text.lower())}; told: set = set()
        if handles:
            hit = [t for t in db.scalars(select(M.User).where(M.User.id.in_([i for i in c.members if i != u.id]), M.User.handle.in_(handles))) if not t.suspended]
            # R114 port of e082dfaee: a block either way (and leaving / deactivated) stops the mention notice, as it stops a direct message; one query for all.
            from .leaving import Away
            away = Away(db, u).among({t.id for t in hit}) if hit else set()
            for t in hit:
                told.add(t.id)
                if t.id not in away and not quiet and (not is_muted(my_state(c, t.id)) or priority(db, t.id, u.id)): chat_notice(db, t.id, "mention", f"{u.name} mentioned you in {c.title}", "Hidden message" if isinstance(m.meta, dict) and m.meta.get("fx") in _HIDE_FX else notice_words(text), "ChatRoom", {"id": c.id})
        if not quiet:
            from .social_extras import everyone; everyone(db, c, u, m, told)      # @everyone (groupEveryone, OFF)

class PollIn(BaseModel):
    q: str = Field(min_length=1, max_length=200); options: list[str] = Field(min_length=2, max_length=6)
    right: int | None = Field(default=None, ge=0, le=9); why: str | None = Field(default=None, max_length=200)      # quizPolls (OFF): which answer is right, and why
    pics: list[Annotated[str, Field(pattern=r"^/media/[A-Za-z0-9]+\.[a-z0-9]+$", max_length=200)] | None] | None = Field(default=None, max_length=6)      # chatPollPics (OFF): one picture per choice
class AttachIn(BaseModel):
    url: str = Field(pattern=r"^/media/[A-Za-z0-9]+\.[a-z0-9]+$")
    poster: str | None = Field(default=None, pattern=r"^/media/[A-Za-z0-9]+\.(jpg|jpeg|png|webp)$")   # CALLS_15DEC #13: a video's cover (chatVideoTrim)
B64 = r"^[A-Za-z0-9+/]+={0,2}$"
class EncIn(BaseModel):
    """v1: one box sealed to one device. v2: one box per recipient device public key (peer's devices + sender's own)."""
    v: Literal[1, 2]; nonce: str = Field(pattern=B64, min_length=32, max_length=32)
    box: str | None = Field(default=None, pattern=B64, min_length=24, max_length=11_000)
    boxes: dict[str, str] | None = None
    senderKey: str = Field(pattern=B64, min_length=44, max_length=44)
    fc: str | None = Field(default=None, pattern=B64, min_length=88, max_length=88)   # L1531 franking commitment (app/franking.py)
    @model_validator(mode="after")
    def _shape(self):
        if self.v == 1:
            if not self.box or self.boxes is not None: raise ValueError("v1 needs box only")
        else:
            if self.box is not None or not self.boxes or len(self.boxes) > 10: raise ValueError("v2 needs 1-10 boxes")
            for k, b in self.boxes.items():
                if len(k) != 44 or not re.match(B64, k) or not (24 <= len(b) <= 11_000) or not re.match(B64, b): raise ValueError("bad box")
        return self
class MegolmIn(BaseModel):
    """#54 Sealed (v3): an m.room.encrypted content object produced by the device's audited Megolm engine. Opaque to us."""
    algorithm: Literal["m.megolm.v1.aes-sha2"]; ciphertext: str = Field(min_length=16, max_length=60_000)
    session_id: str = Field(min_length=10, max_length=100); sender_key: str | None = Field(default=None, max_length=100); device_id: str | None = Field(default=None, max_length=40)
from .moments import SnapLook
class MsgIn(BaseModel):
    sealed: MegolmIn | None = None
    id: str | None = Field(default=None, pattern=r"^[\w-]{3,40}$"); attachment: AttachIn | None = None
    text: str = Field(default="", max_length=4000); kind: Literal["text", "poll", "viewonce", "ping", "file", "voice", "snap", "contact"] = "text"
    contactId: str | None = Field(default=None, max_length=40)  # EM-12-020: share someone's @ID card (never their phone or email)
    durationSec: int | None = Field(default=None, ge=1, le=300); enc: EncIn | None = None
    encFiles: list[str] = Field(default=[], max_length=10)      # features.e2eeMedia: the encrypted photos/videos whose keys are inside enc
    privateReplyTo: str | None = Field(default=None, max_length=40)      # replyPrivately: the group message this answers in our chat of two
    replyTo: str | None = Field(default=None, max_length=40); poll: PollIn | None = None; viewOnce: bool = False; sendAt: int | None = None
    noForward: bool = False   # roadmap M52 share permission (features.fileSharePermission, OFF): the sender asks that this file isn't forwarded
    round: bool = False       # round video message (features.roundVideo, OFF): this video is shown in a circle and plays in the chat
    selfie: bool = False      # L1284 Reaction Selfie (features.reactionSelfie, OFF): this photo reply is a selfie reacting to replyTo
    # HGV2-17 Peekvault: a view-once text can allow 1 or 3 opens per person and/or close after a time window
    viewLimit: Literal[1, 3] = 1; viewForSec: int | None = Field(default=None, ge=60, le=7 * 86400)
    # Proposal P06: this one message (e.g. a sensitive file) disappears after a while. Doesn't recall copies already downloaded.
    expireAfterSec: Literal[3600, 86400, 604800] | None = None
    urgent: bool = False  # proposal P05 quiet escalation (1:1, friends, recipient opted in, ≤ 3 a day)
    silent: bool = False  # audit-A H8: delivered and counted as unread, but no notice and no push (features.silentMessages, per section)
    showSec: int | None = Field(default=None, ge=1, le=3600); replay: Literal["once", "one", "many"] | None = None   # Moments (#335)
    look: SnapLook | None = None   # R150: what is drawn over a Zap when it is opened
    thread: bool = False; topic: str | None = Field(default=None, max_length=24)   # R164 group threads / topics (group_threads)
    effect: str | None = Field(default=None, max_length=20)   # chatSendFx (OFF): one of the 37 send effects, checked by chat_moods.check_effect
@router.post("/conv/{cid}/messages")
def send(cid: str, b: MsgIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    return send_into(db, get_conv(db, cid, u), b, u)

def attachment_flag(media_kind: str | None) -> str:
    """R184 item 4: the switch for a chat attachment by its media kind (photo, video, or any other file as a document)."""
    return {"image": "chatPhotos", "video": "chatVideos", "audio": "voiceNotes"}.get(media_kind or "", "chatDocuments")      # an audio file is a voice note: voiceNotes, not documents


def send_into(db: Session, c: M.Conv, b: MsgIn, u: M.User, ref: dict | None = None, broadcast: bool = False, dry: bool = False, defer: bool = False, checked: bool = False):
    """The one message-send path (all checks: privacy/blocks, trust, group tools, feature switches, attachment owner/size/type).
    `ref` lets callers such as Blink replies (routes_v6.reply_spark) attach context; it never overrides a contact/peek ref.
    dry: every check, nothing stored (returns None). defer: stored but not committed nor published (returns the row): send_batch commits once.
    checked: the trust and group checks already ran (send_batch's dry pass) and are skipped: they may commit, and must not mid-store."""
    from .user_app import setting as _setting
    _mx = int(_setting(db, "limits.messageTextMax", u) or 4000)   # R96: admins may lower it (4000 = the model's ceiling)
    if b.text and len(b.text) > _mx: raise HTTPException(422, f"A message is at most {_mx} characters")
    from .realtime import feature as _feature
    if b.text and (card := CARD_SWITCH.get((CARD_KIND.match(b.text) or [None, ""])[1])) and not _feature(db, u, card) and not (card == "placeDrop" and _place_from_map(db, u)): raise HTTPException(403, "This card is turned off")      # L1792: the admin's switch, on the server too
    from .review_account import NO, marked
    if b.kind == "contact" and marked(db, u.id): raise HTTPException(403, NO)
    from .teen_quiet import check as _teen_quiet; _teen_quiet(db, c, u)   # owner 21 Dec: teen quiet hours (teenQuiet OFF)
    if b.id and (ex := db.get(M.ChatMsg, b.id)):  # v4 idempotent re-send from the offline outbox
        if ex.sender != u.id or ex.conv_id != c.id: raise HTTPException(409, "Message id exists")
        return msg_json(db, ex, u)
    check_can_send(db, c, u, attachment=bool(b.attachment))
    if b.privateReplyTo:
        from .chat_story_extras import private_reply
        if b.enc or b.sealed: raise HTTPException(400, "An encrypted message carries its own quote")
        ref = private_reply(db, c, u, b.privateReplyTo)
    from .routes_trust import check_message
    said = " ".join(x for x in (b.text, b.look.words() if b.look else "") if x)   # words drawn on a Zap follow the same rules
    if not checked:
        check_message(db, u, c, said, broadcast)      # broadcast: server-only, from biz_tools.cast
        from . import group_tools  # CAT10K M029/M030: announcements-only, mute/restriction, slow mode, keyword filter
        group_tools.check_send(db, c, u, said, bool(b.enc), attachment=bool(b.attachment))
    once = b.viewOnce and b.kind == "voice"      # voiceOnce: kept and opened like a Zap, so the sound is never given out with the message
    now = M.now_ms(); kind = "snap" if once else "viewonce" if b.viewOnce else ("poll" if b.poll else (b.kind if b.kind in ("voice", "snap") else ("file" if b.attachment else b.kind)))
    from .realtime import feature
    flag = {"voice": "voiceNotes", "snap": "snaps", "poll": "polls", "viewonce": "viewOnce"}.get(kind)
    if once:
        flag = "voiceOnce"
        if not feature(db, u, "voiceNotes"): raise HTTPException(403, "Not enabled")
        if b.enc or b.sealed: raise HTTPException(409, "A voice message that plays once can't be end-to-end encrypted yet")
    if flag and not feature(db, u, flag): raise HTTPException(403, "Not enabled")
    if c.group and kind in ("viewonce", "snap"):
        from .routes_groups import once_ok
        if not once_ok(db, c, u.id): raise HTTPException(403, "This group's admins turned view-once messages off")
    if b.sendAt is not None and not feature(db, u, "sendLater"): raise HTTPException(403, "Send later is turned off")
    if (b.enc or b.sealed) and team_shared(db, c): raise HTTPException(409, "This chat is shared with the business's team, so it isn't encrypted right now. Nothing was sent.")
    enc = None; extra_kw = {}
    ek = kind      # what the encryption checks see: a sealed view-once is an encrypted text that opens once
    if kind == "viewonce" and (b.enc or b.sealed):
        if not feature(db, u, "sealedViewOnce"): raise HTTPException(403, "View-once can't be end-to-end encrypted here yet")
        if c.group: raise HTTPException(409, "Encrypted view-once is only for one-to-one chats")
        if b.viewLimit != 1 or b.viewForSec or b.sendAt is not None: raise HTTPException(400, "An encrypted view-once message opens once and is sent now")
        ek = "text"; extra_kw["ref"] = {"type": "sealedOnce"}
    if b.enc:
        if not feature(db, u, "e2ee"): raise HTTPException(403, "Not enabled")
        if ek != "text" or b.text.strip() or b.attachment: raise HTTPException(400, "Encrypted messages carry only enc (kind text)")
        if c.group: raise HTTPException(409, "Group chats can't be encrypted yet")
        from .e2ee_devices import on as _device_check
        check_boxes(c.members, u.id, e2ee_ready(db, set(c.members)), b.enc, strict=_device_check(db))
        enc = b.enc.model_dump(exclude_none=True); extra_kw["enc"] = enc
        if b.encFiles: enc["files"] = sealed_files(db, u, c.id, b.encFiles)
    elif b.encFiles: raise HTTPException(400, "Encrypted files travel only in an encrypted message")
    if b.sealed:
        if not feature(db, u, "sealed"): raise HTTPException(403, "Sealed encryption is turned off")
        if c.group and not feature(db, u, "sealedGroups"): raise HTTPException(403, "Sealed encryption in groups is turned off")   # R23: groups have their own switch (waits on the r.4(2) legal sign-off)
        if b.enc or ek != "text" or b.text.strip() or b.attachment: raise HTTPException(400, "Sealed messages carry only the encrypted content (kind text)")
        enc = {"v": 3, "megolm": b.sealed.model_dump(exclude_none=True)}; extra_kw["enc"] = enc   # works in 1:1 and group chats
        if c.group and not ((c.state or {}).get("_g") or {}).get("sealedAt"):      # R164: from now on this group is end-to-end encrypted (bots may not post in it)
            from .routes_groups import save as _gsave; _g = dict((c.state or {}).get("_g") or {}); _g["sealedAt"] = now; _gsave(c, _g)
    if b.sendAt is not None and not (now < b.sendAt <= now + 30 * DAY): raise HTTPException(400, "Choose a time in the next 30 days")
    if b.sendAt is not None and waiting_count(db, c.id, u.id) >= MAX_WAITING: raise HTTPException(409, f"You can plan up to {MAX_WAITING} messages in a chat")
    text = b.text.strip(); poll = None; att = None
    if kind == "poll":
        if not b.poll or any(not o.strip() or len(o) > 80 for o in b.poll.options): raise HTTPException(400, "A poll needs a question and 2–6 options")
        from .more_chat import quiz_in
        from .social_more import poll_pics
        pics = poll_pics(db, u, b.poll.pics, len(b.poll.options))
        poll = {"q": b.poll.q.strip(), "options": [{"text": o.strip(), "votes": 0, **({"pic": x} if x else {})} for o, x in zip(b.poll.options, pics)], "voters": {}, **quiz_in(db, u, b.poll.right, b.poll.why, len(b.poll.options))}
        if not dry:
            for x in filter(None, pics): grant_media(db, x.split("/")[-1].split(".")[0], c.id)
    elif kind in ("file", "voice", "snap"):
        if not b.attachment: raise HTTPException(400, f"A {kind} message needs an attachment")
        mf = db.get(M.MediaFile, b.attachment.url.split("/")[-1].split(".")[0])
        from .gif_library import is_shared_gif
        if not mf or (mf.owner_id != u.id and not (kind == "file" and is_shared_gif(db, mf.id))): raise HTTPException(400, "Upload the file first")
        if mf.kind == "sealed": raise HTTPException(400, "An encrypted file goes only inside an encrypted message")
        if kind == "file" and not feature(db, u, attachment_flag(mf.kind)): raise HTTPException(403, "That kind of file is switched off in chats")      # R184 item 4
        from .transfer_limits import fits_section; fits_section(db, u, mf, "hush")   # R96: a chat is Hush, whatever the upload claimed
        from .user_app import setting as ua_setting
        if mf.size and mf.size > ua_setting(db, "limits.fileMaxMB", u) * 1024 * 1024: raise HTTPException(413, f"Files in chats must be {ua_setting(db, 'limits.fileMaxMB', u)} MB or smaller")
        att = {"url": b.attachment.url, "name": mf.name or b.attachment.url.split("/")[-1], "size": mf.size, "mime": mf.mime, "kind": mf.kind}
        if kind == "file" and mf.kind in ("image", "video"):
            if not feature(db, u, "chatMedia"): raise HTTPException(403, "Not enabled")
            if mf.kind == "video":
                if mf.duration_sec and mf.duration_sec > (vmx := ua_setting(db, "limits.chatVideoMaxSec", u)) + 0.5: raise HTTPException(400, f"Chat videos must be {vmx} seconds or shorter")
                if mf.duration_sec: att["durationSec"] = round(mf.duration_sec, 1)
                if b.attachment.poster:
                    if not feature(db, u, "chatVideoTrim"): raise HTTPException(403, "Video covers aren't available")
                    pf = db.get(M.MediaFile, b.attachment.poster.split("/")[-1].split(".")[0])
                    if not pf or pf.owner_id != u.id or pf.kind != "image" or pf.scan_status != "clean": raise HTTPException(400, "Use a cover you made yourself")
                    att["poster"] = b.attachment.poster
        if kind == "voice" or once:
            if not (mf.mime or "").startswith("audio/"): raise HTTPException(400, "A voice note must be audio")
            if not b.durationSec: raise HTTPException(400, "durationSec (1–300) is required")
            if max(getattr(mf, "duration_sec", None) or 0, b.durationSec) > (vn := ua_setting(db, "limits.voiceNoteMaxSec", u)) + 0.5: raise HTTPException(400, f"Voice notes are at most {vn} seconds")
            att["durationSec"] = b.durationSec
        if once:
            from .chat_story_extras import ONCE_DAYS
            att = {**make_snap(db, mf, b.attachment.url, ("audio",)), "durationSec": b.durationSec}
            extra_kw["expires_at"] = (b.sendAt or now) + ONCE_DAYS * DAY; extra_kw["ref"] = {"type": "voiceOnce", "showSec": b.durationSec, "replay": "once"}
        elif kind == "snap":
            att = make_snap(db, mf, b.attachment.url)
            extra_kw["expires_at"] = (b.sendAt or now) + DAY
            from .moments import moment_ref, snap_look
            extra_kw["ref"] = {**moment_ref(db, b.showSec, b.replay), **snap_look(db, u, b.look)}
        elif not dry: grant_media(db, mf.id, c.id)     # a dry pass grants nothing: a later check's commit would keep it
    elif kind == "contact":
        if not feature(db, u, "chatContacts"): raise HTTPException(403, "Sharing contacts in chats is switched off")      # R184 item 4: before the lookup
        t = db.get(M.User, b.contactId or "")
        if not t or t.suspended or (t.profile or {}).get("hidden") or blocked_between(db, u.id, t.id): raise HTTPException(404, "Can't share that person")
        extra_kw["ref"] = {"type": "contact", "id": t.id, "handle": t.handle, "name": t.name}; text = text or f"{t.name} (@{t.handle.lstrip('@')})"
    elif not text and not enc: raise HTTPException(400, "Empty message")
    if kind == "viewonce" and (b.viewLimit != 1 or b.viewForSec):
        extra_kw["ref"] = {"type": "peek", "limit": b.viewLimit, "until": (b.sendAt or now) + b.viewForSec * 1000 if b.viewForSec else None}
    if b.replyTo:
        r = db.get(M.ChatMsg, b.replyTo)
        if not r or r.conv_id != c.id or not visible(r, u, now): raise HTTPException(400, "Reply target not in this chat")
        # L1270: a photo chain takes photos, not words; only while the switch is on for the sender, and not in a sealed message,
        # where the server can't see what was attached (the app asks there)
        if isinstance(r.ref, dict) and r.ref.get("type") == "photoChain" and not enc and __import__("app.realtime", fromlist=["feature"]).feature(db, u, "photoReplyChain") is True:
            if not (att and str(att.get("mime") or "").startswith("image/")): raise HTTPException(400, "This chain takes photos. Reply with a photo")
    if b.selfie:      # L1284: one photo answering one message; shown round by the app. Nothing else about it is new: it is a photo reply
        from .realtime import feature
        if feature(db, u, "reactionSelfie") is not True: raise HTTPException(403, "Selfie reactions aren't available")
        if not b.replyTo and not (isinstance(ref, dict) and ref.get("type") == "selfiePost"): raise HTTPException(400, "A selfie reaction answers a message")   # or a Drop (L1159)
        if enc: raise HTTPException(400, "Selfie reactions aren't in sealed chats yet")      # the mark would sit beside the ciphertext in the clear (bg vibeloop2): a later version puts it inside the seal
        if not (att and str(att.get("mime") or "").startswith("image/")): raise HTTPException(400, "A selfie reaction is one photo")
        extra_kw["meta"] = {**(extra_kw.get("meta") or {}), "selfie": True}
    if b.round:
        from .feature_center import may
        if feature(db, u, "roundVideo") is not True or not may(db, u, "roundVideo"): raise HTTPException(403, "Round video messages aren't available")
        if enc: raise HTTPException(400, "Round video messages aren't in sealed chats yet")
        if kind != "file" or not (att and str(att.get("mime") or "").startswith("video/")): raise HTTPException(400, "A round video message is one video")
        from .user_app import limit as _lim
        if (att.get("durationSec") or 0) > (mx := _lim(db, "limits.roundVideoMaxSec", 60, 5, 120, user=u)) + 0.5: raise HTTPException(400, f"Round video messages are at most {mx} seconds")
        extra_kw["meta"] = {**(extra_kw.get("meta") or {}), "round": True}
    if b.noForward:      # M52: only for a file, only with the switch; kept with the message's other marks
        from .realtime import feature
        if feature(db, u, "fileSharePermission") is not True: raise HTTPException(403, "Share permission isn't available")
        if not att: raise HTTPException(400, "Only a file can be kept from forwarding")
        extra_kw["meta"] = {**(extra_kw.get("meta") or {}), "noFwd": True}
    extra = {"id": b.id} if b.id else {}
    if b.urgent:
        other = next((i for i in c.members if i != u.id), None); t = db.get(M.User, other) if other and not c.group else None
        if not t or not are_friends(db, u.id, t.id): raise HTTPException(403, "Urgent is only for one-to-one chats with friends")
        if (((t.settings or {}).get("hush") or {}).get("allowUrgent") or "nobody") != "friends": raise HTTPException(403, f"{t.name} doesn't accept urgent messages")
        day_ago = now - DAY; log = [x for x in (my_state(c, u.id).get("urgentLog") or []) if x > day_ago]
        if len(log) >= 3: raise HTTPException(429, "You can mark at most 3 messages a day as urgent to this person")
        set_state(c, u.id, urgentLog=log + [now]); extra_kw["urgent"] = True
    if b.silent:
        from .realtime import feature
        if b.urgent: raise HTTPException(400, "A message can't be urgent and silent")
        if not feature(db, u, "silentMessages", "hush" if (c.module or "hush") == "hush" else "glow"): raise HTTPException(403, "Silent messages aren't available")
        extra_kw["ref"] = {**(extra_kw.get("ref") or ref or {}), "silent": True}
    if b.expireAfterSec and "expires_at" not in extra_kw: extra_kw["expires_at"] = (b.sendAt or now) + b.expireAfterSec * 1000
    if enc: text = "[encrypted]"
    if ref and "ref" not in extra_kw: extra_kw["ref"] = ref
    if b.thread or b.topic:
        from .group_threads import on_send; extra_kw.update(on_send(db, c, u, b.replyTo, b.thread, b.topic))
    if b.effect is not None:      # chatSendFx: refused out loud (EFFECT_NOT_PERMITTED), never dropped
        from .chat_moods import check_effect
        if kind != "text" or b.viewOnce: raise HTTPException(400, {"code": "EFFECT_NOT_PERMITTED", "message": "Effects go on written messages"})
        extra_kw["meta"] = {**(extra_kw.get("meta") or {}), "fx": check_effect(db, c, u, b.effect, bool(enc or b.sealed))}
    if dry: return None
    if b.effect is not None:
        from .chat_moods import effect_gap; effect_gap(u)
    m = add_message(db, c, u, kind, text, reply_to=b.replyTo, poll=poll, send_at=hold(b.sendAt) if b.sendAt else None, attachment=att, **extra, **extra_kw)
    from .franking import stamp; stamp(db, u, m)      # L1531: the server binds a sealed message's proof commitment (switch OFF: dropped)
    from .routes_chat2 import answered; answered(db, m)      # R164 Drop Request: a file sent as the answer marks the request sent
    if defer: return m
    db.commit(); return after_send(db, c, m, u)

def after_send(db: Session, c: M.Conv, m: M.ChatMsg, u: M.User):
    """What follows once a message is stored for good. A caller that used defer and made its own commit (biz_api.send) calls it itself."""
    publish_msg(db, c, m)
    if m.reply_to and (r := db.get(M.ChatMsg, m.reply_to)) and isinstance(r.ref, dict) and r.ref.get("type") == "filereq": publish_msg(db, c, r, "message.updated")
    out = msg_json(db, m, u)
    if not c.group:
        from . import biz_tools; biz_tools.after_message(db, c, m, u)      # R163: away or greeting message of a business (switches OFF)
        from . import rji_auto, rji_shield; rji_auto.after_message(db, c, m, u); rji_shield.after_message(db, c, m, u)   # R192: the receiver's RAJI rule and RAJI Shield scam check (switches OFF)
        from . import shop_chat_order; shop_chat_order.after_message(db, c, m, u)      # 27 Dec: a store's greeting and products on hello (shopChatMenu, OFF)
    return out

ALBUM_EXT = {"jpg", "jpeg", "png", "webp", "heic", "gif", "mp4", "mov", "m4v", "webm"}
class BatchIn(BaseModel): items: list[MsgIn] = Field(min_length=1, max_length=50); album: bool = False      # M22: send the photos/videos as one album (features.chatAlbums, OFF)
@router.post("/conv/{cid}/messages/batch")
def send_batch(cid: str, b: BatchIn, req: Request, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    """L1203/L1204/L1208 (features.chatMultiSend, OFF): several files of any type in one go, each its own message, in order.
    All or nothing: every item goes through send_into's checks first (dry), and only then are they stored and committed together."""
    from .realtime import feature
    from .user_app import setting as ua_setting
    if not feature(db, u, "chatMultiSend"): raise HTTPException(403, "Sending several files at once is turned off")
    mx = max(1, min(50, int(ua_setting(db, "limits.chatMultiSendMax", u) or 10)))
    if len(b.items) > mx: raise HTTPException(400, f"Up to {mx} files at once")
    c = get_conv(db, cid, u)
    album = None
    if b.album:      # M22 album: the same messages, each marked with one album id so readers show them as one grid
        if feature(db, u, "chatAlbums") is not True: raise HTTPException(403, "Albums are turned off")
        if len(b.items) < 2: raise HTTPException(400, "An album needs at least 2 photos or videos")
        if any(not (x.attachment and x.attachment.url.rsplit(".", 1)[-1].lower() in ALBUM_EXT) for x in b.items): raise HTTPException(400, "An album takes photos and videos only")
        album = {"type": "album", "id": M.nid("alb"), "n": len(b.items)}
    for x in b.items:
        if x.kind != "file" or not x.attachment or x.enc or x.sealed or x.encFiles or x.poll or x.viewOnce or x.sendAt is not None or x.urgent or x.contactId or x.thread or x.topic:
            raise HTTPException(400, "Each item is one file (with an optional caption)")
    from .ratelimit import client_ip, enforce_write
    for _ in b.items[1:]: enforce_write("message", u.id, client_ip(req), db, u)     # each item is a message: n against the single send's limit (write_limit charged one), 429 before anything is stored
    if len({x.attachment.url for x in b.items}) != len(b.items) or len({x.id for x in b.items if x.id}) != len([x for x in b.items if x.id]): raise HTTPException(400, "The same file twice")
    try:
        for x in b.items: send_into(db, c, x, u, dry=True)
    finally: db.rollback()      # a dry run may have touched the session (grants, counters): none of it stays
    c = get_conv(db, cid, u); rows = []
    try:
        from .safety_signals import first_message
        first_message(db, u, c)     # the dry pass's count was rolled back and the store pass skips check_message: count once here, saved with the batch
        for i, x in enumerate(b.items):
            if x.id and (ex := db.get(M.ChatMsg, x.id)): rows.append((ex, False)); continue      # an outbox re-send: already there
            rows.append((send_into(db, c, x, u, ref=album and {**album, "i": i}, defer=True, checked=True), True))     # checks (and group flood counts) ran once per item in the dry pass
        db.commit()
    except Exception:
        db.rollback(); raise
    for m, new in rows:
        if new: publish_msg(db, c, m)
    if not c.group:
        from . import biz_tools
        for m, new in rows:
            if new: biz_tools.after_message(db, c, m, u)
    return {"items": [msg_json(db, m, u) for m, _ in rows]}

def make_snap(db: Session, mf: M.MediaFile, url: str, kinds: tuple = ("image", "video")) -> dict:
    """Snap media: image/video, fresh (never shared or public), then served only to the sender or via the 60 s open link."""
    if mf.kind not in kinds: raise HTTPException(400, "A Zap is a photo or video")
    if mf.public or mf.view_once or db.scalar(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == mf.id).limit(1)):
        raise HTTPException(400, "Zaps need a fresh upload")
    mf.view_once = True
    return {"url": url, "name": None, "size": mf.size, "mime": mf.mime, "kind": mf.kind}

def sealed_files(db: Session, u: M.User, conv_id: str, urls: list[str]) -> list[str]:
    """Photos and videos encrypted on the phone: the sender's own .vlenc uploads, size-checked, then readable by the chat (still only as encrypted bytes)."""
    from .realtime import feature
    from .routes_uploads import media_for
    from .user_app import setting as ua_setting
    if not feature(db, u, "e2eeMedia"): raise HTTPException(403, "Encrypted photos and videos are turned off")
    if len(set(urls)) != len(urls): raise HTTPException(400, "The same file twice")
    for url in urls:
        mf = media_for(db, url)
        if not mf or mf.owner_id != u.id or mf.kind != "sealed": raise HTTPException(400, "Upload the encrypted file first")
        if mf.size and mf.size > ua_setting(db, "limits.fileMaxMB", u) * 1024 * 1024: raise HTTPException(413, f"Files in chats must be {ua_setting(db, 'limits.fileMaxMB', u)} MB or smaller")
    for url in urls:
        mid = media_for(db, url).id; grant_media(db, mid, conv_id)
        if not db.get(M.KV, (SEALED_NS, f"{mid}:{conv_id}")): db.add(M.KV(ns=SEALED_NS, key=f"{mid}:{conv_id}", value={"conv": conv_id}))
    return urls

SEALED_NS = "sealed_media"      # <media id>:<chat>: the only chats an encrypted file opens in
def sealed_reader(db: Session, m: M.MediaFile, uid: str | None) -> bool:
    if not uid: return False
    if uid == m.owner_id: return True
    for r in db.scalars(select(M.KV).where(M.KV.ns == SEALED_NS, M.KV.key.startswith(f"{m.id}:", autoescape=True))):
        c = db.get(M.Conv, r.value["conv"])
        if c and uid in c.members: return True
    return False

def grant_media(db: Session, media_id: str, conv_id: str):
    """Chat attachments are private to the conversation: /media serves them only to members (or via a signed link)."""
    if not db.get(M.MediaGrant, (media_id, conv_id)): db.add(M.MediaGrant(media_id=media_id, conv_id=conv_id))

def _may_touch(db: Session, c: M.Conv, u: M.User):
    """Changing a message (edit, react, vote, pin) in a 1:1 is refused once either has blocked the other (sweep 3)."""
    others = [i for i in c.members if i != u.id]
    if c.group or not others: return
    from .leaving import gone_for
    if blocked_between(db, u.id, others[0]) or gone_for(u, db.get(M.User, others[0])): raise HTTPException(403, "You can't change messages with this person")   # not "who can message": a chat already open stays usable


def get_msg(db: Session, mid: str, u: M.User) -> tuple[M.ChatMsg, M.Conv]:
    m = db.get(M.ChatMsg, mid)
    if not m: raise HTTPException(404, "Message not found")
    c = db.get(M.Conv, m.conv_id)
    if not c or u.id not in c.members or not visible(m, u, M.now_ms()): raise HTTPException(404, "Message not found")
    from .chat_story_extras import since
    if m.at < since(db, c, u.id): raise HTTPException(404, "Message not found")
    if my_state(c, u.id).get("locked"):                                   # sweep 3: a message is no way round its chat's lock
        from .duress import decoy
        if decoy(db): raise HTTPException(404, "Message not found")      # a decoy session: the locked chat isn't there
    from . import private_chats as PCx; PCx.reading(db, u, c)
    return m, c

class EditIn(BaseModel): text: str = Field(min_length=1, max_length=4000)
@router.get("/conv/{cid}/planned")
def planned_strip(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Your own planned (and never-sent) messages in this chat, by their time: the "planned" strip, so they don't sit at the top of the chat."""
    c = get_conv(db, cid, u)
    from . import private_chats as PCx; PCx.reading(db, u, c)
    from .chat_due import waiting, due_at
    rows = [m for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.sender == u.id, M.ChatMsg.deleted == False, M.ChatMsg.send_at > M.now_ms()).limit(100)) if waiting(m) or not_sent(m)]  # noqa: E712
    return [msg_json(db, m, u) for m in sorted(rows, key=lambda m: (not_sent(m), due_at(m) or 0))]

@router.patch("/messages/{mid}")
def edit_msg(mid: str, b: EditIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, c = get_msg(db, mid, u)
    if m.sender != u.id: raise HTTPException(403, "You can only edit your own messages")
    _may_touch(db, c, u)
    from .routes_groups import can_post
    if not can_post(c, u.id, db): raise HTTPException(403, "Only admins can post in this group")      # new words are a new post
    from .routes_trust import check_message; check_message(db, u, c, b.text)            # sweep 3: an edit passes the same filters as a send
    from . import group_tools; group_tools.check_send(db, c, u, b.text, False)
    if m.deleted or m.kind not in ("text",) or m.enc: raise HTTPException(409, "This message can't be edited")
    from .chat_due import waiting
    if not_sent(m): raise HTTPException(409, "This message wasn't sent; write it again")
    if waiting(m):      # planned, not sent yet: the writer may change it any time before; it isn't "edited" (nobody saw it), and only they hear of it
        m.text = b.text.strip(); db.commit()
        from .realtime import publish; publish([u.id], {"type": "message.updated", "convId": m.conv_id, "message": msg_json(db, m, u)}); return msg_json(db, m, u)
    from .user_app import setting as ua_setting
    if M.now_ms() - m.at > (w := ua_setting(db, "limits.editWindowMin", u)) * 60_000: raise HTTPException(409, f"Edit window ({w} min) has passed")
    from .realtime import feature
    if feature(db, u, "editHistory") and m.text != b.text.strip():
        m.meta = {**(m.meta or {}), "hist": [*((m.meta or {}).get("hist") or []), {"t": m.text, "at": M.now_ms()}][-5:]}
    m.text, m.edited = b.text.strip(), True; db.commit(); publish_msg(db, db.get(M.Conv, m.conv_id), m, "message.updated"); return msg_json(db, m, u)

@router.delete("/messages/{mid}")
def delete_msg(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .social_more import poll_atts
    from .taken_back import take_back
    m, _ = get_msg(db, mid, u)
    if m.sender != u.id: raise HTTPException(403, "You can only unsend your own messages")
    from .chat_due import waiting
    if waiting(m) or not_sent(m):     # planned or never sent: cancelled any time, and only its writer hears of it
        pics = poll_atts(m.poll); m.deleted, m.text, m.poll, m.ref, m.enc = True, "", None, None, None
        if r := db.get(M.KV, ("chat_due", m.id)): db.delete(r)
        take_back(db, m.conv_id, [m.attachment, *pics]); db.commit()
        from .realtime import publish; publish([u.id], {"type": "message.updated", "convId": m.conv_id, "message": msg_json(db, m, u)}); return msg_json(db, m, u)
    from .user_app import setting as ua_setting
    if M.now_ms() - m.at > (w := ua_setting(db, "limits.undoWindowMin", u)) * 60_000: raise HTTPException(409, f"Undo window ({w} min) has passed")
    pics = poll_atts(m.poll); m.deleted, m.text, m.poll, m.ref, m.enc, m.meta = True, "", None, None, None, None; take_back(db, m.conv_id, [m.attachment, *pics]); db.commit(); publish_msg(db, db.get(M.Conv, m.conv_id), m, "message.updated"); return msg_json(db, m, u)

class ReactIn(BaseModel):
    moji: int = Field(ge=0, le=10000)
    tok: str | None = Field(default=None, max_length=60)      # chatMoodSet: a mood emoji (":joy-mango-dots:"); moji stays for older apps
@router.post("/messages/{mid}/react")
def react(mid: str, b: ReactIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, c = get_msg(db, mid, u); _may_touch(db, c, u)
    from .chat_moods import check_reaction_token; tok = check_reaction_token(db, u, b.tok)
    db.refresh(m, with_for_update=True)          # one at a time per message: two people's reactions at once are both kept
    if m.deleted: raise HTTPException(409, "Message was unsent")
    rs = [r for r in (m.reactions or []) if r["by"] != u.id]
    if not any(r["by"] == u.id and r["moji"] == b.moji and r.get("tok") == tok for r in (m.reactions or [])): rs.append({"moji": b.moji, **({"tok": tok} if tok else {}), "by": u.id, **({"priv": True} if (((u.settings or {}).get("hush") or {}).get("privateReactions")) else {})})
    m.reactions = rs; db.commit(); publish_msg(db, db.get(M.Conv, m.conv_id), m, "message.updated"); return msg_json(db, m, u)

@router.post("/messages/{mid}/star")
def star(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, _ = get_msg(db, mid, u); s = list(m.starred_by or [])
    m.starred_by = [x for x in s if x != u.id] if u.id in s else s + [u.id]; db.commit(); return msg_json(db, m, u)

class StarLabelIn(BaseModel): label: str | None = Field(default=None, max_length=24)

@router.put("/messages/{mid}/star-label")
def star_label(mid: str, b: StarLabelIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Curated #025: your own label on a starred message (e.g. 'Recipes', 'Work'). Private to you; ≤ 1000 labelled."""
    m, _ = get_msg(db, mid, u)
    if u.id not in (m.starred_by or []): raise HTTPException(409, "Star the message first")
    from .private_account import fresh_settings; fresh_settings(db, u)
    st = dict(u.settings or {}); labels = dict(st.get("starLabels") or {}); lab = " ".join((b.label or "").split())
    if lab: labels[m.id] = lab
    else: labels.pop(m.id, None)
    if len(labels) > 1000: raise HTTPException(400, "Up to 1000 labelled messages")
    st["starLabels"] = labels; u.settings = st; db.commit(); return msg_json(db, m, u)

@router.get("/me/starred")
def starred_all(before: str | None = Query(default=None, max_length=80), limit: int = Query(50, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """My own starred messages across my chats, newest first, in one call. The same rules as each chat's message list (visible(),
    "delete for me") and as /me/files/recent for chats (still a member, never a locked chat); unsent messages left out.
    before = the `next` of the previous page ("<at>:<id>")."""
    convs = {c.id: c for c in db.scalars(select(M.Conv).where(mine(db, u))).all()}
    from . import private_chats as PCx
    ok = [cid for cid, c in convs.items() if not PCx.is_locked(db, u, c)]
    q = select(M.ChatMsg).where(M.ChatMsg.conv_id.in_(ok or [""]), M.has_member(M.ChatMsg.starred_by, u.id), M.ChatMsg.deleted == False)  # noqa: E712
    if before:
        at, _, bid = before.partition(":")
        try: at_i = int(at)
        except ValueError: raise HTTPException(400, "Bad cursor")
        q = q.where(or_(M.ChatMsg.at < at_i, and_(M.ChatMsg.at == at_i, M.ChatMsg.id < bid))) if bid else q.where(M.ChatMsg.at < at_i)
    now = M.now_ms(); labels = (u.settings or {}).get("starLabels") or {}; items = []; off = 0; more = False
    while True:      # the visible() and "delete for me" checks run per row, so page on until the page is full
        got = db.scalars(q.order_by(M.ChatMsg.at.desc(), M.ChatMsg.id.desc()).offset(off).limit(limit + 1)).all(); off += len(got)
        for m in got:
            c = convs[m.conv_id]
            if not visible(m, u, now) or m.id in (my_state(c, u.id).get("hidden") or []): continue
            if len(items) == limit: more = True; break
            others = [x for x in (db.get(M.User, i) for i in c.members if i != u.id) if x]
            items.append({**msg_json(db, m, u), "convId": c.id, "convTitle": c.title if c.group else (others[0].name if others else c.title), "starLabel": labels.get(m.id), "_at": m.at})
        if more or len(got) < limit + 1: break
    nxt = f"{items[-1]['_at']}:{items[-1]['id']}" if more else None
    return {"items": [{k: v for k, v in i.items() if k != "_at"} for i in items], "next": nxt}

@router.post("/messages/{mid}/pin")
def pin(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, c = get_msg(db, mid, u); _may_touch(db, c, u)
    if c.group:
        from .routes_groups import can_post
        if not can_post(c, u.id): raise HTTPException(403, "Only admins can pin in this group")
    if m.deleted: raise HTTPException(409, "Message was unsent")
    m.pinned = not m.pinned; db.commit(); publish_msg(db, db.get(M.Conv, m.conv_id), m, "message.updated"); return msg_json(db, m, u)

class ForwardIn(BaseModel): convId: str = Field(min_length=1, max_length=40)
@router.post("/messages/{mid}/forward")
def forward(mid: str, b: ForwardIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, _ = get_msg(db, mid, u)
    if m.deleted or m.kind in ("viewonce", "ping", "system", "snap") or m.enc: raise HTTPException(409, "This message can't be forwarded")
    if (m.meta or {}).get("noFwd") and m.sender != u.id: raise HTTPException(409, "Its sender asked that this file isn't forwarded")   # M52
    from .more_chat import refuse_private; refuse_private(_, "forwarded")      # "keep this chat private": their own messages too, what they answer is in them
    c = get_conv(db, b.convId, u); check_can_send(db, c, u)
    from .routes_trust import check_message; check_message(db, u, c, m.text or "")     # sweep 3: a forward passes the target chat's filters
    from . import group_tools, handy_live; group_tools.check_send(db, c, u, m.text or "", False); slow = handy_live.brake(db, u, m)      # rumour brake (OFF)
    if m.kind == "poll": n = add_message(db, c, u, "text", f"Poll: {m.poll['q']}")
    else:
        n = add_message(db, c, u, m.kind, m.text, ref={k: v for k, v in m.ref.items() if k != "silent"} or None if isinstance(m.ref, dict) else m.ref, attachment=m.attachment)      # "silent" was the first sender's choice
        if m.attachment and (url := m.attachment.get("url", "")).startswith("/media/"): grant_media(db, url.split("/")[-1].split(".")[0], c.id)
    from .realtime import feature
    if slow or feature(db, u, "forwardLabel"): n.meta = {"fwd": min(5, ((m.meta or {}).get("fwd") or 0) + 1)}      # a count only, never whose it was or from which chat
    db.commit(); publish_msg(db, c, n); return msg_json(db, n, u)

@router.get("/messages/{mid}/edits")
def edit_history(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """P18: the earlier texts of a message, for whoever may read the message itself."""
    from .realtime import feature
    if not feature(db, u, "editHistory"): raise HTTPException(404, "Not found")
    m, _ = get_msg(db, mid, u)
    if m.deleted or m.enc: return {"versions": [], "current": ""}
    return {"versions": [{"text": h["t"], "at": h["at"]} for h in (m.meta or {}).get("hist") or []], "current": m.text}

class VoteIn(BaseModel): option: int = Field(ge=0, le=9)
@router.post("/messages/{mid}/vote")
def vote(mid: str, b: VoteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, c = get_msg(db, mid, u); _may_touch(db, c, u)
    db.refresh(m, with_for_update=True)          # one vote at a time per poll: no lost votes, no double vote from parallel taps
    if m.kind != "poll" or not m.poll: raise HTTPException(400, "Not a poll")
    if b.option >= len(m.poll["options"]): raise HTTPException(400, "Unknown option")
    if m.poll.get("right") is not None and m.sender == u.id: raise HTTPException(409, "You wrote this quiz")
    if u.id in m.poll.get("voters", {}): raise HTTPException(409, "You already voted")
    p = {**m.poll, "options": [dict(o) for o in m.poll["options"]], "voters": {**m.poll.get("voters", {}), u.id: b.option}}
    p["options"][b.option]["votes"] += 1; m.poll = p; db.commit(); publish_msg(db, db.get(M.Conv, m.conv_id), m, "message.updated"); return msg_json(db, m, u)

@router.post("/messages/{mid}/open")
def open_once(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, _ = get_msg(db, mid, u)
    if m.kind not in ("viewonce", "snap"): raise HTTPException(400, "Not a view-once message")
    if m.kind == "snap":
        from .realtime import feature
        if not feature(db, u, "voiceNotes" if (m.ref or {}).get("type") == "voiceOnce" else "snaps"): raise HTTPException(403, "Not enabled")      # one that was sent can be heard after voiceOnce goes off
    if m.sender == u.id: raise HTTPException(400, "You sent this one")
    if sealed_once(m): return open_sealed_once(db, m, u)
    # HGV2-D3: lock the row so two concurrent opens can't both see "not opened yet" and both get the content.
    db.refresh(m, with_for_update=True)
    if m.kind == "snap":
        from .moments import open_limit
        limit, until = open_limit(db, m.ref if isinstance(m.ref, dict) else None), None
    else: limit, until = peek_rules(m)
    if until and M.now_ms() > until: raise HTTPException(410, "This message has closed")
    if m.deleted or (m.opened_by or []).count(u.id) >= limit: raise HTTPException(409, "Already opened")
    m.opened_by = [*(m.opened_by or []), u.id]; db.commit()
    publish_msg(db, db.get(M.Conv, m.conv_id), m, "message.updated")
    out = {**msg_json(db, m, u), "text": m.text}
    if m.kind == "snap":
        from .routes_media import snap_link
        r = m.ref if isinstance(m.ref, dict) else {}
        out["mediaUrl"] = snap_link((m.attachment or {}).get("url", ""), int(r.get("showSec") or 0))
        left = limit - (m.opened_by or []).count(u.id)
        return {"message": out, "mediaUrl": out["mediaUrl"], "showSec": r.get("showSec", 10), "replaysLeft": max(0, left), **({"look": r["look"]} if r.get("look") and feature(db, u, "snapLooks") else {})}
    return out

def open_sealed_once(db: Session, m: M.ChatMsg, u: M.User) -> dict:
    """The receiver's "opened" ack for an encrypted view-once message. Its phone already has the ciphertext and shows it once;
    the server then deletes the ciphertext and its encrypted files, and keeps only the tombstone (opened). Never refused by the switch: deleting is always allowed."""
    db.refresh(m, with_for_update=True)
    if m.deleted or m.opened_by: raise HTTPException(409, "Already opened")
    files = [x for x in ((m.enc or {}).get("files") or []) if isinstance(x, str)]
    m.opened_by, m.enc, m.text = [u.id], None, ""
    names = drop_sealed_files(db, m.conv_id, files); db.commit()
    from . import storage
    if names: storage.erase(names, db)
    publish_msg(db, db.get(M.Conv, m.conv_id), m, "message.updated")
    return msg_json(db, m, u)

def drop_sealed_files(db: Session, conv_id: str, urls: list[str]) -> list[str]:
    """The encrypted files of an opened view-once: no longer readable by anyone; returns the stored names to erase after the commit.
    A file held as child-safety evidence stays stored (only staff reach it)."""
    from .routes_uploads import media_for
    from .child_safety import media_on_hold
    from .routes_trust import media_name
    from sqlalchemy import delete as _delete
    names = []
    for url in urls:
        mf = media_for(db, url)
        if not mf or mf.kind != "sealed": continue
        db.execute(_delete(M.MediaGrant).where(M.MediaGrant.media_id == mf.id))
        db.execute(_delete(M.KV).where(M.KV.ns == SEALED_NS, M.KV.key.startswith(f"{mf.id}:", autoescape=True)))
        mf.scan_status = "blocked"; mf.scan_note = "view-once opened"
        if media_on_hold(db, mf.id): mf.scan_note = "child-safety evidence hold"; continue
        names.append(media_name(mf))
    return names

@router.post("/conv/{cid}/screenshot")
def conv_screenshot(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """R44 item 3, iPhone: a screenshot can't be blocked there, only noticed. While the caller's Hush protection is in force, the others in
    the chat are told once per person per chat per day, so a burst of screenshots never repeats the notice. Never says "blocked"."""
    c = get_conv(db, cid, u)
    from .screen_protect import on_for
    if not on_for(db, u, "hush"): raise HTTPException(403, "Screenshot protection isn't on for you")
    from .ratelimit import limiter
    if limiter.hit(f"shot:{u.id}:{c.id}", 1, 86400): return {"ok": True}
    for t in [i for i in c.members if i != u.id]:
        chat_notice(db, t, "screenshot", f"{u.name} took a screenshot", "Detected on iPhone; it can't be blocked there", "ChatRoom", {"id": c.id})
    db.commit()
    from .realtime import publish
    publish([i for i in c.members if i != u.id], {"type": "conv.screenshot", "convId": c.id, "userId": u.id})
    return {"ok": True}

@router.post("/messages/{mid}/screenshot")
def screenshot(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Client-reported (the server can't detect screenshots). Tells the sender, best effort."""
    m, c = get_msg(db, mid, u)
    if m.kind not in ("viewonce", "snap"): raise HTTPException(400, "Only snaps and view-once messages")
    if m.sender == u.id: raise HTTPException(400, "You sent this one")
    # Once per person per message (the call is client-reported and can be repeated), and never across a block.
    import hashlib
    from .search_v3 import _insert_ignore
    first = _insert_ignore(db, "shot_notice", hashlib.sha256(f"{mid}:{u.id}".encode()).hexdigest(), {"at": M.now_ms()})
    tell = first and not blocked_between(db, u.id, m.sender)
    if tell: chat_notice(db, m.sender, "screenshot", f"{u.name} took a screenshot", "Of your Quick Look" if m.kind == "snap" else "Of your view-once message", "ChatRoom", {"id": c.id})
    db.commit()
    from .realtime import publish
    if tell: publish([m.sender], {"type": "message.screenshot", "convId": c.id, "messageId": m.id, "userId": u.id})
    return {"ok": True}

@router.get("/search/messages")
def search(q: str = Query("", max_length=200), convId: str | None = Query(default=None, max_length=40),
           sender: str | None = Query(default=None, max_length=40), since: int | None = Query(default=None, ge=0), until: int | None = Query(default=None, ge=0),
           type: Literal["media", "file", "voice", "link"] | None = Query(default=None), u: M.User = Depends(current_user), db: Session = Depends(get_db), x_private_unlock: str = Header(default="")):
    """Your messages across chats, or inside one chat (convId; curated #026). End-to-end encrypted messages are never
    searched here — the server can't read them; the app searches those on the device.
    Filters (curated #022): sender ("me" or a user id), since/until (ms), type media|file|voice|link. With a filter the
    text may be empty (e.g. "all photos from Riya in March")."""
    q = q.strip(); filtered = bool(sender or since or until or type)
    if len(q) > 100 or (not q and not filtered): raise HTTPException(400, "Search 1–100 characters")
    from . import private_chats as PCx  # CAT10K M028: locked chats stay out of search unless unlocked
    inc = PCx.search_locked(db, u, x_private_unlock)
    mine = [c.id for c in my_convs(db, u) if inc or not PCx.is_locked(db, u, c)]
    from .realtime import feature as _feature
    if convId is None and _feature(db, u, "chatLock") and not (PCx.active(db, u) and inc):   # a chat locked in the app is searched from inside it
        ok = set(mine); mine = [c.id for c in my_convs(db, u) if c.id in ok and not my_state(c, u.id).get("locked")]
    if convId is not None:
        if convId not in mine: raise HTTPException(404, "Chat not found")
        mine = [convId]
    if not mine: return []
    conds = [M.ChatMsg.conv_id.in_(mine), M.ChatMsg.deleted == False, M.ChatMsg.kind.not_in(("viewonce", "snap")), M.ChatMsg.enc.is_(None)]  # noqa: E712
    from .chat_story_extras import may_read
    conds.append(may_read(db, db.scalars(select(M.Conv).where(M.Conv.id.in_(mine))).all(), u.id))      # groupHistory
    conds.append(live_filter(M.now_ms()))   # nothing planned (not yet sent, or never sent) and nothing faded is found (vibeloop5)
    if q:
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        conds.append(M.ChatMsg.text.ilike(like, escape="\\"))
    if sender: conds.append(M.ChatMsg.sender == (u.id if sender == "me" else sender))
    if since: conds.append(M.ChatMsg.at >= since)
    if until: conds.append(M.ChatMsg.at <= until)
    if type == "voice": conds.append(M.ChatMsg.kind == "voice")
    elif type in ("media", "file"):
        conds += [M.ChatMsg.kind == "file", M.ChatMsg.attachment.isnot(None)]
    elif type == "link": conds.append(M.ChatMsg.text.ilike("%http%"))
    rows = db.scalars(select(M.ChatMsg).where(*conds).order_by(M.ChatMsg.at.desc()).limit(300 if type in ("media", "file") else 100)).all()
    if type in ("media", "file"):
        rows = [m for m in rows if ((m.attachment or {}).get("kind") in ("image", "video")) == (type == "media")]
    now = M.now_ms()
    rows = [m for m in rows if visible(m, u, now)][:50]; drops = shared_posts(db, rows, u)
    return [msg_json(db, m, u, drops=drops) for m in rows]

# ---------- bridge ----------
class BridgeIn(BaseModel):
    convId: str = Field(min_length=1, max_length=40); type: Literal["post", "loop", "mood", "profile", "learn", "thing"]; id: str = Field(min_length=1, max_length=100); note: str | None = Field(default=None, max_length=500)
@router.post("/bridge/share")
def bridge(b: BridgeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = get_conv(db, b.convId, u); check_can_send(db, c, u)
    from .realtime import feature
    if b.type == "post" and not feature(db, u, "post2chat"): raise HTTPException(403, "Sharing posts to chats is turned off")
    if b.type == "post":
        from .routes_feed import viewable_post
        p = viewable_post(db, b.id, u)      # nobody shares what they may not see; who may read the words is asked again for each reader (ref_for)
        kind, ref = "post", {"type": "post", "id": p.id, "title": __import__("app.serial", fromlist=["post_label"]).post_label(p), "hue": p.hue}
    elif b.type == "mood":   # L184 Shared Moods (features.sharedMoods, OFF): a card for a Mood the sharer may see now
        if not feature(db, u, "sharedMoods"): raise HTTPException(403, "Sharing Moods to chats is turned off")
        s = db.get(M.Status, b.id[:40])
        if not mood_alive(db, s) or not status_visible(db, s, u): raise HTTPException(404, NO_MOOD)
        kind, ref = "post", {"type": "mood", "id": s.id, "hue": 260}   # no words of the Mood are kept in the chat: the title is made on each read
    elif b.type == "profile":   # Forward my own @ID into a chat: only one's own, and only what the profile already shows
        if not u.handle or b.id.lstrip("@").lower() != u.handle.lstrip("@").lower(): raise HTTPException(403, "You can only share your own @ID")
        kind, ref = "post", {"type": "profile", "id": u.id, "handle": u.handle, "title": u.name or u.handle, "hue": 200}
    elif b.type == "learn":   # R186: a checked Learn Route place or course (features.learnRouteHush, OFF)
        from .routes_learn_route_more import ref_to_share
        kind, ref = "post", ref_to_share(db, u, b.id)
    elif b.type == "thing":   # a booking, order, ride, ticket, event or offer of my own (chatThings, OFF)
        from .chat_things import ref_to_share as thing
        kind, ref = "post", thing(db, u, b.id, c)
    else:
        l = db.get(M.Loop, b.id)
        if not l or l.owner_id != u.id: raise HTTPException(404, "Loop not found")  # Draft Bridge: own loops only
        kind, ref = "draft", {"type": "loop", "id": l.id, "title": l.title, "hue": (l.drafts or [{}])[0].get("hue", 200)}
    note = (b.note or "").strip()
    from .routes_trust import check_message; check_message(db, u, c, note)      # the same filters as a message, and a group's mute
    from . import group_tools; group_tools.check_send(db, c, u, note, False)
    m = add_message(db, c, u, kind, note, ref=ref); db.commit(); publish_msg(db, c, m); return msg_json(db, m, u)

# ---------- roadmap M52 recent files (features.recentFiles, OFF) ----------
@router.get("/me/files/recent")
def recent_files(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The documents (not photos or videos) in my chats, newest first, across chats: only what I may still see in each chat, and
    never from a locked or hidden chat (the same rule as the chat list). Each comes with its chat's id so the app opens it there."""
    from .realtime import feature
    if feature(db, u, "recentFiles") is not True: raise HTTPException(403, "Recent files aren't available")
    convs = {c.id: c for c in db.scalars(select(M.Conv).where(mine(db, u))).all()}
    from . import private_chats as PCx
    ok = {cid for cid, c in convs.items() if not PCx.is_locked(db, u, c)}      # a locked chat's files stay inside it
    now = M.now_ms(); out = []
    from sqlalchemy import func as _f
    kind = _f.coalesce(M.ChatMsg.attachment["kind"].as_string(), "")      # photos and videos left out in the query, so they can't use up the page
    q = select(M.ChatMsg).where(M.ChatMsg.conv_id.in_(list(ok) or [""]), M.ChatMsg.kind == "file", M.ChatMsg.attachment.isnot(None), M.ChatMsg.deleted == False, kind.notin_(("image", "video")), __import__("app.chat_story_extras", fromlist=["x"]).may_read(db, convs.values(), u.id))  # noqa: E712
    rows = []
    for page in range(5):                      # page on until 50 are visible (at most 1,000 rows looked at)
        got = db.scalars(q.order_by(M.ChatMsg.at.desc()).offset(page * 200).limit(200)).all(); rows += got
        if len([m for m in rows if visible(m, u, now)]) >= 50 or len(got) < 200: break
    for m in rows:
        if (m.attachment or {}).get("kind") in ("image", "video") or not visible(m, u, now): continue
        out.append({"convId": m.conv_id, "message": msg_json(db, m, u)})
        if len(out) >= 50: break
    return out

# ---------- L1270 photo reply chain (features.photoReplyChain, OFF) ----------
class PhotoChainIn(BaseModel): text: str = Field(min_length=1, max_length=200)
@router.post("/conv/{cid}/photo-chain")
def start_photo_chain(cid: str, b: PhotoChainIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    """Start a photo chain in a chat: a prompt ("show your desk"); every reply to it must be a photo. The prompt is a normal message
    (filters, mutes, who may send); the photos are normal photo replies. Nothing new is kept beyond the marker on the prompt."""
    from .realtime import feature
    if feature(db, u, "photoReplyChain") is not True: raise HTTPException(403, "Photo chains aren't available")
    c = get_conv(db, cid, u); check_can_send(db, c, u)
    return send_into(db, c, MsgIn(text=b.text.strip()), u, ref={"type": "photoChain"})

@router.get("/conv/{cid}/photo-chain/{mid}")
def photo_chain(cid: str, mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The photos in a chain that this reader may see, oldest first."""
    c = get_conv(db, cid, u); now = M.now_ms()
    root = db.get(M.ChatMsg, mid[:40])
    if not root or root.conv_id != c.id or not visible(root, u, now) or not (isinstance(root.ref, dict) and root.ref.get("type") == "photoChain"): raise HTTPException(404, "Chain not found")
    rows = [m for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.reply_to == root.id).order_by(M.ChatMsg.at).limit(200)) if visible(m, u, now)]
    return [msg_json(db, m, u) for m in rows]

# ---------- L1159 reaction selfie on a Drop (features.postReactionSelfie, OFF) ----------
class PostSelfieIn(BaseModel): url: str = Field(pattern=r"^/media/[A-Za-z0-9]+\.[a-z0-9]+$")
@router.post("/posts/{pid}/selfie")
def post_selfie(pid: str, b: PostSelfieIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    """React to a friend's Drop with a selfie: one photo, sent privately to its author in Hush, shown round like a chat selfie reply.
    The same rules as any message to them (blocks, who may message them, filters); only for a Drop you may see; never your own."""
    from .realtime import feature
    if feature(db, u, "postReactionSelfie") is not True: raise HTTPException(403, "Selfie reactions aren't available")
    from .routes_feed import viewable_post
    p = viewable_post(db, pid[:40], u)
    if p.author_id == u.id: raise HTTPException(400, "That's your own Drop")
    a = db.get(M.User, p.author_id)
    if not a: raise HTTPException(404, "Post not found")
    c = open_dm(db, u, a); check_can_send(db, c, u)
    from .serial import post_label
    return send_into(db, c, MsgIn(kind="file", attachment=AttachIn(url=b.url), selfie=True, text=f"Reacted to your post “{post_label(p)[:60]}”"), u,
                     ref={"type": "selfiePost", "id": p.id})

# ---------- vibes (status, 24h) ----------
def mood_snippet(s: M.Status) -> str:
    return (s.text or "")[:60] or {"photo": "A photo Mood", "video": "A video Mood", "voice": "A voice Mood"}.get(s.kind, "A Mood")

def mood_alive(db: Session, s: M.Status | None) -> bool:
    """A Mood lives by its OWNER's lifetime setting, so it ends at the same moment for every reader."""
    from .moments import mood_life_ms
    owner = db.get(M.User, s.user_id) if s else None
    if not owner: return False      # its owner is gone: the Mood has ended (never an error for the chats holding its card)
    return s.at > M.now_ms() - mood_life_ms(db, s.id, mood_ttl(db, owner))

def mood_ref_for(db: Session, r: dict, me: M.User) -> dict:
    """A shared Mood shows to a reader only while it lives and the reader may see it (its circle, blocks, leaving, its owner's choices);
    otherwise the card says it has ended. Nothing kept at sharing time reaches someone who couldn't see the Mood."""
    s = db.get(M.Status, str(r.get("id") or ""))
    ok = mood_alive(db, s) and status_visible(db, s, me)
    return {"type": "mood", "id": r.get("id"), "title": mood_snippet(s) if ok else NO_MOOD, "hue": r.get("hue", 260), **({} if ok else {"gone": True})}

MOOD_MAX_HOURS = 72
def mood_ttl(db: Session, u) -> int:
    """How long a Mood lives, in ms: admin setting limits.statusHours (1–72, default 24), resolved for this user."""
    from .user_app import setting as ua_setting
    try: h = int(ua_setting(db, "limits.statusHours", u) or 24)
    except (TypeError, ValueError): h = 24
    return max(1, min(MOOD_MAX_HOURS, h)) * 3600_000

def purge_moods(db: Session) -> int:
    """Delete Moods older than the longest allowed lifetime (72 h). Run hourly by the purge loop."""
    from sqlalchemy import delete
    from .moods import one_by_one, remove
    from .mood_archive import kept_ids
    old = (M.Status.at < M.now_ms() - MOOD_MAX_HOURS * 3600_000) & M.Status.id.not_in(kept_ids()); n = 0      # a Mood its owner keeps stays, for them alone
    for sid in list(db.scalars(select(M.Status.id).where(old, one_by_one()))):      # with a file, or reported: one by one; one that fails doesn't keep the others
        try:
            if s := db.get(M.Status, sid): remove(db, s); db.commit(); n += 1
        except Exception: db.rollback(); __import__("logging").getLogger("vibeloop").exception("an expired Mood wasn't removed")
    db.execute(delete(M.KV).where(M.KV.ns == "mood_exp", M.KV.key.in_(select(M.Status.id).where(old, ~one_by_one()))).execution_options(synchronize_session=False))
    n += db.execute(delete(M.Status).where(old, ~one_by_one()).execution_options(synchronize_session=False)).rowcount or 0
    db.commit(); return n

def status_visible(db: Session, s: M.Status, me: M.User) -> bool:
    if s.user_id == me.id: return True
    if blocked_between(db, s.user_id, me.id): return False
    from .leaving import gone_for
    f = db.get(M.Friend, (s.user_id, me.id))
    if not f and gone_for(me, db.get(M.User, s.user_id)): return False   # a stranger who is leaving; friends keep them, as the chat does
    if me.id in (s.hide_ids or []): return False                       # Mood Circle: hidden from me
    if s.audience == "selected": return bool(f) and me.id in (s.audience_ids or [])      # as in the list: chosen among friends
    if s.audience == "public": return True
    return bool(f) and (s.audience == "friends" or (s.audience == "close" and f.close) or __import__("app.ghost_mood", fromlist=["x"]).seen_now(db, s, me))

def status_json(db: Session, s: M.Status, me: M.User, life: int | None = None) -> dict:
    """life: from the list, which has already asked who may see it."""
    seen = life is not None
    if life is None: life = __import__("app.moments", fromlist=["mood_life_ms"]).mood_life_ms(db, s.id, mood_ttl(db, me))
    return {"id": s.id, "by": me_id(s.user_id, me), "user": user_json(db.get(M.User, s.user_id)), "kind": s.kind, "text": s.text, "moji": s.moji,
            "bg": s.bg, "audience": s.audience, "at": s.at, **({"audienceIds": s.audience_ids or [], "hideFrom": s.hide_ids or []} if s.user_id == me.id else {}), "expiresAt": s.at + life, "song": __import__("app.mood_song", fromlist=["song_of"]).song_of(db, s), "media": status_media(db, s, me, seen), **__import__("app.moods", fromlist=["extra"]).extra(db, s, me)}

def status_media(db: Session, s: M.Status, me: M.User, seen: bool = False) -> dict | None:
    """Mood media is private: only viewers the audience allows get an expiring signed URL (same scheme as chat attachments)."""
    if not s.media or not (seen or status_visible(db, s, me)): return None
    from .routes_media import signed_attachment
    return signed_attachment(s.media)

def vault_media(db: Session, mf: M.MediaFile, u: M.User):
    """Grant Mood media to a member-less per-user vault conv, which makes /media treat it as private (owner + signed links only)."""
    vid = f"mv-{u.id}"[:40]
    if not db.get(M.Conv, vid): db.add(M.Conv(id=vid, title="", group=True, members=[], created_by=u.id, state={})); db.flush()
    grant_media(db, mf.id, vid)

class StatusMediaIn(BaseModel): url: str = Field(pattern=r"^/media/[A-Za-z0-9]+\.[a-z0-9]+$")

class StatusIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[\w-]{3,40}$")
    kind: Literal["text", "mood", "photo", "video", "voice"]; attachment: StatusMediaIn | None = None; text: str | None = Field(default=None, max_length=300); moji: int | None = Field(default=None, ge=0, le=10000)
    bg: str | None = Field(default=None, max_length=20); audience: Literal["friends", "close", "public", "selected", "ghost"] = "friends"
    audienceIds: list[str] = Field(default_factory=list, max_length=256); hideFrom: list[str] = Field(default_factory=list, max_length=256)  # Mood Circle
    hours: int | None = Field(default=None, ge=1, le=72)   # Moments spec: end sooner than the admin maximum (#335)
    lens: str | None = Field(default=None, max_length=40)   # features.snapFirst (OFF): the look a photo or video Mood is shown with
@router.post("/status")
def post_status(b: StatusIn, u: M.User = Depends(write_limit("status")), db: Session = Depends(get_db)):
    if b.id and (ex := db.get(M.Status, b.id)):
        if ex.user_id != u.id: raise HTTPException(409, "Id in use")
        return status_json(db, ex, u)
    from . import moods
    moods.check_post(db, u, b.kind)
    from .ghost_mood import check; check(db, u, b.audience)
    if b.kind == "text" and not (b.text or "").strip(): raise HTTPException(400, "Write something")
    if b.kind == "mood" and b.moji is None: raise HTTPException(400, "Pick a mood")
    media = None
    if b.kind in ("photo", "video", "voice"):  # EM-12-081: voice Moods ride the same private-media path
        from .realtime import feature
        if not feature(db, u, "moodMedia"): raise HTTPException(403, "Not enabled")
        if not b.attachment: raise HTTPException(400, f"A {b.kind} Mood needs an attachment")
        mf = db.get(M.MediaFile, b.attachment.url.split("/")[-1].split(".")[0])
        if not mf or mf.owner_id != u.id: raise HTTPException(400, "Upload the file first")
        if b.kind == "voice":
            if not (mf.mime or "").startswith("audio/"): raise HTTPException(400, "A voice Mood must be audio")
            if mf.duration_sec and mf.duration_sec > 60.5: raise HTTPException(400, "Voice Moods must be 60 seconds or shorter")
        elif mf.kind != ("image" if b.kind == "photo" else "video"): raise HTTPException(400, f"That upload isn't a {b.kind}")
        moods.check_file(db, u, mf)
        if mf.public: raise HTTPException(400, "That file is already public — upload it fresh for a Mood")
        vault_media(db, mf, u)  # private: served only via signed links handed to allowed viewers
        media = {"url": b.attachment.url, "kind": mf.kind, "mime": mf.mime, "size": mf.size, "durationSec": mf.duration_sec}
        if b.lens and b.kind != "voice" and b.lens.split("@")[0] != "none":
            from .filter_catalog import allowed, is_look, known, usable
            from .realtime import feature as _on
            look = b.lens.split("@")[0]      # not known, or taken away by the admin: the Mood goes out as it is, without a look
            if _on(db, u, "snapFirst") and known(look) and (usable(db, u, look) if is_look(look) else allowed(db, u, look)): media["lens"] = b.lens
    elif b.attachment: raise HTTPException(400, "Only photo, video and voice Moods carry an attachment")
    aud_ids, hide_ids = None, None
    if b.audience == "selected" or b.hideFrom:
        from .realtime import feature
        if not feature(db, u, "moodCircle"): raise HTTPException(403, "Choosing who sees a Mood is switched off")
        from .v2common import friends_of
        friends = set(friends_of(db, u.id))
        if b.audience == "selected":
            aud_ids = list(dict.fromkeys(i for i in b.audienceIds if i != u.id))
            if not aud_ids: raise HTTPException(400, "Pick at least one person")
            if not set(aud_ids) <= friends: raise HTTPException(400, "You can only pick people in your Squad")
        hide_ids = list(dict.fromkeys(i for i in b.hideFrom if i != u.id)) or None
    from .more_glow import hide_too; hide_ids = hide_too(db, u, hide_ids)
    s = M.Status(id=b.id or M.nid("st"), user_id=u.id, kind=b.kind, text=(b.text or "").strip(), moji=b.moji, bg=b.bg, audience=b.audience, media=media,
                 audience_ids=aud_ids, hide_ids=hide_ids); db.add(s)
    from .moments import set_mood_hours
    ttl = mood_ttl(db, u); set_mood_hours(db, s.id, moods.hours_for(u, b.hours, ttl), ttl)
    from .mood_archive import keep; keep(db, u, s); db.commit()
    return status_json(db, s, u)

@router.get("/status")
def list_status(limit: int = Query(100, ge=1), u: M.User = Depends(current_user), db: Session = Depends(get_db), place: Literal["hush", "glow"] = "hush", *, before: int | None = Query(None, ge=1)):
    """Last 24 h, newest first, ≤100; `before` (a Mood's `at`) gives the older page (27 Dec: more than 100 Moods among friends). Visibility is resolved with two batched lookups (friend rows + blocks), not per status."""
    limit = min(limit, 100)
    fr = {f.user_id: f.close for f in db.scalars(select(M.Friend).where(M.Friend.friend_id == u.id))}  # author → am I close
    blocked = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "block"))) | \
              set(db.scalars(select(M.Edge.user_id).where(M.Edge.target == u.id, M.Edge.kind == "block")))
    muted = set(db.scalars(select(M.MoodMute.muted_id).where(M.MoodMute.user_id == u.id)))
    from .content_prefs import active, muted_author
    prefs = active(db, u, "hush"); hidden = prefs["hide"].get("status", set()) | prefs["ni"].get("status", set())  # FSI-3
    from .leaving import gone_for
    from . import ghost_mood
    from .moments import mood_ends, mood_life_ms
    ttl_all = mood_ttl(db, u); now_ = M.now_ms()
    def ok(s: M.Status) -> bool:
        if now_ - s.at > mood_life_ms(db, s.id, ttl_all, ends): return False   # a Mood set to end sooner is gone for everyone
        if s.user_id == u.id: return True
        if s.id in hidden or muted_author(prefs, s.user_id, "status"): return False
        if s.user_id not in fr and gone_for(u, db.get(M.User, s.user_id)): return False
        if s.user_id in blocked or s.user_id in muted or u.id in (s.hide_ids or []): return False
        if s.audience == "selected": return u.id in (s.audience_ids or [])
        return s.audience == "public" or (s.user_id in fr and (s.audience == "friends" or (s.audience == "close" and fr[s.user_id]) or ghost_mood.seen_now(db, s, u)))
    q = select(M.Status).where(M.Status.at > M.now_ms() - mood_ttl(db, u), or_(M.Status.audience == "public", M.Status.user_id.in_(set(fr) | {u.id})))
    if isinstance(before, int): q = q.where(M.Status.at < before)      # a direct call leaves the Query default in place
    if place == "glow":      # only Moods for everyone, by people who chose to show theirs there
        from .glow_visible import Viewer
        from .moods import chose_glow, in_glow
        from .realtime import feature
        if not feature(db, u, "moodGlow"): return []
        V = Viewer(db, u); q = q.where(M.Status.audience == "public", M.Status.user_id != u.id, M.Status.user_id.in_(chose_glow()), V.authors(M.Status.user_id)); ok_ = ok
        def ok(s: M.Status) -> bool: return ok_(s) and in_glow(db, s, V)
    rows = db.scalars(q.order_by(M.Status.at.desc()).limit(limit * 3)).all()
    ends = mood_ends(db, [s.id for s in rows])
    _people = db.scalars(select(M.User).where(M.User.id.in_({s.user_id for s in rows}))).all() if rows else []      # held in a name: SQLAlchemy forgets rows nobody holds, and then asks for each one again
    rows = [s for s in rows if ok(s)][:limit]
    rows.sort(key=lambda s: s.user_id != u.id)
    opened = set(db.scalars(select(M.StatusView.status_id).where(M.StatusView.viewer_id == u.id, M.StatusView.status_id.in_([s.id for s in rows])))) if rows else set()      # which of them I have opened: my own list only, the other person is told nothing here
    return [{**status_json(db, s, u, mood_life_ms(db, s.id, ttl_all, ends)), "seen": s.id in opened} for s in rows]

@router.get("/status/{sid}/mood")
def one_status(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One Mood, with a fresh link to its file. Ended, deleted, hidden or not for me: the same answer."""
    from .moments import mood_life_ms
    s = db.get(M.Status, sid)
    if not s or s.at <= M.now_ms() - mood_life_ms(db, s.id, mood_ttl(db, u)) or not status_visible(db, s, u): raise HTTPException(404, "This Mood has ended")
    return status_json(db, s, u)

class ReplyIn(BaseModel): text: str = Field(min_length=1, max_length=1000)
@router.post("/status/{sid}/reply")
def reply_status(sid: str, b: ReplyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(M.Status, sid)
    from .moments import mood_life_ms
    if not s or s.at <= M.now_ms() - mood_life_ms(db, s.id, mood_ttl(db, u)) or not status_visible(db, s, u): raise HTTPException(404, "Vibe not found")
    if s.user_id == u.id: raise HTTPException(400, "That's your own Vibe")
    from .moods import need
    need(db, s, u, "reply")
    c = open_dm(db, u, db.get(M.User, s.user_id)); check_can_send(db, c, u)
    from .routes_trust import check_message; check_message(db, u, c, b.text)      # a reply is a message
    snippet = s.text[:60] if s.text else {"photo": "photo", "video": "video"}.get(s.kind, "mood")
    m = add_message(db, c, u, "text", f"{VIBE_REPLY}“{snippet}”: {b.text.strip()}", meta={"mood": s.id}); db.commit(); publish_msg(db, c, m)
    return {"conv": conv_json(db, c, u), "message": msg_json(db, m, u)}

@router.delete("/status/{sid}")
def delete_status(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(M.Status, sid)
    if not s or s.user_id != u.id: raise HTTPException(404, "Vibe not found")
    from .moods import remove
    remove(db, s, u.handle); db.commit(); return {"ok": True}

# ---------- towns ----------
def membership(db: Session, t: M.Town, u: M.User) -> M.TownMember | None: return db.get(M.TownMember, (t.id, u.id))

def get_town(db: Session, tid: str, u: M.User) -> tuple[M.Town, M.TownMember | None]:
    t = db.get(M.Town, tid)
    if not t or t.suspended: raise HTTPException(404, "Town not found")
    mem = membership(db, t, u)
    if not t.open and not mem: raise HTTPException(404, "Town not found")
    return t, mem

def need_role(mem: M.TownMember | None, *roles: str):
    if not mem or mem.role not in roles: raise HTTPException(403, f"Requires town role: {', '.join(roles)}")

def towns_json(db: Session, ts: list, u: M.User) -> list[dict]:
    """Six queries, however many Hoods."""
    ts = list(ts); ids = [t.id for t in ts]
    if not ids: return []
    per = lambda X: dict(db.execute(select(X.town_id, func.count()).where(X.town_id.in_(ids)).group_by(X.town_id)).all())      # noqa: E731
    mem = {m.town_id: m for m in db.scalars(select(M.TownMember).where(M.TownMember.user_id == u.id, M.TownMember.town_id.in_(ids)))}
    asked = set(db.scalars(select(M.TownJoinRequest.town_id).where(M.TownJoinRequest.user_id == u.id, M.TownJoinRequest.town_id.in_(ids))))
    chans: dict = {}; board: dict = {}
    for c in db.scalars(select(M.TownChannel).where(M.TownChannel.town_id.in_(ids)).order_by(M.TownChannel.name)): chans.setdefault(c.town_id, []).append(c)
    nr = select(M.TownBoard.id, func.row_number().over(partition_by=M.TownBoard.town_id, order_by=M.TownBoard.at.desc()).label("nr")).where(M.TownBoard.town_id.in_(ids)).subquery()
    for x in db.scalars(select(M.TownBoard).join(nr, nr.c.id == M.TownBoard.id).where(nr.c.nr <= 20).order_by(M.TownBoard.at.desc())): board.setdefault(x.town_id, []).append(x)
    n, waiting = per(M.TownMember), per(M.TownJoinRequest)
    return [_town_json(t, mem.get(t.id), n.get(t.id, 0), chans.get(t.id, []), board.get(t.id, []), t.id in asked, waiting.get(t.id, 0)) for t in ts]

def town_json(db: Session, t: M.Town, u: M.User) -> dict: return towns_json(db, [t], u)[0]

def _town_json(t: M.Town, mem: M.TownMember | None, n: int, chans: list, board: list, asked: bool, waiting: int) -> dict:
    role = mem.role if mem else None
    return {"id": t.id, "name": t.name, "open": t.open, "hue": t.hue, "about": t.about, "members": n, "role": role,
            "channels": [{"id": c.id, "name": c.name} for c in chans] if (mem or t.open) else [],
            "board": [{"id": x.id, "text": x.text, "at": x.at} for x in board], "invite": t.invite_code if role in ("owner", "admin") else None,
            "rules": t.rules, "approval": bool(t.approval), "requested": (not mem) and asked,
            "pending": waiting if role in ("owner", "admin", "moderator") else None}

def new_code() -> str: return secrets.token_urlsafe(6).replace("-", "x").replace("_", "y").upper()

@router.get("/towns")
def list_towns(limit: int = Query(100, ge=1), offset: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Open towns + towns I belong to, ≤100 per page (offset paging)."""
    mine = select(M.TownMember.town_id).where(M.TownMember.user_id == u.id)
    q = select(M.Town).where(M.Town.suspended == False, or_(M.Town.open == True, M.Town.id.in_(mine))).order_by(M.Town.at, M.Town.id)  # noqa: E712
    return towns_json(db, db.scalars(q.offset(offset).limit(min(limit, 100))).all(), u)

class TownIn(BaseModel):
    name: str = Field(min_length=3, max_length=60); open: bool = True; about: str = Field(default="", max_length=500); hue: int | None = Field(default=None, ge=0, le=360)
@router.post("/towns")
def create_town(b: TownIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = M.Town(name=b.name.strip(), open=b.open, about=b.about.strip(), hue=b.hue if b.hue is not None else secrets.randbelow(360), owner_id=u.id,
               invite_code=None if b.open else new_code())
    db.add(t); db.flush(); db.add_all([M.TownMember(town_id=t.id, user_id=u.id, role="owner"), M.TownChannel(town_id=t.id, name="general")])
    audit(db, u.handle, "town.create", t.id); db.commit(); return town_json(db, t, u)

@router.get("/towns/{tid}")
def get_town_ep(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, _ = get_town(db, tid, u); return town_json(db, t, u)

class JoinIn(BaseModel): code: str | None = Field(default=None, max_length=20); acceptRules: bool = False; note: str | None = Field(default=None, max_length=200)
def _code_ok(t: M.Town, code: str | None) -> bool:
    return bool(t.invite_code and code and hmac.compare_digest(code.strip().upper().encode(), t.invite_code.encode()))

def _code_try(u: M.User):
    """Codes can't be tried one after another: 20 in 10 minutes, for looking and for joining together."""
    from .ratelimit import limiter, _deny
    if retry := limiter.hit(f"town.invited:{u.id}", 20, 600): _deny(retry)

class InvitedIn(BaseModel): code: str = Field(default="", max_length=20)
@router.post("/towns/{tid}/invited")
def invited_to(tid: str, b: InvitedIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What somebody with an invitation sees of a closed Hood before joining: its name, words and rules. One answer for every other case."""
    _code_try(u)
    t = db.get(M.Town, tid)
    ok = t and not t.suspended and _code_ok(t, b.code) and not db.get(M.TownBan, (t.id, u.id))
    if not ok: raise HTTPException(404, "This invitation is no longer valid")
    return {k: v for k, v in town_json(db, t, u).items() if k in ("id", "name", "about", "members", "rules", "approval", "requested")}

@router.post("/towns/{tid}/join")
def join(tid: str, b: JoinIn | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = db.get(M.Town, tid)
    if not t or t.suspended: raise HTTPException(404, "Town not found")
    if membership(db, t, u): raise HTTPException(409, "Already a member")
    if db.get(M.TownBan, (t.id, u.id)): raise HTTPException(403, "You've been removed from this Hood by its moderators")
    from .paid_hoods import join_gate; join_gate(db, t, u)   # L196 paid Hood (features.paidHoods OFF)
    if b and b.code: _code_try(u)      # counted before it is compared: after 20 tries the right code waits too
    invited = _code_ok(t, b and b.code)
    if not t.open and not invited: raise HTTPException(403, "This town needs a valid invite code")
    from .realtime import feature
    watch = feature(db, u, "hoodWatch")
    if watch and t.rules and not (b and b.acceptRules): raise HTTPException(428, "Accept the Hood rules to join")
    from . import campus_buzz
    if campus_buzz.join_check(db, t, u):      # L997: a campus Town (adults only) is joined by a college e-mail (/campus/verify) or by a request its moderators decide
        if not db.get(M.TownJoinRequest, (t.id, u.id)): db.add(M.TownJoinRequest(town_id=t.id, user_id=u.id, note=((b and b.note) or "")[:200]))
        db.commit(); return {**town_json(db, t, u), "requested": True}
    if watch and t.approval and not invited:   # open Hood that wants a moderator's OK first
        if not db.get(M.TownJoinRequest, (t.id, u.id)): db.add(M.TownJoinRequest(town_id=t.id, user_id=u.id, note=((b and b.note) or "")[:200]))
        db.commit(); return {**town_json(db, t, u), "requested": True}
    db.add(M.TownMember(town_id=t.id, user_id=u.id, role="member")); db.commit(); return town_json(db, t, u)

@router.post("/towns/{tid}/leave")
def leave(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    db.get(M.Town, tid, with_for_update=True)          # before any member is read: not while the Hood is being handed over
    t, mem = get_town(db, tid, u)
    if not mem: raise HTTPException(409, "Not a member")
    if mem.role == "owner":
        from .realtime import feature
        raise HTTPException(409, "Hand the Hood to one of its admins first. Then you can leave" if feature(db, u, "hoodWatch") else "The owner can't leave the Hood")
    db.delete(mem); from .group_perms import left; left(db, t.id, u.id); db.commit(); return {"ok": True}

class ChannelIn(BaseModel): name: str = Field(min_length=1, max_length=30)
@router.post("/towns/{tid}/channels")
def add_channel(tid: str, b: ChannelIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, mem = get_town(db, tid, u); need_role(mem, "owner", "admin")
    name = b.name.strip().lower().replace(" ", "-")
    if db.scalar(select(M.TownChannel).where(M.TownChannel.town_id == t.id, M.TownChannel.name == name)): raise HTTPException(409, "Channel exists")
    db.add(M.TownChannel(town_id=t.id, name=name)); db.commit(); return town_json(db, t, u)

def get_channel(db, t: M.Town, cid: str) -> M.TownChannel:
    ch = db.get(M.TownChannel, cid)
    if not ch or ch.town_id != t.id: raise HTTPException(404, "Channel not found")
    return ch

def tmsg_json(m: M.TownMessage, u: M.User, db: Session) -> dict:
    s = db.get(M.User, m.sender)
    return {"id": m.id, "from": me_id(m.sender, u), "user": user_json(s) if s else None, "text": m.text, "at": m.at}

@router.get("/towns/{tid}/channels/{cid}/messages")
def channel_messages(tid: str, cid: str, limit: int = Query(100, ge=1), before: int | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Newest ≤100 messages, oldest first; page back with before=<at>."""
    t, mem = get_town(db, tid, u)
    if not mem: raise HTTPException(403, "Join the town to read channels")
    ch = get_channel(db, t, cid)
    q = select(M.TownMessage).where(M.TownMessage.channel_id == ch.id)
    if before is not None: q = q.where(M.TownMessage.at < before)
    rows = list(reversed(db.scalars(q.order_by(M.TownMessage.at.desc(), M.TownMessage.id.desc()).limit(min(limit, 100))).all()))
    _people = db.scalars(select(M.User).where(M.User.id.in_({m.sender for m in rows}))).all() if rows else []      # held in a name: SQLAlchemy forgets rows nobody holds, and then asks for each one again
    from .v2common import blocked_with
    away = set() if mem.role in ("owner", "admin", "moderator") else blocked_with(db, u.id, {m.sender for m in rows})      # who keeps order sees everything
    return [tmsg_json(m, u, db) for m in rows if m.sender not in away]

class TownMsgIn(BaseModel): text: str = Field(min_length=1, max_length=2000)
@router.post("/towns/{tid}/channels/{cid}/messages")
def channel_send(tid: str, cid: str, b: TownMsgIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    t, mem = get_town(db, tid, u)
    if not mem: raise HTTPException(403, "Join the town to post")
    from .group_perms import need_post; need_post(db, t, mem, u)
    ch = get_channel(db, t, cid); m = M.TownMessage(channel_id=ch.id, sender=u.id, text=b.text.strip()); db.add(m); db.flush()
    if t.open and not t.approval:      # a public group: anyone can join and read it. Never a closed Hood, never a chat
        from . import safety_words; safety_words.look(db, u, "hush", m.text, f"hood:{t.id}:{m.id}")
    db.commit(); return tmsg_json(m, u, db)

class BoardIn(BaseModel): text: str = Field(min_length=1, max_length=1000)
@router.post("/towns/{tid}/board")
def board(tid: str, b: BoardIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, mem = get_town(db, tid, u); need_role(mem, "owner", "admin")
    from .town_board import check_room; check_room(db, u, t)     # L1025 (features.townBoard): the board's size limit, nothing while off
    db.add(M.TownBoard(town_id=t.id, text=b.text.strip())); db.commit(); return town_json(db, t, u)

class InviteIn(BaseModel): revoke: bool = False; to: str | None = Field(default=None, max_length=40)
@router.post("/towns/{tid}/invite")
def invite(tid: str, b: InviteIn | None = None, u: M.User = Depends(write_limit("friend_request")), db: Session = Depends(get_db)):
    t, mem = get_town(db, tid, u); b = b or InviteIn(); from .group_perms import adding, hood_may
    staff = bool(mem) and mem.role in ("owner", "admin")
    if not staff and not (b.to and not b.revoke and hood_may(db, t, mem, u, "invite")): need_role(mem, "owner", "admin")      # a member invites one person; the code itself stays with the admins
    if not staff and t.approval and not t.open: raise HTTPException(403, "New members need an admin's OK here. Ask an admin to invite them")      # the code would let them past the OK
    if not staff and (b.to == u.id or db.get(M.TownMember, (t.id, b.to))): raise HTTPException(409, "They are already in")
    if not staff and not t.open and not t.invite_code: raise HTTPException(409, "The admins turned the invite code off. Ask an admin to invite them")      # only they make a code
    if b.revoke: t.invite_code = None
    elif staff and (not b.to or not t.invite_code): t.invite_code = new_code()
    if b.to and not b.revoke:
        target = db.get(M.User, b.to)
        if not target or target.suspended or (target.settings or {}).get("deletedAt") or blocked_between(db, u.id, target.id): raise HTTPException(404, "Unknown user")
        can_message(db, u, target)
        if prof(target)["who_can_message"] == "friends" and not are_friends(db, u.id, target.id): raise HTTPException(403, "This person only takes invitations from friends")      # an invitation is a message to them
        if not db.get(M.TownMember, (t.id, target.id)): adding(db, u, target)      # their own choice (Who can add me to groups); an invitation is already a question
        if not staff and db.get(M.TownBan, (t.id, target.id)): raise HTTPException(404, "Unknown user")
        chat_notice(db, target.id, "town", f"{u.name} invited you to {t.name}", f"Invite code {t.invite_code}" if not t.open else "", "Town", {"id": t.id, **({"code": t.invite_code} if staff or not t.open else {})})      # an open Hood needs no code, and a code would pass the admins' OK
    audit(db, u.handle, "town.invite_revoke" if b.revoke else "town.invite", t.id); db.commit(); return {"invite": t.invite_code if staff else None}

class RoleIn(BaseModel): role: Literal["admin", "moderator", "member"]
@router.patch("/towns/{tid}/members/{uid}")
def set_role(tid: str, uid: str, b: RoleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    db.get(M.Town, tid, with_for_update=True)          # not while the Hood is being handed over (routes_social2.hood_owner)
    t, mem = get_town(db, tid, u); need_role(mem, "owner")
    target = db.get(M.TownMember, (t.id, uid))
    if not target: raise HTTPException(404, "Not a member")
    if target.role == "owner": raise HTTPException(409, "The owner's role can't change")
    target.role = b.role; audit(db, u.handle, "town.role", f"{t.id} {uid}={b.role}"); db.commit(); return {"ok": True, "userId": uid, "role": b.role}

from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_BASE["features"].setdefault("reactionSelfie", False); _META["reactionSelfie"] = ("hush", "vibeloop4", "normal", [])   # L1284 Reaction Selfie, OFF
