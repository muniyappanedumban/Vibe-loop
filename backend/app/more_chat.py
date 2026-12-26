"""Four more chat parts people know from other apps (owner 16 Dec 2026, "OK all" on the 16 parts page). Every switch is OFF; each person may switch each off (feature_center.USER_OFF).

  allChatFiles     photos, files and links from all my chats in one place    GET /me/files/all, POST /me/files/all/delete (for me only). One chat's own page stays GET /conv/{cid}/media
  privateChatMode  "keep this chat private": no saving, forwarding or PDF from the app, and RAJI stays out    PUT /conv/{cid}/private. Both sides see who turned it on
                   chat state "_private" {by, at}. It stops LoopVib's own buttons; nobody can stop a photo of the screen, and the app says so
  firstMsgKey      4 digits a stranger needs before a first message           GET/PUT/DELETE /me/message-key, POST /people/{uid}/message-key
                   KV ("msgkey", uid) {code, at}, ("msgkey_try", "<owner>:<other>") {n, until, ok}. Friends and people I follow never need it
  listenTogether   one song from the LoopVib sound library, heard at the same time in a chat    GET/POST /conv/{cid}/listen
                   KV ("listen", conv id) {list, i, playing, pos, at, in}. The server keeps the place in the song; each phone plays it. Gone when the last person leaves
  quizPolls        a poll with one right answer, in a chat or on a post       PollIn.right + why (routes_chat, main.PostPoll). The answer and the numbers show after one's own answer
  linksOpened      links I opened, kept on the phone only for 30 days         the app only (lib/linksOpened.ts); nothing here but the switch: the server never gets the list"""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, cast, func, or_, select
from sqlalchemy.orm import Session
from . import feature_center as _FC, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .ratelimit import write_limit
from .security import current_user

SWITCHES = {"allChatFiles": ("hush", "normal", []), "privateChatMode": ("hush", "privacy", []), "firstMsgKey": ("hush", "privacy", []), "listenTogether": ("hush", "normal", ["sounds"]),
            "quizPolls": ("both", "normal", ["polls"]), "linksOpened": ("both", "privacy", [])}
for _k, (_m, _risk, _need) in SWITCHES.items(): BASE["features"].setdefault(_k, False); META[_k] = (_m, "vibeloop5", _risk, _need)
_FC.USER_OFF |= set(SWITCHES)
router = APIRouter(tags=["more chat"])
DAY, HOUR = 86_400_000, 3_600_000


def on(db: Session, u: M.User, key: str) -> bool:
    from .realtime import feature
    return feature(db, u, key) is True and _FC.may(db, u, key)      # may(): the admin's rules for this person, and their own off

def need(db: Session, u: M.User, key: str):
    if not on(db, u, key): raise HTTPException(404, "Not available")

def _kv(db: Session, ns: str, key: str) -> dict:
    r = db.get(M.KV, (ns, key)); return r.value if r and isinstance(r.value, dict) else {}


# ---- a poll with a right answer ----
def quiz_in(db: Session, u: M.User, right: int | None, why: str | None, n: int) -> dict:
    """What a new poll keeps. Without a right answer it is the poll of always."""
    if right is None: return {}
    if not on(db, u, "quizPolls"): raise HTTPException(403, "Quizzes aren't available")
    if right >= n: raise HTTPException(400, "Choose which answer is right")
    return {"right": right, **({"why": w} if (w := (why or "").strip()) else {})}

def quiz_out(poll: dict, d: dict, author: bool) -> dict:
    """`d`: the poll as this person gets it. Before they answer: no numbers and no answer, or the phone could tell it. Works with the switch off too, for quizzes already sent."""
    if poll.get("right") is None: return d
    if d["myVote"] is None and not author: return {**d, "quiz": True, "options": [{**o, "votes": 0} for o in d["options"]]}
    return {**d, "quiz": True, "right": poll["right"], **({"why": poll["why"]} if poll.get("why") else {})}


