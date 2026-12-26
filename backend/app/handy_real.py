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


def _said(q: list[str], sep: str = "; ", n: int = 1900) -> tuple[str, str]:
    """Whole rows only, as many as the box holds, and the words that say so when some stay out."""
    out: list[str] = []
    for x in q:
        if len(sep.join([*out, x])) > n: break
        out.append(x)
    return sep.join(out), "" if len(out) == len(q) else f" The first {len(out)} of {len(q)} are shown."

def _open(cats: bool = False):
    """The open help requests; cats: only those of the support desk, not reports of Speak Up, grievances or legal orders."""
    from .support_desk import OPEN_STATES, SUPPORT_CATS
    return [M.Ticket.status.in_(OPEN_STATES), *([M.Ticket.category.in_(SUPPORT_CATS)] if cats else [])]

KIND = {"user": "person", "spark": "Blink", "campaign": "ad", "msg": "message", "town": "Hood", "biz_update": "business update", "job": "job", "general": "part of the app"}
GRAVE = re.compile(r"child|\bminors?\b|under ?age|suicid|self.?harm|threat|violen|\bkill|terror|\brape", re.I); BAD = re.compile(r"scam|fraud|cheat|\bnud(?:e|ity)|sexual|blackmail|\bhack|harass|\bhate", re.I)
def _kind(db: Session, targets: list[str]) -> dict[str, str]:
    """What was reported, in a word. A bare id is looked up: it is a person's, a post's, a Blink's or a comment's (report_target)."""
    bare = {t for t in targets if ":" not in t and t != "general"}; found = {i: w for m, w in ((M.Comment, "comment"), (M.Spark, "Blink"), (M.Post, "post"), (M.User, "person")) for i in (db.scalars(select(m.id).where(m.id.in_(bare))) if bare else ())}
    return {t: found.get(t, "thing that is gone") if t in bare else KIND.get(t.split(":")[0], _plain(t.split(":")[0].replace("_", " "), 20)) for t in targets}

def shift_notes(db: Session, me: M.User):
    now = M.now_ms(); from .report_desk import LIVE; from .report_target import of_person
    T, R = M.Ticket, M.Report; mine = {i for x in of_person(me.id) for i in db.scalars(x)}      # nobody reads here that they were reported themselves
    q = [(f"Help request {t.code} {_plain(t.category.replace('_', ' '), 20)}", (now - t.at) / HOUR, {"urgent": 3, "high": 2}.get(t.priority, 1)) for t in db.execute(select(T.code, T.category, T.at, T.priority, T.target_id).where(*_open())) if t.target_id not in mine]
    rows = [r for r in db.execute(select(R.target, R.reason, R.reason_code, R.at).where(R.status.in_(LIVE))) if r.target not in mine]; kind = _kind(db, [r.target for r in rows])
    for r in rows: why = f"{r.reason_code or ''} {r.reason or ''}"; q.append((f"Report: {kind[r.target]}", (now - r.at) / HOUR, 3 if GRAVE.search(why) else 2 if BAD.search(why) else 1))
    q.sort(key=lambda x: (-x[2], -x[1])); a, cut = _said([f"{n} {h:.0f} {k}" for n, h, k in q[:25]]); return {"a": a}, f"{len(q)} open help requests and reports, the most urgent first." + (cut or (f" The first 25 of {len(q)} are shown." if len(q) > 25 else ""))

def day_words(db: Session, me: M.User):
    day0 = (M.now_ms() + 19_800_000) // N.DAY * N.DAY - 19_800_000; staff = {u.handle: u.handle.lstrip("@") for u in db.scalars(select(M.User).where(M.User.role.in_(STAFF_ROLES)).limit(500)) if u.handle}
    from .feature_registry import history
    q = [(h.get("at") or 0, _plain(str(h.get("byHandle") or "").lstrip("@"), 20), "changed", k) for k, rows in history(db).items() for h in rows if (h.get("at") or 0) >= day0]
    for a in db.scalars(select(M.Audit).where(M.Audit.at >= day0, M.Audit.actor.in_(list(staff)), M.Audit.action.in_(("feature.switch", "handy.change"))).order_by(M.Audit.id.desc()).limit(300)):      # only switches: staff also use LoopVib as people, with the same name
        m = re.match(r"asked: (.+?) (on|off):", a.detail or ""); q.append((a.at, staff[a.actor], m[2], _plain(m[1], 40)) if m else (a.at, staff[a.actor], "changed", _plain((a.detail or "").split("(")[0], 40)))
    q.sort(); a, cut = _said(list(dict.fromkeys(f"{w} {d} {x}" for _, w, d, x in q if w))); return {"a": a}, f"{len(q)} changes of switches by staff today; the same change twice is written once." + cut

