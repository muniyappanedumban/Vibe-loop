"""R71: a photo or video staff removed comes back a little changed (made smaller, saved again, other colours, mirrored, some words on it).
An exact copy is refused already (BlockedHash). Here a file is remembered by how it looks: 256 yes/no answers, "is this point brighter than the next one?".
A new file that looks nearly the same is held and waits for staff in the scan queue (/admin/scan-queue). Nothing is ever deleted by this: two pictures can look alike.
Not found: a small part cut out of the picture, a strongly turned one. A file uploaded in the moment the server stops isn't compared.
Switch features.nearCopies (OFF). FFmpeg reads the pictures; without it nothing happens. Only the answers are kept, never the picture."""
import logging, os, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import SessionLocal
from .kvutil import kv_ms, kv_put

log = logging.getLogger("vibeloop.near")
BASE["features"].setdefault("nearCopies", False)
NS, HELD, NOTE = "near_copies", "near_held", "waiting for safety check"      # the uploader reads the note: the reason is for staff only (HELD, by media id)
W, H, FRAMES, SAME = 17, 16, 6, 20           # 20 of 256 answers may differ
PLAIN = 40                                   # a plain or evenly shaded picture looks like every other one: not compared
MOST, FRESH, WAITING = 20_000, 60, 200
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="near")
_known: tuple[float, list] = (0.0, [])


def on(db: Session) -> bool:
    from .config_resolver import resolve
    return resolve(db, None)["features"].get("nearCopies") is True

def look(px: bytes) -> tuple[int, int] | None:
    """One small grey picture → its answers and those of its mirror picture. None: too plain to tell."""
    if len(px) != W * H: return None
    rows = [px[i * W:(i + 1) * W] for i in range(H)]
    def bits(rs): return int("".join("1" if r[x] > r[x + 1] + 1 else "0" for r in rs for x in range(W - 1)), 2)
    a = bits(rows), bits([r[::-1] for r in rows])
    return a if min(x.bit_count() for x in a) >= PLAIN else None

def looks(path: str, kind: str) -> list[tuple[int, int]]:
    """Up to FRAMES pictures of a file: the photo itself, or one every two seconds of a video."""
    vf = f"scale={W}:{H}:flags=area,format=gray"; n = 1
    if kind == "video": vf, n = "fps=1/2," + vf, FRAMES
    try: r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "1", "-max_pixels", "50000000", "-protocol_whitelist", "file", "-i", path, "-an", "-vf", vf, "-frames:v", str(n), "-f", "rawvideo", "-"], capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired): return []
    return [x for i in range(n) if (x := look(r.stdout[i * W * H:(i + 1) * W * H]))]

def _of(m: M.MediaFile) -> list[tuple[int, int]]:
    from .routes_trust import _media_dir, media_name
    from .storage import fetch_temp, release_temp
    name = media_name(m); path = os.path.join(_media_dir(), name); tmp = None
    if not os.path.isfile(path): path = tmp = fetch_temp(name)
    try: return looks(path, m.kind) if path else []
    finally: release_temp(tmp)


def remember(db: Session, m: M.MediaFile, label: str):
    """With each file staff (or the scanner) put on the blocklist. Also with the switch off, so that it knows them once it is on. Caller commits."""
    if m.kind not in ("image", "video") or not m.sha256: return
    from .session_end import after_commit
    after_commit(db, _pool.submit, _remember, m.id, label)

def _remember(mid: str, label: str):
    with SessionLocal() as db:
        try:
            m = db.get(M.MediaFile, mid)
            if m and db.get(M.BlockedHash, m.sha256) and (x := _of(m)): db.merge(M.KV(ns=NS, key=m.sha256, value={"looks": [[f"{a:x}", f"{b:x}"] for a, b in x], "label": label[:120], "at": M.now_ms()})); db.commit(); forget_cache()
        except Exception: log.exception("a removed file could not be remembered")

def forget(db: Session, sha: str):
    """Taken off the blocklist. Caller commits."""
    if r := db.get(M.KV, (NS, sha)): db.delete(r)
    forget_cache()

def forget_cache():
    global _known
    _known = (0.0, [])

def known(db: Session) -> list[tuple[int, str, str]]:
    global _known
    if time.monotonic() - _known[0] > FRESH or not _known[0]:
        rows = db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS).order_by(kv_ms("at").desc()).limit(MOST)).all()
        _known = (time.monotonic(), [(int(q, 16), k, v.get("label") or "") for k, v in rows for pair in v.get("looks") or [] for q in pair])
    return _known[1]

