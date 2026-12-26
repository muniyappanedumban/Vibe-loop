"""Handy answers for staff: "Use real numbers" (owner's yes, 26 Dec 2026; vibeloop4). A staff answer works with what somebody types; for those below LoopVib can fill in what is true at this moment.
  GET /admin/handy/{id}/real     {v: {box: value}, from: one sentence that says what was counted}
Only while the answer, its part and the main switch are on, and only for staff who may read that desk anyway (NEED).
Only counts and the platform's own words: no person is named besides staff themselves and public handles, no message, no search of fewer than search_pause.PEOPLE people or with a private person's name, no words of a report."""
import re
from collections import Counter
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import handy as H, models as M, near_base as N
from .db import get_db
from .perms import STAFF_ROLES, perm, user_perms
from .security import audit

router = APIRouter(tags=["handy"])
HOUR, WEEK = N.HOUR, 7 * N.DAY
_plain = lambda s, n=60: " ".join(str(s or "").replace(";", " ").replace(",", " ").split())[:n]      # noqa: E731  these two signs separate the rows of a box


def _tickets(db: Session) -> list[M.Ticket]:
    from .support_desk import OPEN_STATES
    return list(db.scalars(select(M.Ticket).where(M.Ticket.status.in_(OPEN_STATES)).order_by(M.Ticket.at).limit(500)))

def shift_notes(db: Session):
    now = M.now_ms(); from .report_desk import LIVE
    q = [(f"Help request {t.code} {_plain(t.category, 20)}", (now - t.at) / HOUR, {"urgent": 3, "high": 2}.get(t.priority, 1)) for t in _tickets(db)]
    q += [(f"Report on a {_plain(r.target.split(':')[0], 20)}", (now - r.at) / HOUR, 2 if r.reason_code in ("minor", "threat", "self_harm", "scam") else 1) for r in db.scalars(select(M.Report).where(M.Report.status.in_(LIVE)).order_by(M.Report.at).limit(200))]
    q.sort(key=lambda x: (-x[2], -x[1])); return {"a": "; ".join(f"{n} {h:.0f} {k}" for n, h, k in q[:25])}, f"{len(q)} open help requests and reports, the most urgent first."

def day_words(db: Session):
    day0 = (M.now_ms() + 19_800_000) // N.DAY * N.DAY - 19_800_000; staff = {u.handle: u.handle.lstrip("@") for u in db.scalars(select(M.User).where(M.User.role.in_(STAFF_ROLES)).limit(500)) if u.handle}
    from .feature_registry import history
    q = [(h.get("at") or 0, _plain(str(h.get("byHandle") or "").lstrip("@"), 20), "changed", k) for k, rows in history(db).items() for h in rows if (h.get("at") or 0) >= day0]
    for a in db.scalars(select(M.Audit).where(M.Audit.at >= day0, M.Audit.actor.in_(list(staff)), M.Audit.action.in_(("feature.switch", "handy.change"))).order_by(M.Audit.id.desc()).limit(300)):      # only switches: staff also use LoopVib as people, with the same name
        m = re.match(r"asked: (.+?) (on|off):", a.detail or ""); q.append((a.at, staff[a.actor], m[2], _plain(m[1], 40)) if m else (a.at, staff[a.actor], "changed", _plain((a.detail or "").split("(")[0], 40)))
    q.sort(); return {"a": "; ".join(dict.fromkeys(f"{w} {d} {x}" for _, w, d, x in q if w))[:1900]}, f"{len(q)} changes of switches by staff today."

def forgotten(db: Session):
    from .config_resolver import resolve
    from .feature_registry import history
    now, f = M.now_ms(), resolve(db, None)["features"]; q = [(k, int((now - max(h.get("at") or 0 for h in rows)) / N.DAY)) for k, rows in history(db).items() if rows and f.get(k) is True]
    q.sort(key=lambda x: -x[1]); return {"a": ", ".join(f"{k} {n}" for k, n in q[:40])}, f"{len(q)} switches are on; the days since somebody last changed them."

