"""Ending sign-ins, and the push messages that belong to them.

A push token belongs to the sign-in (auth session) that registered it. end() is the ONLY place that ends sessions: it also deletes their push tokens,
so a phone that was signed out stops showing message previews (tests/test_push_session.py fails when other code sets revoked_at). Tokens from before
the column have no session: they go at ANY of these, because nobody knows whose phone they are. The other phones register again at the next START of the app, or when a signed-in call works six hours after
their last registration (an app that stays open in between stays silent that long; older builds only at a start or when they come to the foreground then).
live() is the check at send, one query for all tokens of a person. It also covers what deletes nothing: a registration that was on its way while its
session ended, and a sign-in that has expired by itself (the refresh family's exp: after that the phone can't renew)."""
from sqlalchemy import event, select, update, delete, and_, or_
from sqlalchemy.orm import Session
from . import models as M
from .config import ACCESS_TTL_MIN


def drop_tokens(db: Session, uid: str, sids: list[str] | None = None, tell: bool = False, by: str | None = None, words: str = "out"):
    """sids None: every phone of this person. Caller commits. tell: the phones being dropped get one last fixed line once that is committed, except the
    one that asked for it (by = its session)."""
    P = M.PushToken; where = [P.user_id == uid]
    if sids is not None: where.append(or_(P.session_id.is_(None), P.session_id.in_(sids)))
    if tell:
        rows = db.execute(select(P.token, P.session_id).where(*where, P.provider == "expo")).all()
        if toks := [t for t, s in rows if not by or s != by]: db.info.setdefault("vl_bye", []).append((uid, toks, words))
    db.execute(delete(P).where(*where), execution_options={"synchronize_session": False})

def end(db: Session, uid: str, sids: list[str] | None = None, keep: str | None = None, tell: bool = True, by: str | None = None, words: str = "out") -> list[str]:
    """End these sessions of this person (None: all that are running, except `keep`; also one made earlier in this very transaction, so make the new
    sign-in after it). Returns the ones ended now. Caller commits."""
    S = M.AuthSession; q = select(S.id).where(S.user_id == uid, S.revoked_at.is_(None))
    if sids is not None: q = q.where(S.id.in_(sids))
    if keep: q = q.where(S.id != keep)
    ids = list(db.scalars(q))
    if ids: db.execute(update(S).where(S.id.in_(ids), S.revoked_at.is_(None)).values(revoked_at=M.now_ms()))
    if ids:
        from .duress import forget_session
        for i in ids: forget_session(db, i)       # a decoy mark ends with its session
    from .phone_accounts import forget_keys
    forget_keys(db, uid, sids, keep)      # a phone that was signed out isn't a known phone
    drop_tokens(db, uid, None if sids is None and not keep else ids, tell, by, words)
    return ids

def after_commit(db: Session, fn, *a, **k):
    """Runs fn once the outermost transaction is committed; forgotten when it is rolled back or the session is closed.
    Asked inside a savepoint that rolls back, it still goes out: let fn look whether it is still true (security_push does; nobody else asks in one)."""
    db.info.setdefault("vl_later", []).append((fn, a, k))

# Only the outermost commit sends. A savepoint that is released or rolled back decides nothing (push.farewell asks the database again which tokens are
# really gone), and a transaction that ends in any other way, also by closing the session, forgets the lines.
@event.listens_for(Session, "after_commit")
def _bye(session):
    if session.in_nested_transaction(): return
    items, later = session.info.pop("vl_bye", None) or [], session.info.pop("vl_later", None) or []
    from . import push
    for fn, a, k in later:
        try: fn(*a, **k)
        except Exception: push.log.warning("could not be queued after the commit")
    for uid, toks, words in items:
        try: push.farewell(uid, toks, words)
        except Exception: push.log.warning("sign-out push could not be queued")   # the sign-out itself is already saved

@event.listens_for(Session, "after_transaction_end")
def _no_bye(session, transaction):
    if transaction.parent is None: session.info.pop("vl_bye", None); session.info.pop("vl_later", None)

def runs(tv: int | None, made: int, fam, now: int) -> bool:
    """A sign-in that wasn't ended: hasn't it run out by itself? fam: its refresh family (KV refresh)."""
    num = lambda x: x if isinstance(x, (int, float)) and not isinstance(x, bool) else None  # noqa: E731
    ttl = ACCESS_TTL_MIN * 60_000
    if not isinstance(fam, dict) or not fam: return made + ttl >= now       # a sign-in that can't be renewed (any more)
    if num(fam.get("tv")) is None or fam["tv"] != (tv or 0): return False
    until, rot = num(fam.get("exp")), num(fam.get("rotAt"))
    return max(until or 0, (rot + ttl) if rot is not None else made + ttl) >= now

def live(db: Session, u: M.User) -> list[M.PushToken]:
    """The push tokens of this person whose sign-in still counts. One query, however many phones."""
    if u.suspended or (u.settings or {}).get("deletedAt"): return []
    S, now = M.AuthSession, M.now_ms()
    rows = db.execute(select(M.PushToken, S.user_id, S.revoked_at, S.created_at, M.KV.value)
                      .outerjoin(S, S.id == M.PushToken.session_id)
                      .outerjoin(M.KV, and_(M.KV.ns == "refresh", M.KV.key == M.PushToken.session_id))
                      .where(M.PushToken.user_id == u.id)).all()
    def ok(t, owner, revoked, made, fam):   # each phone for itself: one unreadable row must not silence the others
        if t.session_id is None: return True                                    # from before the column, until that phone registers again
        if owner != u.id or revoked: return False                               # no such session any more, or ended
        return runs(u.token_version, made, fam, now)
    return [r[0] for r in rows if ok(*r)]

def phones_of(db: Session, uid: str, sid: str | None) -> list[dict]:
    """The push tokens of one sign-in, to be kept for the one that replaces it (move_phones, after end())."""
    if not sid: return []
    db.scalar(select(M.AuthSession.id).where(M.AuthSession.id == sid).with_for_update())   # a registration with the old sign-in has either landed before this, or waits and is refused
    return [{"token": t.token, "user_id": uid, "platform": t.platform, "provider": t.provider} for t in db.scalars(select(M.PushToken).where(M.PushToken.user_id == uid, M.PushToken.session_id == sid))]

def move_phones(db: Session, phones: list[dict], sid: str | None):
    for p in phones:
        if sid and not db.scalar(select(M.PushToken.token).where(M.PushToken.token == p["token"])): db.add(M.PushToken(**p, session_id=sid))
