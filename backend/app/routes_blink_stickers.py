"""Interactive Blink stickers: quiz, emoji slider, question box, countdown, link.

The Blink author adds up to 3 stickers to a live Blink. Viewers who can see the Blink (same rule as viewers/replies:
live, not blocked, close-friends only when the Blink is close) answer once. Results are aggregated; individual question
answers and slider values are visible to the author only. Quiz answers reveal the correct option after you answer."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, JSON, ForeignKey, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import current_user
from .routes_v6 import live_spark

router = APIRouter()
MAX_PER_BLINK = 3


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
    kind: Literal["quiz", "slider", "question", "countdown", "link"]
    prompt: str = Field(default="", max_length=120)
    options: list[str] = Field(default_factory=list, max_length=4)  # quiz
    correct: int | None = Field(default=None, ge=0, le=3)  # quiz
    emoji: str = Field(default="😍", max_length=8)  # slider
    endsAt: int | None = None  # countdown (ms)
    url: str | None = Field(default=None, max_length=300, pattern=r"^https://")  # link
    label: str = Field(default="", max_length=40)  # link

def validate(b: StickerIn) -> dict:
    if b.kind == "quiz":
        opts = [o.strip()[:60] for o in b.options if o.strip()]
        if not b.prompt.strip() or not 2 <= len(opts) <= 4: raise HTTPException(400, "A quiz needs a question and 2–4 options")
        if b.correct is None or b.correct >= len(opts): raise HTTPException(400, "Pick the correct option")
        return {"prompt": b.prompt.strip(), "options": opts, "correct": b.correct}
    if b.kind == "slider":
        if not b.prompt.strip(): raise HTTPException(400, "A slider needs a question")
        return {"prompt": b.prompt.strip(), "emoji": b.emoji}
    if b.kind == "question":
        return {"prompt": b.prompt.strip() or "Ask me anything"}
    if b.kind == "countdown":
        if not b.endsAt or b.endsAt <= M.now_ms(): raise HTTPException(400, "A countdown needs a future end time")
        return {"prompt": b.prompt.strip() or "Countdown", "endsAt": b.endsAt}
    if not b.url: raise HTTPException(400, "A link sticker needs an https:// URL")
    return {"url": b.url, "label": b.label.strip() or "Open link"}


def sticker_json(db: Session, s: BlinkSticker, u: M.User, owner: bool) -> dict:
    cfg = dict(s.config); mine = db.get(StickerAnswer, (s.id, u.id))
    answers = db.scalars(select(StickerAnswer.value).where(StickerAnswer.sticker_id == s.id)).all()
    out = {"id": s.id, "kind": s.kind, "answered": bool(mine), "mine": mine.value if mine else None, "responses": len(answers)}
    if s.kind == "quiz":
        if not (mine or owner): cfg.pop("correct", None)
        counts = [0] * len(cfg["options"])
        for v in answers:
            if 0 <= v.get("option", -1) < len(counts): counts[v["option"]] += 1
        out["counts"] = counts if (mine or owner) else None
    elif s.kind == "slider":
        vals = [v["value"] for v in answers if isinstance(v.get("value"), int)]
        out["average"] = round(sum(vals) / len(vals)) if vals and (mine or owner) else None
    elif s.kind == "countdown":
        out["reminders"] = len(answers)
    out["config"] = cfg
    return out


@router.post("/sparks/{sid}/stickers")
def add_sticker(sid: str, b: StickerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = live_spark(db, sid, u)
    if s.author_id != u.id: raise HTTPException(403, "Only the Blink's author can add stickers")
    if (db.scalar(select(func.count()).select_from(BlinkSticker).where(BlinkSticker.spark_id == s.id)) or 0) >= MAX_PER_BLINK:
        raise HTTPException(409, f"At most {MAX_PER_BLINK} stickers per Blink")
    st = BlinkSticker(spark_id=s.id, kind=b.kind, config=validate(b)); db.add(st); db.commit()
    return sticker_json(db, st, u, True)

@router.get("/sparks/{sid}/stickers")
def list_stickers(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = live_spark(db, sid, u)
    return [sticker_json(db, x, u, s.author_id == u.id) for x in db.scalars(select(BlinkSticker).where(BlinkSticker.spark_id == s.id).order_by(BlinkSticker.at))]

class AnswerIn(BaseModel):
    option: int | None = Field(default=None, ge=0, le=3)
    value: int | None = Field(default=None, ge=0, le=100)
    text: str | None = Field(default=None, min_length=1, max_length=280)

def _sticker(db: Session, stid: str, u: M.User) -> tuple[BlinkSticker, M.Spark]:
    st = db.get(BlinkSticker, stid[:40])
    if not st: raise HTTPException(404, "Sticker not found")
    return st, live_spark(db, st.spark_id, u)

@router.post("/stickers/{stid}/answer")
def answer(stid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st, s = _sticker(db, stid, u)
    if s.author_id == u.id: raise HTTPException(400, "You can't answer your own sticker")
    if db.get(StickerAnswer, (st.id, u.id)): raise HTTPException(409, "Already answered")
    if st.kind == "quiz":
        if b.option is None or b.option >= len(st.config["options"]): raise HTTPException(400, "Pick an option")
        v = {"option": b.option}
    elif st.kind == "slider":
        if b.value is None: raise HTTPException(400, "Send a value 0–100");
        v = {"value": b.value}
    elif st.kind == "question":
        if not b.text or not b.text.strip(): raise HTTPException(400, "Write an answer")
        v = {"text": b.text.strip()}
    elif st.kind == "countdown": v = {"remind": True}
    else: v = {"tap": True}
    db.add(StickerAnswer(sticker_id=st.id, user_id=u.id, value=v))
    if st.kind in ("question", "quiz"):
        db.add(M.Notice(user_id=s.author_id, kind="blink", title="New answer on your Blink", body=(v.get("text") or "")[:120], route="Blink", params={"id": s.id}))
    db.commit()
    return sticker_json(db, st, u, False)

@router.get("/stickers/{stid}/responses")
def responses(stid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st, s = _sticker(db, stid, u)
    if s.author_id != u.id: raise HTTPException(403, "Only the Blink's author sees individual responses")
    rows = db.execute(select(StickerAnswer, M.User.handle).join(M.User, M.User.id == StickerAnswer.user_id).where(StickerAnswer.sticker_id == st.id).order_by(StickerAnswer.at.desc())).all()
    return [{"userId": a.user_id, "handle": h, "value": a.value, "at": a.at} for a, h in rows]