def needs(db: Session):
    from .activity import ActiveDay, today
    from .feature_registry import META
    from .feature_center import inventory, switch_lines
    name = lambda k: _plain((inventory().get(k) or switch_lines().get(k) or {}).get("name") or k, 40)      # noqa: E731
    q = [(r, k) for k, m in META.items() for r in (m[3] if len(m) > 3 else []) if isinstance(r, str)]; most = Counter(r for r, _ in q).most_common(1)
    if not most: return {}, "No switch needs another one."
    s = most[0][0]; n = db.scalar(select(func.count()).select_from(ActiveDay).where(ActiveDay.day == today())) or 0
    return {"a": ", ".join(f"{name(r)} > {name(k)}" for r, k in q if r == s)[:1900], "s": name(s), "p": n}, f"The switch that most others need, and the {n} people who used LoopVib today."

def waiting(db: Session):
    now = M.now_ms(); q = len(_tickets(db)); staff = db.scalar(select(func.count(func.distinct(M.Audit.actor))).where(M.Audit.at > now - 8 * HOUR, M.Audit.action.like("support.%"))) or 0
    return {"q": q, "s": max(1, staff)}, f"{q} open help requests; {staff} of the staff answered in the last eight hours. The minutes for one case stay yours."

def helpers(db: Session):
    from .grievance_desk import assignee
    n: Counter = Counter()
    for t in _tickets(db):
        if (who := assignee(t)): n[str(who)] += 1
    out = []
    for i, k in n.most_common(30):
        u = db.get(M.User, i) or db.scalar(select(M.User).where(M.User.handle == i)); lang = str(((u.settings or {}).get("language") if u else None) or "en")[:2]
        if u: out.append(f"{_plain(u.name.split()[0], 20)} {lang} {k}")
    return ({"a": ", ".join(out)} if out else {}), f"{len(out)} helpers have open help requests now, with the language of their own app."

def twins(db: Session):
    from .error_desk import NS, keep
    keep(db); q = sorted(((r.value or {}) for r in db.scalars(select(M.KV).where(M.KV.ns == NS).limit(3000)) if not (r.value or {}).get("solved")), key=lambda v: -int(v.get("count") or 0))[:12]
    rows = [_plain(f"{v.get('module') or ''} {v.get('message') or ''}", 70) for v in q for _ in range(min(8, int(v.get("count") or 1)))]
    return {"a": "; ".join(rows)[:1900]}, f"The {len(q)} open faults that came most often; each at most eight times here. The whole list is on the page Faults."

def unanswered(db: Session):
    from . import search_pause as P
    from .search_ux import SearchLog as L
    n = func.count(func.distinct(L.who)); worst = func.max(L.results)      # L.who is another code every day, so people are only counted inside one day
    q = db.execute(select(L.q, n, worst).where(L.module == "glow", L.at > M.now_ms() - N.DAY).group_by(L.q).having(n >= P.PEOPLE).order_by(worst, n.desc(), L.q).limit(80)).all(); may = {w for w, _ in P.no_names(db, [(w, c) for w, c, _ in q])}; q = [x for x in q if x[0] in may][:20]
    return ({"a": ", ".join(f"{_plain(w, 40)} {r}" for w, c, r in q for _ in range(min(6, c)))[:1900]} if q else {}), f"{len(q)} searches in Glow of the last day that at least {P.PEOPLE} people made, without private names; the ones with the fewest results first."

_LIKE = str.maketrans({"0": "o", "1": "i", "l": "i", "|": "i", "5": "s", "3": "e", "4": "a", "$": "s", "_": "", ".": "", "-": "", "@": ""})
def _shape(h: str) -> str: return (h or "").lower().replace("rn", "m").replace("vv", "w").translate(_LIKE)

def alike(db: Session):
    now = M.now_ms(); known = {_shape(h): h for h in db.scalars(select(M.User.handle).where(M.User.verified == True, M.User.suspended == False).limit(20_000)) if h}      # noqa: E712
    new = db.scalars(select(M.User.handle).where(M.User.created_at > now - WEEK, M.User.verified == False).order_by(M.User.created_at.desc()).limit(20_000)).all(); hit = [(known[_shape(h)], h) for h in new if h and _shape(h) in known and known[_shape(h)] != h]      # noqa: E712
    return ({"a": hit[0][0].lstrip("@"), "b": hit[0][1].lstrip("@")} if hit else {}), f"{len(new)} new accounts of this week against {len(known)} verified names: {len(hit)} look alike." + (" The newest is shown." if hit else "")

