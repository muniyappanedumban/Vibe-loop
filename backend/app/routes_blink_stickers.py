"""Interactive Blink stickers: quiz, emoji slider, question box, countdown, link, and a poll of two answers (features.pollLive, OFF).

The Blink author adds up to 3 stickers to a live Blink. Viewers who can see the Blink (same rule as viewers/replies:
live, not blocked, close-friends only when the Blink is close) answer once. Results are aggregated; individual question
answers and slider values are visible to the author only. Quiz answers reveal the correct option after you answer.

Moderation (staff, `moderation` permission): list / hide / remove / restore. State lives in config["_mod"] (no extra
column): hidden = invisible to viewers, still shown to the author marked hidden; removed = invisible to everyone.
Users report a sticker through the existing POST /reports with target "sticker:<id>"."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, JSON, ForeignKey, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .leaving import gone_for
from .db import Base, get_db
from . import models as M
from .security import current_user, audit
from .perms import perm
from .routes_v6 import live_spark

router = APIRouter()
MAX_PER_BLINK = 3
MOD = perm("moderation")

def mod_status(s) -> str: return ((s.config or {}).get("_mod") or {}).get("status", "active")


class BlinkSticker(Base):
    __tablename__ = "blink_stickers"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("stk"))
    spark_id: Mapped[str] = mapped_column(ForeignKey("sparks.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(12))
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class StickerAnswer(Base):
    __tablename__ = "sticker_answers"
    sticker_id: Mapped[str] = mapped_column(ForeignKey("blink_stickers.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)  # {"option": i} | {"value": 0-100} | {"text": "..."} | {"remind": true} | {"tap": true}
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class StickerIn(BaseModel):
    kind: Literal["quiz", "slider", "question", "countdown", "link", "mention", "music", "poll"]
    prompt: str = Field(default="", max_length=120)
    options: list[str] = Field(default_factory=list, max_length=4)  # quiz, and the two answers of a poll
    correct: int | None = Field(default=None, ge=0, le=3)  # quiz
    emoji: str = Field(default="😍", max_length=8)  # slider
    endsAt: int | None = None  # countdown (ms)
    tint: Literal["Coral", "Lagoon", "Violet"] | None = None  # countdown with digits that flip (features.flipCountdown, OFF)
    url: str | None = Field(default=None, max_length=300, pattern=r"^https://")  # link
    label: str = Field(default="", max_length=40)  # link
    handle: str | None = Field(default=None, max_length=40)  # mention (EM-13-065)
    soundId: str | None = Field(default=None, max_length=40)  # music (R72, features.musicSticker OFF): one of our own sounds only

def validate(b: StickerIn, db: Session | None = None) -> dict:
    if b.kind == "quiz":
        opts = [o.strip()[:60] for o in b.options if o.strip()]
        if not b.prompt.strip() or not 2 <= len(opts) <= 4: raise HTTPException(400, "A quiz needs a question and 2–4 options")
        if b.correct is None or b.correct >= len(opts): raise HTTPException(400, "Pick the correct option")
        return {"prompt": b.prompt.strip(), "options": opts, "correct": b.correct}
    if b.kind == "poll":
        opts = [o.strip()[:40] for o in b.options if o.strip()]
        if not b.prompt.strip() or len(opts) != 2 or opts[0].casefold() == opts[1].casefold(): raise HTTPException(400, "A poll needs a question and two different answers")
        return {"prompt": b.prompt.strip(), "options": opts}
    if b.kind == "slider":
        if not b.prompt.strip(): raise HTTPException(400, "A slider needs a question")
        return {"prompt": b.prompt.strip(), "emoji": b.emoji}
    if b.kind == "question":
        return {"prompt": b.prompt.strip() or "Ask me anything"}
    if b.kind == "countdown":
        if not b.endsAt or b.endsAt <= M.now_ms(): raise HTTPException(400, "A countdown needs a future end time")
        return {"prompt": b.prompt.strip() or "Countdown", "endsAt": b.endsAt, **({"tint": b.tint} if b.tint else {})}
    if not b.url: raise HTTPException(400, "A link sticker needs an https:// URL")
    if db is not None:      # L962 Link Spark: the same approved-link rule as link Drops (no IP, no localhost, not on the staff blocklist)
        from .routes_post_kinds import clean_link; clean_link(db, b.url)
    return {"url": b.url, "label": b.label.strip() or "Open link"}


def _always(db: Session, u: M.User) -> bool:
    """Whether the result of a poll is shown from the start (the setting of features.pollLive), not only to who voted."""
    from .user_app import setting
    return setting(db, "defaults.social.pollShow", u) == "always"

def sticker_json(db: Session, s: BlinkSticker, u: M.User, owner: bool) -> dict:
    cfg = {k: v for k, v in (s.config or {}).items() if k != "_mod"}; mine = db.get(StickerAnswer, (s.id, u.id))
    answers = db.scalars(select(StickerAnswer.value).where(StickerAnswer.sticker_id == s.id)).all()
    out = {"id": s.id, "kind": s.kind, "answered": bool(mine), "mine": mine.value if mine else None, "responses": len(answers)}
    if s.kind in ("quiz", "poll"):
        if not (mine or owner): cfg.pop("correct", None)
        counts = [0] * len(cfg["options"])
        for v in answers:
            if 0 <= v.get("option", -1) < len(counts): counts[v["option"]] += 1
        out["counts"] = counts if (mine or owner or (s.kind == "poll" and _always(db, u))) else None
    elif s.kind == "slider":
        vals = [v["value"] for v in answers if isinstance(v.get("value"), int)]
        out["average"] = round(sum(vals) / len(vals)) if vals and (mine or owner) else None
    elif s.kind == "countdown":
        out["reminders"] = len(answers)
    out["config"] = cfg
    if owner and mod_status(s) != "active": out["moderation"] = mod_status(s)
    return out


@router.post("/sparks/{sid}/stickers")
def add_sticker(sid: str, b: StickerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = live_spark(db, sid, u)
    if s.author_id != u.id: raise HTTPException(403, "Only the Blink's author can add stickers")
    from .user_app import setting
    mx = setting(db, "limits.blinkStickersMax", u); mx = MAX_PER_BLINK if mx is None else int(mx)   # R96
    if (db.scalar(select(func.count()).select_from(BlinkSticker).where(BlinkSticker.spark_id == s.id)) or 0) >= mx:
        raise HTTPException(409, f"At most {mx} stickers per Blink")
    if b.kind == "poll" and not __import__("app.realtime", fromlist=["x"]).feature(db, u, "pollLive"): raise HTTPException(403, "Polls on a story aren't available right now")
    if b.kind == "mention":  # EM-13-065: @mention someone on a Blink; they're told (notification rules apply)
        from .v2common import find_by_handle, blocked_between
        t = find_by_handle(db, (b.handle or "").lstrip("@"))
        if gone_for(u, t) or t.id == u.id or blocked_between(db, u.id, t.id): raise HTTPException(404, "Can't mention that person")
        cfg = {"userId": t.id, "handle": t.handle, "name": t.name}
    elif b.kind == "music":  # R72: until a music licence exists (owner question), only LoopVib's own sounds: originals people recorded, live, never the licensed library
        from .realtime import feature
        from .models_sounds import Sound
        if not feature(db, u, "musicSticker"): raise HTTPException(403, "Music stickers aren't available right now")
        snd = db.get(Sound, b.soundId) if b.soundId else None
        if not snd or snd.source != "original" or snd.status != "active": raise HTTPException(400, "Pick one of our own sounds")
        cfg = {"soundId": snd.id, "title": snd.title[:60]}
    else: cfg = validate(b, db)
    st = BlinkSticker(spark_id=s.id, kind=b.kind, config=cfg); db.add(st); db.flush()
    if b.kind == "mention":
        from .social_notify import activity
        activity(db, cfg["userId"], u, "mention", "mentioned you in a story", "Sparks", {"id": s.id})
    db.commit()
    return sticker_json(db, st, u, True)

@router.get("/sparks/{sid}/stickers")
def list_stickers(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = live_spark(db, sid, u)
    own = s.author_id == u.id
    rows = db.scalars(select(BlinkSticker).where(BlinkSticker.spark_id == s.id).order_by(BlinkSticker.at)).all()
    return [sticker_json(db, x, u, own) for x in rows if mod_status(x) == "active" or (own and mod_status(x) == "hidden")]

class AnswerIn(BaseModel):
    option: int | None = Field(default=None, ge=0, le=3)
    value: int | None = Field(default=None, ge=0, le=100)
    text: str | None = Field(default=None, min_length=1, max_length=280)

def _sticker(db: Session, stid: str, u: M.User) -> tuple[BlinkSticker, M.Spark]:
    st = db.get(BlinkSticker, stid[:40])
    if not st or mod_status(st) == "removed": raise HTTPException(404, "Sticker not found")
    return st, live_spark(db, st.spark_id, u)

@router.post("/stickers/{stid}/answer")
def answer(stid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st, s = _sticker(db, stid, u)
    if s.author_id == u.id: raise HTTPException(400, "You can't answer your own sticker")
    if mod_status(st) != "active": raise HTTPException(404, "Sticker not found")
    if db.get(StickerAnswer, (st.id, u.id)): raise HTTPException(409, "Already answered")
    if st.kind in ("quiz", "poll"):
        if b.option is None or b.option >= len(st.config["options"]): raise HTTPException(400, "Pick an option")
        v = {"option": b.option}
    elif st.kind == "slider":
        if b.value is None: raise HTTPException(400, "Send a value 0–100")
        v = {"value": b.value}
    elif st.kind == "question":
        if not b.text or not b.text.strip(): raise HTTPException(400, "Write an answer")
        v = {"text": b.text.strip()}
    elif st.kind == "countdown": v = {"remind": True}
    else: v = {"tap": True}
    db.add(StickerAnswer(sticker_id=st.id, user_id=u.id, value=v))
    if st.kind in ("question", "quiz"):
        db.add(M.Notice(user_id=s.author_id, kind="blink", title="New answer on your story", body=(v.get("text") or "")[:120], route="BlinkStickersEdit", params={"id": s.id}))
    db.commit()
    return sticker_json(db, st, u, False)

@router.get("/sparks/{sid}/poll")
def poll_now(sid: str, sticker: str | None = Query(None, max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The two counts of a story's poll, for the bar that moves while friends vote (features.pollLive, OFF). Numbers only, and only for who may see the story and its result.
    `sticker` = a poll put on as a sticker; without it, the poll the story was made with."""
    from .realtime import feature
    if not feature(db, u, "pollLive"): raise HTTPException(404, "Not available")
    s = live_spark(db, sid, u)
    if not sticker: n = [int(s.poll.get("va") or 0), int(s.poll.get("vb") or 0)] if s.poll else None
    else:
        st = db.get(BlinkSticker, sticker); own = s.author_id == u.id
        n = sticker_json(db, st, u, own)["counts"] if st and st.spark_id == s.id and st.kind == "poll" and mod_status(st) in (("active", "hidden") if own else ("active",)) else None
    if not n: raise HTTPException(404, "No poll")
    return {"va": n[0], "vb": n[1]}

