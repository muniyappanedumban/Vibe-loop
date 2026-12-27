"""Comment a word, get the link: parts 27 and 28 of the owner's 37 (16 Dec, release 23). Both OFF (parts37.py).
  commentLink      the creator sets, for one own post, a word, an answer, a private message and a link. Who comments the word gets the message once; the answer goes under the comment only when the message really went.
                   GET /me/word-links, PUT and DELETE /posts/{id}/word-link, POST /word-links/{id}/opened (the button under the message), GET and PUT /me/word-messages (the reader stops them: from one person, or from everybody).
  commentLinkAds   the Ads Manager goal "word_link" (ads_goals.py): words, messages and openings of people who saw the ad first. Counts only, never who.
Nobody gets a message who is blocked either way, keeps strangers away, stopped these messages, or is under 18 and no friend. The link is looked at when it is saved and again before every message.
KV: wordlink/<post> the setting; wordsent/<post>:<person> {by, to, at, sent, opened, why}; wordstop/<person>:<creator or *>. All of it goes with the account (erase_extra.py)."""
import logging, unicodedata
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import insert_once, kv_lock, kv_put
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["word-link"]); log = logging.getLogger("vibeloop")
NS, SENT, STOP = "wordlink", "wordsent", "wordstop"

def _on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "commentLink") is True

def _need(db: Session, u: M.User) -> None:
    if not _on(db, u): raise HTTPException(404, "Not available")

def plain(s: str) -> str: return unicodedata.normalize("NFC", s or "").casefold()
def says(text: str, word: str) -> bool:
    """The word as a word of its own: "apps!" says it, "wrapps" does not. Spaces and marks around it count as edges in every script."""
    t, w = plain(text), plain(word); i = t.find(w)
    part = lambda c: unicodedata.category(c)[0] in "LMN"  # noqa: E731   (letters, the marks on them, numbers)
    while w and i >= 0:
        j = i + len(w)
        if not (i and part(t[i - 1])) and not (j < len(t) and part(t[j])): return True
        i = t.find(w, i + 1)
    return False

def link_ok(db: Session, url: str) -> str:
    from .link_safety import blocklist
    from .routes_post_kinds import clean_link
    from .safe_links import problem
    if why := problem(url, blocklist(db)["blockedDomains"]): raise HTTPException(400, why)
    return url if url.startswith(("loopvib://", "vibeloop://")) else clean_link(db, url)["url"]

def counts(db: Session, pid: str) -> dict:
    v = [r or {} for r in db.scalars(select(M.KV.value).where(M.KV.ns == SENT, M.KV.key.like(f"{pid}:%")))]
    return {"words": len(v), "sent": sum(1 for x in v if x.get("sent")), "opened": sum(1 for x in v if x.get("opened"))}

def _post(db: Session, p: M.Post) -> dict: return {"id": p.id, "text": " ".join((p.text or "").split())[:90], "picture": p.media_url if p.media_url and (p.media_kind or "") != "video" else None, "at": p.at}
def _mine(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Not found")
    return p

@router.get("/me/word-links")
def my_links(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); ps = list(db.scalars(select(M.Post).where(M.Post.author_id == u.id).order_by(M.Post.at.desc()).limit(30)))
    set_ = {r.key: r.value or {} for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["by"].as_string() == u.id).limit(200))}; have = {p.id for p in ps}
    ps += list(db.scalars(select(M.Post).where(M.Post.id.in_([k for k in set_ if k not in have]), M.Post.author_id == u.id)))
    return {"items": [{"post": _post(db, p), "set": {k: v for k, v in set_[p.id].items() if k != "by"} if p.id in set_ else None, "counts": counts(db, p.id) if p.id in set_ else None} for p in ps], "perDay": per_day(db, u)}

class LinkIn(BaseModel):
    on: bool = True; word: str = Field(min_length=2, max_length=20); answer: str = Field("", max_length=200); message: str = Field(min_length=2, max_length=500); url: str = Field(min_length=8, max_length=500); follow: bool = False

