"""Profiles and posting (owner yes 21 Dec, vl7's 40-ideas preview, PROFILES + POSTING groups; built by vl5 so vl7 keeps feed/stories/look/speed).
Every part is its own switch, OFF; admin on/off, per person and per state through the Feature Center. Extends what exists:
  introVideo     a short hello video at the top of a profile (a LoopVib upload the owner already has; never an outside link)
  guestbook      visitors leave a one-line note; the profile owner approves each before anyone sees it
  pinnedQ        a pinned question on the profile; followers answer; the owner hides any answer
  verifiedPlace  badge on a profile whose business claim of a map place was checked (all_business.claimed, nothing new kept)
  crowdVote      followers vote between two drafts before the author posts (results to the author only)
  draftCheck     RAJI-style plain checks on a draft (length, all caps, too many tags, photo without a description, links); suggests only
  placeCard      a VibeMap place card on a post (read with post_extras.shown, KV postx "place")
Already built, so NOT here: quiet profile (hidden counts), collab posts (routes_collab), scheduled posts, polls, recipe, series.
Blocks hide everything both ways; nothing here is shown to somebody the owner blocked."""
import copy, re
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .security import current_user

PARTS = ("introVideo", "guestbook", "pinnedQ", "verifiedPlace", "crowdVote", "draftCheck", "placeCard")
for _k in PARTS: BASE["features"].setdefault(_k, False); META.setdefault(_k, ("glow", "vibeloop5", "normal", []))
router = APIRouter(tags=["profile-post-more"])
NS = "profmore"; DAY = 86_400_000


