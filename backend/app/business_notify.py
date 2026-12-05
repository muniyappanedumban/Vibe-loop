"""R169 section 11 (vibeloop7): business notifications with consent, on the existing Notice rows + push (no second store).

biz_update  a verified business posted a Buzz update (news, offer, event): its followers who said yes are told.
            Switch features.bizNotifyUpdates (OFF). Consent: settings.activity.biz_update must be true (marketing starts off).
            Never to under-18s, blocked either way, suspended people or the business's own people; at most one a day per business per person.
biz_reply   a business replied to your enquiry. Switch features.bizNotifyReply (OFF; when off the older in-app "system" notice stays).
            The person turns it off in the same notification types list.
Push then goes through push._send: quiet hours, pause, hourly budget, per-category and per-type switches all apply.
No SMS, no email."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("bizNotifyUpdates", False); META["bizNotifyUpdates"] = ("business", "vibeloop7", "normal", [])
BASE["features"].setdefault("bizNotifyReply", False); META["bizNotifyReply"] = ("business", "vibeloop7", "normal", [])
CONSENT = {"biz_update"}      # marketing: on only when the person said yes
DAY = 86_400_000
ROUTE = "CompanyPage"     # the app screen, params {id}
MAX_FOLLOWERS = 5000          # one update tells at most this many


def _on(db: Session, u: M.User | None, key: str) -> bool:
    from .realtime import feature
    return feature(db, u, key) is True


def consented(u: M.User, kind: str) -> bool:
    v = ((u.settings or {}).get("activity") or {}).get(kind)
    return v is True if kind in CONSENT else v is not False


def update_posted(db: Session, author: M.User, adv, v: dict) -> int:
    """Called after a Buzz update is written. Adds Notices; the after-commit hook pushes them."""
    if not _on(db, author, "bizNotifyUpdates"): return 0
    from .adult import is_minor
    from .v2common import blocked_between
    from .routes_org import _org
    staff = {adv.owner_id, *(_org(db, adv.id).get("members") or {})}
    fids = list(db.scalars(select(M.Edge.user_id).where(M.Edge.kind == "bizfollow", M.Edge.target == adv.id).limit(MAX_FOLLOWERS)))
    since, n = M.now_ms() - DAY, 0
    for fid in fids:
        if fid in staff: continue
        t = db.get(M.User, fid)
        if not t or t.suspended or is_minor(t) or not consented(t, "biz_update"): continue
        if blocked_between(db, adv.owner_id, fid) or blocked_between(db, author.id, fid): continue
        if db.scalar(select(M.Notice.id).where(M.Notice.user_id == fid, M.Notice.kind == "biz_update", M.Notice.at > since,
                                               M.Notice.params["orgId"].as_string() == adv.id).limit(1)): continue   # one a day per business
        db.add(M.Notice(user_id=fid, module="social", kind="biz_update", title=f"{adv.business_name}: {v.get('kind', 'news')}"[:200],
                        body=(v.get("text") or "")[:300], route=ROUTE, params={"id": adv.id, "orgId": adv.id, "updateId": v["id"]}))
        n += 1
    return n


def enquiry_replied(db: Session, adv, to_id: str, subject: str) -> bool:
    """True when this module told the person (else the caller keeps its older notice)."""
    t = db.get(M.User, to_id)
    if not t or not _on(db, t, "bizNotifyReply"): return False
    from .v2common import blocked_between
    if t.suspended or blocked_between(db, adv.owner_id, to_id) or not consented(t, "biz_reply"): return True   # handled: nothing is sent
    db.add(M.Notice(user_id=to_id, module="social", kind="biz_reply", title=f"{adv.business_name} replied to your enquiry"[:200],
                    body=subject[:120], route=ROUTE, params={"id": adv.id, "orgId": adv.id}))
    return True
