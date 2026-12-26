"""HGV2-13 lead forms (V2 §07 "one form lead engine"): one reusable, versioned form placed in many places, one response
per person per form, explicit consent naming the recipient and purpose, answers encrypted at rest.

- Form: name, purpose, standard fields (name/phone/email/city/state/pin) and up to 10 custom questions, consent text,
  retention (days), optional expiry and target count. Editing creates a new version; responses keep the version they answered.
- Placement: where the form is shown (group, post, chat, qr, web, company page). Each has its own attribution code, so the
  inbox can show which placement brought each response (one response id, deduplicated across placements).
- Submit: signed-in people (profile values may prefill on the app) or anyone on the web link (no install needed).
  Duplicates (same person, or same email/phone on the web) are refused quietly. Teens can't create or answer (decision 16).
- The respondent gets a consent receipt: what was shared, with whom, why, and for how long.
Admin switch: features.leadForms (off by default). Inbox, statuses and export are HGV2-14."""
import hashlib, json, re, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Header, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import String, Text, Integer, BigInteger, Boolean, ForeignKey, JSON, Index, UniqueConstraint, select, func, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from .kvutil import kv_ms
from . import models as M
from .models import now_ms, nid
from .security import current_user, audit
from .ratelimit import write_limit, limiter, client_ip, _deny

router = APIRouter()
DAY = 86_400_000
STD_FIELDS = ("name", "phone", "email", "city", "state", "pin")
PLACES = ("group", "post", "chat", "qr", "web", "company")
SIDES = {"hush": ("group", "chat"), "glow": ("post", "company")}   # audit F3: which inbox a lead belongs to; a QR code or web link is neither


