"""What staff approved is what runs (R114 port of bce0d2042, made smaller). A campaign's own fields change only as a draft; the post it shows and the name it runs under change elsewhere, in a dozen ways.
So nobody's way is asked: at the approval a fingerprint is kept (KV ad_seen/<campaign>: {hash}), and it is compared with each ad about to be shown. Another one: not shown, nothing charged, back to the reviewers.
Approved before this was kept: what stands there at its next showing counts as seen."""
import hashlib, json
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from . import models_ads as A
from .kvutil import kv_put

NS, WHY = "ad_seen", "Its post or brand name changed after the review, so it is being reviewed again"

def mark(db: Session, c: A.Campaign) -> str:
    """Only what a viewer sees and its author decides: no counters, votes or reactions, and not how far its video is prepared."""
    from .business_brands import sponsor_name
    p = db.get(M.Post, c.post_id) if c.post_id else None; poll = p.poll if p and isinstance(p.poll, dict) else {}
    post = [p.kind, p.text, p.place, p.hue, p.bg, p.lens, p.tags, p.collab, p.sound, p.media_url, p.media, p.canvas, {k: v for k, v in (p.edit or {}).items() if k != "render"},
            poll.get("q"), [o.get("text") if isinstance(o, dict) else o for o in poll.get("options") or []]] if p else None
    return hashlib.sha256(json.dumps([post, sponsor_name(db, db.get(A.Advertiser, c.advertiser_id), c.creative)], sort_keys=True, default=str).encode()).hexdigest()

def keep(db: Session, c: A.Campaign) -> None:
    kv_put(db, NS, c.id, {"hash": mark(db, c)})      # two people shown the same one at once: no clash

def of_post(db: Session, pid: str) -> list[A.Campaign]:
    """Before our own work changes a post (its video is ready): the campaigns whose post is still what was approved. keep() them afterwards."""
    return [c for c in db.scalars(select(A.Campaign).where(A.Campaign.post_id == pid, A.Campaign.status.in_(("approved", "active", "paused")))) if db.get(M.KV, (NS, c.id)) and same(db, c)]

def same(db: Session, c: A.Campaign) -> bool:
    """Writes nothing: the admin's preview asks too."""
    r = db.get(M.KV, (NS, c.id)); return not r or (isinstance(r.value, dict) and r.value.get("hash") == mark(db, c))

def back(db: Session, c: A.Campaign) -> None:
    """The caller commits. Two people's requests at once: only the one that changes the row tells the business."""
    db.flush()
    if db.execute(A.Campaign.__table__.update().where(A.Campaign.id == c.id, A.Campaign.status == "active").values(status="pending", review_note=WHY)).rowcount and (adv := db.get(A.Advertiser, c.advertiser_id)):
        db.add(M.Notice(user_id=adv.owner_id, kind="business", title=f"Campaign in review again: {c.name}"[:200], body=WHY, route="Business"))
    db.refresh(c)
