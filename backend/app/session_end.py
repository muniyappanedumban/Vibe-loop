"""Ending sign-ins, and the push messages that belong to them.

A push token belongs to the sign-in (auth session) that registered it. end() is the ONLY place that ends sessions: it also deletes their push tokens,
so a phone that was signed out stops showing message previews (tests/test_push_session.py fails when other code sets revoked_at). Tokens from before
the column have no session: they go at ANY of these, because nobody knows whose phone they are; the other phones register again when the app is opened.
live() is the check at send, one query for all tokens of a person. It also covers what deletes nothing: a registration that was on its way while its
session ended, and a sign-in that has expired by itself (the refresh family's exp: after that the phone can't renew)."""
from sqlalchemy import select, update, delete, and_, or_
from sqlalchemy.orm import Session
from . import models as M
from .config import ACCESS_TTL_MIN


def drop_tokens(db: Session, uid: str, sids: list[str] | None = None):
    """sids None: every phone of this person. Caller commits."""
    q = delete(M.PushToken).where(M.PushToken.user_id == uid)
    if sids is not None: q = q.where(or_(M.PushToken.session_id.is_(None), M.PushToken.session_id.in_(sids)))
    db.execute(q, execution_options={"synchronize_session": False})

def end(db: Session, uid: str, sids: list[str] | None = None, keep: str | None = None) -> list[str]:
    """End these sessions of this person (None: all that are running, except `keep`). Returns the ones ended now. Caller commits."""
    S = M.AuthSession; q = select(S.id).where(S.user_id == uid, S.revoked_at.is_(None))
    if sids is not None: q = q.where(S.id.in_(sids))
    if keep: q = q.where(S.id != keep)
    ids = list(db.scalars(q))
    if ids: db.execute(update(S).where(S.id.in_(ids), S.revoked_at.is_(None)).values(revoked_at=M.now_ms()))
    drop_tokens(db, uid, None if sids is None and not keep else ids)
    return ids

def live(db: Session, u: M.User) -> list[M.PushToken]:
    """The push tokens of this person whose sign-in still counts. One query, however many phones."""
    if u.suspended or (u.settings or {}).get("deletedAt"): return []
    S, now, ttl = M.AuthSession, M.now_ms(), ACCESS_TTL_MIN * 60_000
    rows = db.execute(select(M.PushToken, S.user_id, S.revoked_at, S.created_at, M.KV.value)
                      .outerjoin(S, S.id == M.PushToken.session_id)
                      .outerjoin(M.KV, and_(M.KV.ns == "refresh", M.KV.key == M.PushToken.session_id))
                      .where(M.PushToken.user_id == u.id)).all()
    def ok(t, owner, revoked, made, fam):
        if t.session_id is None: return True                                    # from before the column, until that phone registers again
        if owner != u.id or revoked: return False                               # no such session any more, or ended
        if not fam: return made + ttl >= now                                    # a sign-in that can't be renewed
        return fam.get("tv", 0) == (u.token_version or 0) and max(fam.get("exp", 0), fam.get("rotAt", 0) + ttl) >= now
    return [r[0] for r in rows if ok(*r)]
