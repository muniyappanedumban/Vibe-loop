"""Pictures in words (features.pictureWords, OFF; owner yes 26 Dec 2026): a photo without a description of its own gets one from what can be measured, for people who don't see it: its shape, light and colours, the words written in it.
It never says who or what is in it, and it says so. A person's own description (imageAlt, M23) always comes first; the person who posts can write one here or say "no automatic words" for a post. Extends rji_vision.look and read_text: free programs
on this server, no model, no key. The sentence is made by the app in the reader's language (lib/describeLine).
  GET|PUT /posts/{pid}/picture-words · POST /posts/{pid}/picture-words/wrong {id, why} · staff: GET /admin/picture-words?state= · POST /admin/picture-words/{mid} {show, note}
KV picwords {media id} {seen, state: ok|flag|off, post, by, wrong: [people], note, at} · picnone {post id} {by}: the poster wants none"""
import logging, re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .kvutil import kv_lock, kv_ms, kv_put
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

KEY, NS, NONE, DAYS = "pictureWords", "picwords", "picnone", 14
log, router = logging.getLogger("vibeloop.words"), APIRouter(tags=["picture-words"])


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return u is not None and feature(db, u, KEY) is True

def mid_of(url) -> str: return str(url or "").split("/")[-1].split("?")[0].split(".")[0]
def pics(p: M.Post) -> list[dict]:
    """The photos of a post: address and its own description."""
    l = [m for m in p.media or [] if isinstance(m, dict) and m.get("url") and m.get("kind") != "video"] or ([{"url": p.media_url}] if p.media_url and p.media_kind != "video" and not p.media else [])
    return [{"id": mid_of(m["url"]), "url": m["url"], "alt": m.get("alt")} for m in l if not str(m["url"]).lower().split("?")[0].endswith((".mp4", ".mov", ".webm", ".m4a", ".mp3"))]

LONG_NUMBER = re.compile(r"(?<!\d)\+?\d(?:[\s().-]{0,2}\d){9,}(?!\d)")      # ten digits and more: a phone, a card, an account. A date or a price has fewer

def facts(data: bytes) -> dict:
    """What is measured. Numbers of phones, cards and the like in the words are covered."""
    from . import read_text
    from .assistant import mask
    from .rji_vision import look
    seen = look(data); t = read_text.words(data); w = "" if not t else " ".join(x for x in LONG_NUMBER.sub("•••", mask(t)[0]).split() if any(c.isalnum() for c in x))
    return {**seen, "text": w[:300] if len(w) >= 3 else "", "wordsRead": t is not None, "page": len(w) >= 220}

def make(db: Session, p: M.Post, mid: str) -> dict | None:
    """One photo, once. None: it can't be read here now."""
    from . import render, safety_rules
    from .routes_trust import media_name
    m = db.get(M.MediaFile, mid)
    if not m or m.kind != "image" or m.scan_status != "clean": return None
    path = render.path_of(f"/media/{media_name(m)}"); by, pid = p.author_id, p.id; db.commit()      # no connection is held while it is read
    if not path: return None
    try:
        with open(path, "rb") as f: seen = facts(f.read())
    except Exception as e: log.warning("a photo got no words (%s)", type(e).__name__); seen = None
    finally: render.release(path)
    bad = bool(seen and seen["text"] and safety_rules.detect(seen["text"])); r = kv_lock(db, NS, mid, {})
    if not r.value: r.value = {"seen": seen, "state": "off" if seen is None else "flag" if bad else "ok", "post": pid, "by": by, "wrong": [], "at": M.now_ms()}
    v = dict(r.value); db.commit(); return v

def of(db: Session, posts: list, me: M.User | None) -> dict[str, dict]:
    if not on(db, me): return {}
    want = {x["id"] for p in posts for x in pics(p) if not x["alt"]}
    if not want: return {}
    none = set(db.scalars(select(M.KV.key).where(M.KV.ns == NONE, M.KV.key.in_([p.id for p in posts]))))
    rows = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(want)))}
    return {x["id"]: {"seen": v["seen"]} for p in posts if p.id not in none for x in pics(p) if not x["alt"] and (v := rows.get(x["id"])) and v["state"] == "ok" and v.get("seen")}

def cards(db: Session, posts: list, me: M.User | None) -> dict[str, dict]:
    """For serial.preload_posts: {post id: {media id: {seen?, edited?}}}. Two features, one place in the answer."""
    from .edited_signs import of as signs
    if me is None: return {}
    ids = {p.id: [x["id"] for x in pics(p)] for p in posts}; a = of(db, posts, me); b = signs(db, [m for l in ids.values() for m in l], me)
    return {pid: got for pid, l in ids.items() if (got := {m: {**a.get(m, {}), **b.get(m, {})} for m in l if m in a or m in b})}

def sweep(db: Session) -> int:
    """The clock: new posts whose photos have no description. The newest first, a few at a time (App settings)."""
    from .config_resolver import resolve
    from .user_app import limit
    if resolve(db, None)["features"].get(KEY) is not True: return 0
    most, n = limit(db, "limits.wordsPerRun", 12, 0, 200), 0
    if not most: return 0
    posts = db.scalars(select(M.Post).where(M.Post.at > M.now_ms() - DAYS * N.DAY, M.Post.hidden.is_(False), M.Post.publish_at.is_(None)).order_by(M.Post.at.desc()).limit(600)).all()
    todo = [(p.id, x["id"]) for p in posts for x in pics(p) if not x["alt"]]; have = set(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.in_([m for _, m in todo])))) if todo else set()
    for pid, m in todo:
        if m in have: continue
        if n >= most: break
        p = db.get(M.Post, pid)
        if p and make(db, p, m): n += 1; have.add(m)
    return n


