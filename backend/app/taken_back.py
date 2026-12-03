"""A file sent in a chat no longer opens for the chat's people once its message was unsent, removed or has faded, unless another message there still has it.
It stays its owner's, and private: the right to open it moves to the owner's own chat without members (as Moods' files, routes_chat.vault_media), so "was sent in a chat" stays true."""
from sqlalchemy import Text, cast, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from . import models as M

def take_back(db: Session, conv_id: str, atts) -> int:
    """atts: the attachments of messages that are gone. The caller marked or deleted the messages already, and commits."""
    urls = sorted({a["url"] for a in atts if isinstance(a, dict) and isinstance(a.get("url"), str) and a["url"].startswith("/media/")})
    if not urls: return 0
    db.flush(); words = cast(M.ChatMsg.attachment, Text); n = 0      # as text: ->> fails on a row with a zero character in any field
    for i in range(0, len(urls), 100):
        some = urls[i:i + 100]
        left = db.scalars(select(words).where(M.ChatMsg.conv_id == conv_id, M.ChatMsg.deleted.is_(False), or_(*[func.strpos(words, f'"{x}"') > 0 for x in some]))).all()
        ids = [x.split("/")[-1].split(".")[0] for x in some if not any(f'"{x}"' in w for w in left)]
        for mid, owner in db.execute(select(M.MediaFile.id, M.MediaFile.owner_id).join(M.MediaGrant, M.MediaGrant.media_id == M.MediaFile.id).where(M.MediaFile.id.in_(ids), M.MediaGrant.conv_id == conv_id)).all():
            own = f"mv-{owner}"[:40]; n += 1
            db.execute(insert(M.Conv).values(id=own, title="", group=True, members=[], created_by=owner, state={}).on_conflict_do_nothing())
            db.execute(insert(M.MediaGrant).values(media_id=mid, conv_id=own).on_conflict_do_nothing())
            db.execute(delete(M.MediaGrant).where(M.MediaGrant.media_id == mid, M.MediaGrant.conv_id == conv_id))
    return n