def match(mine: list[tuple[int, int]], removed: list[tuple[int, str, str]]) -> tuple[str, str] | None:
    """(sha256, label) of the removed file one of these pictures looks like. The removed ones are kept mirrored too."""
    return next(((sha, label) for a, _ in mine for b, sha, label in removed if (a ^ b).bit_count() <= SAME), None)


def held(db: Session, mid: str) -> dict | None:
    """Why a file waits, for staff: {"label", "sha256"} of the removed file it looks like. Only staff decide about it, not the scanner."""
    r = db.get(M.KV, (HELD, mid), populate_existing=True); return dict(r.value) if r else None

def decided(db: Session, mid: str):
    if r := db.get(M.KV, (HELD, mid)): db.delete(r)

def check_later(db: Session, m: M.MediaFile):
    """After an upload. The person doesn't wait for it."""
    if m.kind not in ("image", "video") or not on(db): return
    if _pool._work_queue.qsize() > WAITING: log.warning("too many uploads at once: one wasn't compared"); return
    from .session_end import after_commit
    after_commit(db, _pool.submit, check, m.id)

def check(mid: str) -> bool:
    with SessionLocal() as db:
        try:
            m = db.get(M.MediaFile, mid); hit = match(_of(m), known(db)) if m and m.scan_status != "blocked" and known(db) else None
            if not hit: return False
            m = db.get(M.MediaFile, mid, with_for_update=True, populate_existing=True)
            if not m or m.scan_status == "blocked": return False
            from .routes_trust import incident
            from .security import audit
            sha, label = hit; m.scan_status, m.scan_note = "pending", NOTE; kv_put(db, HELD, m.id, {"label": label, "sha256": sha})
            db.execute(delete(M.KV).where(M.KV.ns == HELD, ~select(M.MediaFile.id).where(M.MediaFile.id == M.KV.key).exists()), execution_options={"synchronize_session": False})      # of files deleted since
            if any(k in label.lower() for k in ("csam", "child")): incident(db, "An upload looks like a file removed for child safety", "critical", "near_copy", f"media={m.id} like={sha}", m.owner_id)
            audit(db, "system", "media.near_copy", f"{m.id} {sha[:16]}"); db.commit(); return True
        except Exception: log.exception("an upload could not be compared"); return False


# ---------------- The same video posted twice (owner 16 Dec, platform list M8; features.sameVideo, OFF): a list for staff to look at ----------------
# Nothing is deleted, hidden, held or told to anyone by this. Only videos that are public posts are compared, after they are posted, never a chat or a Circle's video.
# Once an hour (routes_trust.purge_loop), up to BATCH posts; the first run only sets the starting point, so older videos are not compared.
# KV ("video_looks", <post id>) {looks, sha, at}; ("same_video", <post id>) {like, exact, at, seen}; ("same_video_run", "mark") {at, since}. The first two go with the post (erase_extra.BY_POST).
BASE["features"].setdefault("sameVideo", False)
LOOKS, SAMEV, RUN, BATCH, ALIKE, LEAST = "video_looks", "same_video", "same_video_run", 40, 0.6, 3

def same_on(db: Session) -> bool:
    from .config_resolver import resolve
    return resolve(db, None)["features"].get("sameVideo") is True

def alike(a: list[int], b: list[int]) -> bool:
    """Most of the pictures of one video are found in the other, at about the same moment (one picture earlier or later: a cut at the start moves them)."""
    if min(len(a), len(b)) < LEAST: return False
    hit = sum(any((x ^ y).bit_count() <= SAME for y in b[max(0, i - 1):i + 2]) for i, x in enumerate(a))
    return hit >= LEAST and hit / len(a) >= ALIKE

def _public(db: Session, ids: list[str]) -> dict:
    P = M.Post
    return {p.id: p for p in db.scalars(select(P).where(P.id.in_(ids or [""]), P.hidden == False, P.audience == "public", P.publish_at.is_(None), P.media_kind == "video"))}      # noqa: E712

def _media_of(db: Session, p: M.Post) -> M.MediaFile | None:
    import re
    m = re.match(r"^/media/([\w-]{3,40})\.", p.media_url or ""); f = db.get(M.MediaFile, m.group(1)) if m else None
    return f if f and f.kind == "video" and f.public and f.scope == "everyone" and f.scan_status == "clean" else None