@router.get("/stickers/{stid}/responses")
def responses(stid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st, s = _sticker(db, stid, u)
    if s.author_id != u.id: raise HTTPException(403, "Only the Blink's author sees individual responses")
    rows = db.execute(select(StickerAnswer, M.User.handle).join(M.User, M.User.id == StickerAnswer.user_id).where(StickerAnswer.sticker_id == st.id).order_by(StickerAnswer.at.desc())).all()
    from .leaving import Leaving
    hide, lv = __import__("app.leaving", fromlist=["Blocked"]).Blocked(db, u.id).load(a.user_id for a, _ in rows), Leaving(db).load(a.user_id for a, _ in rows)     # leaving accounts, and blocked since by either (as in the list of viewers). The counts stay
    return [{"userId": a.user_id, "handle": h, "value": a.value, "at": a.at} for a, h in rows if a.user_id not in hide and a.user_id not in lv]


# ---------- staff moderation ----------
def report_counts(db: Session, ids: list[str]) -> dict[str, int]:
    if not ids: return {}
    rows = db.execute(select(M.Report.target, func.count()).where(M.Report.target.in_([f"sticker:{i}" for i in ids])).group_by(M.Report.target)).all()
    return {t.split(":", 1)[1]: n for t, n in rows}

def admin_json(db: Session, st: BlinkSticker, sp: M.Spark | None, author: M.User | None, reports: int) -> dict:
    m = (st.config or {}).get("_mod") or {}
    return {"id": st.id, "kind": st.kind, "config": {k: v for k, v in (st.config or {}).items() if k != "_mod"}, "status": m.get("status", "active"),
            "moderatedBy": m.get("by"), "moderatedAt": m.get("at"), "note": m.get("note", ""), "at": st.at,
            "responses": db.scalar(select(func.count()).select_from(StickerAnswer).where(StickerAnswer.sticker_id == st.id)) or 0, "reports": reports,
            "blink": {"id": sp.id, "text": sp.text, "at": sp.at, "expiresAt": sp.expires_at or sp.at + 86_400_000, "close": sp.close} if sp else None,
            "author": {"id": author.id, "handle": author.handle, "name": author.name} if author else None}

@router.get("/admin/stickers")
def admin_list(kind: Literal["quiz", "slider", "question", "countdown", "link", "mention", "music", "poll"] | None = None,
               status: Literal["active", "hidden", "removed"] | None = None, reported: bool = False,
               limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    """Newest first. status/reported are applied in Python on top of the kind filter (sticker volume is small: 3 per Blink)."""
    q = select(BlinkSticker).order_by(BlinkSticker.at.desc())
    if kind: q = q.where(BlinkSticker.kind == kind)
    rows = db.scalars(q).all()
    reps = report_counts(db, [r.id for r in rows])
    rows = [r for r in rows if (not status or mod_status(r) == status) and (not reported or reps.get(r.id, 0) > 0)]
    if reported: rows.sort(key=lambda r: -reps.get(r.id, 0))
    page = rows[offset:offset + limit]
    sparks = {x.id: x for x in db.scalars(select(M.Spark).where(M.Spark.id.in_([r.spark_id for r in page] or [""])))}
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([sp.author_id for sp in sparks.values()] or [""])))}
    items = [admin_json(db, r, sparks.get(r.spark_id), users.get(sparks[r.spark_id].author_id) if r.spark_id in sparks else None, reps.get(r.id, 0)) for r in page]
    return {"items": items, "total": len(rows), "limit": limit, "offset": offset}

