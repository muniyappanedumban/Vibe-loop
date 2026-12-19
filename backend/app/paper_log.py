"""Every decision about a paper, kept for good (owner, 17 Dec 2026, ADMIN_WEB part C): who decided, under which name and role, about which paper, needed or not, and why.

Extends what decides already (trust.py, shop_desks.py, shop_drivers.py, lift_desks.py, payouts.py): each of them calls add() inside its own change, so a decision and its row are saved together.
  step   paper: yes or no to one paper · final: the last yes or no about the person, store, vehicle or payout details · opened: somebody opened the file
  final yes: may_finish(), a right of its own (papers_final, write). Whoever only checks papers can't give it
The name of the person who decides is asked once (PUT /admin/papers/me), kept, and can be changed; rows that exist keep the old name.
Never kept here: the paper, its number, a link to the file. Six digits or more in a row are covered, in case somebody types a number into a remark.
  GET /admin/papers/me · PUT /admin/papers/me {name} · GET /admin/papers/decisions?of=&step=&after="""
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, Boolean, Index, String, event, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from typing import Literal
from . import models as M
from .db import Base, get_db
from .kvutil import insert_once, kv_put
from .perms import ROLE_LABELS, perm, user_perms
from .security import audit

router = APIRouter(tags=["trust"]); NS = "reviewer_name"; FILE = "trust_file"
AREAS = {"trust": ("trust_docs", "Identity papers"), "store": ("shop_stores", "Store"), "driver": ("shop_drivers", "Driver"), "vehicle": ("shop_drivers", "Vehicle"), "payout": ("finance", "Payout details")}


class PaperDecision(Base):
    """Only added. user ids are plain text on purpose: the row stays when an account goes."""
    __tablename__ = "paper_decisions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("pdn")); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    area: Mapped[str] = mapped_column(String(10)); step: Mapped[str] = mapped_column(String(8)); person_id: Mapped[str] = mapped_column(String(40)); ref: Mapped[str] = mapped_column(String(40), default="")
    kind: Mapped[str] = mapped_column(String(40), default=""); needed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)      # empty: nobody asks for this paper
    decision: Mapped[str] = mapped_column(String(12)); reason: Mapped[str] = mapped_column(String(300), default=""); remark: Mapped[str] = mapped_column(String(500), default="")      # reason: the person reads it · remark: staff only
    reviewer_id: Mapped[str | None] = mapped_column(String(40), nullable=True); reviewer_handle: Mapped[str] = mapped_column(String(80), default="")
    reviewer_name: Mapped[str] = mapped_column(String(80), default=""); reviewer_role: Mapped[str] = mapped_column(String(40), default="")
    __table_args__ = (Index("ix_paper_decisions_at", "at", "id"), Index("ix_paper_decisions_person", "person_id", "at"), Index("ix_paper_decisions_ref", "ref"))

def _never(*_a): raise RuntimeError("A decision about a paper is never changed or deleted: add a new one")
event.listen(PaperDecision, "before_update", _never); event.listen(PaperDecision, "before_delete", _never)


def name_of(db: Session, a: M.User) -> str | None:
    r = db.get(M.KV, (NS, a.id)); return (r.value or {}).get("name") if r else None

def _clean(s: str, n: int) -> str: return re.sub(r"\d(?:[ -]?\d){5,}", "•••", (s or "").strip())[:n]

def add(db: Session, a: M.User | None, area: str, step: str, person: str, decision: str, *, ref: str = "", kind: str = "", needed: bool | None = None, reason: str = "", remark: str = "") -> None:
    """The caller commits. a empty: the automatic check."""
    role = "" if a is None else ROLE_LABELS.get(a.role, a.role.replace("_", " ").capitalize())
    db.add(PaperDecision(at=M.now_ms() + (step == "final"), area=area, step=step, person_id=person, ref=ref[:40], kind=kind[:40], needed=needed, decision=decision, reason=_clean(reason, 300), remark=_clean(remark, 500),
                         reviewer_id=a.id if a else None, reviewer_handle=(a.handle if a else "")[:80], reviewer_name=((name_of(db, a) or a.name or a.handle) if a else "Automatic check")[:80], reviewer_role=role[:40]))

def may_finish(db: Session, a: M.User) -> None:
    if "papers_final.write" not in user_perms(db, a): raise HTTPException(403, "The final yes is a right of its own. The owner gives it in Roles: “Papers: the final yes”")

def level(c: dict, check: str, kind: str) -> str: return ((c.get("checkPapers") or {}).get(check) or {}).get(kind, "needed")

def missing(db: Session, c: dict, k) -> list[str]:
    """Needed papers of a check that aren't accepted. A paper given for a check is needed unless the admin made it optional for that kind of check."""
    from .trust_models import TrustDoc
    now = M.now_ms(); have = {d.kind: d for d in db.scalars(select(TrustDoc).where(TrustDoc.id.in_(k.docs or [])))}
    for d in db.scalars(select(TrustDoc).where(TrustDoc.user_id == k.user_id, TrustDoc.status == "accepted").order_by(TrustDoc.at)): have[d.kind] = d if d.kind in have else have.get(d.kind) or d      # sent again: the new one counts
    given = set(db.scalars(select(TrustDoc.kind).where(TrustDoc.id.in_(k.docs or []))))
    want = [x for x in given if level(c, k.kind, x) == "needed"] + [x for x, w in ((c.get("checkPapers") or {}).get(k.kind) or {}).items() if w == "needed" and x not in given]
    return [x for x in want if x not in have or have[x].status != "accepted" or (have[x].valid_until or now + 1) <= now]

