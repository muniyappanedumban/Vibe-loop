"""More parts people know from other apps, on the Glow side (owner 16 Dec 2026, "OK all" on the 16 parts page). Every switch is OFF; each person may switch each off (feature_center.USER_OFF).

  postAlerts       tell me when one person posts      GET/PUT /people/{uid}/post-alerts, GET /me/post-alerts
                   KV ("postalert", "<author>:<me>") {kinds, when, since}, ("postalert_me", me) {ids}, ("postalert_due", "<ms>:<me>:<when>"), ("postalert_at", "all") {at}
                   At once, or one notice a day or a week. Found by run_alerts() every half minute, so planned posts count too. The author is never told
  friendPhotos     friends add a photo to my post     PUT /posts/{pid}/friend-photos (open or close), GET, POST, POST .../{id}/answer, DELETE .../{id}
                   KV ("friendpic_on", pid) {owner, on}, ("friendpic", "<pid>:<id>") {by, url, at, state}. The file stays private: only people who may see the post get a link
  deletedPosts     what I deleted, for 30 days        GET /me/deleted-posts, POST /posts/{pid}/put-back, POST /me/deleted-posts/empty {ids?}
                   routes_archive.taken_away writes ("post_deleted", pid) {at, was}; run_empty() empties a post after limits.deletedPostDays. A post staff hid isn't in it
  handsFreeVideos  Watch goes on by itself            the app only; nothing here but the switch and the longest time
  storyFinder      find a person among who saw my story, and hide my stories from them    GET /me/story-hidden, PUT/DELETE /me/story-hidden/{uid}     KV ("storyhide", uid) {ids}
  newParts         one page with each person's own on and off for all the new parts        GET /me/new-parts, PUT /me/new-parts/{key}
  (A saved list with friends is there already: Save Stack, routes_micro /collections/{cid}/members.)"""
import logging
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import feature_center as _FC, models as M, parts37 as _P37  # noqa: F401 (its switches)
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .more_chat import SWITCHES as CHAT, _kv, need, on
from .ratelimit import write_limit
from .security import current_user

SWITCHES = {"postAlerts": ("glow", "normal", []), "friendPhotos": ("glow", "normal", []), "deletedPosts": ("glow", "privacy", []), "handsFreeVideos": ("glow", "normal", []),
            "storyFinder": ("glow", "privacy", ["storyViewers"]), "newParts": ("both", "normal", [])}
for _k, (_m, _risk, _need) in SWITCHES.items(): BASE["features"].setdefault(_k, False); META[_k] = (_m, "vibeloop5", _risk, _need)
_FC.USER_OFF |= set(SWITCHES) - {"newParts"}      # the page itself stays, or nobody finds the way back
router = APIRouter(tags=["more glow"])
log = logging.getLogger("vibeloop.more_glow")
DAY = 86_400_000


# ---- tell me when a person posts ----
AL, AL_ME, AL_DUE, AL_AT = "postalert", "postalert_me", "postalert_due", "postalert_at"
KINDS = ("post", "video", "story", "live"); Kind = Literal["post", "video", "story", "live"]; EVERY = {"day": DAY, "week": 7 * DAY}

def _most_alerts(db: Session, u: M.User) -> int:
    from .user_app import limit
    return limit(db, "limits.postAlertsMost", 50, 1, 200, user=u)

class AlertIn(BaseModel): kinds: list[Kind] = Field(default_factory=list, max_length=4); when: Literal["now", "day", "week"] = "now"

@router.get("/people/{uid}/post-alerts")
def alerts_of(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "postAlerts"); v = _kv(db, AL, f"{uid[:40]}:{u.id}"); return {"kinds": v.get("kinds") or [], "when": v.get("when") or "now"}