class LeadForm(Base):
    __tablename__ = "lead_forms"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("lf"))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80)); purpose: Mapped[str] = mapped_column(String(300))
    template: Mapped[str] = mapped_column(String(24), default="custom")
    version: Mapped[int] = mapped_column(Integer, default=1)
    spec: Mapped[dict] = mapped_column(JSON, default=dict)          # {fields:[..], questions:[{id,label,type,options,required}], consent, thankYou}
    retention_days: Mapped[int] = mapped_column(Integer, default=90)
    expires_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    target_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(10), default="active")   # active | closed
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class LeadPlacement(Base):
    __tablename__ = "lead_placements"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("lp"))
    form_id: Mapped[str] = mapped_column(ForeignKey("lead_forms.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10)); ref_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    code: Mapped[str] = mapped_column(String(24), unique=True)       # public attribution code used in links / QR
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    views: Mapped[int] = mapped_column(Integer, default=0)
    duplicates: Mapped[int] = mapped_column(Integer, default=0)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class LeadResponse(Base):
    __tablename__ = "lead_responses"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("lr"))
    form_id: Mapped[str] = mapped_column(ForeignKey("lead_forms.id", ondelete="CASCADE"))
    form_version: Mapped[int] = mapped_column(Integer)
    placement_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    user_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    dedupe_key: Mapped[str] = mapped_column(String(64))
    answers: Mapped[str] = mapped_column(Text)                        # encrypted JSON (crypto_store)
    marketing_opt_in: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(12), default="new")   # new | assigned | contacted | interested | qualified | converted | no_interest | invalid | closed | disputed
    assignee: Mapped[str | None] = mapped_column(String(40), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")              # the business's own; staff never see it
    dispute: Mapped[str | None] = mapped_column(Text, nullable=True)  # why the business disputed the lead: staff see this
    purge_at: Mapped[int] = mapped_column(BigInteger)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (UniqueConstraint("form_id", "dedupe_key", name="uq_lead_responses_form_dedupe"), Index("ix_lead_responses_form_at", "form_id", "at"), Index("ix_lead_responses_purge_at", "purge_at"),
                      Index("ix_lead_responses_disputed", "at", "id", postgresql_where=text("status = 'disputed'")))


def _on(db: Session, u: M.User | None):
    from .realtime import feature
    if not feature(db, u, "leadForms"): raise HTTPException(403, "Lead forms are turned off")

def _adult(u: M.User):
    from .adult import need_adult; need_adult(u, "Lead forms are for adults")

class Question(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9_]{1,24}$"); label: str = Field(min_length=1, max_length=120)
    type: Literal["text", "choice", "number", "yesno"] = "text"; options: list[str] = Field(default_factory=list, max_length=12); required: bool = False

class FormIn(BaseModel):
    name: str = Field(min_length=2, max_length=80); purpose: str = Field(min_length=5, max_length=300)
    template: Literal["custom", "event_rsvp", "community_interest", "local_service", "feedback", "creator_interest", "group_registration",
                      "hiring", "it_project", "freelance", "client_vendor", "business_meeting", "app_promotion"] = "custom"
    fields: list[Literal[STD_FIELDS]] = Field(default_factory=lambda: ["name"], max_length=6)  # type: ignore[valid-type]
    questions: list[Question] = Field(default_factory=list, max_length=10)
    consent: str = Field(min_length=10, max_length=500); thankYou: str = Field(default="Thanks — your answers were sent.", max_length=200)
    join: dict | None = None  # #347: {kind: group|town, refId}: consented respondents may join it (owner must run it)
    retentionDays: int = Field(default=90, ge=7, le=365); expiresInDays: int | None = Field(default=None, ge=1, le=365); targetCount: int | None = Field(default=None, ge=1, le=1_000_000)

def form_json(f: LeadForm, owner: M.User | None = None, counts: dict | None = None) -> dict:
    return {"id": f.id, "name": f.name, "purpose": f.purpose, "template": f.template, "version": f.version, "fields": f.spec.get("fields", []),
            "questions": f.spec.get("questions", []), "consent": f.spec.get("consent"), "thankYou": f.spec.get("thankYou"), "retentionDays": f.retention_days,
            "expiresAt": f.expires_at, "targetCount": f.target_count, "status": f.status,
            "refused": (f.spec.get("review") or {}).get("reason") if f.status == "refused" else None, "join": f.spec.get("join"), **({"recipient": owner.name} if owner else {}), **(counts or {})}

def _review_on(db: Session, u: M.User | None = None) -> bool:
    """The platform-wide (base layer) switch only: no zone, plan or rollout layer can skip review for some businesses."""
    from .config_resolver import BASE, layers
    return bool(((layers(db).get("base") or {}).get("features") or {}).get("leadFormReview", BASE["features"].get("leadFormReview", False)))

def _words(db: Session, b: FormIn) -> None:
    """features.leadFormWords (OFF): a form's own questions may not ask for Aadhaar, PAN, bank or card details, passwords, caste, religion or health (lead_words.py)."""
    from .config_resolver import BASE, layers
    if not ((layers(db).get("base") or {}).get("features") or {}).get("leadFormWords", BASE["features"].get("leadFormWords", False)): return
    from . import lead_words as LW
    v, why = LW.check([q.model_dump() for q in b.questions], [])
    if v == "block": raise HTTPException(400, f"A form can't ask for {why}. Change or remove that question.")

def _spec(b: FormIn) -> dict:
    ids = [q.id for q in b.questions]
    if len(set(ids)) != len(ids): raise HTTPException(400, "Question ids must be unique")
    if not b.fields and not b.questions: raise HTTPException(400, "Add at least one field or question")
    return {"fields": list(dict.fromkeys(b.fields)), "questions": [q.model_dump() for q in b.questions], "consent": b.consent, "thankYou": b.thankYou}

@router.post("/lead-forms")
def create_form(b: FormIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u); _adult(u); _words(db, b)
    from . import lead_billing as LB
    LB.check_new_form(db, u.id); spec = {**_spec(b), "join": LB.validate_join(db, u, b.join)}
    f = LeadForm(owner_id=u.id, name=b.name.strip(), purpose=b.purpose.strip(), template=b.template, spec=spec, retention_days=b.retentionDays,
                 expires_at=now_ms() + b.expiresInDays * DAY if b.expiresInDays else None, target_count=b.targetCount,
                 status="held" if _review_on(db, u) else "active")   # held: not shown or answerable until staff approve (R114)
    db.add(f); db.flush()
    if f.status == "active": LB.go_live(db, f)   # chargeWhen before/both: the deposit, or 409 and nothing is created
    audit(db, u.handle, "leadform.create", f.id); db.commit(); return form_json(f)

def _export_form(db: Session, fid: str, u: M.User, req: Request) -> LeadForm:
    f = db.get(LeadForm, fid)
    if not f: raise HTTPException(404, "Form not found")
    if f.owner_id == u.id: return f
    try: from .biz_access import require_biz            # org workspace roles (#292); absent on older servers
    except ImportError: raise HTTPException(404, "Form not found")
    from . import models_ads as A
    adv = db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == f.owner_id))
    if not adv: raise HTTPException(404, "Form not found")
    require_biz(db, u, adv, "leads.export", authorization=req.headers.get("authorization", ""), x_step_up=req.headers.get("x-step-up", ""))
    return f

def _own(db: Session, fid: str, u: M.User) -> LeadForm:
    f = db.get(LeadForm, fid)
    if not f or f.owner_id != u.id: raise HTTPException(404, "Form not found")
    return f

