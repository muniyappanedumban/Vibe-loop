"""Six things people know from other apps (owner's yes, 15 Dec, the page of features from other apps). Every switch is OFF; each person may switch each one off for themselves (feature_center.USER_OFF).

  features.chatPollPics   a picture on each choice of a chat poll (routes_chat PollIn.pics; poll_pics() here)
  features.photoSticker   POST /media/photo-sticker {url}  the subject of one's own photo cut out on this server (OpenCV GrabCut, no model, nothing leaves the server) → a see-through PNG
                          GET  /me/photo-stickers          DELETE /me/photo-stickers/{id}      KV ("photostick", uid) {"ids"}
  features.duoFeed        videos for two friends, only while both said yes:  GET /me/duo · POST /me/duo/{uid} (asks, or says yes) · DELETE /me/duo/{uid} · GET /me/duo/{uid}/feed
                          KV ("duofeed", "<a>:<b>") {"by", "on", "at"}. Public videos both may see; nobody is told whose taste brought one
  features.calmTime       PUT /me/calm {hours: 0|24|72|168}: until then people who are neither friends nor followed by this person can't start a chat, add them to a group or send a friend request,
                          and their comments wait for review (private_account.guarded). It ends by itself.      KV ("calmtime", uid) {"until"}
  features.flicksCuts     "Use as template" also hands over how long each shot of the video is (flick_template), found with FFmpeg and kept     KV ("vidcuts", pid)
  features.codePosts      a post that opens with a secret code. It is a post for chosen people (chosen_posts) whose list starts empty; the right code adds the person to it.
                          PUT/DELETE /posts/{pid}/code · GET /users/{uid}/code-posts (hint only) · POST /posts/{pid}/unlock      KV ("codepost", pid) {"hash", "hint", "in"}, ("codetry", "<pid>:<uid>")"""
import contextlib, logging, os, secrets, subprocess, sys, threading
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .ratelimit import write_limit
from .security import current_user

SWITCHES = {"chatPollPics": ("hush", "normal", []), "photoSticker": ("hush", "normal", ["stickerStudio"]), "duoFeed": ("glow", "normal", []), "calmTime": ("glow", "privacy", []),
            "flicksCuts": ("glow", "normal", ["flicksTemplate"]), "codePosts": ("glow", "privacy", []),
            "waImport": ("hush", "privacy", [])}      # bring an old chat (16 Dec): read and kept on the phone only (mobile/src/lib/waImport.ts); the server has nothing but this switch
for _k, (_m, _risk, _need) in SWITCHES.items(): BASE["features"].setdefault(_k, False); META[_k] = (_m, "vibeloop6", _risk, _need)
from . import feature_center as _FC
_FC.USER_OFF |= set(SWITCHES)
router = APIRouter(tags=["social more"])
HOUR = 3_600_000


def on(db: Session, u: M.User, key: str) -> bool:
    from .realtime import feature
    return feature(db, u, key) is True

def need(db: Session, u: M.User, key: str):
    if not on(db, u, key): raise HTTPException(404, "Not available")

def _kv(db: Session, ns: str, key: str) -> dict:
    r = db.get(M.KV, (ns, key)); return r.value if r and isinstance(r.value, dict) else {}


# ---- pictures in chat polls ----
def poll_pics(db: Session, u: M.User, pics: list[str | None] | None, n: int) -> list[str | None]:
    """The person's own checked pictures, one per choice or none at all. They go to the chat's members the way a photo does."""
    if not pics or not any(pics): return [None] * n
    if not on(db, u, "chatPollPics"): raise HTTPException(403, "Pictures in polls aren't available")
    if len(pics) != n: raise HTTPException(400, "One picture for each choice")
    for url in filter(None, pics):
        mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
        if not mf or mf.owner_id != u.id or mf.kind != "image" or mf.view_once or mf.scan_status != "clean": raise HTTPException(400, "Choose photos of yours")
    return list(pics)

def poll_atts(poll: dict | None) -> list[dict]:
    return [{"url": o["pic"]} for o in (poll or {}).get("options", []) if o.get("pic")]


