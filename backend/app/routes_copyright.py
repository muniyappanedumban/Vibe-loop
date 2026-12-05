"""Copyright notice-and-takedown (DMCA-style) for Glow posts.

1. Anyone signed in files a notice against a post (claimant details, the original work, good-faith + accuracy statements,
   typed signature). Filing alone changes nothing.
2. Moderation staff decide: `takedown` hides the post and notifies its author (who may counter-notify), or `reject`.
3. The author may file one counter-notice (statement + signature). Staff may then `restore` the post.
Every step is audited; repeat takedowns are counted per author (strikes) for moderation decisions."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Text, BigInteger, Boolean, ForeignKey, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import current_user, audit
from .perms import perm

router = APIRouter()
MOD = perm("moderation")


class CopyrightNotice(Base):
    __tablename__ = "copyright_notices"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("cpy"))
    post_id: Mapped[str] = mapped_column(ForeignKey("posts.id"), index=True)
    author_id: Mapped[str] = mapped_column(String(40), index=True)  # post author at filing time
    filed_by: Mapped[str] = mapped_column(String(40), index=True)
    claimant_name: Mapped[str] = mapped_column(String(120)); claimant_email: Mapped[str] = mapped_column(String(200))
    work: Mapped[str] = mapped_column(Text)  # description / link to the original work
    signature: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(16), default="open", index=True)  # open|taken_down|rejected|countered|restored
    decided_by: Mapped[str | None] = mapped_column(String(120), nullable=True); decision_note: Mapped[str] = mapped_column(String(500), default="")
    counter_statement: Mapped[str | None] = mapped_column(Text, nullable=True); counter_signature: Mapped[str | None] = mapped_column(String(120), nullable=True)
    restored: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True)
    decided_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); countered_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


def nj(n: CopyrightNotice, staff: bool = False) -> dict:
    d = {"id": n.id, "postId": n.post_id, "status": n.status, "work": n.work, "at": n.at, "decidedAt": n.decided_at,
         "decisionNote": n.decision_note, "counterStatement": n.counter_statement, "counteredAt": n.countered_at}
    if staff: d.update(claimantName=n.claimant_name, claimantEmail=n.claimant_email, signature=n.signature, filedBy=n.filed_by,
                       authorId=n.author_id, decidedBy=n.decided_by, counterSignature=n.counter_signature)
    return d


class NoticeIn(BaseModel):
    postId: str = Field(max_length=40)
    claimantName: str = Field(min_length=2, max_length=120)
    claimantEmail: str = Field(max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    work: str = Field(min_length=10, max_length=2000)
    goodFaith: bool
    accurate: bool
    signature: str = Field(min_length=2, max_length=120)

@router.post("/copyright/notices")
def file_notice(b: NoticeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not (b.goodFaith and b.accurate): raise HTTPException(400, "Both statements (good faith, accuracy under penalty of perjury) are required")
    from .routes_feed import viewable_post
    p = viewable_post(db, b.postId, u)      # a notice only about a post the filer may see (it doesn't say whether others exist)
    if p.author_id == u.id: raise HTTPException(400, "You can't file a notice against your own post")
    if db.scalar(select(CopyrightNotice).where(CopyrightNotice.post_id == p.id, CopyrightNotice.filed_by == u.id, CopyrightNotice.status == "open")):
        raise HTTPException(409, "You already have an open notice for this post")
    n = CopyrightNotice(post_id=p.id, author_id=p.author_id, filed_by=u.id, claimant_name=b.claimantName.strip(), claimant_email=str(b.claimantEmail),
                        work=b.work.strip(), signature=b.signature.strip())
    db.add(n); audit(db, u.handle, "copyright.file", f"{n.id} post {p.id}"); db.commit()
    return nj(n)

@router.get("/me/copyright")
def my_notices(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Notices you filed, and notices against your posts (without the claimant's private contact details)."""
    filed = db.scalars(select(CopyrightNotice).where(CopyrightNotice.filed_by == u.id).order_by(CopyrightNotice.at.desc()).limit(100))
    against = db.scalars(select(CopyrightNotice).where(CopyrightNotice.author_id == u.id, CopyrightNotice.status != "open").order_by(CopyrightNotice.at.desc()).limit(100))
    return {"filed": [nj(n) for n in filed], "againstMe": [{**nj(n), "claimantName": n.claimant_name} for n in against]}

class CounterIn(BaseModel):
    statement: str = Field(min_length=20, max_length=2000)
    signature: str = Field(min_length=2, max_length=120)
    consent: bool  # consent to jurisdiction / good-faith belief the removal was a mistake

