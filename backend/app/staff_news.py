"""Notices for staff that are not a fault: new accounts, papers that wait, papers that end soon, failed sign-ins, and server errors. Extends alert_sink/watch: same row (ops/alertsink), same loop, same mail server.
Each one has its own two switches (a notice in the app, an email to the owner), all OFF. Numbers only: no names, no contact details. Once a day for each kind and way, only when there is something.
  GET/PUT /admin/ops/alert-sink   "news": {kind: {"app": bool, "mail": bool}}"""
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .kvutil import kv_put

DAY = 86_400_000
FAILED = ("password_wrong", "mfa_failed", "password_guessing", "suspicious_sign_in")      # what counts as a failed or odd sign-in of an account
# kind -> (title, page of the admin, who is told: the owner, and staff with one of these rights)
KINDS = {"accounts": ("New accounts", "People", ("users.read",)), "papers": ("Papers are waiting", "Papers", ("trust_docs.read", "finance.write", "shop_stores.write", "shop_drivers.write")),
         "ending": ("Papers end soon", "Papers", ("trust_docs.read", "shop_stores.write", "shop_drivers.write")), "signins": ("Failed sign-ins", "People", ("security.read",)), "errors": ("Server errors", "Vitals", ("ops.read",))}
ENDING_DAYS = 30


def chosen(s: dict) -> dict:
    have = s.get("news") if isinstance(s.get("news"), dict) else {}
    return {k: {w: (have.get(k) or {}).get(w) is True for w in ("app", "mail")} for k in KINDS}

def merged(s: dict, v) -> dict:
    """What the admin sent, put over what was there. Only known kinds, only true/false."""
    if not isinstance(v, dict) or any(k not in KINDS or not isinstance(x, dict) or any(w not in ("app", "mail") or not isinstance(on, bool) for w, on in x.items()) for k, x in v.items()):
        raise HTTPException(400, "news: {kind: {app, mail}} with true or false; kinds: " + ", ".join(KINDS))
    return {k: {**x, **v.get(k, {})} for k, x in chosen(s).items()}

def failed_tries(db: Session, ids: list[str], since: int) -> dict[str, int]:
    E = M.SecurityEvent; return dict(db.execute(select(E.user_id, func.count()).where(E.user_id.in_(ids or [""]), E.at > since, E.kind.in_(FAILED)).group_by(E.user_id)).all())


def found(db: Session, kind: str, since: int) -> str:
    """One line with numbers, or "" when there is nothing to say."""
    n = lambda m, *w: db.scalar(select(func.count()).select_from(m).where(*w)) or 0      # noqa: E731
    if kind == "accounts": c = n(M.User, M.User.created_at > since); return f"{c} new since the last notice" if c else ""
    if kind == "signins":
        E = M.SecurityEvent; c, who = db.execute(select(func.count(), func.count(func.distinct(E.user_id))).where(E.at > since, E.kind.in_(FAILED))).one(); return f"{c} at {who} accounts since the last notice" if c else ""
    if kind == "errors":
        from .observability import _series
        c = sum(r.get("e5", 0) for r in _series(60)); return f"{c} in the last hour" if c else ""
    from .models_shop import ShopStore
    from .models_shop_drivers import ShopDriver
    from .payouts import CreatorKyc
    from .trust_models import TrustCheck, TrustDoc
    if kind == "papers": parts = (("ID checks", n(TrustCheck, TrustCheck.status == "in_review")), ("payout details", n(CreatorKyc, CreatorKyc.status == "pending")), ("stores", n(ShopStore, ShopStore.state == "waiting")), ("delivery people", n(ShopDriver, ShopDriver.state == "waiting")))
    else: now = M.now_ms(); parts = ((f"papers in the next {ENDING_DAYS} days", n(TrustDoc, TrustDoc.status == "accepted", TrustDoc.valid_until > now, TrustDoc.valid_until <= now + ENDING_DAYS * DAY)),)
    return ", ".join(f"{c} {name}" for name, c in parts if c)


def tell(db: Session, s: dict) -> None:
    """From the alert loop. An email that did not go out is tried again in the next round."""
    from . import watch as W
    from .perms import STAFF_ROLES, user_perms
    on = chosen(s)
    if not any(w for x in on.values() for w in x.values()): return
    row = db.get(M.KV, ("ops", "news_told")); told = dict((row.value if row else None) or {}); now = M.now_ms(); staff = None; post = []
    for kind, (title, page, rights) in KINDS.items():
        for way in ("app", "mail"):
            last = int(told.get(f"{way}:{kind}") or 0)
            if not on[kind][way] or last > now - DAY or not (line := found(db, kind, max(last, now - 7 * DAY) if last else now - DAY)): continue
            if staff is None: staff = [(u, user_perms(db, u)) for u in db.scalars(select(M.User).where(M.User.role.in_({"owner", *STAFF_ROLES}), M.User.suspended == False).order_by(M.User.id).limit(500))]      # noqa: E712
            if way == "mail": post.append({"key": kind, "title": title, "detail": f"{line}. Admin page: {page}"}); continue
            for u, can in staff:
                if u.role == "owner" or can & set(rights): db.add(M.Notice(user_id=u.id, kind="system", title=title, body=f"{line}. Open the admin, {page}.", route="Notifications"))
            told[f"app:{kind}"] = now
    kv_put(db, "ops", "news_told", told); to = [u.email for u, _ in staff or () if u.role == "owner" and u.email]; db.commit()
    if post and to and W.mail(db, to, post): kv_put(db, "ops", "news_told", {**told, **{f"mail:{a['key']}": now for a in post}}); db.commit()
