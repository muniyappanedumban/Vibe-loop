"""After older code ran on a newer database (deploy/production/README.md, "Going back"): fills again what that code doesn't keep. The newest message
of each chat, the hashtag rows, and the email and phone indexes, also of addresses changed meanwhile. Run it on the new version: python -m app.refill
Small batches, each its own transaction; nothing that is right is written, so it can be stopped and run again."""
from sqlalchemy import delete, select, text
from . import models as M
from .db import SessionLocal

BATCH = 1000


def _ids(table):
    after = ""
    while True:
        with SessionLocal() as db: ids = list(db.scalars(select(table.id).where(table.id > after).order_by(table.id).limit(BATCH)))
        if not ids: return
        yield ids; after = ids[-1]


def run() -> dict:
    from .pii import bidx, fill
    from .post_tags import PostTag, rows_for
    out = {"chats": 0, "posts": 0, "people": 0}
    for ids in _ids(M.Conv):
        with SessionLocal() as db:
            # messages that wait for their time have an "at" far ahead (chat_due.py): they don't count, and don't keep a chat on top
            out["chats"] += db.execute(text("UPDATE convs c SET last_at = x.at FROM (SELECT i AS id, (SELECT max(at) FROM chat_messages WHERE conv_id = i AND at <= :now) AS at FROM unnest(CAST(:ids AS text[])) i) x "
                                            "WHERE c.id = x.id AND ((x.at IS NOT NULL AND (c.last_at IS NULL OR c.last_at < x.at)) OR c.last_at > :now + 86400000)"), {"ids": ids, "now": M.now_ms()}).rowcount; db.commit()
    for ids in _ids(M.Post):
        with SessionLocal() as db:
            have: dict[str, set] = {}
            for pid, tag in db.execute(select(PostTag.post_id, PostTag.tag).where(PostTag.post_id.in_(ids))): have.setdefault(pid, set()).add(tag)
            bad = [p.id for p in db.scalars(select(M.Post).where(M.Post.id.in_(ids))) if {t.tag for t in rows_for(p)} != have.get(p.id, set())]
            for p in db.scalars(select(M.Post).where(M.Post.id.in_(bad)).order_by(M.Post.id).with_for_update().execution_options(populate_existing=True)).all():
                db.execute(delete(PostTag).where(PostTag.post_id == p.id)); db.add_all(rows_for(p)); out["posts"] += 1
            db.commit()
    wrong = lambda u: (u.email_bidx, u.phone_bidx) != (bidx("email", u.email), bidx("phone", u.phone))
    # All wrong ones are emptied before the first is filled: a phone number can have moved between people, and the index is unique.
    for clear in (True, False):
        for ids in _ids(M.User):
            with SessionLocal() as db:
                bad = [u.id for u in db.scalars(select(M.User).where(M.User.id.in_(ids))) if wrong(u)]
                for u in db.scalars(select(M.User).where(M.User.id.in_(bad)).order_by(M.User.id).with_for_update().execution_options(populate_existing=True)).all():
                    if clear: u.email_bidx = u.phone_bidx = None
                    else: fill(u); out["people"] += 1
                db.commit()
    return out


if __name__ == "__main__": print(run())