def forgotten(db: Session, me: M.User):
    from .config_resolver import resolve
    from .feature_registry import history
    now, f = M.now_ms(), resolve(db, None)["features"]; last = {k: max(h.get("at") or 0 for h in rows) for k, rows in history(db).items() if rows}
    for d, at in db.execute(select(M.Audit.detail, func.max(M.Audit.at)).where(M.Audit.action == "feature.switch").group_by(M.Audit.detail)):      # the short way to switch writes only here
        if m := re.match(r"asked: (\S+) (?:on|off):", d or ""): last[m[1]] = max(last.get(m[1], 0), at)
    q = sorted(((k, int((now - at) / N.DAY)) for k, at in last.items() if at and f.get(k) is True), key=lambda x: -x[1]); a, cut = _said([f"{k} {n}" for k, n in q], ", ")
    return {"a": a}, f"{len(q)} switches are on and were changed by staff at least once: the days since the last change, not since somebody used them." + cut

def needs(db: Session, me: M.User):
    from .activity import ActiveDay, today
    from .feature_registry import META
    from .feature_center import inventory, switch_lines
    name = lambda k: _plain((inventory().get(k) or switch_lines().get(k) or {}).get("name") or k, 40)      # noqa: E731
    q = [(r, k) for k, m in META.items() for r in (m[3] if len(m) > 3 else []) if isinstance(r, str)]; most = Counter(r for r, _ in q).most_common(1)
    if not most: return {}, "No switch needs another one."
    s = most[0][0]; n = db.scalar(select(func.count()).select_from(ActiveDay).where(ActiveDay.day == today())) or 0
    a, cut = _said([f"{name(r)} > {name(k)}" for r, k in q if r == s], ", ")
    return {"a": a, "s": name(s), "p": n}, f"Only what needs {name(s)}, the switch that most others need; and the {n} people who used LoopVib today, not only this part." + cut

def waiting(db: Session, me: M.User):
    now = M.now_ms(); q = db.scalar(select(func.count()).select_from(M.Ticket).where(*_open(True))) or 0
    staff = db.scalar(select(func.count(func.distinct(M.Audit.actor))).where(M.Audit.at > now - 8 * HOUR, M.Audit.action.in_(("support.reply", "support.set")), M.Audit.actor.in_(select(M.User.handle).where(M.User.role.in_(STAFF_ROLES))))) or 0
    return {"q": q, "s": max(1, staff)}, f"{q} open help requests; {staff} of the staff worked on one in the last eight hours" + ("" if staff else ", so it counts with one") + ". The minutes for one case stay yours."

def helpers(db: Session, me: M.User):
    from .grievance_desk import assignee
    n = Counter(str(w) for t in db.scalars(select(M.Ticket).where(*_open(True))) if (w := assignee(t))); out = []
    for u in db.scalars(select(M.User).where(M.User.role.in_(STAFF_ROLES), M.User.suspended == False).order_by(M.User.handle).limit(500)):      # noqa: E712
        if "support.write" not in user_perms(db, u) or not u.handle: continue
        lang = str((u.settings or {}).get("lang") or (u.profile or {}).get("lang") or "en")[:2]; out.append((n[u.id] + n[u.handle], f"{_plain(u.handle.lstrip('@'), 30)} {lang}"))
    a, cut = _said([f"{w} {k}" for k, w in sorted(out)], ", "); return {"a": a}, f"{len(out)} of the staff may answer help requests; {sum(1 for k, _ in out if not k)} have none open. The language is the one of their own app." + cut

def twins(db: Session, me: M.User):
    from .error_desk import NS, keep
    keep(db); q = sorted(((r.value or {}) for r in db.scalars(select(M.KV).where(M.KV.ns == NS).limit(3000)) if not (r.value or {}).get("solved")), key=lambda v: -int(v.get("count") or 0))[:12]
    rows = [_plain(f"{v.get('module') or ''} {v.get('message') or ''}", 70) for v in q for _ in range(min(8, int(v.get("count") or 1)))]
    a, cut = _said(rows); return {"a": a}, f"The {len(q)} open faults that came most often; each at most eight times here. The whole list is on the page Faults." + cut

def unanswered(db: Session, me: M.User):
    from . import search_pause as P
    from .search_ux import SearchLog as L
    n = func.count(func.distinct(L.who)); worst = func.max(L.results)      # L.who is another code every day, so people are only counted inside one day
    q = db.execute(select(L.q, n, worst).where(L.module == "glow", L.at > M.now_ms() - N.DAY).group_by(L.q).having(n >= P.PEOPLE).order_by(worst, n.desc(), L.q).limit(80)).all(); may = {w for w, _ in P.no_names(db, [(w, c) for w, c, _ in q])}; q = [x for x in q if x[0] in may][:20]
    a, cut = _said([f"{_plain(w, 40)} {r}" for w, c, r in q for _ in range(min(6, c))], ", "); return {"a": a}, f"{len(q)} searches in Glow of the last day that at least {P.PEOPLE} people made, without private names; the ones with the fewest results first." + cut

