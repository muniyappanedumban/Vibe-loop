"""R169 VibeGovern (vibeloop5 bg): a business whose account staff refused can appeal, through the one appeals queue (routes_trust /appeals,
kind "business"; staff decide in the same Appeals desk). features.businessAppeals, OFF.
Only the business's owner, only while it is "rejected". Reversing sends it back to review ("pending") with a note: an appeal never verifies a
business by itself, staff still approve it on the advertisers page like any other. Upholding leaves it as it is."""
from sqlalchemy.orm import Session
from . import models as M
from . import models_ads as A
from .config_resolver import BASE
from .feature_registry import META
from .security import audit

BASE["features"].setdefault("businessAppeals", False); META["businessAppeals"] = ("glow", "vibeloop5", "normal", ["adsManager"])


def may_appeal(db: Session, u: M.User, aid: str) -> bool:
    from .realtime import feature
    if not feature(db, u, "businessAppeals"): return False
    x = db.get(A.Advertiser, aid or "")
    return bool(x and x.owner_id == u.id and x.status == "rejected")


def reverse(db: Session, aid: str, by: str) -> None:
    x = db.get(A.Advertiser, aid, with_for_update=True)
    if not x or x.status != "rejected": return      # something changed meanwhile: nothing to undo
    x.status = "pending"; x.review_note = f"Back to review after an appeal ({by})"[:300]
    db.add(M.Notice(user_id=x.owner_id, kind="business", title="Your business is being reviewed again", body="Staff looked at your appeal and will check your business again.", route="Business"))
    audit(db, by, "advertiser.appeal_reverse", aid)