# ---- everything sent in all my chats ----
def _open_chats(db: Session, u: M.User) -> dict[str, M.Conv]:
    """As GET /me/files/recent: never from a chat locked with the PIN, nor from a request nobody accepted yet."""
    from . import private_chats as PCx
    from .routes_chat import mine, my_state
    return {c.id: c for c in db.scalars(select(M.Conv).where(mine(db, u))) if not PCx.is_locked(db, u, c) and not my_state(c, u.id).get("request") and not my_state(c, u.id).get("locked")}

@router.get("/me/files/all")
def all_files(kind: Literal["media", "files", "links"] = "media", sort: Literal["new", "big"] = "new", q: str = Query("", max_length=80), chat: str | None = Query(None, max_length=40),
              off: int = Query(0, ge=0, le=20_000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .chat_story_extras import may_read
    from .routes_chat import live_filter, my_state
    from .routes_chat2 import URL_RE, URL_SQL
    from .routes_media import signed_attachment
    need(db, u, "allChatFiles"); convs = _open_chats(db, u)
    if chat: convs = {k: c for k, c in convs.items() if k == chat}
    a = M.ChatMsg.attachment; url, mk, mime, name = (a[x].as_string() for x in ("url", "kind", "mime", "name")); size = func.coalesce(cast(a["size"].as_string(), BigInteger), 0)
    s = select(M.ChatMsg).where(M.ChatMsg.conv_id.in_(list(convs) or [""]), M.ChatMsg.deleted.is_(False), M.ChatMsg.enc.is_(None), live_filter(M.now_ms()), M.ChatMsg.kind.notin_(("snap", "viewonce")),
                                func.coalesce(a["viewOnce"].as_string(), "false") != "true", may_read(db, convs.values(), u.id))
    gone = [i for c in convs.values() for i in my_state(c, u.id).get("hidden") or []]
    if gone: s = s.where(M.ChatMsg.id.notin_(gone))
    if kind == "links": s = s.where(M.ChatMsg.text.regexp_match(URL_SQL, flags="i"))
    else:
        pic = func.coalesce(or_(mk.in_(("image", "video")), mime.like("image/%"), mime.like("video/%")), False); s = s.where(url.is_not(None), pic if kind == "media" else ~pic)
    if t := q.strip():      # a word from the file's name, what was written with it, or the chat's or person's name
        like = "%" + t.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        people = {x.id: x.name or "" for x in db.scalars(select(M.User).where(M.User.id.in_({i for c in convs.values() if not c.group for i in c.members})))}
        named = [c.id for c in convs.values() if t.lower() in ((c.title or "") if c.group else " ".join(people.get(i, "") for i in c.members if i != u.id)).lower()]
        s = s.where(or_(M.ChatMsg.text.ilike(like), name.ilike(like), M.ChatMsg.conv_id.in_(named or [""])))
    s = s.order_by(*([size.desc()] if sort == "big" and kind != "links" else []), M.ChatMsg.at.desc(), M.ChatMsg.id.desc())
    rows = db.scalars(s.offset(off).limit(61)).all(); names = {x.id: x.name for x in db.scalars(select(M.User).where(M.User.id.in_({i for m in rows for i in convs[m.conv_id].members})))} if rows else {}
    can_save = on(db, u, "chatDownloads"); out = []
    for m in rows[:60]:
        c = convs[m.conv_id]; title = c.title if c.group else next((names.get(i) or "" for i in c.members if i != u.id), names.get(u.id) or "")
        x = {"id": m.id, "convId": c.id, "chat": title, "at": m.at, "from": "me" if m.sender == u.id else m.sender, "canDownload": can_save and not private(c), "caption": (m.text or "")[:200]}
        if kind == "links": x["links"] = URL_RE.findall(m.text or "")[:5]
        else: x["attachment"] = signed_attachment({k: (m.attachment or {}).get(k) for k in ("url", "name", "size", "mime", "kind", "durationSec")}, db=db, viewer=u.id, conv=c)
        out.append(x)
    return {"items": out, "next": off + 60 if len(rows) > 60 else None}

class IdsIn(BaseModel): ids: list[str] = Field(min_length=1, max_length=100)

@router.post("/me/files/all/delete")
def delete_files(b: IdsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """"Delete for me" for many at once (routes_chat2.hide_for_me). The others in the chat keep theirs."""
    from .routes_chat import set_state
    from .routes_chat2 import HIDE_MAX
    need(db, u, "allChatFiles"); convs = _open_chats(db, u); by: dict[str, list] = {}
    for mid, cid in db.execute(select(M.ChatMsg.id, M.ChatMsg.conv_id).where(M.ChatMsg.id.in_([i[:40] for i in b.ids]), M.ChatMsg.conv_id.in_(list(convs) or [""]))): by.setdefault(cid, []).append(mid)
    for cid in sorted(by):
        c = db.get(M.Conv, cid, with_for_update=True, populate_existing=True); had = list(((c.state or {}).get(u.id) or {}).get("hidden") or [])
        set_state(c, u.id, hidden=(had + [i for i in by[cid] if i not in had])[-HIDE_MAX:])
    db.commit(); return {"deleted": sum(len(v) for v in by.values())}


# ---- keep this chat private ----
def private(c: M.Conv | None) -> dict | None:
    """Stays in force with the switch off: what two people agreed on isn't undone by an admin. Turning it off always works."""
    v = (c.state or {}).get("_private") if c is not None else None
    return v if isinstance(v, dict) else None

def private_json(c: M.Conv, uid: str) -> dict:
    v = private(c); return {"privateMode": {"mine": v.get("by") == uid, "by": v.get("by"), "at": v.get("at")}} if v else {}

def refuse_private(c: M.Conv | None, what: str):
    if private(c): raise HTTPException(409, f"This chat is kept private, so it can't be {what}")

def raji_out(c: M.Conv | None) -> bool: return private(c) is not None

class PrivateIn(BaseModel): on: bool

@router.put("/conv/{cid}/private")
def set_private(cid: str, b: PrivateIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """In a chat of two either person, in a group its admins. The chat itself says who did it, so nobody is surprised."""
    from .private_chats import reading
    from .routes_chat import add_message, get_conv, publish_msg
    c = get_conv(db, cid, u); reading(db, u, c); db.refresh(c, with_for_update=True); now = private(c)
    if b.on: need(db, u, "privateChatMode")
    if c.group:
        from .routes_groups import need_admin
        need_admin(c, u)
    if bool(now) == b.on: return private_json(c, u.id)
    st = dict(c.state or {})
    if b.on: st["_private"] = {"by": u.id, "at": M.now_ms()}
    else: st.pop("_private", None)
    c.state = st; name = (u.name or "").split(" ")[0] or "Someone"
    m = add_message(db, c, u, "system", f"{name} turned on Keep this chat private" if b.on else f"{name} turned off Keep this chat private"); db.commit(); publish_msg(db, c, m)
    return private_json(c, u.id)


# ---- a key for first messages ----
KEY, TRY = "msgkey", "msgkey_try"

def key_of(db: Session, t: M.User) -> str | None:
    c = _kv(db, KEY, t.id).get("code"); return c if isinstance(c, str) and on(db, t, "firstMsgKey") else None

def key_wanted(db: Session, me: M.User, t: M.User) -> bool:
    """`t` asks strangers for a key and `me` hasn't given it. A chat that is already there never asks."""
    from .v2common import are_friends
    if me.id == t.id or not key_of(db, t) or are_friends(db, me.id, t.id) or db.get(M.Edge, (t.id, "follow", me.id)): return False
    return _kv(db, TRY, f"{t.id}:{me.id}").get("ok") is not True

def ask_key(db: Session, me: M.User, t: M.User):
    if key_wanted(db, me, t): raise HTTPException(403, {"code": "message_key", "message": "This person asks for a key before a first message"})

def tries(db: Session, u: M.User) -> int:
    from .user_app import limit
    return limit(db, "limits.msgKeyTries", 3, 1, 10, user=u)

@router.get("/me/message-key")
def my_key(u: M.User = Depends(current_user), db: Session = Depends(get_db)): need(db, u, "firstMsgKey"); return {"code": key_of(db, u)}

@router.put("/me/message-key")
def new_key(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Turns it on, or makes another key. Whoever used the old one stays let in."""
    need(db, u, "firstMsgKey"); old = _kv(db, KEY, u.id).get("code"); code = old
    while code == old: code = f"{secrets.randbelow(10_000):04d}"
    kv_put(db, KEY, u.id, {"code": code, "at": M.now_ms()}); db.commit(); return {"code": code}

@router.delete("/me/message-key")
def no_key(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if r := db.get(M.KV, (KEY, u.id)): db.delete(r); db.commit()
    return {"code": None}

class KeyIn(BaseModel): code: str = Field(pattern=r"^[0-9]{4}$")

@router.post("/people/{uid}/message-key")
def give_key(uid: str, b: KeyIn, u: M.User = Depends(write_limit("message_key")), db: Session = Depends(get_db)):
    from .v2common import can_message
    t = db.get(M.User, uid[:40])
    if not t: raise HTTPException(404, "User not found")
    can_message(db, u, t); code = key_of(db, t)
    if not code or not key_wanted(db, u, t): return {"ok": True}
    r = kv_lock(db, TRY, f"{t.id}:{u.id}"); v = dict(r.value or {}); now = M.now_ms()
    if (v.get("until") or 0) > now: raise HTTPException(429, "Too many wrong keys. Try again tomorrow")
    if secrets.compare_digest(b.code, code): r.value = {"ok": True, "at": now}; db.commit(); return {"ok": True}
    n = (v.get("n") or 0) + 1; most = tries(db, t); r.value = {"n": 0, "until": now + DAY} if n >= most else {"n": n}; db.commit()
    raise HTTPException(429, "Too many wrong keys. Try again tomorrow") if n >= most else HTTPException(403, f"That isn't the key. {most - n} {'try' if most - n == 1 else 'tries'} left")


# ---- hear a song together ----
LISTEN, MOST_SONGS, STALE = "listen", 50, 6 * HOUR

def _songs(db: Session, u: M.User, ids: list[str]) -> dict:
    from .models_sounds import Sound
    from .routes_sounds import rights_ok
    return {s.id: s for s in db.scalars(select(Sound).where(Sound.id.in_(ids or [""]), Sound.status == "active", rights_ok(db, u)))}

def _listen(db: Session, u: M.User, c: M.Conv, v: dict) -> dict:
    """What this person sees. The place in the song is worked out from the server's clock, so every phone lands on the same second."""
    from .leaving import gone_for
    if not v.get("list"): return {"on": False, "now": M.now_ms()}
    songs = _songs(db, u, [x["id"] for x in v["list"]]); people = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(list(v.get("in") or {}) or [""])))}
    items = [{"id": s.id, "title": s.title, "artist": s.artist, "url": s.url, "durationSec": s.duration_sec, "coverUrl": s.cover_url, "by": x.get("by")} if (s := songs.get(x["id"])) else {"id": x["id"], "gone": True, "by": x.get("by")} for x in v["list"]]
    return {"on": True, "now": M.now_ms(), "i": v.get("i", 0), "playing": bool(v.get("playing")), "pos": v.get("pos", 0), "at": v.get("at"), "items": items,
            "people": [{"id": i, "name": people[i].name} for i in v.get("in") or {} if i in people and i in c.members and not gone_for(u, people[i])],      # somebody leaving or suspended isn't shown as listening now
            "joined": u.id in (v.get("in") or {})}

def _place(v: dict, now: int) -> int: return int(v.get("pos", 0) + (now - v.get("at", now) if v.get("playing") else 0))

@router.get("/conv/{cid}/listen")
def listen_state(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_chats import reading
    from .routes_chat import get_conv
    need(db, u, "listenTogether"); c = get_conv(db, cid, u); reading(db, u, c); v = _kv(db, LISTEN, c.id)
    return _listen(db, u, c, {} if v and M.now_ms() - (v.get("at") or 0) > STALE else v)

class ListenIn(BaseModel):
    do: Literal["add", "play", "pause", "next", "join", "leave", "remove"]; sound: str | None = Field(default=None, max_length=40); song: int | None = Field(default=None, ge=0, le=MOST_SONGS)

@router.post("/conv/{cid}/listen")
def listen(cid: str, b: ListenIn, u: M.User = Depends(write_limit("listen_together")), db: Session = Depends(get_db)):
    """`song`: the place in the list the phone was showing, so two people who press Next at the same moment skip one song, not two."""
    from .private_chats import reading
    from .realtime import publish
    from .routes_chat import get_conv, my_state, one_to_one_ok
    c = get_conv(db, cid, u); reading(db, u, c)
    if b.do != "leave":
        need(db, u, "listenTogether")
        if any(my_state(c, i).get("request") for i in c.members): raise HTTPException(409, "Wait until the message request is accepted")
        if not c.group and (other := next((i for i in c.members if i != u.id), None)): one_to_one_ok(db, u, other)
    r = kv_lock(db, LISTEN, c.id); now = M.now_ms(); v = dict(r.value or {})
    if v and now - (v.get("at") or 0) > STALE: v = {}
    here = {k: t for k, t in (v.get("in") or {}).items() if k in c.members}
    if b.do == "leave": here.pop(u.id, None)
    else: here[u.id] = here.get(u.id) or now
    if b.do == "add":
        if not b.sound or b.sound not in _songs(db, u, [b.sound]): raise HTTPException(404, "That sound isn't available")
        if len(v.get("list") or []) >= MOST_SONGS: raise HTTPException(409, f"Up to {MOST_SONGS} songs at once")
        v["list"] = [*(v.get("list") or []), {"id": b.sound, "by": u.id}]
        if len(v["list"]) == 1: v.update(i=0, playing=True, pos=0, at=now)
        elif v.get("ended"): v.update(i=len(v["list"]) - 1, playing=True, pos=0, at=now, ended=False)
    elif b.do in ("play", "pause") and v.get("list") and (b.do == "play") != bool(v.get("playing")): v.update(pos=_place(v, now) if not v.get("ended") else 0, playing=b.do == "play", at=now, ended=False)
    elif b.do == "next" and v.get("list") and (b.song is None or b.song == v.get("i", 0)):
        last = v.get("i", 0) + 1 >= len(v["list"]); v.update(i=v.get("i", 0) if last else v.get("i", 0) + 1, pos=0, at=now, playing=not last, ended=last)
    elif b.do == "remove" and v.get("list") and b.song is not None and b.song < len(v["list"]) and b.song != v.get("i", 0):
        if v["list"][b.song].get("by") != u.id: raise HTTPException(403, "Only the person who added it can take it out")
        v["list"] = [x for n, x in enumerate(v["list"]) if n != b.song]; v["i"] = v.get("i", 0) - (1 if b.song < v.get("i", 0) else 0)
    if here and v.get("list"): r.value = {**v, "in": here}; out = r.value
    else: db.delete(r); out = {}
    db.commit(); publish(list(c.members), {"type": "listen.changed", "convId": c.id}); return _listen(db, u, c, out)

def end_old(db: Session) -> None:
    """Hourly: a song nobody stopped is forgotten, with who was listening; wrong keys of days ago too."""
    from sqlalchemy import delete
    now = M.now_ms(); db.execute(delete(M.KV).where(M.KV.ns == LISTEN, M.KV.value["at"].as_string() < str(now - STALE)))
    db.execute(delete(M.KV).where(M.KV.ns == TRY, M.KV.value["until"].as_string() < str(now))); db.commit()
    from .engine_chat import choir_sweep; choir_sweep(db)
