"""What POST /reports may point at. A report about nothing looks sent and helps nobody, so a target that isn't there is refused."""
from sqlalchemy.orm import Session
from . import models as M


def _kinds() -> dict:
    from .models_ads import Campaign
    from .routes_blink_stickers import BlinkSticker
    return {"status": M.Status, "sticker": BlinkSticker, "campaign": Campaign, "post": M.Post, "user": M.User, "comment": M.Comment, "spark": M.Spark}

def exists(db: Session, target: str) -> bool:
    if ":" in target:
        kind, _, i = target.partition(":")
        if kind == "ad": return bool(i) and i != "undefined" and i != "null"      # ads come from several places (campaigns, house ads): losing one of these reports would be worse
        m = _kinds().get(kind); return bool(m and i and db.get(m, i))
    return any(db.get(m, target) for m in (M.Post, M.User, M.Spark, M.Comment))   # by the bare id, as the app has always sent posts and people
