"""Read and save: parts 20 to 23 of the owner's 37 (16 Dec, release 23). All OFF (parts37.py).
  reads         GET /reads: long stories (text posts of 600 letters and more) this person may see, newest first, by topic or from people they follow; with the reading time.
                GET /reads/{id}: one story whole, for the reading page (readsPage). Saving, following and answering use the ordinary routes of a post.
  boardParts    parts inside one saved board: PUT /collections/{id}/parts, PUT /collections/{id}/items/{postId}/part. The people a board is shared with can use them too.
                KV ("boardparts", <board id>) {parts: [{id, name}], of: {post id: part id}}; it goes with the board.
  knownAboutMe  GET /me/known: what LoopVib keeps about the person who asks, in plain words, who can see it and where to change it. Only their own; never in the admin panel."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .security import current_user

router = APIRouter(tags=["reads"])
LONG_FROM, PAGE, PARTS_MAX, WORDS_A_MINUTE = 600, 12, 12, 200

def _need(db: Session, u: M.User, key: str) -> None:
    from .realtime import feature
    if feature(db, u, key) is not True: raise HTTPException(404, "Not available")

# ---------------------------------------------------------------- long stories
def split_title(text: str) -> tuple[str, str]:
    """The first line is the title when it is short; else the first sentence or words, and the whole text stays the body."""
    t = (text or "").strip(); first, _, rest = t.partition("\n"); first = first.strip(" #*")
    if rest.strip() and 3 <= len(first) <= 120: return first, rest.strip()
    s = re.split(r"(?<=[.!?।])\s", first, maxsplit=1)[0]; return (s if len(s) <= 90 else s[:88].rsplit(" ", 1)[0] + "…"), t

def minutes(text: str) -> int: return max(1, round(len((text or "").split()) / WORDS_A_MINUTE))

def _card(db: Session, p: M.Post, u: M.User) -> dict:
    title, body = split_title(p.text); a = db.get(M.User, p.author_id)
    return {"id": p.id, "title": title, "start": " ".join(body.split())[:180], "minutes": minutes(p.text), "at": p.at, "topics": [str(x).lstrip("#") for x in (p.tags or [])][:3], "picture": p.media_url if p.media_url and not re.search(r"\.(mp4|mov|webm|m4v)$", p.media_url) else None,
            "by": {"id": a.id, "name": a.name, "handle": a.handle, "avatar": a.avatar_social, "hue": a.hue}}

@router.get("/reads")
def reads(topic: str | None = Query(None, max_length=40), who: Literal["all", "following"] = "all", before: int | None = Query(None, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_ranking import _base, _visible
    _need(db, u, "reads"); q = _base(db, u).where(func.length(M.Post.text) >= LONG_FROM)
    if who == "following":
        q = q.where(M.Post.author_id.in_(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow")))
    out: list[M.Post] = []; at = before; tag = (topic or "").strip().lstrip("#").lower(); more = True
    for _ in range(6):      # what this person may not see is passed over; never more than six looks for one page
        rows = db.scalars((q.where(M.Post.at < at) if at else q).order_by(M.Post.at.desc()).limit(PAGE * 3)).all()
        if not rows: more = False; break
        ok = {p.id for p in _visible(db, u, list(rows))}
        for p in rows:
            at = p.at
            if p.id in ok and (not tag or tag in [str(x).lstrip("#").lower() for x in (p.tags or [])]): out.append(p)
            if len(out) == PAGE: break
        if len(out) == PAGE: break
    seen: dict[str, int] = {}
    for p in out:
        for x in p.tags or []: seen[str(x).lstrip("#")] = seen.get(str(x).lstrip("#"), 0) + 1
    from .routes_topics import my_topics
    return {"items": [_card(db, p, u) for p in out], "topics": list(dict.fromkeys([*my_topics(db, u), *sorted(seen, key=lambda k: -seen[k])]))[:12], "next": at if more and out else None}

@router.get("/reads/{pid}")
def one(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_feed import viewable_post
    _need(db, u, "readsPage"); p = viewable_post(db, pid, u)
    if len(p.text or "") < LONG_FROM: raise HTTPException(404, "This is not a long story")
    follows = db.scalar(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow", M.Edge.target == p.author_id).limit(1)) is not None
    title, body = split_title(p.text); return {**_card(db, p, u), "title": title, "body": body, "mine": p.author_id == u.id, "following": follows}


# ---------------------------------------------------------------- parts of a board
class PartsIn(BaseModel): parts: list[dict] = Field(max_length=PARTS_MAX)
class PartOf(BaseModel): part: str | None = Field(default=None, max_length=40)

def _board(db: Session, u: M.User, cid: str) -> M.Collection:
    from .routes_micro import can_edit
    _need(db, u, "boardParts"); c = db.get(M.Collection, cid)
    if not c or not can_edit(db, c, u): raise HTTPException(404, "Collection not found")
    return c

@router.get("/collections/{cid}/board")
def board(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The board with its parts; a post in no part stays under "Everything else". Only posts this person may see."""
    from .routes_micro import col_json
    from .routes_ranking import _visible
    from .serial import posts_json
    c = _board(db, u, cid); r = db.get(M.KV, ("boardparts", cid)); v = dict(r.value) if r else {"parts": [], "of": {}}; ids = col_json(c, db, u)["items"]
    rows = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(ids or [""]), M.Post.hidden == False))}; ok = {p.id for p in _visible(db, u, list(rows.values()))}; show = [rows[i] for i in ids if i in ok][:200]  # noqa: E712
    return {**{k: x for k, x in col_json(c, db, u).items() if k != "items"}, "parts": v.get("parts") or [], "of": {k: p for k, p in (v.get("of") or {}).items() if k in ok}, "posts": posts_json(db, show, u)}