@router.get("/lead-forms")
def my_forms(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    rows = db.scalars(select(LeadForm).where(LeadForm.owner_id == u.id).order_by(LeadForm.at.desc()).limit(200)).all()
    n = dict(db.execute(select(LeadResponse.form_id, func.count()).where(LeadResponse.form_id.in_([f.id for f in rows] or [""])).group_by(LeadResponse.form_id)).all())
    return [form_json(f, counts={"responses": n.get(f.id, 0)}) for f in rows]

@router.put("/lead-forms/{fid}")
def edit_form(fid: str, b: FormIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A material edit makes a new version; earlier responses keep the version they answered."""
    _on(db, u); f = _own(db, fid, u); _words(db, b)
    from . import lead_billing as LB
    f.name, f.purpose, f.template, f.spec, f.retention_days = b.name.strip(), b.purpose.strip(), b.template, {**_spec(b), "join": LB.validate_join(db, u, b.join)}, b.retentionDays
    f.expires_at = now_ms() + b.expiresInDays * DAY if b.expiresInDays else None; f.target_count = b.targetCount; f.version += 1
    if f.status in ("active", "refused", "held") and _review_on(db, u): f.status = "held"   # an edited form is reviewed again
    audit(db, u.handle, "leadform.edit", f"{f.id} v{f.version}"); db.commit(); return form_json(f)

@router.post("/lead-forms/{fid}/close")
def close_form(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); f = _own(db, fid, u); f.status = "closed"   # held or refused forms can be closed too
    from . import lead_billing as LB; LB.on_close(db, f)  # responses are kept at most leadFormsDays from the close, never longer than people were told
    audit(db, u.handle, "leadform.close", f.id); db.commit(); return form_json(f)

class PlaceIn(BaseModel): kind: Literal[PLACES]; refId: str | None = Field(default=None, max_length=40)  # type: ignore[valid-type]

@router.post("/lead-forms/{fid}/placements")
def add_placement(fid: str, b: list[PlaceIn], u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Attach the form to many places in one action; each gets its own attribution code."""
    _on(db, u); f = _own(db, fid, u)
    if not 1 <= len(b) <= 50: raise HTTPException(400, "Add 1 to 50 placements at a time")
    out = []
    for p in b:
        x = LeadPlacement(form_id=f.id, kind=p.kind, ref_id=p.refId, code=secrets.token_urlsafe(9)); db.add(x); out.append(x)
    db.flush(); audit(db, u.handle, "leadform.place", f"{f.id} {len(out)}"); db.commit()
    from .public_site import site_base
    base = site_base(); return [{"id": x.id, "kind": x.kind, "refId": x.ref_id, "code": x.code, "link": f"/f/{x.code}", "url": f"{base}/form/{x.code}" if base else None} for x in out]

def _by_code(db: Session, code: str) -> tuple[LeadPlacement, LeadForm]:
    x = db.scalar(select(LeadPlacement).where(LeadPlacement.code == code, LeadPlacement.active == True))  # noqa: E712
    f = db.get(LeadForm, x.form_id) if x else None
    if not x or not f: raise HTTPException(404, "Form not found")
    if f.status != "active" or (f.expires_at and f.expires_at <= now_ms()): raise HTTPException(410, "This form is closed")
    from .leaving import no_sale
    if no_sale(db, f.owner_id): raise HTTPException(410, "This form is closed")
    if f.target_count and db.scalar(select(func.count()).select_from(LeadResponse).where(LeadResponse.form_id == f.id)) >= f.target_count:
        raise HTTPException(410, "This form has all the responses it needs")
    return x, f

def _viewer(db: Session, authorization: str) -> M.User | None:
    from .routes_config import optional_user
    return optional_user(db, authorization)

@router.get("/f/{code}")
def public_form(code: str, authorization: str = Header(default=""), db: Session = Depends(get_db)):
    """What the respondent sees before answering: who receives it, why, for how long. No install or sign-in needed."""
    u = _viewer(db, authorization); _on(db, u); x, f = _by_code(db, code)
    db.execute(update(LeadPlacement).where(LeadPlacement.id == x.id).values(views=LeadPlacement.views + 1)); db.commit()
    from . import lead_billing as LB
    fee = LB.apply_fee(db, f) or None
    return {**form_json(f, owner=db.get(M.User, f.owner_id)), "placement": x.kind, "applyFeePaise": fee,   # the fee is shown before anyone answers
            **({"myFee": LB.my_fee(db, u.id, f.id)} if fee and u else {})}   # the fee is shown before anyone answers

class AnswerIn(BaseModel):
    values: dict[str, str] = Field(default_factory=dict); consent: bool = False; marketingOptIn: bool = False
    join: bool = False  # #347: separate, unticked-by-default box to join the form's Hush group / Town

def _norm(k: str, v: str) -> str:
    v = (v or "").strip()[:200]
    if k == "email": v = v.lower()
    if k == "phone": v = "".join(ch for ch in v if ch.isdigit())[-10:]
    return v

@router.post("/f/{code}")
def submit(code: str, b: AnswerIn, req: Request, authorization: str = Header(default=""), db: Session = Depends(get_db)):
    u = _viewer(db, authorization); _on(db, u)
    ip = client_ip(req)
    if (r := limiter.hit(f"w:leadform:{'u:' + u.id if u else 'ip:' + ip}", 20, 3600)): _deny(r)
    # Answering shares name, phone and more with a business: only a signed-in person, so 18+ is always asked (vibeloop1, 1 Dec; was open to anybody)
    if not u: raise HTTPException(401, "Sign in to LoopVib to answer this form")
    x, f = _by_code(db, code)
    _adult(u)
    if u and u.id == f.owner_id: raise HTTPException(400, "You can't answer your own form")
    from . import lead_billing as LB
    LB.require_fee_paid(db, f, u)      # applicant fee on: a paid, server-verified fee order first (POST /f/{code}/fee); never for hiring
    if not b.consent: raise HTTPException(400, "Tick the box to share your answers with this recipient")
    ans: dict[str, str] = {}
    for k in f.spec.get("fields", []):
        v = _norm(k, b.values.get(k, ""))
        if not v: raise HTTPException(400, f"Please fill in {k}")
        if k == "email" and ("@" not in v or "." not in v.split("@")[-1]): raise HTTPException(400, "Enter a valid email")
        if k == "phone" and len(v) < 10: raise HTTPException(400, "Enter a valid 10-digit phone number")
        if k == "pin" and not (v.isdigit() and len(v) == 6): raise HTTPException(400, "Enter a 6-digit PIN code")
        ans[k] = v
    for q in f.spec.get("questions", []):
        v = (b.values.get(q["id"]) or "").strip()[:500]
        if q["required"] and not v: raise HTTPException(400, f"Please answer: {q['label']}")
        if v and q["type"] == "choice" and v not in q["options"]: raise HTTPException(400, f"Pick one of the options for: {q['label']}")
        if v and q["type"] == "number" and not v.lstrip("-").replace(".", "", 1).isdigit(): raise HTTPException(400, f"Enter a number for: {q['label']}")
        if v and q["type"] == "yesno" and v not in ("yes", "no"): raise HTTPException(400, f"Answer yes or no: {q['label']}")
        if v: ans[q["id"]] = v
    if u: key = "u:" + u.id
    elif ans.get("email") or ans.get("phone"): key = "c:" + (ans.get("email") or ans.get("phone"))
    else: raise HTTPException(400, "Sign in, or give an email or phone number, so we can avoid duplicates")
    dkey = hashlib.sha256(f"{f.id}:{key}".encode()).hexdigest()
    from . import lead_billing as LB
    LB.precheck(db, f)  # response cap + (billing on) the owner's wallet can pay for this lead
    from .crypto_store import encrypt
    resp = LeadResponse(form_id=f.id, form_version=f.version, placement_id=x.id, user_id=u.id if u else None, dedupe_key=dkey,
                        answers=encrypt(json.dumps(ans)), marketing_opt_in=b.marketingOptIn, purge_at=now_ms() + f.retention_days * DAY)
    try:
        with db.begin_nested(): db.add(resp); db.flush()
    except IntegrityError:
        db.execute(update(LeadPlacement).where(LeadPlacement.id == x.id).values(duplicates=LeadPlacement.duplicates + 1)); db.commit()
        return {"submitted": True, "duplicate": True, "thankYou": f.spec.get("thankYou")}
    LB.charge(db, f, resp)                    # pay per valid lead (idempotent; off by default)
    LB.notify(db, f, resp)                    # Glow + Hush notices and push, no answers in the text
    from .lead_plus import on_new; on_new(db, f, resp, u)      # leadPlus (OFF): next team member, consented Hush welcome
    joined = LB.do_join(db, f, u, b.join)     # consented join, admin cap
    db.commit()
    from .lead_plus import welcome; welcome(db, f, resp, u)      # leadPlus (OFF): consented Hush welcome, after the lead is safe
    owner = db.get(M.User, f.owner_id)
    return {"submitted": True, "id": resp.id, "thankYou": f.spec.get("thankYou"),
            "receipt": {"recipient": owner.name if owner else "", "purpose": f.purpose, "shared": sorted(ans), "keptForDays": f.retention_days,
                        "marketingOptIn": b.marketingOptIn, **({"joined": joined} if joined else {})}}

@router.get("/lead-forms/{fid}/responses")
def responses(fid: str, resp: Response, status: str | None = None, due: bool = False, limit: int = Query(500, ge=1, le=500), before: str | None = Query(None, max_length=80),
              side: Literal["hush", "glow"] | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Owner view (decrypted, audited). Statuses, assignment and export arrive with the inbox (HGV2-14)."""
    from .crypto_store import decrypt
    _on(db, u); f = _own(db, fid, u)
    q = select(LeadResponse).where(LeadResponse.form_id == f.id, LeadResponse.purge_at > now_ms())
    if status: q = q.where(LeadResponse.status == status)
    if side: q = q.where(LeadResponse.placement_id.in_(select(LeadPlacement.id).where(LeadPlacement.form_id == f.id, LeadPlacement.kind.in_(SIDES[side]))))
    from .paging import page
    if due: q = q.where(LeadResponse.id.in_(select(M.KV.key).where(M.KV.ns == FOLLOW, kv_ms("at") <= now_ms())))      # L1547: follow-ups that are due
    rows = page(db, q, LeadResponse.at, LeadResponse.id, limit, before, resp)
    fu = follow_ups(db, [r.id for r in rows])
    places = {p.id: p.kind for p in db.scalars(select(LeadPlacement).where(LeadPlacement.form_id == f.id))}
    audit(db, u.handle, "leadform.read", f"{f.id} {len(rows)}"); db.commit()
    from . import lead_billing as LB; bill = LB.billing_of(db, [r.id for r in rows])   # R67: billed / amount / reason per lead, from the wallet
    seen = revealed(db, u, [r.id for r in rows])      # L1452: contact masked until revealed (features.maskedContact, OFF)
    return [{"id": r.id, "version": r.form_version, "source": places.get(r.placement_id), "answers": masked(json.loads(decrypt(r.answers) or "{}"), seen, r.id), "contactShown": seen is None or r.id in seen,
             "marketingOptIn": r.marketing_opt_in, "status": r.status, "assignee": r.assignee, "note": r.note, "followUpAt": fu.get(r.id), "at": r.at, "billing": bill[r.id]} for r in rows]

def purge_expired(db: Session) -> int:
    """Retention: delete responses past their purge date (called by the background loop)."""
    from sqlalchemy import delete
    n = db.execute(delete(LeadResponse).where(LeadResponse.purge_at <= now_ms())).rowcount
    db.execute(delete(M.KV).where(M.KV.ns == FOLLOW, M.KV.key.not_in(select(LeadResponse.id))))      # a follow-up goes with its answer
    db.execute(delete(M.KV).where(M.KV.ns == REVEAL, M.KV.key.not_in(select(LeadResponse.id))))      # L1452: a reveal goes with its answer
    db.execute(delete(M.KV).where(M.KV.ns == "leadmore", M.KV.key.not_in(select(LeadResponse.id))))      # tags and tasks go with their answer
    db.commit(); return n or 0


# ---------- HGV2-14 lead inbox: funnel, statuses, assignment, notes, export, revoke, dispute ----------
STATUSES = ("new", "assigned", "contacted", "interested", "qualified", "converted", "no_interest", "invalid", "closed", "disputed")   # R169 §2 LeadBridge: the owner's 9, plus disputed
OWNER_SETS = tuple(x for x in STATUSES if x != "disputed")      # disputed is set only by the dispute (POST .../dispute) and left only by staff's decision

@router.get("/lead-forms/{fid}/funnel")
def funnel(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Real counts only: link views, accepted responses, refused duplicates, and responses by status and by placement."""
    _on(db, u); f = _own(db, fid, u)
    pls = db.scalars(select(LeadPlacement).where(LeadPlacement.form_id == f.id)).all()
    by_pl = dict(db.execute(select(LeadResponse.placement_id, func.count()).where(LeadResponse.form_id == f.id).group_by(LeadResponse.placement_id)).all())
    by_st = dict(db.execute(select(LeadResponse.status, func.count()).where(LeadResponse.form_id == f.id).group_by(LeadResponse.status)).all())
    total = sum(by_pl.values())
    return {"views": sum(p.views for p in pls), "responses": total, "duplicates": sum(p.duplicates for p in pls),
            "remaining": max(0, f.target_count - total) if f.target_count else None, "byStatus": {k: by_st.get(k, 0) for k in STATUSES},
            "byPlacement": [{"id": p.id, "kind": p.kind, "refId": p.ref_id, "views": p.views, "responses": by_pl.get(p.id, 0), "duplicates": p.duplicates} for p in pls]}

class TriageIn(BaseModel):
    status: Literal[OWNER_SETS] | None = None  # type: ignore[valid-type]
    assignee: str | None = Field(default=None, max_length=40); note: str | None = Field(default=None, max_length=1000)
    followUpAt: int | None = Field(default=None, ge=0, le=4_102_444_800_000)      # L1547: ms; 0 clears it

def _resp(db: Session, fid: str, rid: str, u: M.User) -> tuple[LeadForm, LeadResponse]:
    f = _own(db, fid, u); r = db.get(LeadResponse, rid)
    if not r or r.form_id != f.id: raise HTTPException(404, "Response not found")
    return f, r

def team(db: Session, owner_id: str) -> set[str]:
    """Who a lead may be given to: the form's owner and the members of the business they own (routes_org workspace). Never anyone else."""
    from . import models_ads as A
    from .routes_org import _org
    adv = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == owner_id).limit(1))
    return {owner_id} | (set(_org(db, adv.id)["members"]) if adv else set())

FOLLOW = "leadFollow"      # L1547: kv leadFollow/<response id> {at, form}: when the business means to get back to them; gone with the answer


def follow_ups(db: Session, ids: list[str]) -> dict[str, int]:
    if not ids: return {}
    return {r.key: int((r.value or {}).get("at") or 0) for r in db.scalars(select(M.KV).where(M.KV.ns == FOLLOW, M.KV.key.in_(ids)))}


def note_parts(note: str | None) -> tuple[str, str]:
    """(the owner's words, the lines of a check: "[dispute] ...", "[staff valid] ...")."""
    m = re.search(r"^\[(dispute|staff (valid|invalid))\] ", note or "", re.M); i = m.start() if m else len(note or "")
    return (note or "")[:i].strip(), (note or "")[i:].strip()

LB_REJECTED = ("no_interest", "invalid")      # lead_billing.REJECTED

@router.patch("/lead-forms/{fid}/responses/{rid}")
def triage(fid: str, rid: str, b: TriageIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); f, r = _resp(db, fid, rid, u)
    r = db.get(LeadResponse, rid, with_for_update=True, populate_existing=True)
    if not r: raise HTTPException(404, "Response not found")
    if b.status and r.status == "disputed": raise HTTPException(409, "Our team is checking this answer: its status changes when they decide")
    was, back = (r.status, r.assignee), False
    if b.assignee is not None:
        who = db.scalar(select(M.User.id).where((M.User.id == b.assignee) | (M.User.handle == b.assignee))) if b.assignee else None
        if b.assignee and (not who or who not in team(db, f.owner_id)): raise HTTPException(404, "Assign it to yourself or someone in your business team")
        if who:
            from .leaving import gone_for
            if gone_for(None, db.get(M.User, who)): raise HTTPException(404, "Assign it to yourself or someone in your business team")      # leaving, suspended or erased: not given leads
        r.assignee = who
        if who and r.status == "new" and not b.status: r.status = "assigned"
    if b.status: r.status = b.status
    if b.status in LB_REJECTED and r.user_id:      # turned down: a paid applicant fee goes back
        from . import lead_billing as LB; back = LB.refund_fee(db, r.user_id, f.id, "the application was turned down") is not None
    if b.note is not None:      # only the owner's words: the lines of a check stay, also when staff decided after the page was opened
        r.note = "\n".join(x for x in (note_parts(b.note)[0], note_parts(r.note)[1]) if x)
    if b.followUpAt is not None:
        k = db.get(M.KV, (FOLLOW, r.id))
        if b.followUpAt == 0:
            if k: db.delete(k)
        else: db.merge(M.KV(ns=FOLLOW, key=r.id, value={"at": b.followUpAt, "form": f.id}))
    from . import lead_more; lead_more.moved(db, f, r, was, back)      # so this step can be undone
    audit(db, u.handle, "leadform.triage", f"{r.id} {r.status}"); db.commit()
    return {"id": r.id, "status": r.status, "assignee": r.assignee, "note": r.note, "followUpAt": (b.followUpAt or None) if b.followUpAt is not None else follow_ups(db, [r.id]).get(r.id)}

@router.delete("/lead-forms/{fid}/responses/{rid}")
def revoke_response(fid: str, rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Owner deletes a response (e.g. the person asked): the data is gone, not hidden."""
    _on(db, u); f, r = _resp(db, fid, rid, u); db.delete(r)
    if (k := db.get(M.KV, (FOLLOW, rid))): db.delete(k)
    if (k := db.get(M.KV, (REVEAL, rid))): db.delete(k)      # L1452
    from . import lead_more; lead_more.gone(db, rid)
    audit(db, u.handle, "leadform.delete_response", rid); db.commit(); return {"deleted": True}

@router.get("/lead-forms/{fid}/export.csv")
def export_csv(fid: str, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """CSV of the form's permitted fields and answers only (no internal ids of respondents). Every export is audited.
    Who may export: the form's owner, or (once the org workspace #292 is on the server) a team member of the owner's
    business whose role grants leads.export (owner/admin/lead_operator), after step-up — via biz_access.require_biz."""
    import csv, io
    from fastapi.responses import Response
    from .crypto_store import decrypt
    _on(db, u); f = _export_form(db, fid, u, req)
    cols = list(f.spec.get("fields", [])) + [q["id"] for q in f.spec.get("questions", [])]
    places = {p.id: p.kind for p in db.scalars(select(LeadPlacement).where(LeadPlacement.form_id == f.id))}
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(["received_ist", "source", "status", "marketing_opt_in", *cols])
    import datetime as dt
    from .csv_safe import row
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30)); n = 0
    seen = revealed(db, u, None, f.id)
    for r in db.scalars(select(LeadResponse).where(LeadResponse.form_id == f.id, LeadResponse.purge_at > now_ms()).order_by(LeadResponse.at)):
        a = masked(json.loads(decrypt(r.answers) or "{}"), seen, r.id)
        # spreadsheet formula injection guard
        w.writerow([dt.datetime.fromtimestamp(r.at / 1000, ist).strftime("%Y-%m-%d %H:%M"), places.get(r.placement_id, ""), r.status, "yes" if r.marketing_opt_in else "no",
                    *row(str(a.get(c, "")) for c in cols)]); n += 1
    from .lead_plus import count_export; count_export(db, u, f.id, n, "csv")      # leadPlus (OFF): daily limit + log
    audit(db, u.handle, "leadform.export", f"{f.id} {n}"); db.commit()
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{f.id}.csv"'})

class DisputeIn(BaseModel): reason: str = Field(min_length=5, max_length=500)

@router.post("/lead-forms/{fid}/responses/{rid}/dispute")
def dispute(fid: str, rid: str, b: DisputeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Owner flags an invalid or duplicate response for staff review (matters once paid lead allowances exist)."""
    _on(db, u); f, r = _resp(db, fid, rid, u); r.status = "disputed"; r.dispute = b.reason.strip(); r.note = (r.note + f"\n[dispute] {b.reason.strip()}").strip()
    audit(db, u.handle, "leadform.dispute", f"{r.id} {b.reason[:80]}"); db.commit(); return {"id": r.id, "status": r.status}


# HGV2-31 (#182): lead forms are reportable in the one Speak Up queue (registry from vibeloop3's #386).
# Guarded so this module works whichever of the two PRs merges first.
# ---- staff review of lead forms (R114, features.leadFormReview) ----
from .perms import perm  # noqa: E402
REVIEWER = perm("moderation")

@router.get("/admin/lead-forms/review")
def review_queue(after: str | None = Query(None, max_length=80), limit: int = Query(50, ge=1, le=200), a: M.User = Depends(REVIEWER), db: Session = Depends(get_db)):
    """Held forms, oldest first; pass `next` back as `after`."""
    q = select(LeadForm).where(LeadForm.status == "held")
    from .paging import oldest
    rows, nxt = oldest(db, q, LeadForm.at, LeadForm.id, limit, after)
    owners = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({f.owner_id for f in rows})))} if rows else {}
    return {"items": [{**form_json(f), "seen": f.version, "owner": {"id": f.owner_id, "handle": getattr(owners.get(f.owner_id), "handle", None)}, "at": f.at} for f in rows],
            "next": nxt}