def same_pass(db: Session) -> int:
    """One round. The batch is taken first and saved, so two servers never compare the same posts; a server that stops in the middle leaves that batch out."""
    from .kvutil import kv_lock
    if not same_on(db): return 0
    P, now = M.Post, M.now_ms(); r = kv_lock(db, RUN, "mark", {}); v = dict(r.value or {})
    if not v.get("at"): r.value = {"at": now, "since": now, "id": ""}; db.commit(); return 0
    from sqlalchemy import and_, or_
    rows = db.execute(select(P.id, P.at).where(or_(P.at > v["at"], and_(P.at == v["at"], P.id > v.get("id", ""))), P.at <= now, P.hidden == False, P.audience == "public", P.publish_at.is_(None), P.media_kind == "video").order_by(P.at, P.id).limit(BATCH)).all()      # noqa: E712
    if not rows: db.commit(); return 0
    r.value = {**v, "at": rows[-1][1], "id": rows[-1][0]}; db.commit(); n = 0
    old = {k: (x.get("sha"), [int(y, 16) for y in x.get("looks") or []]) for k, x in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == LOOKS).order_by(kv_ms("at").desc()).limit(MOST))}
    for pid, _ in rows:
        try: n += _compare(db, pid, old)
        except Exception: db.rollback(); log.exception("a video could not be compared")
    return n

def _compare(db: Session, pid: str, old: dict) -> bool:
    p = db.get(M.Post, pid); f = _media_of(db, p) if p else None
    if not f: return False
    db.commit(); mine = [a for a, _ in _of(f)]      # no lock is held while FFmpeg reads the file
    if not _public(db, [pid]): return False         # taken away meanwhile
    hits = [(bool(sha) and sha == f.sha256, k) for k, (sha, looks_) in old.items() if k != pid and ((sha and sha == f.sha256) or alike(mine, looks_))]
    old[pid] = (f.sha256, mine)
    kv_put(db, LOOKS, pid, {"looks": [f"{x:x}" for x in mine], "sha": f.sha256, "at": M.now_ms()})
    there = _public(db, [k for _, k in hits]); hits = sorted((h for h in hits if h[1] in there), key=lambda h: (not h[0], there[h[1]].at))      # an exact copy before a look-alike, then the oldest
    if hits: kv_put(db, SAMEV, pid, {"like": hits[0][1], "exact": hits[0][0], "at": M.now_ms(), "seen": None})
    db.commit(); return bool(hits)

from fastapi import APIRouter, Depends, HTTPException      # noqa: E402
from .db import get_db      # noqa: E402
from .perms import perm      # noqa: E402
router = APIRouter(tags=["trust"])

@router.get("/admin/same-videos")
def same_list(seen: bool = False, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """Pairs of public posts with the same video. A pair leaves the list when one of the two is no longer public."""
    r = db.get(M.KV, (RUN, "mark")); rows = db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == SAMEV).order_by(kv_ms("at").desc()).limit(400)).all()
    rows = [(k, v) for k, v in rows if bool(v.get("seen")) == seen][:100]; ps = _public(db, [k for k, _ in rows] + [v["like"] for _, v in rows])
    who = {u.id: u.handle for u in db.scalars(select(M.User).where(M.User.id.in_({p.author_id for p in ps.values()} or {""})))}
    side = lambda p: {"id": p.id, "by": who.get(p.author_id, ""), "at": p.at, "text": (p.text or "")[:120], "url": p.media_url}
    return {"on": same_on(db), "since": ((r.value if r else None) or {}).get("since"), "items": [{"id": k, "exact": v.get("exact") is True, "sameAuthor": ps[k].author_id == ps[v["like"]].author_id, "new": side(ps[k]), "old": side(ps[v["like"]]), "seen": v.get("seen")}
                                                                                                     for k, v in rows if k in ps and v["like"] in ps]}

@router.post("/admin/same-videos/{pid}/seen")
def same_seen(pid: str, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """A member of staff looked at the pair. Changes nothing about the two posts."""
    from .security import audit
    r = db.get(M.KV, (SAMEV, pid), with_for_update=True)
    if not r: raise HTTPException(404, "Not on the list")
    r.value = {**r.value, "seen": {"by": a.handle, "at": M.now_ms()}}; audit(db, a.handle, "media.same_video.seen", f"{pid} {r.value['like']}"); db.commit(); return {"ok": True}
