"""R111a (owner via vibeloop1, 2 Dec 2026): the registered business name shown on the legal, contact and grievance pages (and, for the
money lane, on GST invoices) comes from ONE admin setting, legal.businessName, default "LoopVib". The owner sets the true registered
name here without a code change. Stored in KV ("legal", "settings"); every change is audited.
  GET /public/legal            anyone: {businessName}  (the public website reads it; no personal data)
  GET /admin/legal             config.read
  PUT /admin/legal             finance.write {businessName}; a SECOND person approves it (maker-checker, always, like the money
                               switches; vibeloop1 decision): the change is a 202 request until another finance staff member approves.
Past invoices keep the name they were issued with (they store their own seller block; money lane)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit
from .ratelimit import ip_limit
from .cache import cache

router = APIRouter(tags=["legal"])
DEFAULT = {"businessName": "LoopVib"}


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("legal", "settings")); return {**DEFAULT, **((r.value if r else None) or {})}


def business_name(db: Session) -> str:
    return settings(db)["businessName"]


CACHE_KEY, CACHE_SEC = "legal:public", 60


@router.get("/public/legal", dependencies=[Depends(ip_limit("public_legal"))])
def public_legal(db: Session = Depends(get_db)):
    return {"businessName": cache.get_or_set(CACHE_KEY, CACHE_SEC, lambda: business_name(db))}   # per-IP limit + 60 s cache (vibeloop2 LOW)


@router.get("/admin/legal")
def admin_get(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    return settings(db)


class LegalIn(BaseModel):
    businessName: str = Field(min_length=2, max_length=120)


@router.put("/admin/legal")
def admin_put(b: LegalIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    name = " ".join(b.businessName.split())
    if len(name) < 2 or any(c in name for c in "<>{}"): raise HTTPException(400, "Business name: 2–120 characters, plain text")
    from . import makerchecker as MC
    if (g := MC.gate(db, a, "tax", "legal.settings", {"businessName": name}, 0, f"registered business name -> {name}", always=True)): return g
    return _apply(db, a, name)


def _lock(db: Session):
    """Both writers of this row (the name approval and PUT /admin/company) lock it first, so one can't undo the other."""
    db.get(M.KV, ("legal", "settings"), with_for_update=True, populate_existing=True)


def _apply(db: Session, a: M.User, name: str) -> dict:
    _lock(db)
    before = business_name(db)
    db.merge(M.KV(ns="legal", key="settings", value={**settings(db), "businessName": name}))
    audit(db, a.handle, "legal.businessName", f"{before} -> {name}"); db.commit(); cache.delete(CACHE_KEY, "legal:company")   # the site sees a change at once
    return settings(db)


def _register():
    from . import makerchecker as MC
    MC.register("legal.settings")(lambda db, p, ap: _apply(db, ap, p["businessName"]))
    MC.LOOK["legal.settings"] = "Legal settings: is the registered business name the one asked for?"
_register()


# ---------- vl5tab (owner, 5 Dec 2026): company & legal details, in the SAME KV record ("legal", "settings") ----------
# "Your grievance officer's details, GSTIN, business name and refund policy text: I will give later; set an admin panel section."
# registeredBusinessName IS businessName above (changed only through PUT /admin/legal, with its second-person approval).
# GSTIN / state / GST legal name stay in gst.py (KV money/gst, Admin > GST & invoices); nothing about GST is stored here.
#   GET /legal/company   anyone: the public fields only (PUBLIC below); never the phone, CIN-less internals or nodal contact
#   GET /admin/company   config.read: everything
#   PUT /admin/company   finance.write: every field except the business name; audited with before/after
import json as _json, re as _re, time as _time

COURT_CITY = "Dharmapuri, Tamil Nadu"   # the court city legal_drafts has always named
COMPANY_DEFAULT = {"brandName": "LoopVib", "registeredAddress": "", "cin": "",
                   "grievanceOfficer": {"name": "", "email": "", "phone": "", "postalAddress": "", "phonePublic": False},
                   "nodalContact": "", "supportEmail": "", "complaintAckHours": 24, "complaintResolveDays": 15,
                   "courtCity": COURT_CITY, "refundPolicyText": "", "refundPolicyUpdatedAt": None}
EMAIL = _re.compile(r"^[^@\s<>]+@[^@\s<>]+\.[A-Za-z]{2,}$")
COMPANY_CACHE = "legal:company"


def company(db: Session) -> dict:
    s = settings(db); out = {k: s.get(k, v) for k, v in COMPANY_DEFAULT.items()}
    out["grievanceOfficer"] = {**COMPANY_DEFAULT["grievanceOfficer"], **(s.get("grievanceOfficer") or {})}
    out["registeredBusinessName"] = s["businessName"]
    return out


SUPPORT_EMAIL = "support@dendo.store"      # shown until Admin > Company & legal says another

