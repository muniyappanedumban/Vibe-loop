"""Owner, 12 Dec: a genuine proof opens the account by itself; anything else waits or is asked again (features.trustAutoDecide, OFF).

Runs when a document is added. Three outcomes, never a guess:
  accepted  only when the verification provider says the document is genuine AND matches the details given (trust_providers.verify).
            The provider is a stub until the owner picks a paid one, so today nothing is accepted automatically.
  reupload  the number fails its own check digit (GSTIN) or shape rule (PAN holder type): the person is told why and can add it again.
  added     everything else stays for staff, including a number another account already uses (possible misuse, never auto-refused).
Free checks only: nothing here calls the network or a paid service."""
import re
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M

_CS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_ok(g: str) -> bool:
    """GSTIN check digit (the 15th character), the published mod-36 rule."""
    if not re.fullmatch(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]", g): return False
    s = 0
    for i, ch in enumerate(g[:14]):
        p = _CS.index(ch) * (2 if i % 2 else 1); s += p // 36 + p % 36
    return _CS[(36 - s % 36) % 36] == g[14]


def pan_ok(p: str) -> bool:
    return bool(re.fullmatch(r"[A-Z]{3}[PCHFATBLJG][A-Z]\d{4}[A-Z]", p))   # 4th letter: the holder type (person, company, firm, ...)


def decide(db: Session, u: M.User, d, number: str | None, fields: dict) -> None:
    from .realtime import feature
    if feature(db, u, "trustAutoDecide") is not True: return
    why = None
    if d.kind == "gstin" and number and not gstin_ok(number): why = "This GSTIN's last character doesn't match its check digit. Check the number and add it again."
    if d.kind == "pan" and number and not pan_ok(number): why = "This PAN's 4th letter isn't a valid holder type. Check the number and add it again."
    if why:
        d.status, d.reason = "reupload", why
        db.add(M.Notice(user_id=u.id, kind="account", title="Please upload the document again", body=why, route="Badges")); return
    from .trust_models import TrustDoc
    if d.number_bidx and db.scalar(select(TrustDoc.id).where(TrustDoc.number_bidx == d.number_bidx, TrustDoc.user_id != u.id,
                                                          TrustDoc.status.in_(("added", "in_review", "accepted"))).limit(1)):
        d.reason = "Same number on another account: staff check"; return
    from .trust_providers import verify
    r = verify(d.kind, number, fields)
    if r.get("result") == "genuine" and r.get("match") is True:
        d.status, d.decided_at, d.reason = "accepted", M.now_ms(), "Checked automatically by the verification provider"
        db.add(M.Notice(user_id=u.id, kind="account", title="Document accepted", body="Your document was checked and accepted.", route="Badges"))
    elif r.get("result") == "mismatch":
        d.status, d.reason = "reupload", "The details don't match the official record. Check them and add the document again."
        db.add(M.Notice(user_id=u.id, kind="account", title="Please upload the document again", body=d.reason, route="Badges"))