@router.put("/people/{uid}/post-alerts")
def set_alerts(uid: str, b: AlertIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """No kinds: no more notices. Turning it off works with the switch off too."""
    from .leaving import gone_for
    from .v2common import blocked_between
    uid = uid[:40]; key = f"{uid}:{u.id}"; mine = kv_lock(db, AL_ME, u.id, {"ids": []}); ids = [i for i in mine.value.get("ids") or [] if i != uid]
    if b.kinds:
        need(db, u, "postAlerts"); t = db.get(M.User, uid)
        if not t or t.id == u.id or gone_for(u, t) or blocked_between(db, u.id, uid): raise HTTPException(404, "User not found")
        if len(ids) >= (n := _most_alerts(db, u)): raise HTTPException(409, f"You can follow the posts of up to {n} people this way")
        kv_put(db, AL, key, {"kinds": [k for k in KINDS if k in b.kinds], "when": b.when, "since": M.now_ms()}); ids.append(uid)
        if b.when != "now" and not db.scalar(select(M.KV.key).where(M.KV.ns == AL_DUE, M.KV.key.endswith(f":{u.id}:{b.when}", autoescape=True)).limit(1)):
            db.add(M.KV(ns=AL_DUE, key=f"{M.now_ms() + EVERY[b.when]}:{u.id}:{b.when}", value={}))
    elif r := db.get(M.KV, (AL, key)): db.delete(r)
    mine.value = {"ids": ids}; db.commit(); return {"kinds": [k for k in KINDS if k in b.kinds], "when": b.when}

@router.get("/me/post-alerts")
def my_alerts(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "postAlerts"); ids = _kv(db, AL_ME, u.id).get("ids") or []
    people = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids or [""])))}; from .leaving import gone_for
    return {"items": [{"user": {"id": i, "name": people[i].name, "handle": people[i].handle}, "kinds": v.get("kinds") or [], "when": v.get("when")} for i in ids if i in people and not gone_for(u, people[i]) and (v := _kv(db, AL, f"{i}:{u.id}"))]}

def _fresh(db: Session, lo: int, hi: int) -> list[tuple]:
    """(when, kind, author, row) of everything that came out in (lo, hi]."""
    P, S, L, V = M.Post, M.Spark, M.Status, M.LiveEvent; out = []
    out += [(p.at, "video" if p.media_kind == "video" else "post", p.author_id, p) for p in db.scalars(select(P).where(P.at > lo, P.at <= hi, P.hidden.is_(False), P.publish_at.is_(None), P.audience != "trial"))]
    out += [(s.at, "story", s.author_id, s) for s in db.scalars(select(S).where(S.at > lo, S.at <= hi))] + [(s.at, "story", s.user_id, s) for s in db.scalars(select(L).where(L.at > lo, L.at <= hi))]
    out += [(v.started_at, "live", v.author_id, v) for v in db.scalars(select(V).where(V.status == "live", V.started_at > lo, V.started_at <= hi))]
    return sorted(out, key=lambda x: x[0])

def _sees(db: Session, t: M.User, row) -> bool:
    """The rule of each thing itself, asked for this one person."""
    if isinstance(row, M.Post): from .routes_feed import can_see; return can_see(db, row, t)
    if isinstance(row, M.Spark): from .blink_rule import Viewer; return Viewer(db, t).sees(row)
    if isinstance(row, M.Status): from .routes_chat import status_visible; return status_visible(db, row, t)
    from .routes_live import _may_watch
    try: _may_watch(db, row, t); return True
    except HTTPException: return False

SAYS = {"post": ("posted something new", "PostDetail"), "video": ("posted a new video", "PostDetail"), "story": ("added to their story", "CreatorProfile"), "live": ("is live now", "LiveRoom")}

def run_alerts(db: Session) -> int:
    """Every half minute (routes_schedule.schedule_loop). Starts at the moment it first runs: nothing old is told."""
    from .social_notify import _ok
    if db.scalar(select(M.KV.key).where(M.KV.ns == AL).limit(1)) is None: return 0      # nobody chose anybody; each person's switch is asked below, so a rule about people works
    now = M.now_ms(); r = kv_lock(db, AL_AT, "all"); lo = r.value.get("at") or 0; hi = now - 2000; n = 0
    if now - lo > 3_600_000: r.value = {"at": hi}; db.commit(); return 0      # the first time, or after the switch was off for a while
    for _at, kind, author, row in _fresh(db, lo, hi):
        a = db.get(M.User, author)
        if not a: continue
        for k in db.scalars(select(M.KV).where(M.KV.ns == AL, M.KV.key.startswith(f"{author}:", autoescape=True)).execution_options(yield_per=500)):
            v = k.value or {}; me = k.key.split(":", 1)[1]
            if v.get("when") != "now" or kind not in (v.get("kinds") or []): continue
            try:
                t = _ok(db, me, a, "postAlert")
                if not t or not on(db, t, "postAlerts") or not _sees(db, t, row): continue
                says, route = SAYS[kind]; pid = getattr(row, "id")
                db.add(M.Notice(user_id=me, module="social", kind="live" if kind == "live" else "blink" if kind == "story" else "post", title=f"{a.name} {says}"[:200], body=(getattr(row, "text", None) or getattr(row, "title", None) or "")[:120], route=route, params={"id": a.id if kind == "story" else pid, "from": a.id})); n += 1
            except Exception: log.exception("post alert %s", k.key)
    r.value = {"at": hi}; db.commit(); return n + _digests(db, now)