@router.post("/copyright/notices/{nid}/counter")
def counter(nid: str, b: CounterIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.get(CopyrightNotice, nid)
    if not n or n.author_id != u.id: raise HTTPException(404, "Notice not found")
    if n.status != "taken_down": raise HTTPException(409, f"Counter-notices are only for taken-down posts (status: {n.status})")
    if not b.consent: raise HTTPException(400, "The counter-notice statement must be confirmed")
    n.status, n.counter_statement, n.counter_signature, n.countered_at = "countered", b.statement.strip(), b.signature.strip(), M.now_ms()
    audit(db, u.handle, "copyright.counter", n.id); db.commit()
    return nj(n)


# ---------- staff ----------
@router.get("/admin/copyright")
def admin_list(status: str | None = None, limit: int = Query(100, ge=1, le=500), a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    q = select(CopyrightNotice).order_by(CopyrightNotice.at.desc()).limit(limit)
    if status: q = q.where(CopyrightNotice.status == status)
    rows = db.scalars(q).all()
    strikes = dict(db.execute(select(CopyrightNotice.author_id, func.count()).where(CopyrightNotice.status.in_(("taken_down", "countered"))).group_by(CopyrightNotice.author_id)).all())
    from .staff_security import may_see
    who = () if may_see(db, a, "moderation.write", "rights.write") else ("claimantName", "claimantEmail", "signature", "filedBy", "counterSignature")
    return [{**nj(n, True), **dict.fromkeys(who), "authorStrikes": strikes.get(n.author_id, 0)} for n in rows]

class DecideIn(BaseModel):
    action: Literal["takedown", "reject", "restore"]
    note: str = Field(default="", max_length=500)

def repeat(db: Session, author_id: str):
    """L62 repeat infringer: at limits.copyrightRepeatStrikes takedowns (admin setting; 0 = off, the default) the author is flagged for staff
    through the one spam path (routes_trust.flag: staff queue, and the usual temporary restriction when spam.autoRestrict is on). A takedown
    that was reversed (restored) or is being disputed (countered) doesn't count, and the person is flagged once."""
    from .user_app import limit
    most = limit(db, "limits.copyrightRepeatStrikes", 0, 0, 100)
    if not most: return
    db.flush()
    n = db.scalar(select(func.count()).select_from(CopyrightNotice).where(CopyrightNotice.author_id == author_id, CopyrightNotice.status == "taken_down")) or 0      # a counter-notice is a dispute, not a strike
    if n < most or not (u := db.get(M.User, author_id)): return
    from .kvutil import kv_lock
    mark = kv_lock(db, "copyrightFlag", author_id, {"uid": author_id})      # the row taken: two takedowns decided at once flag once
    if (mark.value or {}).get("at"): return      # once per person, also when the limit is set below where they already are
    from .routes_trust import flag
    flag(db, u, "repeat_infringer", f"{n} copyright takedowns")
    mark.value = {"uid": author_id, "at": M.now_ms(), "n": n}


@router.post("/admin/copyright/{nid}/decide")
def decide(nid: str, b: DecideIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    n = db.get(CopyrightNotice, nid)
    if not n: raise HTTPException(404, "Notice not found")
    allowed = {"takedown": ("open",), "reject": ("open",), "restore": ("countered", "taken_down")}[b.action]
    if n.status not in allowed: raise HTTPException(409, f"Can't {b.action} a notice that is {n.status}")
    p = db.get(M.Post, n.post_id)
    if b.action == "takedown":
        n.status = "taken_down"
        if p: p.hidden = True; from .report_desk import stay_down; stay_down(db, p.id)
        db.add(M.Notice(user_id=n.author_id, kind="copyright", title="A post was removed after a copyright notice",
                        body="If you believe this was a mistake you can send a counter-notice from Settings → Copyright.", route="Copyright", params={"id": n.id}))
        repeat(db, n.author_id)
    elif b.action == "reject":
        n.status = "rejected"
    else:
        n.status, n.restored = "restored", True
        if p: from .routes_archive import bring_back; bring_back(db, p)
        db.add(M.Notice(user_id=n.author_id, kind="copyright", title="Your post was restored", body=b.note[:500], route="Copyright", params={"id": n.id}))
    n.decided_by, n.decided_at, n.decision_note = a.handle, M.now_ms(), b.note
    audit(db, a.handle, f"copyright.{b.action}", f"{n.id} post {n.post_id}"); db.commit()
    return nj(n, True)
