"""Six parts around a post (ideas26; all OFF).
  5  dubTracks     PUT|DELETE /posts/{pid}/voices/{lang}   the author, after listening, shows a finished dub (dubbing.py makes it) to viewers · GET /posts/{pid}/voices
                   Always labelled as a translated voice; the original stays the first choice
  6  videoBuy      GET /posts/{pid}/buy · POST /posts/{pid}/ask-shop {text, productId?, second?}   the tagged products (routes_shoptags), and a question to the seller in Hush
  13 captionCheck  POST /posts/{pid}/captions/draft {langs} · PUT /posts/{pid}/captions/{lang} {text, ok}   drafts are the author's only; a language shows after their own yes (post_extras)
  14 bestTime      GET /me/post-times?by=town|lang          whole town or language, counts of people, never a person; too few people: it says so
  15 shopWords     GET|PUT /me/shop-words                   the shop's own word list (word_link.after_comment asks shop_word when the post has no link of its own)
  17 waTaps        GET|PUT|DELETE /me/wa-button {phone, text} · GET /users/{uid}/wa-button      a short link to the person's own WhatsApp; its taps are the short link's counts"""
import hashlib, logging, re
from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from typing import Literal
from . import models as M, near_base as N
from .db import get_db
from .kvutil import insert_once, kv_lock, kv_ms, kv_put
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["post-tools"]); log = logging.getLogger("vibeloop")
SIX = ("ta", "hi", "te", "kn", "ml", "en"); NAMES = {"ta": "Tamil", "hi": "Hindi", "te": "Telugu", "kn": "Kannada", "ml": "Malayalam", "en": "English"}


def _mine(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, "Post not found")
    return p

# ---------------------------------------------------------------- 5 voices
TRACK = "vdubs"

@router.get("/posts/{pid}/voices")
def voices(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, "dubTracks")
    from .routes_feed import viewable_post
    from .town_common import signed, visible_file
    p = viewable_post(db, pid, u); items = [{"lang": r.key.split(":")[1], "url": (signed(r.value["file"]) or {}).get("url"), "label": "Translated voice", "lines": [{"at": x["at"], "until": x["until"], "text": x["dubbed"]} for x in r.value.get("lines") or []]}
                                             for r in N.many(db, TRACK, f"{p.id}:") if visible_file(db, r.value["file"])]
    want = str((u.settings or {}).get("lang") or "en")[:2]
    return {"original": {"lang": p.lang}, "items": items, "suggest": want if any(x["lang"] == want for x in items) and want != p.lang else None}

class CheckedIn(BaseModel): checked: Literal[True]      # the author's own word that they listened