@router.put("/posts/{pid}/word-link")
def put_link(pid: str, b: LinkIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    _need(db, u); p = _mine(db, pid, u)
    from .adult import need_adult; need_adult(u, "Sending a link by message is for people aged 18 or over")
    from .review_account import names_nobody; names_nobody(db, u, {"text": f"{b.answer} {b.message}"})
    w = unicodedata.normalize("NFC", b.word.strip())
    if not 2 <= len(w) <= 20 or any(c.isspace() or not unicodedata.category(c)[0] in "LMN" for c in w): raise HTTPException(400, "One word, letters and numbers only")
    v = {"by": u.id, "on": b.on, "word": w, "answer": b.answer.strip(), "message": b.message.strip(), "url": link_ok(db, b.url.strip()), "follow": b.follow, "at": M.now_ms()}
    kv_put(db, NS, p.id, v); audit(db, u.handle, "word.link", f"{p.id} {'on' if b.on else 'off'}"); db.commit()
    return {"post": _post(db, p), "set": {k: x for k, x in v.items() if k != "by"}, "counts": counts(db, p.id)}

@router.delete("/posts/{pid}/word-link")
def drop_link(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always works, also with the part off. Who had the message stays counted, so nobody gets it twice when it is set again."""
    _mine(db, pid, u); db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key == pid)); db.commit(); return {"ok": True}

@router.post("/word-links/{pid}/opened")
def opened(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not db.get(M.KV, (SENT, f"{pid}:{u.id}")): raise HTTPException(404, "Not found")
    r = kv_lock(db, SENT, f"{pid}:{u.id}")
    if not r.value.get("sent"): raise HTTPException(404, "Not found")
    if not r.value.get("opened"): r.value = {**r.value, "opened": M.now_ms()}
    db.commit(); return {"ok": True}

@router.get("/me/word-messages")
def stopped_list(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import gone_for
    ids = [k.split(":", 1)[1] for k in db.scalars(select(M.KV.key).where(M.KV.ns == STOP, M.KV.key.like(f"{u.id}:%")).limit(500))]
    return {"all": "*" in ids, "people": [{"id": x.id, "name": x.name, "handle": x.handle} for x in db.scalars(select(M.User).where(M.User.id.in_(ids))) if not gone_for(u, x)]}

class StopIn(BaseModel): from_: str | None = Field(None, alias="from", max_length=40); stop: bool
@router.put("/me/word-messages")
def stop(b: StopIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Stopping works whatever the switches say."""
    if b.from_ and (b.from_ == u.id or not db.get(M.User, b.from_)): raise HTTPException(404, "Not found")
    k = f"{u.id}:{b.from_ or '*'}"
    if b.stop: insert_once(db, M.KV, ns=STOP, key=k, value={"at": M.now_ms()})
    else: db.execute(delete(M.KV).where(M.KV.ns == STOP, M.KV.key == k))
    db.commit(); return stopped_list(u, db)

# ---------------------------------------------------------------- a comment came
def per_day(db: Session, u: M.User) -> int:
    from .user_app import setting
    return int(setting(db, "limits.wordLinksPerDay", u))

def _may(db: Session, a: M.User, to: M.User) -> bool:
    from .adult import is_minor
    from .social_more import keeps_away
    from .v2common import are_friends, blocked_between
    if blocked_between(db, a.id, to.id) or keeps_away(db, to, a): return False
    if is_minor(to) and not are_friends(db, a.id, to.id): return False
    return not db.scalar(select(M.KV.key).where(M.KV.ns == STOP, M.KV.key.in_([f"{to.id}:*", f"{to.id}:{a.id}"])).limit(1))

def after_comment(db: Session, p: M.Post, cm: M.Comment, by: M.User) -> bool:
    """True when the message went. Never raises: the comment itself is stored already."""
    try:
        if by.id == p.author_id or cm.held or not cm.text: return False
        r = db.get(M.KV, (NS, p.id)); v = (r.value or {}) if r else {}
        if not v.get("on") or v.get("by") != p.author_id or not says(cm.text, v["word"]):
            from .post_tools import shop_word; return shop_word(db, p, cm, by)      # the post has no word of its own here: the shop's word list (shopWords)
        a = db.get(M.User, p.author_id)
        if not a or a.suspended or not _on(db, a) or not _on(db, by): return False
        key = f"{p.id}:{by.id}"; insert_once(db, M.KV, ns=SENT, key=key, value={"by": a.id, "to": by.id, "at": M.now_ms(), "sent": None}); m = kv_lock(db, SENT, key)
        if m.value.get("sent"): db.commit(); return False      # once for each person and post
        told, why, msg = m.value.get("told"), None, None
        if not _may(db, a, by): why = "no"
        elif v.get("follow") and not db.get(M.Edge, (by.id, "follow", a.id)): why = "follow"
        else:
            kv_lock(db, NS, p.id); day = M.now_ms() - 86_400_000
            n = sum(1 for x in db.scalars(select(M.KV.value).where(M.KV.ns == SENT, M.KV.value["by"].as_string() == a.id)) if (x or {}).get("sent") and x["sent"] > day)
            if n >= per_day(db, a): why = "day"
        if not why:
            try:
                link = link_ok(db, v["url"])
                from .routes_chat import add_message, open_dm
                with db.begin_nested():
                    c = open_dm(db, a, by, "glow"); msg = add_message(db, c, a, "text", f"{v['message']}\n{link}", meta={"auto": "word", "word": {"post": p.id, "by": a.id, "url": link}})
                    from .shop_doors import brought; brought(db, by, a.id, "post")      # leadDoors (OFF): a word under a post brought this buyer to the writer's store
            except HTTPException: why = "no"; msg = None
        if msg is None:
            m.value = {**m.value, "why": why, **({"told": M.now_ms()} if why == "follow" else {})}
            if why == "follow" and not told: db.add(M.Notice(user_id=by.id, kind="follow", title=f"Follow {a.name} to get the link", body="Then comment the word again.", route="CreatorProfile", params={"id": a.id}))
            db.commit(); return False
        m.value = {**m.value, "sent": M.now_ms(), "why": None}
        if v.get("answer"):
            ans = M.Comment(post_id=p.id, by=a.id, text=v["answer"], reply_to=cm.id); db.add(ans); db.flush()
            from . import safety_words; safety_words.comment(db, a, p, ans)
        db.commit()
        from .routes_chat import publish_msg
        publish_msg(db, c, msg); return True
    except Exception: db.rollback(); log.exception("word link failed"); return False

# ---------------------------------------------------------------- the ad goal, and the end of an account
def ad_counts(db: Session, campaign_id: str, post_id: str | None) -> dict:
    """Of the people who saw this ad before they wrote the word."""
    from .models_ads import AdEvent as E
    if not post_id: return {"words": 0, "sent": 0, "opened": 0}
    seen = dict(db.execute(select(E.user_id, func.min(E.at)).where(E.campaign_id == campaign_id, E.kind == "impression").group_by(E.user_id)).all())
    v = [x for x in db.scalars(select(M.KV.value).where(M.KV.ns == SENT, M.KV.key.like(f"{post_id}:%"))) if x and x.get("to") in seen and x["at"] >= seen[x["to"]]]
    return {"words": len(v), "sent": sum(1 for x in v if x.get("sent")), "opened": sum(1 for x in v if x.get("opened"))}

def need_set(db: Session, post_id: str | None, owner_id: str) -> None:
    r = db.get(M.KV, (NS, post_id)) if post_id else None
    if not r or not (r.value or {}).get("on") or r.value.get("by") != owner_id: raise HTTPException(400, "First set the word and the link on this post")

def forget(db: Session, uid: str) -> None:
    V = M.KV.value; db.execute(delete(M.KV).where(M.KV.ns == NS, V["by"].as_string() == uid))
    db.execute(delete(M.KV).where(M.KV.ns == SENT, (V["by"].as_string() == uid) | (V["to"].as_string() == uid)))
    db.execute(delete(M.KV).where(M.KV.ns == STOP, M.KV.key.like(f"{uid}:%") | M.KV.key.like(f"%:{uid}")))