def _on(db: Session, u: M.User | None, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

def _need(db: Session, u: M.User, k: str) -> None:
    if not _on(db, u, k): raise HTTPException(404, "Not found")

def _kv(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return dict(r.value) if r and isinstance(r.value, dict) else {}

def _person(db: Session, me: M.User, handle: str) -> M.User:
    from .v2common import blocked_between
    h = handle.lower().lstrip("@"); p = db.scalar(select(M.User).where(func.lower(M.User.handle).in_([h, "@" + h])))
    if not p or (p.id != me.id and blocked_between(db, me.id, p.id)): raise HTTPException(404, "Not found")
    return p

def _follows(db: Session, a: str, b: str) -> bool:
    return db.get(M.Edge, (a, "follow", b)) is not None

def _text(v, most: int) -> str:
    t = re.sub(r"\s+", " ", str(v or "")).strip()
    if not t: raise HTTPException(422, "Write something")
    return t[:most]


# ---------------------------------------------------------------- a profile's extras, for whoever looks
@router.get("/people/{handle}/more")
def profile_more(handle: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _person(db, u, handle); v = _kv(db, p.id); mine = p.id == u.id; out: dict = {}
    if _on(db, u, "introVideo") and v.get("intro"):
        from .town_common import visible_file
        if (mf := visible_file(db, v["intro"])) and mf.owner_id == p.id: out["intro"] = v["intro"]      # gone or held by the safety check: not shown
    if _on(db, u, "pinnedQ") and v.get("q"):
        ans = [a for a in v.get("answers", []) if not a.get("hidden") or mine]
        out["question"] = {"text": v["q"], "answers": ans[-20:], "canAnswer": not mine and _follows(db, u.id, p.id)}
    if _on(db, u, "guestbook"):
        out["guestbook"] = [g for g in v.get("book", []) if g["ok"] or mine][-30:]
    if _on(db, u, "verifiedPlace"):
        from .all_business import CLAIM
        r = db.scalars(select(M.KV).where(M.KV.ns == CLAIM, M.KV.value["state"].as_string() == "yes", M.KV.key.like(f"%:{p.id}"))).first()
        if r: out["verifiedPlace"] = {"place": r.value.get("place"), "name": r.value.get("name") or "Checked business"}
    return out

@router.put("/me/profile/more")
def put_profile_more(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, u.id, {}); v = copy.deepcopy(r.value or {})
    if "intro" in b:
        _need(db, u, "introVideo"); url = b["intro"]
        if url and not (isinstance(url, str) and re.fullmatch(r"/media/[\w./-]{1,200}\.(mp4|webm|mov)", url)): raise HTTPException(422, "Upload the video in LoopVib first")
        if url:
            from .routes_media import mark_public
            from .town_common import own_file
            if own_file(db, u, url).kind != "video": raise HTTPException(422, "Choose a video")
            mark_public(db, url, u)      # whoever may see the profile can play it; never a file that was sent to somebody in private
        v["intro"] = url or None
    if "question" in b:
        _need(db, u, "pinnedQ"); q = b["question"]
        v["q"] = _text(q, 140) if q else None
        if v["q"] != (r.value or {}).get("q"): v["answers"] = []
    r.value = v; db.commit(); return {"intro": v.get("intro"), "question": v.get("q")}

@router.post("/people/{handle}/question/answer")
def answer_q(handle: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "pinnedQ"); p = _person(db, u, handle)
    if p.id == u.id or not _follows(db, u.id, p.id): raise HTTPException(403, "Follow first to answer")
    r = kv_lock(db, NS, p.id, {}); v = copy.deepcopy(r.value or {})
    if not v.get("q"): raise HTTPException(404, "No question")
    ans = [a for a in v.get("answers", []) if a["by"] != u.handle]
    ans.append({"id": M.nid("pqa"), "by": u.handle, "text": _text(b.get("text"), 200), "at": M.now_ms(), "hidden": False})
    v["answers"] = ans[-200:]; r.value = v; db.commit(); return {"ok": True}

@router.post("/people/{handle}/guestbook")
def sign_book(handle: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "guestbook"); p = _person(db, u, handle)
    if p.id == u.id: raise HTTPException(422, "Not on your own page")
    r = kv_lock(db, NS, p.id, {}); v = copy.deepcopy(r.value or {}); book = list(v.get("book", []))
    if any(g["by"] == u.handle and g["at"] > M.now_ms() - DAY for g in book): raise HTTPException(429, "One note a day")
    book.append({"id": M.nid("gb"), "by": u.handle, "text": _text(b.get("text"), 120), "at": M.now_ms(), "ok": False})
    v["book"] = book[-300:]; r.value = v
    db.add(M.Notice(user_id=p.id, module="social", kind="social", title="A note for your guestbook", body="Approve it to show it.", route="Profile", params={"handle": p.handle}))
    db.commit(); return {"waiting": True}

@router.post("/me/profile/more/{what}/{iid}")
def decide(what: str, iid: str, b: dict = Body(default={}), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The owner: guestbook note show/remove, pinned answer hide/show."""
    if what not in ("guestbook", "answer"): raise HTTPException(404, "Not found")
    _need(db, u, "guestbook" if what == "guestbook" else "pinnedQ")
    r = kv_lock(db, NS, u.id, {}); v = copy.deepcopy(r.value or {}); key = "book" if what == "guestbook" else "answers"; xs = list(v.get(key, []))
    x = next((y for y in xs if y["id"] == iid), None)
    if not x: raise HTTPException(404, "Not found")
    if b.get("remove"): xs = [y for y in xs if y["id"] != iid]
    elif what == "guestbook": x["ok"] = bool(b.get("ok", True))
    else: x["hidden"] = bool(b.get("hidden", True))
    v[key] = xs; r.value = v; db.commit(); return {"ok": True}


# ---------------------------------------------------------------- posting
@router.post("/me/draft-votes")
def new_vote(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "crowdVote"); a, c = _text(b.get("a"), 500), _text(b.get("b"), 500)
    vid = M.nid("dv"); db.merge(M.KV(ns="draftvote", key=vid, value={"by": u.id, "a": a, "b": c, "votes": {}, "at": M.now_ms(), "until": M.now_ms() + DAY}))
    db.commit(); return {"id": vid}

@router.get("/draft-votes/{vid}")
def get_vote(vid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "crowdVote"); r = db.get(M.KV, ("draftvote", vid))
    if not r: raise HTTPException(404, "Not found")
    v = r.value; mine = v["by"] == u.id
    if not mine and not _follows(db, u.id, v["by"]): raise HTTPException(404, "Not found")
    out = {"id": vid, "a": v["a"], "b": v["b"], "open": v["until"] > M.now_ms(), "myVote": v["votes"].get(u.id)}
    if mine: out["count"] = {"a": sum(1 for x in v["votes"].values() if x == "a"), "b": sum(1 for x in v["votes"].values() if x == "b")}
    return out

@router.post("/draft-votes/{vid}/vote")
def vote(vid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "crowdVote"); r = kv_lock(db, "draftvote", vid, {}); v = copy.deepcopy(r.value or {})
    if not v or v["by"] == u.id or not _follows(db, u.id, v["by"]): raise HTTPException(404, "Not found")
    if v["until"] < M.now_ms(): raise HTTPException(409, "Voting has closed")
    if b.get("pick") not in ("a", "b"): raise HTTPException(422, "pick is a or b")
    v["votes"] = {**v["votes"], u.id: b["pick"]}; r.value = v; db.commit(); return {"ok": True}

TAG = re.compile(r"#\w+"); URL = re.compile(r"https?://\S+", re.I)
@router.post("/me/draft-check")
def draft_check(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Plain checks only; the author decides. Never blocks posting."""
    _need(db, u, "draftCheck"); t = str(b.get("text") or "")[:5000]; media = int(b.get("media") or 0); alts = [a for a in (b.get("alts") or []) if str(a).strip()]
    tips = []
    if len(t) > 2000: tips.append("The caption is long; the first two lines show in the feed.")
    letters = [c for c in t if c.isalpha()]
    if len(letters) > 20 and sum(c.isupper() for c in letters) > 0.7 * len(letters): tips.append("Mostly capital letters reads like shouting.")
    if len(TAG.findall(t)) > 10: tips.append("More than 10 tags; 3 to 5 clear tags work better.")
    if media and len(alts) < media: tips.append(f"{media - len(alts)} photo(s) have no description for people who can't see them.")
    if URL.search(t): tips.append("A link is checked for safety when people open it.")
    if re.search(r"(.)\1{5,}", t): tips.append("A letter repeats many times.")
    return {"tips": tips, "ok": not tips}

def place_of(db: Session, pid: str | None) -> dict | None:
    """For post_extras: a place card {id, name, kind} or None."""
    if not pid: return None
    from .travel import TravelPlace
    p = db.get(TravelPlace, pid); return {"id": p.id, "name": p.name, "kind": p.kind} if p else None

@router.put("/posts/{pid}/place")
def put_place(pid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "placeCard"); p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Not found")
    card = place_of(db, b.get("place")) if b.get("place") else None
    if b.get("place") and not card: raise HTTPException(404, "No such place")
    r = kv_lock(db, "postx", p.id, {}); v = copy.deepcopy(r.value or {}); v["place"] = card; r.value = v; db.commit(); return {"place": card}