def support_email(db: Session) -> str: return (company(db)["supportEmail"] or "").strip() or SUPPORT_EMAIL

def with_support(db: Session, v):
    """A saved text (or a list of contacts) that names the built-in address, with the address of today."""
    to = support_email(db)
    if to == SUPPORT_EMAIL: return v
    if isinstance(v, str): return v.replace(SUPPORT_EMAIL, to)
    if isinstance(v, list): return [with_support(db, x) for x in v]
    return {k: with_support(db, x) for k, x in v.items()} if isinstance(v, dict) else v


def public_company(c: dict) -> dict:
    g = c["grievanceOfficer"]
    return {"registeredBusinessName": c["registeredBusinessName"], "brandName": c["brandName"],
            "grievanceOfficer": {"name": g["name"], "email": g["email"], "postalAddress": g["postalAddress"], **({"phone": g["phone"]} if g["phonePublic"] and g["phone"] else {})},
            "supportEmail": c["supportEmail"], "complaintAckHours": c["complaintAckHours"], "complaintResolveDays": c["complaintResolveDays"],
            "courtCity": c["courtCity"], "refundPolicyText": c["refundPolicyText"], "refundPolicyUpdatedAt": c["refundPolicyUpdatedAt"]}


@router.get("/legal/company", dependencies=[Depends(ip_limit("public_legal"))])
def legal_company(db: Session = Depends(get_db)):
    return cache.get_or_set(COMPANY_CACHE, CACHE_SEC, lambda: public_company(company(db)))