@router.put("/posts/{pid}/voices/{lang}")
def show_voice(pid: str, lang: str, b: CheckedIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    N.need(db, u, "dubTracks"); p = _mine(db, pid, u); j = kv_lock(db, "vdub", p.id, {}); v = j.value or {}
    if v.get("status") != "done" or v.get("lang") != lang or not v.get("file") or v.get("src") != p.media_url: db.rollback(); raise HTTPException(409, "Make the voice for this language first")
    _drop_track(db, p.id, lang); kv_put(db, TRACK, f"{p.id}:{lang}", {"file": v["file"], "lines": v.get("lines") or [], "at": M.now_ms()})
    j.value = {**v, "file": None, "status": "shared"}      # the file belongs to the track now; asking for another language does not delete it
    audit(db, u.handle, "video.voice_on", f"{p.id} {lang}"); db.commit(); return voices(p.id, u, db)

def _drop_track(db: Session, pid: str, lang: str) -> None:
    if r := db.get(M.KV, (TRACK, f"{pid}:{lang}"[:80])):
        from .dubbing import _drop_file
        _drop_file(db, r.value); db.delete(r); db.flush()

@router.delete("/posts/{pid}/voices/{lang}")
def hide_voice(pid: str, lang: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _mine(db, pid, u); _drop_track(db, p.id, lang); db.commit(); return {"ok": True}

# ---------------------------------------------------------------- 6 buy from the video
def _pays(db: Session, u: M.User) -> bool:
    """May a price lead to an order here? The payments switch of today, whatever it is; hidden unless it is surely on."""
    from .realtime import feature
    return feature(db, u, "payments") is True

def _tagged(db: Session, p: M.Post, u: M.User) -> list[dict]:
    from .routes_shoptags import get_tags
    return get_tags(p.id, u, db)["products"]

@router.get("/posts/{pid}/buy")
def buy(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, "videoBuy")
    from .routes_feed import viewable_post
    p = viewable_post(db, pid, u); items = _tagged(db, p, u); order = _pays(db, u); a = db.get(M.User, p.author_id)
    return {"items": [{k: v for k, v in x.items() if k != "orderInChat"} for x in items], "canOrder": order, "canAsk": bool(items) and p.author_id != u.id and N.meets(db, u, a), "shop": N.person(db, p.author_id)}

class ShopAsk(BaseModel): text: str = Field(min_length=1, max_length=500); productId: str | None = Field(None, max_length=40); second: int | None = Field(None, ge=0, le=36000)

@router.post("/posts/{pid}/ask-shop")
def ask_shop(pid: str, b: ShopAsk, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    """The person's own message, through the one way messages go (blocks, requests and limits are asked there)."""
    N.need(db, u, "videoBuy")
    from .routes_chat import MsgIn, open_dm, send_into
    from .routes_feed import viewable_post
    p = viewable_post(db, pid, u); items = {x["id"]: x for x in _tagged(db, p, u)}; a = db.get(M.User, p.author_id)
    if not items or (b.productId and b.productId not in items): raise HTTPException(404, "This product is not shown on the video now")
    if p.author_id == u.id or not N.meets(db, u, a): raise HTTPException(404, "You can't message this shop")
    x = items.get(b.productId) if b.productId else None; at = f" at {b.second // 60}:{b.second % 60:02d}" if b.second is not None else ""
    head = f"About {x['title']}{at}: " if x else f"About your video{at}: "
    c = open_dm(db, u, a, "glow"); send_into(db, c, MsgIn(text=(head + " ".join(b.text.split()))[:4000]), u); db.commit(); return {"convId": c.id}

# ---------------------------------------------------------------- 13 captions, checked one by one
class DraftIn(BaseModel): langs: list[Literal["ta", "hi", "te", "kn", "ml", "en"]] = Field(min_length=1, max_length=6)

@router.get("/posts/{pid}/caption-langs")      # not /captions: that address is the subtitles of a video (captions.py)
def captions(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, "captionLangs"); N.need(db, u, "captionCheck"); p = _mine(db, pid, u); x = N.get(db, "postx", p.id); ok, dr = x.get("captions") or {}, x.get("drafts") or {}
    return {"items": [{"lang": l, "name": NAMES[l], "text": ok.get(l) or dr.get(l) or "", "checked": l in ok, "draft": l in dr and l not in ok} for l in SIX], "original": p.text}

@router.post("/posts/{pid}/captions/draft")
def draft(pid: str, b: DraftIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    N.need(db, u, "captionLangs"); N.need(db, u, "captionCheck"); p = _mine(db, pid, u)
    if not (p.text or "").strip(): raise HTTPException(422, "The post has no words yet")
    from .ai_stop import refuse; refuse(db)
    from .local_ai import translate_text
    got, why, text, me = {}, None, p.text[:2000], u.id; db.commit()      # no row is held while our own server translates
    for l in dict.fromkeys(b.langs):
        try: got[l] = (translate_text(text, l).get("text") or "").strip()[:2200]
        except HTTPException as e: why = str(e.detail)
    if not got: raise HTTPException(503, why or "Drafts are not ready on this server. You can write the captions yourself")
    r = kv_lock(db, "postx", pid, {}); r.value = {**(r.value or {}), "drafts": {**((r.value or {}).get("drafts") or {}), **{k: t for k, t in got.items() if t}}}; db.commit(); return captions(pid, db.get(M.User, me), db)

class CapIn(BaseModel): text: str = Field(max_length=2200); ok: bool

@router.put("/posts/{pid}/captions/{lang}")
def check(pid: str, lang: Literal["ta", "hi", "te", "kn", "ml", "en"], b: CapIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    N.need(db, u, "captionLangs"); N.need(db, u, "captionCheck"); p = _mine(db, pid, u); t = b.text.strip()
    if b.ok and not t: raise HTTPException(422, "Write the caption first")
    r = kv_lock(db, "postx", p.id, {}); x = dict(r.value or {}); cap, dr = dict(x.get("captions") or {}), dict(x.get("drafts") or {}); cap.pop(lang, None); dr.pop(lang, None)
    if b.ok: cap[lang] = t
    elif t: dr[lang] = t
    r.value = {**x, "captions": cap, "drafts": dr}
    if b.ok: from . import safety_words; safety_words.look(db, u, "glow", t, f"post:{p.id}:{lang}")
    db.commit(); return captions(p.id, u, db)

# ---------------------------------------------------------------- 14 best time
IST = 19_800_000

@router.get("/me/post-times")
def post_times(by: Literal["town", "lang"] = Query("town"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, "bestTime"); least = N.count(db, u, "limits.bestTimeLeast", 30, 10, 1000); since = M.now_ms() - 28 * N.DAY; out = {"by": by, "least": least, "perDay": N.count(db, u, "limits.crossPostsDay", 2, 1, 20)}
    if by == "town": N.town(u); whom = select(M.User.id).where(func.lower(func.trim(M.User.city)) == N.norm(u.city), M.User.suspended == False); out["of"] = u.city  # noqa: E712
    else: lang = str((u.settings or {}).get("lang") or "en")[:2]; whom = select(M.User.id).where(M.User.settings["lang"].as_string() == lang, M.User.suspended == False); out["of"] = lang  # noqa: E712
    hour = ((M.PostReaction.at + IST) / N.HOUR) % 24 if db.bind.dialect.name != "postgresql" else func.mod(func.div(M.PostReaction.at + IST, N.HOUR), 24)
    rows = [(int(h), n) for h, n in db.execute(select(hour.label("h"), func.count(func.distinct(M.PostReaction.user_id))).where(M.PostReaction.at > since, M.PostReaction.user_id.in_(whom)).group_by("h")) if n >= least]
    if not rows: return {**out, "enough": False, "hours": [], "note": "Too few people to say. Pick a time yourself."}
    top = sorted(rows, key=lambda x: (-x[1], x[0]))[:3]; hi = top[0][1]; now = M.now_ms(); day0 = (now + IST) // N.DAY * N.DAY - IST
    nxt = lambda h: day0 + h * N.HOUR if day0 + h * N.HOUR > now + 10 * 60_000 else day0 + N.DAY + h * N.HOUR  # noqa: E731
    return {**out, "enough": True, "hours": [{"hour": h, "level": round(n / hi, 1), "next": nxt(h)} for h, n in top]}      # how strong against the best hour, no numbers of people

# ---------------------------------------------------------------- 15 a word opens a chat
SW, SWS = "shopwords", "shopwordsent"
class Word(BaseModel): word: str = Field(min_length=2, max_length=20); answer: str = Field(min_length=2, max_length=500)
class WordsIn(BaseModel): on: bool; words: list[Word] = Field(max_length=20)

@router.get("/me/shop-words")
def my_words(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, "commentLink"); N.need(db, u, "shopWords"); v = N.get(db, SW, u.id)
    from .word_link import per_day
    sent = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == SWS, M.KV.value["by"].as_string() == u.id)) or 0
    return {"on": bool(v.get("on")), "words": v.get("words") or [], "opened": sent, "perDay": per_day(db, u), "suggest": ["PRICE", "SIZE", "ADDRESS", "OPEN"]}

@router.put("/me/shop-words")
def put_words(b: WordsIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    N.need(db, u, "commentLink"); N.need(db, u, "shopWords"); N.adult(u, "Answering comments by message"); seen, out = set(), []
    from .review_account import names_nobody
    for x in b.words:
        w = x.word.strip()
        if not re.fullmatch(r"[^\W_]\S{1,19}", w): raise HTTPException(422, "One word, letters and numbers only")
        if N.norm(w) in seen: raise HTTPException(422, f"{w} is there twice")
        names_nobody(db, u, {"text": x.answer}); seen.add(N.norm(w)); out.append({"word": w, "answer": N.words(x.answer, 2)})
    kv_put(db, SW, u.id, {"on": b.on and bool(out), "words": out}); audit(db, u.handle, "shop.words", f"{len(out)} {'on' if b.on else 'off'}"); db.commit(); return my_words(u, db)

def shop_word(db: Session, p: M.Post, cm: M.Comment, by: M.User) -> bool:
    """After a comment (word_link.after_comment). One chat message for each person, post and word; the same stops, day limit and age rules as the word link. Never raises."""
    try:
        if by.id == p.author_id or cm.held or not cm.text: return False
        v = N.get(db, SW, p.author_id)
        if not v.get("on"): return False
        from . import word_link as W
        hit = next((x for x in v["words"] if W.says(cm.text, x["word"])), None); a = db.get(M.User, p.author_id)
        if not hit or not a or a.suspended: return False
        from .feature_center import may
        if not all(may(db, x, k) for x in (a, by) for k in ("commentLink", "shopWords")) or not W._may(db, a, by): return False
        key = f"{p.id}:{by.id}:{hashlib.sha256(N.norm(hit['word']).encode()).hexdigest()[:8]}"; kv_lock(db, SW, a.id)      # the shop's row is the lock for its day count
        n = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == SWS, M.KV.value["by"].as_string() == a.id, kv_ms("at") > M.now_ms() - N.DAY)) or 0
        if n >= W.per_day(db, a) or not insert_once(db, M.KV, ns=SWS, key=key, value={"by": a.id, "to": by.id, "at": M.now_ms()}): db.commit(); return False
        from .routes_chat import add_message, open_dm, publish_msg
        try:
            with db.begin_nested(): c = open_dm(db, a, by, "glow"); m = add_message(db, c, a, "text", hit["answer"], meta={"auto": "word", "word": {"post": p.id, "by": a.id}})
        except HTTPException: db.commit(); return False
        db.commit(); publish_msg(db, c, m); return True
    except Exception: db.rollback(); log.exception("shop word failed"); return False

# ---------------------------------------------------------------- 17 the WhatsApp button
WA = "wabutton"
class WaIn(BaseModel): phone: str = Field(pattern=r"^\+?[0-9 ]{10,16}$"); text: str = Field("", max_length=200)

def _wa(db: Session, uid: str) -> dict | None:
    v = N.get(db, WA, uid); s = N.get(db, "ushort", v["code"]) if v else None
    return {"path": f"/go/{v['code']}", "text": v["text"], "taps": sum((s.get("opens") or {}).values()), "days": s.get("opens") or {}, "last4": v["last4"]} if s else None

@router.get("/me/wa-button")
def my_wa(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, "waTaps"); return {"button": _wa(db, u.id), "note": "Only taps are counted. Who tapped and what is written in WhatsApp is not known here."}

@router.put("/me/wa-button")
def put_wa(b: WaIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    N.need(db, u, "waTaps"); N.adult(u, "A WhatsApp button"); n = re.sub(r"\D", "", b.phone); n = f"91{n}" if len(n) == 10 else n
    if not 11 <= len(n) <= 15: raise HTTPException(422, "Write the number with its country code")
    from .links_more import UrlIn, drop_short, make_short
    old = N.get(db, WA, u.id); new = make_short(UrlIn(url=f"https://wa.me/{n}" + (f"?text={quote(b.text.strip())}" if b.text.strip() else "")), u, db)
    if old:
        try: drop_short(old["code"], u, db)
        except HTTPException: pass
    kv_put(db, WA, u.id, {"code": new["code"], "text": b.text.strip(), "last4": n[-4:]}); db.commit(); return my_wa(u, db)

@router.delete("/me/wa-button")
def drop_wa(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always works: the button and its short link go together."""
    v = N.get(db, WA, u.id)
    if v:
        mine = db.get(M.KV, ("ushortmine", u.id))
        if mine and isinstance(mine.value, list): mine.value = [c for c in mine.value if c != v["code"]]
        for k in ((WA, u.id), ("ushort", v["code"])):
            if r := db.get(M.KV, k): db.delete(r)
        db.commit()
    return {"button": None}

@router.get("/users/{uid}/wa-button")
def their_wa(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, "waTaps")
    from .feature_center import may
    from .leaving import blocked_between, gone_for
    from .private_account import is_private
    o = db.get(M.User, uid); w = _wa(db, uid) if o and may(db, o, "waTaps") and not gone_for(u, o) and not blocked_between(db, u.id, uid) and not is_private(o) else None
    return {"button": {"path": w["path"]} if w else None}