def _post(db: Session, u: M.User, pid: str) -> M.Post:
    from .routes_feed import can_see
    N.need(db, u, KEY); p = db.get(M.Post, pid[:40])
    if not p or not can_see(db, p, u): raise HTTPException(404, "Post not found")
    return p

def _out(db: Session, u: M.User, p: M.Post) -> dict:
    off, mine, l = db.get(M.KV, (NONE, p.id)) is not None, p.author_id == u.id, []
    for x in pics(p)[:20]:
        v = N.get(db, NS, x["id"]); l.append({**x, "seen": v.get("seen") if v.get("state") == "ok" and (mine or not off) else None, "state": v.get("state") or "none", "said": u.id in (v.get("wrong") or [])})
    return {"items": l, "off": off, "mine": mine}

@router.get("/posts/{pid}/picture-words")
def look_at(pid: str, u: M.User = Depends(write_limit("edge")), db: Session = Depends(get_db)):
    """Asked for on the page of one post: a photo the clock hasn't reached yet is read now, one of them for each call."""
    p = _post(db, u, pid)
    for x in pics(p)[:20]:
        if not x["alt"] and not db.get(M.KV, (NS, x["id"])): make(db, p, x["id"]); p = db.get(M.Post, pid[:40]); break
    return _out(db, u, p)

class AltIn(BaseModel): id: str = Field(max_length=40); alt: str = Field(max_length=200)
class PutIn(BaseModel): off: bool | None = None; alts: list[AltIn] = Field(default=[], max_length=20)

@router.put("/posts/{pid}/picture-words")
def change(pid: str, b: PutIn, u: M.User = Depends(write_limit("edge")), db: Session = Depends(get_db)):
    """The person who posted: words of their own for a photo, or no automatic words for this post."""
    from sqlalchemy.orm.attributes import flag_modified
    from . import safety_rules
    p = _post(db, u, pid); new = {x.id: " ".join(x.alt.split()) for x in b.alts}
    if p.author_id != u.id: raise HTTPException(403, "Only the person who posted can change this")
    if any(new.values()): safety_rules.check(db, u, "glow", " ".join(new.values()), [], "post"); p = db.get(M.Post, pid[:40], with_for_update=True, populate_existing=True)
    if new:
        known = {x["id"] for x in pics(p)}
        if not set(new) <= known: raise HTTPException(400, "This photo is not in the post any more")
        media = [dict(m) if isinstance(m, dict) else m for m in p.media or []] or [{"url": p.media_url, "kind": "image"}]
        for m in media:
            if isinstance(m, dict) and (i := mid_of(m.get("url"))) in new: m.pop("alt", None); m.update({"alt": new[i]} if new[i] else {})
        p.media = media; flag_modified(p, "media")
    if b.off is not None:
        r = db.get(M.KV, (NONE, p.id))
        if b.off and not r: kv_put(db, NONE, p.id, {"by": u.id, "at": M.now_ms()})
        elif not b.off and r: db.delete(r)
    db.commit(); return _out(db, u, p)

class WrongIn(BaseModel): id: str = Field(max_length=40); why: Literal["wrong", "hurts"] = "wrong"

@router.post("/posts/{pid}/picture-words/wrong")
def wrong(pid: str, b: WrongIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    """Somebody says the words are wrong or hurt. One who says they hurt, or several who say wrong, and they go until staff have looked."""
    p = _post(db, u, pid); r = db.get(M.KV, (NS, b.id), with_for_update=True)
    if not r or b.id not in {x["id"] for x in pics(p)}: raise HTTPException(404, "Not found")
    v = r.value
    if u.id not in (v.get("wrong") or []):
        l = [*(v.get("wrong") or []), u.id][-50:]; seen = v["state"] == "ok" and not v.get("note")      # staff have said that they are right: they stay
        r.value = {**v, "wrong": l, "state": "flag" if seen and (b.why == "hurts" or len(l) >= N.count(db, u, "limits.wordsWrong", 3, 1, 50)) else v["state"]}
    db.commit(); return {"ok": True}


@router.get("/admin/picture-words")
def desk(state: Literal["flag", "ok", "off"] = "flag", a=Depends(perm("moderation.read")), db: Session = Depends(get_db)):
    from .town_common import signed
    out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string() == state).order_by(kv_ms("at").desc()).limit(80)):
        p = db.get(M.Post, r.value["post"]); url = next((x["url"] for x in pics(p) if x["id"] == r.key), None) if p else None
        out.append({"id": r.key, "post": r.value["post"], "url": (signed(url) or {}).get("url") if url else None, "seen": r.value.get("seen"), "wrong": len(r.value.get("wrong") or []), "by": N.person(db, r.value["by"]), "note": r.value.get("note"), "at": r.value["at"]})
    return {"items": out}

class SayIn(BaseModel): show: bool; note: str = Field(min_length=5, max_length=200)

@router.post("/admin/picture-words/{mid}")
def decide(mid: str, b: SayIn, a=Depends(perm("moderation.write")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, mid[:40]), with_for_update=True)
    if not r: raise HTTPException(404, "Not found")
    if b.show and not r.value.get("seen"): raise HTTPException(400, "There are no words for this photo")
    r.value = {**r.value, "state": "ok" if b.show else "off", "note": b.note.strip()}; audit(db, a.handle, "words.show" if b.show else "words.hide", f"{mid}: {b.note.strip()}"[:300]); db.commit(); return {"ok": True}