_LIKE = str.maketrans({"0": "o", "1": "i", "l": "i", "|": "i", "5": "s", "3": "e", "4": "a", "$": "s", "_": "", ".": "", "-": "", "@": ""})
def _shape(h: str) -> str: return (h or "").lower().replace("rn", "m").replace("vv", "w").translate(_LIKE)

def alike(db: Session, me: M.User):
    now, U = M.now_ms(), M.User; known = {_shape(h): h for h in db.scalars(select(U.handle).where(U.badge == True, U.suspended == False)) if h}      # noqa: E712
    new = [h for h in db.scalars(select(U.handle).where(U.created_at > now - WEEK, U.badge == False, U.verified == True, U.suspended == False).order_by(U.created_at.desc())) if h]; hit = [(known[_shape(h)], h) for h in new if _shape(h) in known]      # noqa: E712  badge = the tick, verified = sign-up is finished
    return ({"a": hit[0][0].lstrip("@"), "b": hit[0][1].lstrip("@")} if hit else {}), f"{len(new)} new accounts of this week against {len(known)} names with the tick: {len(hit)} look alike." + (" The newest is shown." if hit else "")

def stars(db: Session, me: M.User):
    now, R = M.now_ms(), M.Review; top = db.execute(select(R.target_id, func.count()).where(R.type == "product", R.status == "visible", R.rating == 5, R.at > now - WEEK).group_by(R.target_id).order_by(func.count().desc()).limit(1)).first()
    if not top: return {}, "No five-star review came this week."
    rows = db.execute(select(R.at, M.User.created_at).join(M.User, M.User.id == R.author_id).where(R.type == "product", R.status == "visible", R.rating == 5, R.target_id == top[0], R.at > now - WEEK)).all(); days = Counter(6 - int((now - a) // N.DAY) for a, _ in rows)
    name = _plain(getattr(db.get(M.Product, top[0]), "title", None) or "a product that is gone", 60); young = sum(1 for a, c in rows if a - (c or 0) < WEEK); return {"a": ", ".join(str(days.get(i, 0)) for i in range(7)), "w": round(100 * young / len(rows))}, f"{name}: {len(rows)} five-star reviews this week, the most of all products."

def turns(db: Session, me: M.User):
    from .models_shop_drivers import ShopJob as J
    since = M.now_ms() - N.DAY; q: dict[str, list] = {}
    for j in db.scalars(select(J).where(J.driver_id.is_not(None), J.state == "delivered", J.over_at > since, J.pay_paise.is_not(None)).limit(5000)): q.setdefault(j.driver_id, []).append(j)
    rows = [(sum(j.pay_paise for j in js) / 100, max(0.5, (max(j.over_at for j in js) - min(j.at for j in js)) / HOUR)) for js in q.values()]
    return ({"a": "; ".join(f"Driver {chr(65 + i)} {p:.0f} {h:.1f}" for i, (p, h) in enumerate(rows[:25]))} if rows else {}), f"{len(rows)} drivers who delivered in the last day, with letters for names; the hours run from the first job to the last delivery." + (f" The first 25 of {len(rows)} are shown." if len(rows) > 25 else "")      # letters: the first number of a row is the money

def growth(db: Session, me: M.User):
    from .activity import ActiveDay as D, today
    now = M.now_ms(); week = lambda k: db.scalar(select(func.count(func.distinct(D.user_id))).where(D.day.in_([today(now - (i + 7 * k) * N.DAY) for i in range(7)]))) or 0      # noqa: E731
    a, b = week(0), week(1); g = round(100 * (a / b - 1)) if b else 0
    return {"g": max(0, min(100, g))}, f"{a} people used LoopVib in the last seven days, {b} in the seven days before." + ("" if b else " Without anybody the week before there is no growth to count.") + (f" That is {g} %; the box ends at 100." if g > 100 else " Fewer people came, so growth is 0." if g < 0 else "") + " The people of the busiest minute and what the server carries stay yours."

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
    v, said = REAL[hid](db, a); audit(db, a.handle, "handy.real", H.ITEMS[hid]["name"]); db.commit()
    return {"v": {k: x for k, x in v.items() if x not in ("", None)}, "from": said if any(v.values()) else said + " The example stays."}
