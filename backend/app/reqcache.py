"""Per-request memo (scale pass, 13 Dec). One HTTP request used to read the same users row, auth session, person's config layer and
follower count several times: once per middleware gate (each has its own DB session) and again in the route. RequestContextMiddleware
opens a fresh dict per request; everything here is a no-op outside a request (scripts, tests calling functions directly).
Only plain values are kept, never ORM objects, so no session ever sees another session's instance. ORM writes of the rows memoised here
drop them (after_flush), so a route that changes them and reads again sees its own write. Cross-request caching stays in app.cache
(memory or Redis, with invalidation): this is only the per-request layer."""
import copy
from contextvars import ContextVar
from sqlalchemy import event
from sqlalchemy.orm import Session, attributes, make_transient_to_detached

REQ: ContextVar[dict | None] = ContextVar("vl_req_memo", default=None)


def begin():
    return REQ.set({})

def end(token): REQ.reset(token)

def memo() -> dict | None: return REQ.get()

def remember(key, compute):
    m = REQ.get()
    if m is None: return compute()
    if key in m: return copy.deepcopy(m[key])
    v = compute(); m[key] = copy.deepcopy(v); return v

def drop(key):
    m = REQ.get()
    if m is not None: m.pop(key, None)


def forget_resolved():
    """The settings as worked out for somebody (config_resolver._resolve): gone at any write, or when a kept value they rest on is thrown away."""
    m = REQ.get()
    if m:
        for k in [k for k in m if k[0] == "resolved"]: m.pop(k, None)


# ---- users row: a column snapshot, rebuilt into each session without SQL ----
def _cols(model): return [c.key for c in model.__mapper__.column_attrs]

def keep_user(u):
    m = REQ.get()
    if m is not None and u is not None: m[("user", u.id)] = {k: copy.deepcopy(u.__dict__[k]) for k in _cols(type(u)) if k in u.__dict__}

def get_user(db: Session, uid: str):
    """db.get(User, uid), served from this request's snapshot when one exists (identity-map hit first, as db.get would)."""
    from . import models as M
    m = REQ.get(); snap = m.get(("user", uid)) if m is not None else None
    if snap is None or db.info.get("cfg_dirty"):
        u = db.get(M.User, uid); keep_user(u); return u
    have = db.identity_map.get(M.User.__mapper__.identity_key_from_primary_key((uid,)))
    if have is not None: return have
    obj = M.User.__mapper__.class_manager.new_instance()      # no __init__: nothing pending
    for k, v in snap.items(): attributes.set_committed_value(obj, k, copy.deepcopy(v))
    make_transient_to_detached(obj)
    return db.merge(obj, load=False)


@event.listens_for(Session, "after_flush")
def _forget_written(session, ctx):
    m = REQ.get()
    if not m: return
    from . import models as M
    forget_resolved()      # any saved row may be one of the reasons
    for o in list(session.new) + list(session.dirty) + list(session.deleted):
        if isinstance(o, M.User): m.pop(("user", o.id), None)
        elif isinstance(o, M.AuthSession): m.pop(("ses", o.id), None)
        elif isinstance(o, M.KV): m.pop(("kv", o.ns, o.key), None)
        elif isinstance(o, M.Edge): m.pop(("followers", o.target), None)


@event.listens_for(Session, "do_orm_execute")
def _forget_bulk(state):
    """Bulk writes (update()/delete()/insert()/raw SQL through a Session) never reach after_flush: forget everything, it is only a memo."""
    m = REQ.get()
    if m and not state.is_select: m.clear()


@event.listens_for(Session, "after_soft_rollback")
def _forget_rolled_back(session, previous):
    m = REQ.get()
    if m: m.clear()
