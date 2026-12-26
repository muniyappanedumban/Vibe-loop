"""An account whose deletion is running: hidden from others at once, erased only when the date is over AND its money is settled. Nothing is written into posts, so cancelling brings
everything back. Chats stay for the other side. The person's own export, sign-in and cancelling work."""
from sqlalchemy import delete, event, inspect, select, update
from sqlalchemy.orm import Session
from . import models as M
from .db import among

NS, LIST, TELL_AGAIN = "purge_wait", "leaving", 30 * 86_400_000
DEACT_KEY = "_deactivatedAt"   # routes_deactivate.KEY (a server-owned settings key), named here so the registry scan can read it
DEACT = "deactivated"      # self-deactivated accounts, beside users like LIST: hidden lists read this, never a scan of users
WORDS = {"payment": "a payment that isn't finished", "payout": "a payout that isn't finished", "refund": "a refund that isn't finished",
         "refund_request": "a refund request that isn't answered", "dispute": "a dispute about a payment", "session": "a paid session that hasn't taken place (hold it, or cancel it so the money goes back)",
         "play": "a Google Play plan that still renews (we are stopping it, so you aren't charged again)"}

def leaving(u: M.User | None) -> bool:
    s = (u.settings if u else None) or {}; at = s.get("deleteAt")
    if s.get("deletedAt") or at is None: return False
    return at > 0 if isinstance(at, int) and not isinstance(at, bool) else True      # unreadable is still in force, as user_json has it: hidden, never erased, and the person can cancel

def hidden_from(me: M.User | None, t: M.User | None) -> bool: return leaving(t) and (me is None or t is None or me.id != t.id)

def gone_for(me: M.User | None, t: M.User | None) -> bool:
    """The ONE question before somebody is shown, named or written to outside a chat: not there, suspended, erased, or leaving (nobody is hidden from themselves)."""
    return t is None or bool(t.suspended) or bool((t.settings or {}).get("deletedAt")) or hidden_from(me, t)

def no_sale(db: Session, uid: str | None) -> bool:
    """The money doors (start of a campaign, serving, boosts, lead forms): nothing is sold or charged for an owner who is missing, suspended, erased or leaving."""
    return gone_for(None, db.get(M.User, uid) if uid else None)

def wallet_owner(db: Session, advertiser_id: str | None) -> str | None:
    from .models_ads import Advertiser
    a = db.get(Advertiser, advertiser_id) if advertiser_id else None; return a.owner_id if a else None

def leaving_ids(db: Session) -> set[str]:
    """Everybody leaving, from the list beside users (the key of kv is (ns, key): an index range as long as the list, never a scan of users)."""
    return set(db.scalars(select(M.KV.key).where(M.KV.ns == LIST)))

class Leaving:
    """Who is leaving, asked only about the people in hand (scale: never the whole leaving list per request). load(ids) is one query on the
    list's key (an index range); `x in lv` on someone not loaded loads them alone (slower, never wrong). `but` = the viewer, never hidden from
    themselves. Membership only: bool/len/iter/set operators raise, so a wrong use fails in tests."""
    def __init__(self, db: Session, but: str | None = None): self.db, self.but, self.known = db, but, {}

    def load(self, ids) -> "Leaving":
        ids = {i for i in ids if isinstance(i, str) and i and i not in self.known}
        if ids:
            got = set(self.db.scalars(select(M.KV.key).where(M.KV.ns == LIST, among(M.KV.key, ids))))
            for i in ids: self.known[i] = i in got and i != self.but
        return self

    def among(self, ids) -> set[str]:
        ids = set(ids); self.load(ids); return {i for i in ids if self.known.get(i)}

    def __contains__(self, i) -> bool:
        if i not in self.known: self.load({i})
        return bool(self.known.get(i, False))

    def _no(self, *a): raise TypeError("Leaving answers `id in lv` only (it is not the whole list)")
    __bool__ = __len__ = __iter__ = __or__ = __ror__ = __and__ = __rand__ = __sub__ = __rsub__ = _no