def _digests(db: Session, now: int) -> int:
    """One notice with the number of new things from the people they chose. Nothing new: no notice."""
    n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == AL_DUE, func.left(M.KV.key, 13) <= str(now)).order_by(M.KV.key).limit(500).with_for_update(skip_locked=True)).all():
        _t, me, when = r.key.split(":", 2); t = db.get(M.User, me); db.delete(r)
        picked = [(i, v) for i in _kv(db, AL_ME, me).get("ids") or [] if (v := _kv(db, AL, f"{i}:{me}")).get("when") == when]
        if not t or not picked: continue
        db.add(M.KV(ns=AL_DUE, key=f"{now + EVERY[when]}:{me}:{when}", value={}))
        if not on(db, t, "postAlerts"): continue
        from .social_notify import _ok
        names, total = [], 0
        for i, v in picked:
            a = db.get(M.User, i)
            if not a or not _ok(db, me, a, "postAlert"): continue
            since = max(now - EVERY[when], v.get("since") or 0); P, kinds = M.Post, v.get("kinds") or []
            posts = [p for p in db.scalars(select(P).where(P.author_id == i, P.at > since, P.hidden.is_(False), P.publish_at.is_(None), P.audience != "trial").order_by(P.at.desc()).limit(50)) if ("video" if p.media_kind == "video" else "post") in kinds and _sees(db, t, p)]
            if posts: names.append(a.name); total += len(posts)
        if total: db.add(M.Notice(user_id=me, module="social", kind="post", title=f"{total} new {'post' if total == 1 else 'posts'} from {names[0]}{f' and {len(names) - 1} more' if len(names) > 1 else ''}"[:200], body="", route="PostAlerts", params={})); n += 1
    db.commit(); return n


# ---- friends add a photo to my post ----
PIC_ON, PIC = "friendpic_on", "friendpic"

def _shown(db: Session, pid: str, u: M.User) -> M.Post:
    from .routes_feed import viewable_post
    return viewable_post(db, pid[:40], u)

def _pics(db: Session, pid: str) -> list[M.KV]: return sorted(db.scalars(select(M.KV).where(M.KV.ns == PIC, M.KV.key.startswith(f"{pid}:", autoescape=True))), key=lambda r: r.value.get("at") or 0)