# ---- a sticker from one's own photo ----
STICK, MOST_STICKERS, CUT_SEC = "photostick", 30, 20
_cutting = threading.BoundedSemaphore(2)      # GrabCut takes about a second of one core

class PhotoIn(BaseModel):
    url: str = Field(max_length=200, pattern=r"^/media/[A-Za-z0-9]+\.[a-z0-9]+$")
    rim: int = Field(0, ge=0, le=10); sense: int = Field(18, ge=4, le=60)      # features.cutoutBorder (OFF): the white border, and how close it is cut (photo_cut.py)

@contextlib.contextmanager
def a_place():
    """One of the two places for heavy work on a picture, from opening it until it is saved."""
    if not _cutting.acquire(timeout=10): raise _cut_busy()
    try: yield
    finally: _cutting.release()

def _cut_busy() -> HTTPException: return HTTPException(503, "Busy just now. Please try again in a moment")

def cut_file(db: Session, u: M.User) -> str | None:
    """The file for finer edges (features.cleanCut, OFF; engine_packs "cutout"), or None: the cut by colour, as before."""
    from . import engine_packs
    return engine_packs.file_of(db, "cutout") if on(db, u, "cleanCut") else None

def cut_out(img, out: str, side: int = 512, rim: int = 0, sense: int = 18, file: str | None = None) -> bool:
    """Writes the see-through PNG to `out`. False: nothing stands out (the helper's exit code 3). Too long or a helper that failed is our side: 503, never "your photo"."""
    import cv2
    src = out + ".in.png"
    try:
        if not cv2.imwrite(src, img): raise _cut_busy()
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "photo_cut.py"), src, out, str(int(side)), str(int(rim)), str(int(sense)), *([file] if file else [])], capture_output=True, timeout=CUT_SEC, env={**{k: v for k, v in os.environ.items() if k in ("PATH", "LD_LIBRARY_PATH", "PYTHONPATH", "TMPDIR")}, "OMP_NUM_THREADS": "1"})
        if r.returncode not in (0, 3): logging.getLogger(__name__).warning("photo_cut ended with %s: %s", r.returncode, r.stderr[-300:].decode("utf-8", "replace")); raise _cut_busy()
        return r.returncode == 0 and os.path.isfile(out)
    except subprocess.TimeoutExpired: raise _cut_busy()
    finally:
        if os.path.isfile(src): os.unlink(src)

def alpha_of(img, tmp: str, side: int, file: str | None = None):
    """How much each point of the whole picture belongs to the subject (0-255), or None when nothing stands out. `tmp`: a free name for the helper's file."""
    import cv2, numpy as np
    try:
        if not cut_out(img, tmp, side, file=file): return None
        c = cv2.imread(tmp, cv2.IMREAD_UNCHANGED); ch, cw = c.shape[:2]; alpha = np.zeros(img.shape[:2], np.uint8)      # the cut comes back cropped: find where it was
        if (ch, cw) == img.shape[:2]: y = x = 0
        else: seen = (c[:, :, 3] > 200).astype(np.uint8); y, x = cv2.minMaxLoc(cv2.matchTemplate(img, c[:, :, :3], cv2.TM_SQDIFF, mask=cv2.merge([seen] * 3)))[2][::-1]
        alpha[y:y + ch, x:x + cw] = c[:, :, 3]; return alpha
    finally:
        if os.path.isfile(tmp): os.unlink(tmp)

def _stickers(db: Session, u: M.User) -> list[dict]:
    from .routes_media import signed_attachment
    ids = _kv(db, STICK, u.id).get("ids") or []; rows = {m.id: m for m in db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_(ids), M.MediaFile.owner_id == u.id))}
    return [{"id": i, "url": f"/media/{i}.png", "show": signed_attachment({"url": f"/media/{i}.png"})["url"]} for i in ids if i in rows]