@router.get("/admin/company")
def admin_company(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    return company(db)


def _plain(v: str, n: int) -> str:
    v = " ".join((v or "").split())
    if len(v) > n or any(c in v for c in "<>{}"): raise HTTPException(422, f"Plain text, at most {n} characters")
    return v


class OfficerIn(BaseModel):
    name: str = Field(default="", max_length=120); email: str = Field(default="", max_length=200)
    phone: str = Field(default="", max_length=30); postalAddress: str = Field(default="", max_length=400); phonePublic: bool = False


class CompanyIn(BaseModel):
    brandName: str = Field(default="LoopVib", min_length=2, max_length=60); registeredAddress: str = Field(default="", max_length=400)
    cin: str = Field(default="", max_length=30); grievanceOfficer: OfficerIn = OfficerIn(); nodalContact: str = Field(default="", max_length=300)
    supportEmail: str = Field(default="", max_length=200); complaintAckHours: int = Field(default=24, ge=1, le=72)
    complaintResolveDays: int = Field(default=15, ge=1, le=30); courtCity: str = Field(default=COURT_CITY, min_length=2, max_length=80)
    refundPolicyText: str = Field(default="", max_length=20000)


@router.put("/admin/company")
def admin_company_put(b: CompanyIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    g = b.grievanceOfficer
    for label, e in (("Grievance Officer email", g.email), ("Support email", b.supportEmail)):
        if e.strip() and not EMAIL.match(e.strip()): raise HTTPException(422, f"{label} is not a valid email")
    if g.phone.strip() and not _re.fullmatch(r"\+?[\d\s\-()]{6,20}", g.phone.strip()): raise HTTPException(422, "Phone: digits, spaces, + - ( ) only")
    if b.cin.strip() and not _re.fullmatch(r"[A-Z0-9]{21}", b.cin.strip().upper()): raise HTTPException(422, "CIN is 21 letters and digits")
    _lock(db); before = company(db)
    new = {"brandName": _plain(b.brandName, 60), "registeredAddress": _plain(b.registeredAddress, 400), "cin": b.cin.strip().upper(),
           "grievanceOfficer": {"name": _plain(g.name, 120), "email": g.email.strip(), "phone": g.phone.strip(), "postalAddress": _plain(g.postalAddress, 400), "phonePublic": g.phonePublic},
           "nodalContact": _plain(b.nodalContact, 300), "supportEmail": b.supportEmail.strip(), "complaintAckHours": b.complaintAckHours,
           "complaintResolveDays": b.complaintResolveDays, "courtCity": _plain(b.courtCity, 80), "refundPolicyText": b.refundPolicyText.replace("\r\n", "\n").strip(),
           "refundPolicyUpdatedAt": before["refundPolicyUpdatedAt"]}
    if new["refundPolicyText"] != before["refundPolicyText"]: new["refundPolicyUpdatedAt"] = int(_time.time() * 1000)
    changed = {k: {"before": before[k], "after": v} for k, v in new.items() if before.get(k) != v}
    db.merge(M.KV(ns="legal", key="settings", value={**settings(db), **new}))
    for k in ("refundPolicyText",):   # long text: the audit keeps lengths, not the whole policy twice
        if k in changed: changed[k] = {"before": f"{len(before[k])} chars", "after": f"{len(new[k])} chars"}
    audit(db, a.handle, "legal.company", _json.dumps(changed, ensure_ascii=False)[:8000] if changed else "no change"); db.commit()
    cache.delete(COMPANY_CACHE)
    return company(db)


# ---------- The company's own account (owner, 16 Dec 13:45): every amount LoopVib earns goes here and nowhere else, never to a person ----------
#   GET /admin/company/account   finance.read: the name, bank and last 4 digits; never the whole number
#   PUT /admin/company/account   finance.write: a SECOND person approves, always; the name must be the registered business name; the owner is told when it is asked and when it is done
# account_number(db) is for the code that books or sends our income. A changed business name makes the account wait until it is entered again.
ACCOUNT = ("legal", "account")
def _same(a: str, b: str) -> bool:
    k = lambda v: _re.sub(r"[^a-z0-9]", "", _re.sub(r"\b(private|pvt)\b\.?", "pvt", _re.sub(r"\b(limited|ltd)\b\.?", "ltd", v.lower())))      # noqa: E731
    return bool(k(a)) and k(a) == k(b)

def company_account(db: Session) -> dict | None:
    r = db.get(M.KV, ACCOUNT, populate_existing=True); v = r.value if r and isinstance(r.value, dict) else None
    return {**{k: v.get(k) for k in ("holder", "bank", "last4", "ifsc", "by", "approvedBy", "at")}, "matches": _same(v["holder"], business_name(db))} if v else None

def account_number(db: Session) -> str | None:
    """The whole number, or None while there is none or its name is no longer the company's."""
    from .crypto_store import decrypt
    c = company_account(db); return decrypt(db.get(M.KV, ACCOUNT).value["number"]) if c and c["matches"] else None

def _tell_owner(db: Session, title: str, body: str) -> None:
    from sqlalchemy import select
    for uid in db.scalars(select(M.User.id).where(M.User.role == "owner")): db.add(M.Notice(user_id=uid, kind="security", title=title, body=body[:300], route="Notifications"))

class AccountIn(BaseModel):
    holder: str = Field(min_length=2, max_length=120); bank: str = Field(min_length=2, max_length=80); number: str = Field(min_length=9, max_length=24)
    again: str = Field(max_length=24); ifsc: str = Field(max_length=11); reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/company/account")
def get_account(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)): return {"account": company_account(db), "name": business_name(db)}

@router.put("/admin/company/account")
def put_account(b: AccountIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    from .crypto_store import encrypt
    num, ifsc, holder, bank, name = _re.sub(r"\s", "", b.number), b.ifsc.strip().upper(), _plain(b.holder, 120), _plain(b.bank, 80), business_name(db)
    if _same(name, DEFAULT["businessName"]): raise HTTPException(409, "Enter the registered business name first, in Business name & documents")
    if not _same(holder, name): raise HTTPException(422, f"The account must be in the company's name: {name}")
    if not _re.fullmatch(r"\d{9,18}", num): raise HTTPException(422, "Account number: 9 to 18 digits")
    if num != _re.sub(r"\s", "", b.again): raise HTTPException(422, "The two account numbers are not the same")
    if not _re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", ifsc): raise HTTPException(422, "IFSC: 4 letters, a zero and 6 more")
    from .company_account import a_persons
    if a_persons(db, num): raise HTTPException(422, "A member gets their own earnings on this account. Use the company's own account")
    words = f"{bank}, account ending {num[-4:]}"; _tell_owner(db, "Company account: a change was asked", f"{a.handle} asks for {words}. Another person must approve it. Not expected? Reject it in Approvals.")
    return MC.gate(db, a, "tax", "legal.account", {"holder": holder, "bank": bank, "number": encrypt(num), "last4": num[-4:], "ifsc": ifsc, "by": a.handle}, 0, f"company account -> {words}: {b.reason.strip()}", always=True)

def _apply_account(db: Session, ap: M.User, p: dict) -> dict:
    if not _same(p["holder"], business_name(db)): raise HTTPException(409, "The company's name changed since this was asked. Enter the account again")
    from .company_account import a_persons
    from .crypto_store import decrypt
    if a_persons(db, decrypt(p["number"])): raise HTTPException(409, "A member now gets their own earnings on this account")
    db.merge(M.KV(ns=ACCOUNT[0], key=ACCOUNT[1], value={**{k: p[k] for k in ("holder", "bank", "number", "last4", "ifsc", "by")}, "approvedBy": ap.handle, "at": M.now_ms()}))
    audit(db, ap.handle, "legal.account", f"{p['bank']} ending {p['last4']}, asked by {p['by']}"); _tell_owner(db, "Company account changed", f"{p['bank']}, account ending {p['last4']}. Asked by {p['by']}, approved by {ap.handle}."); db.commit()
    return {"account": company_account(db)}

def _register_account():
    from . import makerchecker as MC
    MC.register("legal.account")(lambda db, p, ap: _apply_account(db, ap, p))
    MC.LOOK["legal.account"] = "Company account: is it the company's own account, and did the owner ask for it?"
_register_account()