def not_suspended(col):
    """The account in this column isn't suspended. Asked by its id: `NOT IN (every suspended account)` read all 100,000 users each time (speed, 17 Dec)."""
    from sqlalchemy.orm import aliased
    U = aliased(M.User)
    return ~select(U.id).where(U.id == col, U.suspended == True).exists()  # noqa: E712


def away_sql(col, uid: str):
    """away_ids() as a condition inside the query (scale: no list of everybody leaving or deactivated per request). The same people:
    blocked either way, on the leaving list, on the deactivated list (pending_deletion's deactivated part; its scheduled deletions are all on the
    leaving list, which _keep_list writes with deleteAt), never `uid` itself. Each NOT IN is over a non-null key: no NULL trap.
    Known edge (vibeloop2): an int deleteAt <= 0 counted as pending in pending_deletion_ids but is not leaving(); only corrupt data has it."""
    from sqlalchemy import and_
    E = M.Edge
    return and_(col.not_in(select(E.target).where(E.user_id == uid, E.kind == "block")), col.not_in(select(E.user_id).where(E.target == uid, E.kind == "block")),
                col.not_in(select(M.KV.key).where(M.KV.ns.in_((LIST, DEACT)), M.KV.key != uid)),
                col.not_in(_scheduled(uid)))     # vibeloop5: pending_deletion's scheduled part asked itself, so a row the list hook missed (raw SQL, old rows) is still hidden


def gone_ids():
    """SQL: the ids of people who are suspended or erased, for a NOT IN of any list (index ix_users_gone: keep the words of the condition the same as there)."""
    return select(M.User.id).where((M.User.suspended == True) | M.User.settings["deletedAt"].as_string().is_not(None))  # noqa: E712


def blocked_sql(col, uid: str):
    """routes_feed.blocked_ids() as a condition inside the query: blocked either way, a scheduled deletion (pending_deletion_ids' first part),
    a deactivated account (its second part); never uid. No platform-wide list in Python per request."""
    from sqlalchemy import and_
    E = M.Edge
    return and_(col.not_in(select(E.target).where(E.user_id == uid, E.kind == "block")), col.not_in(select(E.user_id).where(E.target == uid, E.kind == "block")),
                col.not_in(_scheduled(uid)), col.not_in(select(M.KV.key).where(M.KV.ns == DEACT, M.KV.key != uid)))


class Away:
    """away_ids() asked about the people in hand: load(ids) is one query (those of ids that away_sql keeps), `x in away` on one not loaded
    loads it alone. Membership only, like Leaving (bool/len/iter/set operators raise). Blocked(db, uid) is the same for blocked_ids()."""
    COND = staticmethod(lambda col, uid: away_sql(col, uid))

    def __init__(self, db: Session, uid): self.db, self.uid, self.known = db, (uid if isinstance(uid, str) else uid.id), {}   # a person or their id, as away_ids()

    def load(self, ids) -> "Away":
        ids = {i for i in ids if isinstance(i, str) and i and i not in self.known}
        if ids:
            from sqlalchemy import case
            got = dict(self.db.execute(select(M.User.id, case((self.COND(M.User.id, self.uid), False), else_=True)).where(among(M.User.id, ids))).all())
            for i in ids: self.known[i] = i != self.uid and bool(got.get(i, False))   # an id with no account: not away, as away_ids() never listed it
        return self

    def __contains__(self, i) -> bool:
        if i not in self.known: self.load({i})
        return bool(self.known.get(i, False))

    def among(self, ids) -> set[str]:
        """Those of ids that are away (or blocked): a real, bounded set, for code that does set arithmetic."""
        ids = set(ids); self.load(ids); return {i for i in ids if self.known.get(i)}

    def _no(self, *a): raise TypeError("Away answers `id in away` only (it is not the whole set)")
    __bool__ = __len__ = __iter__ = __or__ = __ror__ = __and__ = __rand__ = __sub__ = __rsub__ = _no