class ReviewIn(BaseModel):
    action: Literal["approve", "refuse"]; reason: str = Field(default="", max_length=300)
    seen: int = Field(ge=1)   # the version staff read in the queue; an edit since then → 409

@router.post("/admin/lead-forms/{fid}/review")
def review_form(fid: str, b: ReviewIn, a: M.User = Depends(REVIEWER), db: Session = Depends(get_db)):
    f = db.scalar(select(LeadForm).where(LeadForm.id == fid).with_for_update())
    if not f: raise HTTPException(404, "Form not found")
    if f.status != "held": raise HTTPException(409, f"Only a form waiting for review can be decided (this one is {f.status})")
    if b.action == "refuse" and not b.reason.strip(): raise HTTPException(400, "Tell the owner why")
    if b.seen != f.version: raise HTTPException(409, "The form changed, reload")
    f.status = "active" if b.action == "approve" else "refused"
    if f.status == "active":
        from . import lead_billing as LB; LB.go_live(db, f)   # chargeWhen before/both: no deposit, no going live
    f.spec = {**(f.spec or {}), "review": {"reason": b.reason.strip()[:300] if b.action == "refuse" else None, "at": now_ms()}}   # no staff name to the owner
    db.add(M.Notice(user_id=f.owner_id, kind="business", title=f"Lead form {'approved' if b.action == 'approve' else 'not approved'}: {f.name}",
                    body=b.reason.strip()[:300], route="Business"))
    audit(db, a.handle, f"leadform.{b.action}", f"{f.id} {b.reason.strip()[:120]}"); db.commit(); return form_json(f)