@router.get("/posts/{pid}/friend-photos")
def friend_photos(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What the author let in, each with the name of who took it. The author also sees what waits, and each person their own."""
    from .leaving import Away
    from .routes_media import signed_attachment
    from .v2common import are_friends
    need(db, u, "friendPhotos"); p = _shown(db, pid, u); opened = _kv(db, PIC_ON, p.id).get("on") is True; mine = p.author_id == u.id; rows = _pics(db, p.id)
    people = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({r.value["by"] for r in rows} or {""})))}; gone = Away(db, u).load(people)
    out = [{"id": r.key.split(":", 1)[1], "url": signed_attachment({"url": r.value["url"]})["url"], "state": r.value["state"], "mine": r.value["by"] == u.id, "by": {"id": a.id, "name": a.name, "handle": a.handle}}
           for r in rows if (a := people.get(r.value["by"])) and (a.id == u.id or a.id not in gone) and (r.value["state"] == "in" or mine or r.value["by"] == u.id)]
    return {"open": opened, "author": mine, "canAdd": opened and not mine and are_friends(db, p.author_id, u.id), "items": out}

class OpenIn(BaseModel): on: bool
class PicIn(BaseModel): url: str = Field(max_length=200, pattern=r"^/media/[A-Za-z0-9]+\.[a-z0-9]+$")
class YesIn(BaseModel): yes: bool

@router.put("/posts/{pid}/friend-photos")
def open_photos(pid: str, b: OpenIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.on: need(db, u, "friendPhotos")
    p = _shown(db, pid, u)
    if p.author_id != u.id: raise HTTPException(404, "Not your post")
    kv_put(db, PIC_ON, p.id, {"owner": u.id, "on": b.on}); db.commit(); return {"open": b.on}

@router.post("/posts/{pid}/friend-photos")
def add_photo(pid: str, b: PicIn, u: M.User = Depends(write_limit("friend_photo")), db: Session = Depends(get_db)):
    from .routes_chat import vault_media
    from .routes_trust import assert_not_restricted
    from .social_notify import activity
    from .user_app import limit
    from .v2common import are_friends, publishing_open
    need(db, u, "friendPhotos"); publishing_open(db); assert_not_restricted(u); p = _shown(db, pid, u)
    on_row = kv_lock(db, PIC_ON, p.id)      # one adding at a time, so the two numbers hold
    if on_row.value.get("on") is not True or p.author_id == u.id or not are_friends(db, p.author_id, u.id): raise HTTPException(403, "Only friends can add a photo, when the author asks for them")
    mf = db.get(M.MediaFile, b.url.split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != u.id or mf.kind != "image" or mf.view_once or mf.scan_status != "clean": raise HTTPException(400, "Choose a photo of yours")
    if mf.public: raise HTTPException(400, "That photo is already public. Upload it fresh")
    rows = _pics(db, p.id)
    if sum(r.value["by"] == u.id for r in rows) >= 3: raise HTTPException(409, "You can add up to 3 photos to one post")
    if len(rows) >= (n := limit(db, "limits.friendPhotosMost", 20, 1, 50, user=None)): raise HTTPException(409, f"This post has {n} photos from friends already")
    vault_media(db, mf, u); i = M.nid("fp"); db.add(M.KV(ns=PIC, key=f"{p.id}:{i}", value={"by": u.id, "url": b.url, "at": M.now_ms(), "state": "waiting"}))
    activity(db, p.author_id, u, "comment", "wants to add a photo to your post", "PostDetail", {"id": p.id}); db.commit(); return {"id": i, "state": "waiting"}

def _pic(db: Session, pid: str, i: str) -> M.KV:
    r = db.get(M.KV, (PIC, f"{pid[:40]}:{i[:40]}"), with_for_update=True)
    if not r: raise HTTPException(404, "Photo not found")
    return r

@router.post("/posts/{pid}/friend-photos/{i}/answer")
def answer_photo(pid: str, i: str, b: YesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .social_notify import activity
    p = _shown(db, pid, u); r = _pic(db, pid, i)
    if p.author_id != u.id: raise HTTPException(404, "Photo not found")
    if not b.yes: db.delete(r); db.commit(); return {"state": "gone"}      # the person who sent it isn't told
    if r.value["state"] != "in": r.value = {**r.value, "state": "in"}; activity(db, r.value["by"], u, "comment", "added your photo to their post", "PostDetail", {"id": p.id})
    db.commit(); return {"state": "in"}

@router.delete("/posts/{pid}/friend-photos/{i}")
def drop_photo(pid: str, i: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The author, or the person whose photo it is, at any time, also with the switch off."""
    r = _pic(db, pid, i); p = db.get(M.Post, pid[:40])
    if u.id not in (r.value["by"], p.author_id if p else None): raise HTTPException(404, "Photo not found")
    db.delete(r); db.commit(); return {"ok": True}


# ---- recently deleted ----
DEL = "post_deleted"

def days(db: Session) -> int:
    from .user_app import limit
    return limit(db, "limits.deletedPostDays", 30, 7, 90)

def _deleted(db: Session, u: M.User, ids: list[str] | None = None, lock: bool = False) -> list[tuple[M.Post, M.KV]]:
    """Mine, deleted by me while I had this page, not emptied, and not one that staff had hidden."""
    s = select(M.Post, M.KV).join(M.KV, (M.KV.ns == DEL) & (M.KV.key == M.Post.id)).where(M.Post.author_id == u.id, M.Post.hidden.is_(True)).order_by(M.Post.at.desc()).limit(500)
    if ids is not None: s = s.where(M.Post.id.in_(ids or [""]))
    if lock: s = s.with_for_update()
    cut = M.now_ms() - days(db) * DAY
    return [(p, r) for p, r in db.execute(s) if (r.value or {}).get("at", 0) > cut and r.value.get("told") and not r.value.get("was") and not r.value.get("gone")]

@router.get("/me/deleted-posts")
def deleted(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .media_links import link
    need(db, u, "deletedPosts"); n = days(db)
    out = [{"id": p.id, "text": (p.text or "")[:140], "mediaUrl": link(db, p.media_url, u.id) if p.media_url else None, "mediaKind": p.media_kind, "deletedAt": r.value["at"], "daysLeft": max(1, -(-(r.value["at"] + n * DAY - M.now_ms()) // DAY))} for p, r in _deleted(db, u)]
    return {"items": sorted(out, key=lambda x: -x["deletedAt"]), "days": n}

@router.post("/posts/{pid}/put-back")
def put_back(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """As it was, with its comments, likes and own date. Battles it was in and people tagged on it don't come back."""
    from . import safety_words
    from .routes_trust import assert_not_restricted
    from .security import audit
    from .v2common import publishing_open
    need(db, u, "deletedPosts"); publishing_open(db); assert_not_restricted(u); got = _deleted(db, u, [pid[:40]], lock=True)
    if not got: raise HTTPException(404, "That post can't be put back")
    p, r = got[0]
    if db.scalar(select(M.Report.id).where(M.Report.target == p.id, M.Report.status == "open").limit(1)): raise HTTPException(409, "Our team is looking at a report about this post. Try again later")
    db.delete(r); p.hidden = False; safety_words.post(db, u, p); audit(db, u.handle, "post.put_back", p.id); db.commit(); return {"ok": True, "id": p.id}

def _empty(db: Session, p: M.Post, r: M.KV):
    from .erase_extra import POST_EMPTY
    for c, v in POST_EMPTY.items(): setattr(p, c, type(v)(v) if isinstance(v, (list, dict)) else v)
    r.value = {**(r.value or {}), "gone": M.now_ms()}

class EmptyIn(BaseModel): ids: list[str] | None = Field(default=None, max_length=500)

@router.post("/me/deleted-posts/empty")
def empty(b: EmptyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .security import audit
    need(db, u, "deletedPosts"); got = _deleted(db, u, None if b.ids is None else [i[:40] for i in b.ids], lock=True)
    for p, r in got: _empty(db, p, r)
    if got: audit(db, u.handle, "post.deleted_for_good", f"{len(got)}")
    db.commit(); return {"emptied": len(got)}

def run_empty(db: Session, most: int = 200) -> int:
    """Hourly, also with the switch OFF: whoever deleted a post while they had the page was told it goes for good (`told`), and that is kept. A post deleted without the page is never touched, nor one with an open report."""
    from .more_chat import end_old
    end_old(db)
    cut = M.now_ms() - days(db) * DAY
    rows = db.execute(select(M.Post, M.KV).join(M.KV, (M.KV.ns == DEL) & (M.KV.key == M.Post.id)).where(M.Post.hidden.is_(True), M.KV.value["at"].as_string() < str(cut), M.KV.value["gone"].as_string().is_(None), M.KV.value["told"].as_string() == "true", ~select(M.Report.id).where(M.Report.target == M.Post.id, M.Report.status == "open").exists()).limit(most)).all()
    for p, r in rows: _empty(db, p, r)
    db.commit(); return len(rows)


# ---- who saw my story ----
HIDE = "storyhide"

def story_hidden(db: Session, u: M.User) -> list[str]: return list(_kv(db, HIDE, u.id).get("ids") or [])

def hide_too(db: Session, u: M.User, had: list[str] | None) -> list[str] | None:
    """The people chosen for this one story and those hidden from all of them. Stays in force with the switch off: closing stays closed."""
    return list(dict.fromkeys([*(had or []), *story_hidden(db, u)])) or None

def replied(db: Session, u: M.User, sid: str, ids: list[str]) -> set[str]:
    ref = M.ChatMsg.ref
    return set(db.scalars(select(M.ChatMsg.sender).join(M.Conv, M.Conv.id == M.ChatMsg.conv_id).where(M.ChatMsg.sender.in_(ids or [""]), M.ChatMsg.at > M.now_ms() - 3 * DAY, M.ChatMsg.deleted.is_(False),
                                                                                  ref["type"].as_string() == "spark", ref["id"].as_string() == sid, M.Conv.group.is_(False))))

@router.get("/me/story-hidden")
def hidden_people(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "storyFinder"); ids = story_hidden(db, u); people = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids or [""])))}
    return {"items": [{"id": i, "name": people[i].name, "handle": people[i].handle} for i in ids if i in people]}

@router.put("/me/story-hidden/{uid}")
def hide_person(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """From now on, and from the stories that are out. They aren't told."""
    need(db, u, "storyFinder"); t = db.get(M.User, uid[:40])
    if not t or t.id == u.id: raise HTTPException(404, "User not found")
    r = kv_lock(db, HIDE, u.id, {"ids": []}); ids = r.value.get("ids") or []
    if len(ids) >= 1000 and t.id not in ids: raise HTTPException(409, "That list is full")
    r.value = {"ids": [*[i for i in ids if i != t.id], t.id]}; now = M.now_ms()
    for s in db.scalars(select(M.Spark).where(M.Spark.author_id == u.id, M.Spark.expires_at > now)): s.hide_from = list(dict.fromkeys([*(s.hide_from or []), t.id]))
    for s in db.scalars(select(M.Status).where(M.Status.user_id == u.id, M.Status.at > now - 7 * DAY)): s.hide_ids = list(dict.fromkeys([*(s.hide_ids or []), t.id]))
    db.commit(); return {"ok": True}

@router.delete("/me/story-hidden/{uid}")
def show_person(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = kv_lock(db, HIDE, u.id, {"ids": []}); r.value = {"ids": [i for i in r.value.get("ids") or [] if i != uid]}; db.commit(); return {"ok": True}      # new stories only


# ---- one page for the new parts ----
NEW = (*CHAT, *(k for k in SWITCHES if k != "newParts"), "liveLocation", "contentLicencePaid", "familyPeople", "groupKinds", "sharedBoard", "roundVideo", "trialVideo", "storyComments", "voiceOnce", "replyPrivately", "duoFeed", "calmTime", "codePosts", "chatPollPics", "photoSticker", "savedPay", "autoRenew",
       "myDayRings", "myDayGarden", "myDayRoutines", "myDayFriend", "myDayJars", "jarTogether", "myDayTimer", "myDayHead", "myDayEnergy", "myDayBrief", "rajiParts", "rajiOwnTasks",
       "photoLight", "videoColour", "proCamera", "swipeSplit", "moodSplit", "fileChange", "birthdayNumber", "sideBySide", "reads", "readsPage", "boardParts", "knownAboutMe", "chatActs", "listPerson", "movingWallpaper", "commentLink", "commentLinkAds")      # the owner's 37 parts (16 Dec): these are My Day and RAJI
_FC.USER_OFF |= set(NEW[NEW.index("myDayRings"):])

@router.get("/me/new-parts")
def new_parts(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The new parts this person may have, each with their own on or off (the same choice as /me/extensions). What the admin hasn't opened for them isn't here."""
    need(db, u, "newParts"); F = _FC; own, cfg = F._own_switches(db, u); v = F.Viewer(db, u, own, cfg["resolvedFor"].get("zone"), None); rules, out = F.rules_of(db), []
    for k in NEW:
        r = rules.get(k, {})
        if not own.get(k) or not isinstance(r, dict) or r.get("visible") is False: continue
        code = F.why(k, r, v) or "ok"
        if code not in ("ok", "pref_off"): continue
        a = F.about(k, r); out.append({"id": k, "name": a["name"], "line": a["purpose"], "on": code == "ok", "canSwitchOff": F.may_switch_off(k, r), "side": F.side(k) or "both"})
    return {"items": out, "saveTogether": True}

@router.put("/me/new-parts/{key}")
def set_part(key: str, b: OpenIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "newParts")
    if key not in NEW: raise HTTPException(404, "Unknown part")
    return _FC.set_own(db, u, key, b.on)