def stars(db: Session):
    now, R = M.now_ms(), M.Review; top = db.execute(select(R.target_id, func.count()).where(R.type == "product", R.rating == 5, R.at > now - WEEK).group_by(R.target_id).order_by(func.count().desc()).limit(1)).first()
    if not top: return {}, "No five-star review came this week."
    rows = db.execute(select(R.at, M.User.created_at).join(M.User, M.User.id == R.author_id).where(R.type == "product", R.rating == 5, R.target_id == top[0], R.at > now - WEEK)).all(); days = Counter(6 - int((now - a) // N.DAY) for a, _ in rows)
    young = sum(1 for a, c in rows if a - (c or 0) < WEEK); return {"a": ", ".join(str(days.get(i, 0)) for i in range(7)), "w": round(100 * young / len(rows))}, f"The product with the most five-star reviews this week ({len(rows)})."

def turns(db: Session):
    from .models_shop_drivers import ShopJob as J
    since = M.now_ms() - N.DAY; q: dict[str, list] = {}
    for j in db.scalars(select(J).where(J.driver_id.is_not(None), J.over_at > since, J.pay_paise.is_not(None)).limit(5000)): q.setdefault(j.driver_id, []).append(j)
    rows = [(sum(j.pay_paise for j in js) / 100, max(0.5, (max(j.over_at for j in js) - min(j.at for j in js)) / HOUR)) for js in q.values()]
    return ({"a": "; ".join(f"Driver {i + 1} {p:.0f} {h:.1f}" for i, (p, h) in enumerate(rows[:25]))} if rows else {}), f"{len(rows)} drivers with paid jobs in the last day, without their names."

def growth(db: Session):
    from .activity import ActiveDay as D, today
    now = M.now_ms(); week = lambda k: db.scalar(select(func.count(func.distinct(D.user_id))).where(D.day.in_([today(now - (i + 7 * k) * N.DAY) for i in range(7)]))) or 0      # noqa: E731
    a, b = week(0), week(1); g = round(100 * (a / b - 1)) if b else 0
    return {"g": max(0, min(100, g))}, f"{a} people used LoopVib in the last seven days, {b} in the seven days before. The people of the busiest minute and what the server carries stay yours."

REAL = {"admin-shift-notes": shift_notes, "admin-the-day-in-sentences": day_words, "admin-forgotten-switches": forgotten, "admin-before-you-press": needs, "admin-honest-waiting-time": waiting, "group-even-helper-desk": helpers,
        "fast-fault-twins": twins, "web-searches-without-an-answer": unanswered, "safe-look-alike-names": alike, "shop-true-stars": stars, "move-whose-turn-to-earn": turns, "fast-bigger-server-day": growth}

NEED = {"admin-shift-notes": ("moderation.read", "support.read"), "admin-the-day-in-sentences": ("audit.read",), "admin-forgotten-switches": (), "admin-before-you-press": (), "admin-honest-waiting-time": ("support.read",), "group-even-helper-desk": ("support.read",),
        "fast-fault-twins": ("ops.read",), "web-searches-without-an-answer": ("analytics.read",), "safe-look-alike-names": ("users.read",), "shop-true-stars": ("moderation.read",), "move-whose-turn-to-earn": ("shop_money.read",), "fast-bigger-server-day": ("analytics.read",)}

def may(db: Session, a: M.User) -> list[str]:
    """The real numbers this member of staff can ask for now: the answer is on, and the desk behind it is theirs to read."""
    mine = user_perms(db, a); return sorted(i for i, n in NEED.items() if set(n) <= mine and H.everywhere(db, i))

@router.get("/admin/handy/{hid}/real")
def real(hid: str, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    if hid not in REAL: raise HTTPException(404, "There are no real numbers for this one")
    if not set(NEED[hid]) <= user_perms(db, a): raise HTTPException(403, "These numbers belong to a desk you can't read")
    if not H.everywhere(db, hid): raise HTTPException(409, "Switch this answer on first")
    v, said = REAL[hid](db); audit(db, a.handle, "handy.real", H.ITEMS[hid]["name"]); db.commit()
    return {"v": {k: x for k, x in v.items() if x not in ("", None)}, "from": said if v else said + " The example stays."}