@router.get("/admin/stickers/{stid}/responses")
def admin_responses(stid: str, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    """Individual answers (e.g. abusive question-box replies) for review."""
    if not db.get(BlinkSticker, stid[:40]): raise HTTPException(404, "Sticker not found")
    rows = db.execute(select(StickerAnswer, M.User.handle).join(M.User, M.User.id == StickerAnswer.user_id).where(StickerAnswer.sticker_id == stid).order_by(StickerAnswer.at.desc()).limit(500)).all()
    return [{"userId": x.user_id, "handle": h, "value": x.value, "at": x.at} for x, h in rows]

class ModIn(BaseModel):
    note: str = Field(default="", max_length=300)

@router.post("/admin/stickers/{stid}/{action}")
def admin_moderate(stid: str, action: Literal["hide", "remove", "restore"], b: ModIn | None = None, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    st = db.get(BlinkSticker, stid[:40])
    if not st: raise HTTPException(404, "Sticker not found")
    cur = mod_status(st); new = {"hide": "hidden", "remove": "removed", "restore": "active"}[action]
    if cur == new: raise HTTPException(409, f"Sticker is already {cur}")
    cfg = dict(st.config or {}); cfg["_mod"] = {"status": new, "by": a.handle, "at": M.now_ms(), "note": (b.note if b else "")}
    st.config = cfg
    if action != "restore":
        db.query(M.Report).filter(M.Report.target == f"sticker:{st.id}", M.Report.status == "open").update({"status": "removed"}, synchronize_session=False)
    audit(db, a.handle, f"sticker.{action}", f"{st.id} ({st.kind}) {cur}->{new}")
    db.commit()
    sp = db.get(M.Spark, st.spark_id); author = db.get(M.User, sp.author_id) if sp else None
    return admin_json(db, st, sp, author, report_counts(db, [st.id]).get(st.id, 0))