def pre(lazy, rows, attr: str = "user_id", people: bool = False) -> list:
    """rows as a list, with lazy (Away/Blocked/Leaving/HiddenAuthors/Pending) loaded for their `attr` ids in one query first: a loop that then asks
    `row.attr in lazy` costs no query per row. A plain set is left alone. people=True: their accounts are fetched in one question too and stay with lazy,
    so a line that names its person (db.get) finds them there."""
    rows = list(rows)
    if people and _db_of(lazy) is not None and rows: from .v2common import people as fetch; lazy.held = fetch(lazy.db, [getattr(r, attr) for r in rows])
    if hasattr(lazy, "load"): lazy.load(getattr(r, attr) for r in rows)
    from .v2common import pending
    pending(_db_of(lazy)).load(getattr(r, attr) for r in rows) if _db_of(lazy) is not None else None   # can_see asks pending() about the same people
    return rows


def _db_of(lazy): return getattr(lazy, "db", None)


class Blocked(Away):
    """blocked_ids() asked about the people in hand (blocks either way, scheduled deletions, deactivated; never oneself)."""
    COND = staticmethod(lambda col, uid: blocked_sql(col, uid))


def _scheduled(uid: str):
    """pending_deletion_ids()'s scheduled deletions, in SQL: a scheduled deletion request, a truthy deleteAt, no deletedAt; never uid.
    KEEP THE JOIN to users: it drops any request with a NULL user_id, and one NULL inside NOT IN would make the condition NULL and hide everybody.
    Uses ix_privacy_requests_kind_status. ("[]"/"{}" as deleteAt count as truthy here, not in Python: corrupt data only, accepted.)"""
    from sqlalchemy import or_
    d = M.User.settings["deleteAt"].as_string(); gone = M.User.settings["deletedAt"].as_string()
    return (select(M.PrivacyRequest.user_id).join(M.User, M.User.id == M.PrivacyRequest.user_id)
            .where(M.PrivacyRequest.kind == "deletion", M.PrivacyRequest.status == "scheduled", M.PrivacyRequest.user_id != uid,
                   d.is_not(None), d.not_in(("0", "false", "", "0.0")), or_(gone.is_(None), gone.in_(("0", "false", ""))) ))


def away_ids(db: Session, me) -> set[str]:
    """For lists: blocked either way, or leaving. me: the person or their id. Never oneself."""
    from .routes_feed import blocked_ids
    from types import SimpleNamespace
    uid = me if isinstance(me, str) else me.id
    return blocked_ids(db, SimpleNamespace(id=uid)) | (leaving_ids(db) - {uid})

def blocked_between(db: Session, me: str, other: str) -> bool:
    """As v2common's, and `other` is missing, suspended, erased or leaving. For Glow's add-ons; chats ask v2common's own."""
    from .v2common import blocked_between as blocked
    return blocked(db, me, other) or (me != other and gone_for(None, db.get(M.User, other)))

def _list(db: Session, u: M.User) -> None:
    k = db.get(M.KV, (LIST, u.id))
    if leaving(u) and not k: db.add(M.KV(ns=LIST, key=u.id, value={}))
    elif k and not leaving(u): db.delete(k)

def deactivated_ids(db: Session) -> set[str]:
    return set(db.scalars(select(M.KV.key).where(M.KV.ns == DEACT)))

def _deact(db: Session, u: M.User) -> None:
    from .routes_deactivate import is_deactivated
    k = db.get(M.KV, (DEACT, u.id))
    if is_deactivated(u) and not k: db.add(M.KV(ns=DEACT, key=u.id, value={}))
    elif k and not is_deactivated(u): db.delete(k)

def end_sharing(db: Session, uid: str) -> None:
    """The live position of somebody who is leaving: shares end for good (cancelling doesn't start them again) and the position goes. Never while the person is held FOR UPDATE: start() of Orbit
    holds share rows and then wants the person. Until it has run the readers drop leaving owners."""
    from .models_orbit import OrbitPosition, OrbitShare
    db.execute(update(OrbitShare).where(OrbitShare.owner_id == uid, OrbitShare.ended_at.is_(None)).values(ended_at=M.now_ms(), end_reason="stopped").execution_options(synchronize_session=False))
    db.execute(delete(OrbitPosition).where(OrbitPosition.owner_id == uid).execution_options(synchronize_session=False))