def _report_info(db: Session, fid: str):
    f = db.get(LeadForm, fid)
    return {"label": f"Lead form: {f.name}", "userId": f.owner_id, "purpose": f.purpose} if f else None

def _report_visible(db: Session, u: M.User, fid: str) -> bool:
    """IDOR guard: only a form the reporter could actually open (live, or their own) can be reported."""
    f = db.get(LeadForm, fid)
    return bool(f) and (f.owner_id == u.id or (f.status == "active" and not (f.expires_at and f.expires_at <= now_ms())))

def _report_remove(db: Session, fid: str):
    f = db.get(LeadForm, fid)
    if not f: return None
    f.status = "closed"
    from . import lead_billing as LB; LB.refund_deposit(db, f)
    return f"closed lead_form:{fid}"

try:
    from .routes_speakup import register_target
    register_target("lead_form", info=_report_info, visible=_report_visible, remove=_report_remove)
except ImportError:
    pass


# ---------- #347: Excel + PDF exports (same permitted columns, same audit, same formula guard as the CSV) ----------
def _export_table(db: Session, f: LeadForm, u: M.User | None = None) -> tuple[list[str], list[list[str]]]:
    import datetime as dt
    from .crypto_store import decrypt
    cols = list(f.spec.get("fields", [])) + [q["id"] for q in f.spec.get("questions", [])]
    places = {p.id: p.kind for p in db.scalars(select(LeadPlacement).where(LeadPlacement.form_id == f.id))}
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30)); rows = []
    seen = revealed(db, u or db.get(M.User, f.owner_id), None, f.id)
    for r in db.scalars(select(LeadResponse).where(LeadResponse.form_id == f.id, LeadResponse.purge_at > now_ms()).order_by(LeadResponse.at)):
        a = masked(json.loads(decrypt(r.answers) or "{}"), seen, r.id)
        rows.append([dt.datetime.fromtimestamp(r.at / 1000, ist).strftime("%Y-%m-%d %H:%M"), places.get(r.placement_id, ""), r.status, "yes" if r.marketing_opt_in else "no",
                     *[("'" + v if (v := str(a.get(c, "")))[:1] in ("=", "+", "-", "@") else v) for c in cols]])
    return ["received_ist", "source", "status", "marketing_opt_in", *cols], rows