@router.post("/media/photo-sticker")
def photo_sticker(b: PhotoIn, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    from . import magic_edit as ME, render, storage
    need(db, u, "photoSticker"); mf = ME._own(db, u, b.url)
    if mf.kind != "image": raise HTTPException(400, "Choose a photo")
    if len(_kv(db, STICK, u.id).get("ids") or []) >= MOST_STICKERS: raise HTTPException(409, f"Up to {MOST_STICKERS} photo stickers. Remove one first")
    if not _cutting.acquire(timeout=10): raise HTTPException(503, "Busy just now. Please try again in a moment")
    path, tmp = None, os.path.join(render.media_dir(), f"stick-{secrets.token_hex(6)}.png")
    try:
        path = render.path_of(b.url)
        if not path: raise HTTPException(404, "This photo isn't here any more")
        done = cut_out(ME.load(path), tmp, file=cut_file(db, u), **({"rim": b.rim, "sense": b.sense} if on(db, u, "cutoutBorder") else {}))
    finally:
        _cutting.release(); render.release(path)
    if not done: raise HTTPException(422, "Nothing stands out in this photo. Try one with a clear subject in the middle")
    new, url = render._new_media(db, u.id, tmp, "image", "image/png", "png", mf); new.public = False; new.name = "sticker.png"; db.flush()
    row = kv_lock(db, STICK, u.id); row.value = {"ids": [new.id, *((row.value or {}).get("ids") or [])][:MOST_STICKERS]}; db.commit()
    name = url.split("/")[-1]; storage.commit(os.path.join(render.media_dir(), name), name, "image/png")
    return _stickers(db, u)[0]

@router.get("/me/photo-stickers")
def my_stickers(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "photoSticker"); return {"items": _stickers(db, u), "max": MOST_STICKERS}

@router.delete("/me/photo-stickers/{sid}")
def drop_sticker(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Off the list; stickers already sent stay in their chats. Works while the switch is off."""
    row = kv_lock(db, STICK, u.id); row.value = {"ids": [i for i in (row.value or {}).get("ids") or [] if i != sid]}; db.commit(); return {"ok": True}


# ---- videos for two ----
DUO = "duofeed"

def _pair(a: str, b: str) -> str: return ":".join(sorted((a, b)))

def _friend(db: Session, u: M.User, uid: str) -> M.User:
    from .adult import may_meet
    from .leaving import gone_for
    from .v2common import are_friends, blocked_between
    t = db.get(M.User, uid[:40])
    if not t or t.id == u.id or gone_for(u, t) or blocked_between(db, u.id, t.id) or not are_friends(db, u.id, t.id) or not may_meet(db, u, t): raise HTTPException(404, "Pick a friend")
    return t

@router.get("/me/duo")
def duos(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .v2common import user_json
    need(db, u, "duoFeed"); out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == DUO, or_(M.KV.key.like(f"{u.id}:%"), M.KV.key.like(f"%:{u.id}"))).limit(200)):
        other = next((x for x in r.key.split(":") if x != u.id), "")
        try: t = _friend(db, u, other)
        except HTTPException: continue
        if on(db, t, "duoFeed"): out.append({"user": user_json(t), "state": "on" if r.value.get("on") else "asked" if r.value.get("by") == u.id else "asks"})
    return {"items": out}

@router.post("/me/duo/{uid}")
def duo_yes(uid: str, u: M.User = Depends(write_limit("duo")), db: Session = Depends(get_db)):
    from .social_notify import activity
    need(db, u, "duoFeed"); t = _friend(db, u, uid)
    if not on(db, t, "duoFeed"): raise HTTPException(409, "Your friend can't use this yet")
    row = kv_lock(db, DUO, _pair(u.id, t.id)); v = dict(row.value or {})
    if not v: row.value = {"by": u.id, "on": False, "at": M.now_ms()}; activity(db, t.id, u, "shared", "wants to watch videos picked for you both", "DuoFeed", {"id": u.id})
    elif not v.get("on") and v.get("by") != u.id: row.value = {**v, "on": True, "at": M.now_ms()}; activity(db, t.id, u, "shared", "said yes to videos for you both", "DuoFeed", {"id": u.id})
    db.commit(); return {"state": "on" if row.value.get("on") else "asked"}

@router.delete("/me/duo/{uid}")
def duo_no(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Either may end it, any time, also with the switch off. The other isn't told."""
    if uid != u.id and (r := db.get(M.KV, (DUO, _pair(u.id, uid[:40])))): db.delete(r); db.commit()
    return {"ok": True}

@router.get("/me/duo/{uid}/feed")
def duo_feed(uid: str, off: int = Query(0, ge=0, le=2000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Public videos both may see, liked by the lower of the two scores: one that suits both comes before one that suits a single person. The answer never says which."""
    from . import ranking as RK
    from .adult_posts import hidden_for
    from .routes_ranking import _base, _visible
    from .serial import posts_json
    need(db, u, "duoFeed"); t = _friend(db, u, uid)
    if not _kv(db, DUO, _pair(u.id, t.id)).get("on") or not on(db, t, "duoFeed"): raise HTTPException(403, "Both of you need to say yes first")
    cfg = RK.get_config(db); now = M.now_ms(); size = int(cfg["pageSize"])
    q = _base(db, u).where(or_(M.Post.kind == "motion", M.Post.media_kind == "video"), M.Post.audience == "public", M.Post.author_id.not_in((u.id, t.id)), M.Post.at > now - cfg["windowDays"] * 86_400_000)
    posts = db.scalars(q.order_by(M.Post.at.desc(), M.Post.id).limit(int(cfg["candidateLimit"]))).all(); ctxs = []
    for who in (u, t):
        ctx = RK.user_context(db, who, cfg); ctxs.append(ctx); posts = _visible(db, who, posts, ctx); hide = hidden_for(db, who, [p.id for p in posts]); posts = [p for p in posts if p.id not in hide]
        from .leaving import Blocked
        away = Blocked(db, who.id); posts = [p for p in posts if p.author_id not in away]
    ids = [p.id for p in posts]; eng = RK.engagement_counts(db, ids, cfg); comp = RK.completion_rates(db, ids)
    posts = [p for p in posts if eng[p.id]["reports"] < cfg["safetyReportThreshold"]]; marks: dict[str, float] = {}
    for ctx in ctxs:
        RK.attach_states(db, posts, ctx)
        for p in posts: s = RK.score(RK.features(p, ctx, eng, comp, now, cfg), cfg, ctx); marks[p.id] = min(marks.get(p.id, s), s)
    ranked = RK.diversify(sorted(posts, key=lambda p: (-marks[p.id], -p.at, p.id)), cfg); ranked = list({p.id: p for p in ranked}.values())
    return {"items": posts_json(db, ranked[off:off + size], u), "next": off + size if off + size < len(ranked) else None}


# ---- a quiet time from strangers ----
CALM = "calmtime"

class CalmIn(BaseModel): hours: Literal[0, 24, 72, 168]

def calm_until(db: Session, u: M.User) -> int:
    v = _kv(db, CALM, u.id).get("until"); v = v if isinstance(v, int) and v > M.now_ms() else 0
    return v if v and on(db, u, "calmTime") else 0

def keeps_away(db: Session, me: M.User, other: M.User) -> bool:
    """`me` asked for a quiet time, and `other` is neither a friend nor somebody `me` follows."""
    if me.id == other.id or not calm_until(db, me): return False
    from .v2common import are_friends
    return not are_friends(db, me.id, other.id) and db.get(M.Edge, (me.id, "follow", other.id)) is None

@router.get("/me/calm")
def calm(u: M.User = Depends(current_user), db: Session = Depends(get_db)): need(db, u, "calmTime"); return {"until": calm_until(db, u) or None}

@router.put("/me/calm")
def set_calm(b: CalmIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.hours: need(db, u, "calmTime"); kv_put(db, CALM, u.id, {"until": M.now_ms() + b.hours * HOUR})
    elif r := db.get(M.KV, (CALM, u.id)): db.delete(r)
    db.commit(); return {"until": calm_until(db, u) or None}


# ---- the cuts of a video, for "Use as template" ----
CUTS, MAX_SEC, MAX_CUTS = "vidcuts", 180, 20
_looking = threading.BoundedSemaphore(1)

def slots(splits: list[float], dur: float) -> list[float]:
    """Scene changes → how long each shot is. Shots under 0.3 s join the one before; one long shot isn't a style."""
    at = [0.0]
    for x in sorted(splits):
        if x - at[-1] >= 0.3 and dur - x >= 0.3: at.append(x)
    out = [round(b - a, 1) for a, b in zip(at, [*at[1:], dur])]
    return out if 2 <= len(out) <= MAX_CUTS else []

def cuts_of(db: Session, p: M.Post) -> list[float]:
    """Found once per file. Too long, busy or unreadable: none, and the rest of the template still comes."""
    from . import render as R
    from .routes_uploads import probe_duration
    from .video_ops import parse_scenes, scene_cmd
    url = p.media_url or ""; v = _kv(db, CUTS, p.id)
    if v.get("src") == url: return v.get("cuts") or []
    if not R.FFMPEG or not _looking.acquire(blocking=False): return []
    path, pid = None, p.id
    try:
        db.commit(); path = R.path_of(url); dur = float(probe_duration(path) or 0) if path else 0      # nothing is held in the database while the file is read
        if not 0 < dur <= MAX_SEC: return []
        r = subprocess.run(scene_cmd(R.FFMPEG, path, 0.35), capture_output=True, text=True, timeout=25)
        if r.returncode: return []
        out = slots(parse_scenes(r.stderr), dur)
    except (subprocess.TimeoutExpired, OSError): return []
    finally: _looking.release(); R.release(path)
    kv_put(db, CUTS, pid, {"src": url, "cuts": out}); db.commit(); return out


# ---- a post behind a secret code ----
CODE, TRY, TRIES, WAIT, MOST_IN = "codepost", "codetry", 5, HOUR, 2000

class CodeIn(BaseModel): code: str = Field(min_length=4, max_length=40); hint: str = Field(default="", max_length=80)
class UnlockIn(BaseModel): code: str = Field(min_length=1, max_length=40)

def _clean(code: str) -> str: return " ".join(code.split()).casefold()

def _wrong(hint: str = "That isn't the code") -> HTTPException: return HTTPException(403, hint)

@router.put("/posts/{pid}/code")
def set_code(pid: str, b: CodeIn, u: M.User = Depends(write_limit("code_post")), db: Session = Depends(get_db)):
    """On an own post. Whoever has it open already keeps it; a new code only counts for those who come after."""
    from . import chosen_posts as CP, members_posts as MP, safety_words
    from .security import audit, hash_password
    need(db, u, "codePosts"); p = db.get(M.Post, pid[:40], with_for_update={"key_share": True}, populate_existing=True)
    if not p or p.hidden or p.author_id != u.id: raise HTTPException(404, "Post not found")
    if p.collab: raise HTTPException(400, "Remove the collaborator before locking it with a code")
    code, hint = _clean(b.code), " ".join(b.hint.split())
    if len(code) < 4: raise HTTPException(400, "Use at least 4 letters or numbers")
    if code in hint.casefold(): raise HTTPException(400, "The hint gives the code away")
    if hint: safety_words.look(db, u, "glow", hint, p.id)
    was = _kv(db, CP.NS, p.id)
    if p.audience != CP.AUD or was.get("mode") != "only": p.audience = CP.AUD; CP.remember(db, p, {"mode": "only", "ids": []}); MP.remember(db, p, None)
    old = _kv(db, CODE, p.id); kv_put(db, CODE, p.id, {"hash": hash_password(code), "hint": hint, "in": old.get("in") or []})
    audit(db, u.handle, "post.code.set", p.id); db.commit(); return {"ok": True, "hint": hint}

@router.get("/posts/{pid}/code")
def get_code(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, "Post not found")
    v = _kv(db, CODE, p.id); return {"on": bool(v), "hint": v.get("hint", ""), "opened": len(v.get("in") or [])}

@router.delete("/posts/{pid}/code")
def drop_code(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The code stops working; the post stays with those who opened it (the author can change who sees it as for any post). Works while the switch is off."""
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
    if r := db.get(M.KV, (CODE, p.id)): db.delete(r); db.commit()
    return {"ok": True}

def _reachable(db: Session, u: M.User, a: M.User | None) -> bool:
    from . import chosen_posts as CP
    from .routes_v6 import hidden_private
    return bool(a) and a.id != u.id and bool(CP.picked(db, a, [u.id], strict=False)) and a.id not in hidden_private(db, u).load([a.id])

def _locked(db: Session, u: M.User, p: M.Post | None) -> dict | None:
    """The lock of a post this person could open: up, really for "only", its author still has the switch, and not opened yet."""
    if not p or p.hidden or p.publish_at is not None or p.audience != "chosen" or not (v := _kv(db, CODE, p.id)): return None
    c = _kv(db, "chosenPost", p.id); return v if c.get("mode") == "only" and u.id not in (c.get("ids") or []) else None

@router.get("/users/{uid}/code-posts")
def code_posts(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only that there is a locked post, its hint and its day. Nothing of what is inside."""
    need(db, u, "codePosts"); a = db.get(M.User, uid[:40])
    if not _reachable(db, u, a) or not on(db, a, "codePosts"): return {"items": []}
    from .adult_posts import hidden_for
    rows = db.scalars(select(M.Post).join(M.KV, (M.KV.ns == CODE) & (M.KV.key == M.Post.id)).where(M.Post.author_id == a.id, M.Post.hidden.is_(False), M.Post.audience == "chosen").order_by(M.Post.at.desc()).limit(30)).all()
    hide = hidden_for(db, u, [p.id for p in rows]); return {"items": [{"id": p.id, "hint": v.get("hint", ""), "at": p.at} for p in rows if p.id not in hide and (v := _locked(db, u, p))]}

@router.post("/posts/{pid}/unlock")
def unlock(pid: str, b: UnlockIn, u: M.User = Depends(write_limit("unlock")), db: Session = Depends(get_db)):
    from .adult_posts import hidden_for
    from .security import verify_password
    need(db, u, "codePosts"); p = db.get(M.Post, pid[:40]); a = db.get(M.User, p.author_id) if p else None; v = _locked(db, u, p)
    if v is None or not _reachable(db, u, a) or not on(db, a, "codePosts") or p.id in hidden_for(db, u, [p.id]): raise HTTPException(404, "Post not found")
    t = kv_lock(db, TRY, f"{p.id}:{u.id}"); now = M.now_ms(); n, since = (t.value or {}).get("n", 0), (t.value or {}).get("at", 0)
    if now - since >= WAIT: n = 0
    if n >= TRIES: db.rollback(); raise HTTPException(429, "Too many tries. Please wait an hour")
    if not verify_password(_clean(b.code), v.get("hash", "")) or u.id in (v.get("in") or []):      # opened before and taken off since by the author: the code doesn't bring them back, and they aren't told
        t.value = {"n": n + 1, "at": now}; db.commit(); raise _wrong()
    db.get(M.Post, p.id, with_for_update={"key_share": True}, populate_existing=True); c = kv_lock(db, "chosenPost", p.id); k = kv_lock(db, CODE, p.id)
    if p.audience != "chosen" or (c.value or {}).get("mode") != "only" or not k.value: db.rollback(); raise HTTPException(404, "Post not found")
    ids = (c.value or {}).get("ids") or []
    if len(ids) >= MOST_IN: db.rollback(); raise HTTPException(409, "This post has reached its limit of people")
    c.value = {**c.value, "ids": [*ids, u.id]}; k.value = {**k.value, "in": [*(k.value.get("in") or []), u.id]}; db.delete(t); db.commit(); return {"ok": True, "id": p.id}

def forget_person(db: Session, uid: str):
    """Erasure: out of the lists of who opened a locked post (chosen_posts.forget_person does the post's own list)."""
    from sqlalchemy import String, cast
    for r in db.scalars(select(M.KV).where(M.KV.ns == CODE, cast(M.KV.value, String).contains(f'"{uid}"', autoescape=True))): r.value = {**r.value, "in": [i for i in r.value.get("in") or [] if i != uid]}