@event.listens_for(Session, "before_flush")
def _keep_list(db: Session, ctx, instances) -> None:
    """The list is written in the same transaction as settings.deleteAt, whoever writes it (the person's row is theirs then), so nobody can forget it."""
    for u in [x for x in (*db.new, *db.dirty) if isinstance(x, M.User)]:
        if not u.id: continue
        a = inspect(u).attrs
        if a.settings.history.has_changes(): _list(db, u)
        if a.settings.history.has_changes() or a.suspended.history.has_changes(): _deact(db, u)

PAGE = 500
def _dated(db: Session):
    """Who has a deletion date at all, in pages: the database filters, so the work is as long as the list of leavers."""
    last = ""
    while rows := db.execute(select(M.User.id, M.User.settings).where(M.User.id > last, M.User.settings["deleteAt"].as_string().is_not(None)).order_by(M.User.id).limit(PAGE)).all():
        yield from rows; last = rows[-1][0]

def repair(db: Session) -> int:
    """Hourly, and when the process starts (two processes at once do no harm: each person is asked again under their row): the list against what the accounts say (what was set before the list existed, or by hand in the database). Each under the person's row."""
    say = {i for i, s in _dated(db) if leaving(M.User(settings=s))}; n = 0
    for uid in say ^ leaving_ids(db):
        u = db.get(M.User, uid, with_for_update={"key_share": True}, populate_existing=True)
        if u: _list(db, u)
        elif k := db.get(M.KV, (LIST, uid)): db.delete(k)
        db.commit(); n += 1
    from .models_orbit import OrbitPosition, OrbitShare
    from .routes_deactivate import KEY, is_deactivated      # the deactivated list against the accounts, the same way
    assert KEY == DEACT_KEY
    say = {u.id for u in db.scalars(select(M.User).where(M.User.suspended == True, M.User.settings[DEACT_KEY].as_string().is_not(None))) if is_deactivated(u)}  # noqa: E712
    for uid in say ^ deactivated_ids(db):
        u = db.get(M.User, uid, with_for_update={"key_share": True}, populate_existing=True)
        if u: _deact(db, u)
        elif k := db.get(M.KV, (DEACT, uid)): db.delete(k)
        db.commit(); n += 1
    away = leaving_ids(db)
    for uid in {*db.scalars(select(OrbitShare.owner_id).where(OrbitShare.ended_at.is_(None))), *db.scalars(select(OrbitPosition.owner_id))} & away: end_sharing(db, uid); db.commit()
    return n

def words(reasons: list[str]) -> str:
    """Kinds only: no number of an order or a dispute in a notice."""
    return " and ".join(sorted({WORDS.get(r.split(":", 1)[0], "money that isn't settled") for r in reasons}))

def reasons(db: Session, uid: str) -> list[str]:
    from .money_settled import unsettled
    return unsettled(db, uid)

def may_erase(db: Session, u: M.User) -> list[str]:
    """The last question before the first step of an erasure: what still holds it (empty: nothing). The caller holds the person's row FOR UPDATE and has read nothing of money before
    it, so a payment either began earlier and is seen here, or waits for the row and is refused. What holds it is written down, and the person told, at first and every 30 days."""
    why, now = reasons(db, u.id), M.now_ms(); k = db.get(M.KV, (NS, u.id), populate_existing=True)
    if not why:
        if k: db.delete(k)
        return why
    v = dict(k.value) if k and isinstance(k.value, dict) else {}; told = v.get("told") if isinstance(v.get("told"), int) else 0
    if tell := told < now - TELL_AGAIN:
        db.add(M.Notice(user_id=u.id, kind="system", title="Your account can't be erased yet", body=f"There is {words(why)}. Your account stays hidden, and it is erased as soon as that is settled. You can still cancel in Privacy & Safety.", route="AccountStanding"))
    new = {"since": v.get("since") if isinstance(v.get("since"), int) else now, "reasons": why[:50], "at": now, "told": now if tell else told}
    if k: k.value = new
    else: db.add(M.KV(ns=NS, key=u.id, value=new))
    return why

def forget(db: Session, uid: str) -> None:
    if k := db.get(M.KV, (NS, uid)): db.delete(k)