@router.get("/lead-forms/{fid}/export.{fmt}")
def export_file(fid: str, fmt: Literal["xlsx", "pdf"], req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from fastapi.responses import Response
    from . import lead_billing as LB
    _on(db, u); f = _export_form(db, fid, u, req)
    header, rows = _export_table(db, f, u)
    from .lead_plus import count_export; count_export(db, u, f.id, len(rows), fmt)
    data, mime = LB.export_bytes(fmt, f"{f.name} · leads", header, rows)
    audit(db, u.handle, "leadform.export", f"{f.id} {len(rows)} {fmt}"); db.commit()
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{f.id}.{fmt}"'})


# ---------- L1452 masked contact: phone and email stay masked in the inbox and every export until someone with the inbox right
# reveals one lead, which is audited and kept (kv leadReveal/<response id> {by, at}; gone with the answer). The respondent's consent is
# the form's own explicit consent; a lead that is invalid or withdrawn is never revealed. features.maskedContact (OFF = as before). ----------
from .config_resolver import BASE  # noqa: E402
from .feature_registry import META  # noqa: E402
BASE["features"].setdefault("maskedContact", False); META["maskedContact"] = ("glow", "vibeloop9", "privacy", [])
REVEAL = "leadReveal"
CONTACT = ("phone", "email")


def _mask(k: str, v) -> str:
    v = str(v or "")
    if not v: return v
    if k == "email" and "@" in v:
        name, dom = v.split("@", 1); return (name[:1] + "•••@" + dom) if name else "•••@" + dom
    digits = [c for c in v if c.isdigit()]
    return "••••••" + "".join(digits[-4:]) if len(digits) >= 4 else "••••"


def masked(a: dict, seen: set | None, rid: str) -> dict:
    if seen is None or rid in seen: return a
    return {k: (_mask(k, v) if k in CONTACT else v) for k, v in a.items()}


def revealed(db: Session, u: M.User | None, rids: list[str] | None, fid: str | None = None) -> set | None:
    """None = masking is off for this person (show everything, as before); else the response ids already revealed."""
    from .realtime import feature
    if u is None or not feature(db, u, "maskedContact"): return None
    q = select(M.KV.key).where(M.KV.ns == REVEAL)
    q = q.where(M.KV.key.in_(rids)) if rids is not None else q.where(M.KV.key.in_(select(LeadResponse.id).where(LeadResponse.form_id == fid)))
    return set(db.scalars(q))


@router.post("/lead-forms/{fid}/responses/{rid}/reveal")
def reveal(fid: str, rid: str, u: M.User = Depends(write_limit("lead_reveal")), db: Session = Depends(get_db)):
    from .crypto_store import decrypt
    _on(db, u); f = _own(db, fid, u)
    from .realtime import feature
    if not feature(db, u, "maskedContact"): raise HTTPException(404, "Not available")
    r = db.get(LeadResponse, rid)
    if not r or r.form_id != f.id or r.purge_at <= now_ms(): raise HTTPException(404, "Not found")
    if r.status in ("invalid", "withdrawn"): raise HTTPException(409, "This person's answer can't be revealed")
    if not db.get(M.KV, (REVEAL, rid)):
        db.add(M.KV(ns=REVEAL, key=rid, value={"by": u.id, "at": now_ms(), "form": f.id}))
    audit(db, u.handle, "leadform.reveal", f"{f.id} {rid}"); db.commit()
    a = json.loads(decrypt(r.answers) or "{}")
    return {"id": rid, "contact": {k: a.get(k) for k in CONTACT if a.get(k)}}


@router.get("/admin/leads/reveals")
def reveal_log(limit: int = Query(100, ge=1, le=500), a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    """L1452 for staff: whether masking is on (base switch) and who showed which lead's contact, newest first. Never the contact itself."""
    rows = sorted(db.scalars(select(M.KV).where(M.KV.ns == REVEAL).limit(5000)), key=lambda r: -int((r.value or {}).get("at") or 0))[:limit]
    ids = {(r.value or {}).get("by") for r in rows} - {None}
    who = {x.id: x.handle for x in db.scalars(select(M.User).where(M.User.id.in_(ids)))} if ids else {}
    forms = {(r.value or {}).get("form") for r in rows} - {None}
    names = {f.id: f.name for f in db.scalars(select(LeadForm).where(LeadForm.id.in_(forms)))} if forms else {}
    from .config_resolver import layers, deep_merge
    base = deep_merge({"features": dict(BASE["features"])}, layers(db).get("base") or {})   # the code default plus the admin's base layer
    return {"on": (base.get("features") or {}).get("maskedContact") is True,
            "items": [{"response": r.key, "form": (r.value or {}).get("form"), "formName": names.get((r.value or {}).get("form")),
                       "by": who.get((r.value or {}).get("by")), "at": (r.value or {}).get("at")} for r in rows]}