@router.put("/collections/{cid}/parts")
def put_parts(cid: str, b: PartsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _board(db, u, cid); out = []; had = set()
    for x in b.parts:
        name = " ".join(str(x.get("name") or "").split())[:30]; pid = str(x.get("id") or "")[:40]
        if not name: raise HTTPException(422, "Give the part a name")
        pid = pid if re.fullmatch(r"[\w-]{3,40}", pid) and pid not in had else M.nid("bp"); had.add(pid); out.append({"id": pid, "name": name})
    r = kv_lock(db, "boardparts", cid, {"parts": [], "of": {}}); r.value = {"parts": out, "of": {k: p for k, p in (r.value.get("of") or {}).items() if p in had}}; db.commit(); return r.value

@router.put("/collections/{cid}/items/{pid}/part")
def put_part(cid: str, pid: str, b: PartOf, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _board(db, u, cid); r = kv_lock(db, "boardparts", cid, {"parts": [], "of": {}}); v = r.value or {}
    if pid not in (c.items or []): raise HTTPException(404, "This post is not on the board")
    if b.part and b.part not in {x["id"] for x in v.get("parts") or []}: raise HTTPException(404, "That part is gone")
    of = {k: x for k, x in (v.get("of") or {}).items() if k in (c.items or []) and k != pid}
    if b.part: of[pid] = b.part
    r.value = {"parts": v.get("parts") or [], "of": of}; db.commit(); return r.value


# ---------------------------------------------------------------- what is known about me
ME, TEAM = "Only you", "You, and our team when you ask for help"
@router.get("/me/known")
def known(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Counts and the person's own settings. A part that can't be read is left out, never guessed. `open` is the page where it is changed or deleted."""
    from .adult import birth_of
    from .realtime import feature
    from .v2common import mask_email
    _need(db, u, "knownAboutMe"); out: list[dict] = []
    def row(group: str, name: str, what, who: str, open_: str | None = None):
        sp = db.begin_nested()
        try: v = what() if callable(what) else what; sp.commit()
        except Exception: sp.rollback(); return
        if v not in (None, "", [], False): out.append({"group": group, "name": name, "what": str(v), "who": who, "open": open_})
    n = lambda k, one, many: one if k == 1 else f"{k} {many}"
    count = lambda q: int(db.scalar(select(func.count()).select_from(q.subquery())) or 0)
    from .auth_otp import is_nomail, mask_phone
    row("You", "Name and username", f"{u.name}, @{u.handle}", "Everybody", "EditProfile"); row("You", "Phone number", lambda: mask_phone(u.phone) if u.phone else None, TEAM, "Settings"); row("You", "E-mail", lambda: None if is_nomail(u.email) else mask_email(u.email), TEAM, "Settings")
    row("You", "Birthday", lambda: birth_of(u), "Only you, unless you show it", "Settings"); row("You", "Town", u.city, "People who can see your profile", "EditProfile"); row("You", "About you", (u.bio or "")[:80], "People who can see your profile", "EditProfile")
    row("You", "Here since", lambda: __import__("datetime").datetime.fromtimestamp(u.created_at / 1000, __import__("datetime").timezone.utc).strftime("%d/%m/%Y"), ME)
    row("What you did here", "Posts", lambda: n(count(select(M.Post.id).where(M.Post.author_id == u.id)), "1 post", "posts"), "The people you chose for each post", "YourActivity"); row("What you did here", "Saved boards", lambda: (lambda k: n(k, "1 board", "boards") if k else None)(count(select(M.Collection.id).where(M.Collection.owner_id == u.id))), "You and the friends you shared them with", "SaveStack")
    row("What you did here", "Topics you follow", lambda: ", ".join(__import__("app.routes_topics", fromlist=["x"]).my_topics(db, u)[:8]), ME)
    row("Your phones", "Phones and browsers that are signed in", lambda: n(count(select(M.AuthSession.id).where(M.AuthSession.user_id == u.id, M.AuthSession.revoked_at.is_(None))), "1 device", "devices"), ME, "Devices")
    row("Finding you", "Friends can find you by your number", lambda: "Yes" if __import__("app.contact_match", fromlist=["x"]).findable(db, u.id) else "No", ME, "WhoFindsMe" if feature(db, u, "findRequest") is True else "Settings")
    row("Finding you", "Others see when you were last here", "Yes" if u.last_seen_visible else "No", ME, "Settings")
    row("Ads", "Your area may be used for ads", lambda: {"none": "No", "approx": "Roughly", "precise": "Exactly"}.get(__import__("app.ad_location", fromlist=["x"]).consent(db, u.id)["choice"]), "Never shown to a business", "Settings")
    if feature(db, u, "rji") is True: row("RAJI", "What RAJI remembers for you", lambda: (lambda k: n(k, "1 note", "notes") if k else "Nothing")(len(__import__("app.rji_chat", fromlist=["x"]).memory_items(db, u))), ME, "RjiSettings")
    return {"items": out, "download": "MyData"}
