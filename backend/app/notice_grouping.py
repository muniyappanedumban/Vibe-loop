"""Quiet Stack: collapse repeat notifications instead of stacking them ("Aanya and 4 others reacted to your Drop").

Works for every code path that adds a Notice (17+ call sites) without touching them: a before_flush hook looks for
an UNREAD notice for the same user, kind and target (route + params.id) inside the grouping window. If one exists,
the new notice is folded into it — count +1, newest title/body, `at` bumped so it rises to the top — and the
duplicate row is never inserted, so no extra realtime event or push is sent (push dedup for free).
The merged notice is re-announced to the user's open sockets as `notice.update` after commit.

Admin control: features.noticeGrouping (default on) and limits.noticeGroupWindowMin (default 360) in app-config.
Never grouped: actionable or one-off kinds (follow_request, friend, approval, earning, copyright, system, call…).
"""
from sqlalchemy import event, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from . import models as M

GROUPABLE = {"reaction", "blink", "ping", "comment", "mention", "like", "echo", "post_view"}
DEFAULT_WINDOW_MIN = 360


def _settings(session: Session, uid: str) -> tuple[bool, int]:
    from . import config_resolver as R
    ck = ("vl_notice_grouping", uid)
    if ck not in session.info:
        with session.no_autoflush:
            cfg = R.resolve(session, session.get(M.User, uid))
        session.info[ck] = (cfg["features"].get("noticeGrouping") is True,
                            int((cfg.get("limits") or {}).get("noticeGroupWindowMin", DEFAULT_WINDOW_MIN) or DEFAULT_WINDOW_MIN))
    return session.info[ck]


def group_key(n: M.Notice) -> tuple:
    p = n.params if isinstance(n.params, dict) else {}
    return (n.user_id, n.kind, n.route or "", str(p.get("id") or p.get("postId") or p.get("from") or ""))


def _actor(title: str) -> str:
    t = (title or "").strip()
    for sep in (" left ", " reacted", " sent ", " replied", " answered", " mentioned", " liked", " commented"):
        if sep in t: return t.split(sep)[0][:40]
    return ""


@event.listens_for(Session, "before_flush")
def _collapse(session: Session, flush_context, instances):
    new = [o for o in session.new if isinstance(o, M.Notice) and o.kind in GROUPABLE and not o.read]
    if not new: return
    for n in new:
        on, window = _settings(session, n.user_id)
        if not on: continue
        key = group_key(n); now = M.now_ms()
        with session.no_autoflush:
            q = (select(M.Notice).where(M.Notice.user_id == n.user_id, M.Notice.kind == n.kind, M.Notice.read == False,  # noqa: E712
                                        M.Notice.at > now - window * 60_000).order_by(M.Notice.at.desc()).limit(20))
            prev = next((x for x in session.scalars(q) if x is not n and x not in session.new and group_key(x) == key), None)
        if prev is None: continue
        p = dict(prev.params) if isinstance(prev.params, dict) else {}
        actors = [a for a in (p.get("_actors") or [_actor(prev.title)]) if a]
        a = _actor(n.title)
        if a and a not in actors: actors = [a] + actors
        cnt = int(p.get("_count") or 1) + 1
        p.update({**(n.params or {}), "_count": cnt, "_actors": actors[:5]})
        prev.params = p; flag_modified(prev, "params")
        others = cnt - 1
        prev.title = (n.title if not a else f"{a} and {others} other{'s' if others != 1 else ''}" + n.title[len(a):])[:200]
        prev.body, prev.at = (n.body if n.body is not None else prev.body or ""), now
        session.expunge(n)  # the duplicate never hits the DB → no extra notice.new, no extra push
        session.info.setdefault("vl_notice_updates", []).append(prev)


@event.listens_for(Session, "after_commit")
def _announce(session: Session):
    items = session.info.pop("vl_notice_updates", None)
    if not items: return
    from .realtime import hub
    from .v2common import shown_params
    for n in items:
        hub.publish([n.user_id], {"type": "notice.update", "notice": {"id": n.id, "module": n.module or "social", "kind": n.kind, "title": n.title,
                                                                       "body": n.body, "at": n.at, "read": n.read, "route": n.route, "params": shown_params(n)}})


@event.listens_for(Session, "after_rollback")
def _drop(session: Session): session.info.pop("vl_notice_updates", None)