def needed(db: Session, c: dict, d) -> bool | None:
    """Is this paper needed for this person now: for a check that waits, a store of theirs, driving, or the general rules."""
    from . import models_shop as S, shop_paper_rules as R
    from .trust_models import TrustCheck
    u = db.get(M.User, d.user_id); said = [level(c, k.kind, d.kind) for k in db.scalars(select(TrustCheck).where(TrustCheck.user_id == d.user_id, TrustCheck.status == "in_review")) if d.id in (k.docs or [])]
    for s in [*db.scalars(select(S.ShopStore).where(S.ShopStore.owner_id == d.user_id).limit(5)), None]:
        if (p := R._docs(db, s, u)[0].get(d.kind)): said.append(p["level"])
    said += [w for r in (c.get("rules") or {}).values() for w in (r.get(d.kind) or {}).values()]
    return True if "needed" in said else False if "optional" in said else None


# ---------------------------------------------------------------- the same file on two accounts
def seen_file(db: Session, uid: str, fp: str | None) -> None:
    if fp: insert_once(db, M.KV, ns=FILE, key=f"{fp}:{uid}", value={"at": M.now_ms()})

def also_file(db: Session, d) -> int:
    """How many other accounts sent one of these files."""
    fps = [f["fp"] for f in d.files_enc or [] if f.get("fp")]
    if not fps: return 0
    return len({k.partition(":")[2] for k in db.scalars(select(M.KV.key).where(M.KV.ns == FILE, or_(*(M.KV.key.like(f"{x}:%") for x in fps))))} - {d.user_id})


# ---------------------------------------------------------------- the admin
class NameIn(BaseModel): name: str = Field(min_length=2, max_length=80)

_DECIDES = {"payouts.write", "papers_final.write", "shop_stores.write", "shop_drivers.write", "trust_docs.write"}


def decider(a: M.User = Depends(perm()), db: Session = Depends(get_db)) -> M.User:
    """Only staff who decide papers set the name shown with decisions; others get 403."""
    if a.role != "owner" and not (_DECIDES & set(user_perms(db, a))): raise HTTPException(403, "Only people who check papers")
    return a


@router.get("/admin/papers/me")
def me(a: M.User = Depends(decider), db: Session = Depends(get_db)):
    return {"name": name_of(db, a), "handle": a.handle, "final": "papers_final.write" in user_perms(db, a)}

@router.put("/admin/papers/me")
def put_me(b: NameIn, a: M.User = Depends(decider), db: Session = Depends(get_db)):
    n = " ".join(b.name.split())
    if len(n) < 2 or re.search(r"\d|[<>@]", n): raise HTTPException(422, "Write your own name, as your team knows it")
    kv_put(db, NS, a.id, {"name": n, "at": M.now_ms()}); audit(db, a.handle, "papers.name", "changed the name shown with decisions"); db.commit(); return me(a, db)

@router.get("/admin/papers/decisions")
def decisions(of: str = Query("", max_length=80), step: Literal["", "paper", "final", "opened"] = "", after: str = Query("", max_length=40), a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    """Newest first. Only the kinds of papers this staff member may see, only in their places, never about themselves."""
    from . import models_shop as S, shop_admin as SA
    from .models_shop_drivers import ShopDriver as SD
    P = PaperDecision; mine = user_perms(db, a); areas = [k for k, (p, _) in AREAS.items() if f"{p}.read" in mine]
    if not areas: raise HTTPException(403, "Decisions about papers are for staff who check them")
    q = select(P, M.User.handle).outerjoin(M.User, M.User.id == P.person_id).where(P.area.in_(areas), P.person_id != a.id); w = SA.where_of(db, a)
    if not w.all: q = q.where(or_(P.person_id.in_(select(S.ShopStore.owner_id).where(w.sql(S.ShopStore.state_code, S.ShopStore.district))), P.person_id.in_(select(SD.user_id).where(w.sql(SD.state_code, SD.state_code)))))
    if of:
        of = of.removeprefix("u:"); s = db.get(S.ShopStore, of); ids = [of, *([s.owner_id] if s else [])]
        if of.startswith("@"): ids = list(db.scalars(select(M.User.id).where(M.User.handle == of)))
        # a person with two stores: the final yes of the other store is not this store's
        q = q.where(or_(P.ref == of, P.person_id.in_(ids) & (P.area == "trust")) if s else or_(P.ref == of, P.person_id.in_(ids)))
    if step: q = q.where(P.step == step)
    if after and (x := db.get(P, after)): q = q.where(or_(P.at < x.at, (P.at == x.at) & (P.id < x.id)))
    rows = db.execute(q.order_by(P.at.desc(), P.id.desc()).limit(51)).all()
    return {"items": [{"id": p.id, "at": p.at, "area": AREAS[p.area][1], "step": p.step, "personId": p.person_id, "handle": h, "ref": p.ref, "kind": p.kind, "needed": p.needed, "decision": p.decision, "reason": p.reason, "remark": p.remark,
                       "by": p.reviewer_name, "role": p.reviewer_role, "account": p.reviewer_handle} for p, h in rows[:50]], "next": rows[49][0].id if len(rows) > 50 else None}
