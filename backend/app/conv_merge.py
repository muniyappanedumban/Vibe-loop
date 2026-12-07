"""Two people change the same chat at the same moment: both changes stay. Conv.state and Conv.members are whole JSON values, and every reading phone writes
its read mark there, so the later save used to undo the earlier one (a mute, a chat lock, a "delete for me", somebody joining).
Just before such a row is saved, its current value is read under the row lock, and only what this request changed is put on top."""
from sqlalchemy import event, inspect, select
from . import models as M

GONE = object()

def merge(old, mine, now):
    """What `mine` changed since `old`, on top of `now`."""
    if mine == old or mine == now: return now
    if now == old: return mine
    if isinstance(mine, dict) and isinstance(now, dict):
        old = old if isinstance(old, dict) else {}; out = {}
        for k in [*now, *(k for k in mine if k not in now)]:
            a, b, c = old.get(k, GONE), mine.get(k, GONE), now.get(k, GONE)
            v = max(b, c) if k == "lastRead" and isinstance(b, int) and isinstance(c, int) else merge(a, b, c)
            if v is not GONE: out[k] = v
        return out
    if isinstance(mine, list) and isinstance(now, list) and all(isinstance(x, (str, int)) for x in [*mine, *now]):
        old = old if isinstance(old, list) else []
        return [x for x in now if x in mine or x not in old] + [x for x in mine if x not in old and x not in now]
    return mine

def merge_state(old: dict, mine: dict, now: dict) -> dict:
    """The same, but somebody who left meanwhile isn't put back by a late read mark."""
    return merge(old, {k: v for k, v in mine.items() if k in now or k not in old}, now)

@event.listens_for(M.Conv, "before_update")
def _keep_both(mapper, con, c: M.Conv) -> None:
    # (at the UPDATE itself, not before the flush: rows are locked in the same order as without this)
    old = {}
    for f in ("state", "members"):
        h = inspect(c).attrs[f].history
        if h.added and h.deleted: old[f] = h.deleted[0]
    if not old: return
    t = M.Conv.__table__; now = con.execute(select(t.c.state, t.c.members).where(t.c.id == c.id).with_for_update()).mappings().first()
    if not now: return
    for f, was in old.items():
        if now[f] != was: setattr(c, f, (merge_state if f == "state" else merge)(was or type(now[f])(), getattr(c, f), now[f]))
