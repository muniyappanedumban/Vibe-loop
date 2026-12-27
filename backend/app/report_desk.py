"""What happens to a report after somebody sent it: staff see what it is about, "removed" really removes it, both people are told, another person decides the appeal, and
reports nobody opens raise an alert. General reports (POST /reports) and Speak Up tickets both use it."""
import re
from fastapi import HTTPException
from sqlalchemy import Text, case, cast, func, or_, select
from sqlalchemy.orm import Session
from . import models as M
from .security import audit

NS = "post_reports"      # key = the post. {"auto": when reports alone hid it} or {"kept": when staff looked and kept it}. Goes with the post (erase_extra.BY_POST)
HOUR = 3_600_000
KEPT_MS = 7 * 24 * HOUR      # a post staff kept isn't hidden by reports alone for a week; they still reach staff
LIVE = ("open", "reviewing", "assigned", "waiting", "internal", "escalated", "reopened")


# ---------- who may decide ----------
def may_decide(db: Session, a: M.User, t: M.Ticket, about: str | None):
    """Speak Up is answered by support. Its reports are decided by moderators too when safety.moderatorsSpeakUp is ON (OFF until the owner says yes)."""
    from .perms import perm, user_perms
    from .routes_speakup import CATEGORIES
    from .user_app import setting
    if a.role == "owner": return
    mine = user_perms(db, a); mod = "support.write" not in mine and "moderation.write" in mine and setting(db, "safety.moderatorsSpeakUp")
    perm("moderation" if mod else "support")(db.info["staff_request"], a, db)      # with the role's own limits
    if mod:
        if t.category not in CATEGORIES + ("legal_order",): raise HTTPException(403, "The support team answers this one")
    if about == a.id: raise HTTPException(403, "Somebody else has to handle a report about you")

# What a staff decision leaves in the audit log -> how it names the target. Asked only when an appeal is decided.
DECISIONS = ("moderation.removed", "speakup.update", "admin.user_update", "spam.suspend", "spam.restrict", "risk.suspend", "childsafety.report", "media.blocked", "copyright.takedown")
def decided_by(db: Session, a: M.User, ap: M.Appeal) -> bool:
    """Did this staff member take the decision that is appealed? In the last half year; a name is compared whole ("@ann" isn't "@anna")."""
    if ap.kind == "item": from .removed_content import item; return ((item(db, ap.user_id, ap.target) or {}).get("by")) == a.id
    names = {ap.target, ap.user_id}
    if ap.kind in ("ban", "restrict") and (u := db.get(M.User, ap.user_id)): names.add(u.handle)
    elif ap.kind not in ("ban", "restrict"): names = {ap.target}
    names = {n for n in names if n}; find = re.compile(r"(?<![\w.@-])(?:" + "|".join(re.escape(n) for n in sorted(names)) + r")(?![\w-]|\.\w)")
    rows = db.scalars(select(M.Audit.detail).where(M.Audit.actor == a.handle, M.Audit.action.in_(DECISIONS), M.Audit.at > M.now_ms() - 183 * 24 * HOUR,
                                                  or_(*[M.Audit.detail.contains(n, autoescape=True) for n in names])).order_by(M.Audit.at.desc()).limit(500))
    return any(find.search(d or "") and not (ap.kind == "ban" and "{" in d and "'suspended': True" not in d) for d in rows)      # admin.user_update: only when it suspended them

def other_person(db: Session, a: M.User, ap: M.Appeal):
    if a.role != "owner" and (ap.user_id == a.id or decided_by(db, a, ap)): raise HTTPException(403, "Somebody else has to look at this again: you took the first decision")


# ---------- what a report is about ----------
def same_target(t: str) -> list[str]:
    """Apps send a post as its id, "post:<id>" names the same one."""
    return [t, t.removeprefix("post:")] if t.startswith("post:") else [t, f"post:{t}"]

IN_KV = ("idea", "biz_update")      # the idea board, business updates

def found(db: Session, target: str) -> tuple[str, object | None]:
    from .report_target import _kinds
    kinds = _kinds(); kind, sep, i = target.partition(":")
    if kind in IN_KV: return kind, db.get(M.KV, (kind, i))
    if sep: return (kind, db.get(kinds[kind], i)) if kind in kinds else ("", None)      # an ad, or a kind this server doesn't know
    for kind in ("post", "user", "spark", "comment"):
        if (x := db.get(kinds[kind], target)): return kind, x
    return "", None

def whose(db: Session, kind: str, x) -> str | None:
    if x is None or kind in ("campaign", "ad"): return None
    if kind == "user": return x.id
    if kind in IN_KV: return (x.value or {}).get("by")
    if kind == "sticker": return (s.author_id if (s := db.get(M.Spark, x.spark_id)) else None)
    return next((v for c in ("author_id", "owner_id", "user_id", "by", "creator_id") if (v := getattr(x, c, None))), None)

def content(db: Session, target: str) -> dict:
    """For staff, when they open a report: the words, the files and whose it is."""
    from .report_target import state
    kind, x = found(db, target)
    if kind == "status" and x is None and (k := db.get(M.KV, ("mood_held", target[7:]))): return _held_mood(db, kind, k)
    d = {"kind": kind or None, "state": state(db, target), "text": "", "media": [], "by": None, "removed": False}
    if x is None: return d
    _fill(d, kind, x)
    d["text"] = d["text"][:2000]
    if (w := whose(db, kind, x)) and (p := db.get(M.User, w)): d["by"] = {"id": p.id, "handle": p.handle, "name": p.name}
    return d


def _held_mood(db: Session, kind: str, k) -> dict:
    """Its writer deleted it after the report: kept until staff decide (moods.py)."""
    p = db.get(M.User, k.value.get("user") or ""); m = (k.value.get("media") or {}).get("url")
    return {"kind": kind, "state": "gone", "text": k.value.get("text") or "", "media": [m] if m else [], "removed": True, "by": {"id": p.id, "handle": p.handle, "name": p.name} if p else None}


def _fill(d: dict, kind: str, x) -> None:
    """The words, files and whether it is taken down, by kind."""
    if kind == "post":
        from .layers import post_words
        d |= {"text": "\n".join(w for w in (x.text, post_words(x.canvas)) if w), "removed": bool(x.hidden), "media": list(dict.fromkeys(m for m in (x.media_url, *[s.get("url") if isinstance(s, dict) else s for s in (x.media or [])]) if isinstance(m, str)))}
    elif kind == "user": d |= {"text": str((x.profile or {}).get("bio") or ""), "removed": bool(x.suspended)}
    elif kind == "sticker": d["text"] = str({k: v for k, v in (x.config or {}).items() if isinstance(v, (str, list))})
    elif kind in IN_KV: d |= {"text": "\n".join(v for c in ("title", "body", "text") if isinstance(v := (x.value or {}).get(c), str) and v), "removed": x.value.get("status") == "hidden"}
    elif kind == "campaign": d["text"] = x.name if hasattr(x, "name") else x.id
    else: _fill_other(d, kind, x)


def _fill_other(d: dict, kind: str, x) -> None:
    d["text"] = "\n".join(v for c in ("title", "text", "body") if isinstance(v := getattr(x, c, None), str) and v)
    if kind == "spark": d |= {"media": [x.media_url] if x.media_url else [], "removed": x.include_ids == []}
    if kind == "status" and isinstance(x.media, dict) and x.media.get("url"): d["media"] = [x.media["url"]]
    if kind == "comment": d["removed"] = bool(x.held)
    if kind == "review": d["removed"] = x.status == "hidden"


# ---------- taking it away, and giving it back ----------
def take_post(db: Session, p: M.Post):
    from .loop_battles import forget_post
    p.hidden = True; forget_post(db, p.id)

def stay_down(db: Session, pid: str):
    """It is down for another reason now: staff who keep it after reports don't bring it back."""
    if (r := db.get(M.KV, (NS, pid))): db.delete(r)

def kept(db: Session, p: M.Post):
    """Staff looked and it may stay. If only the number of reports had hidden it, it is back."""
    r = db.get(M.KV, (NS, p.id)); a = db.get(M.User, p.author_id)
    if r and (r.value or {}).get("auto") and p.hidden and a and not (a.settings or {}).get("deletedAt") and not db.get(M.KV, ("post_deleted", p.id)):
        p.hidden = False; tell(db, p.author_id, "Your post is back", "It was hidden after some reports. We looked, and it can stay.")
    db.merge(M.KV(ns=NS, key=p.id, value={"kept": M.now_ms()}))

def kept_at(db: Session, pid: str) -> int:
    """Reports from before staff looked don't count again."""
    r = db.get(M.KV, (NS, pid)); return ((r.value or {}).get("kept") or 0) if r else 0
def kept_lately(db: Session, pid: str) -> bool: return kept_at(db, pid) > M.now_ms() - KEPT_MS

def give_back(db: Session, p: M.Post):
    """An appeal succeeded. Not past its author, who deleted it (routes_archive.taken_away writes post_deleted), nor past a copyright takedown that stands."""
    from .routes_copyright import CopyrightNotice as C
    if db.get(M.KV, ("post_deleted", p.id)): raise HTTPException(409, "Its author has deleted it. Keep the decision.")
    if db.scalar(select(C.id).where(C.post_id == p.id, C.status.in_(("taken_down", "countered"))).limit(1)): raise HTTPException(409, "It is down after a copyright notice. Answer that first.")
    p.hidden = False; kept(db, p)

CHILDREN = re.compile(r"child|minor|under.?age|under.?18|\bkids?\b|\bteen|porn|csam|csae|pocso|grooming", re.I)      # whoever it is about isn't told: it could warn somebody who is being looked into

def hidden_by_reports(db: Session, p: M.Post):
    p.hidden = True; db.merge(M.KV(ns=NS, key=p.id, value={"auto": M.now_ms()}))
    if not any(CHILDREN.search(x or "") for x in db.scalars(select(M.Report.reason).where(M.Report.target.in_(same_target(p.id))).distinct().limit(200))): tell(db, p.author_id, "Your post is hidden while we look at it", "Several people reported it. If it's within the House Rules, it comes back.")

def tell(db: Session, uid: str | None, title: str, body: str, route: str = "AccountStanding"):
    if uid and db.get(M.User, uid): db.add(M.Notice(user_id=uid, kind="system", title=title, body=body, route=route))

def taken_down(db: Session, uid: str | None, post: bool):
    tell(db, uid, "Something you shared was taken down", "It goes against the House Rules. " + ("If you think that's a mistake, ask us to look again." if post else "If you think that's a mistake, write to us in Speak Up."), "AccountStanding" if post else "SpeakUp")

NAMES = {"comment": "Comment", "spark": "Blink", "status": "Mood", "sticker": "Blink sticker", "review": "Review", "job": "Job", "idea": "Idea", "biz_update": "Business update", "product": "Product"}
def product_off(db: Session, p: M.Product) -> None:
    """Out of every list. In the shop it is blocked too: only hidden, the store's next change brought it back."""
    from .models_shop import ShopItem
    p.active = False
    if i := db.get(ShopItem, p.id, with_for_update=True, populate_existing=True): i.state, i.reason = "blocked", "Taken out after a report"
def remove(db: Session, a: M.User, kind: str, x, target: str, quiet: bool = False) -> tuple[bool, str]:
    """(was something done, what staff are told). quiet: the person isn't told. Caller commits."""
    if x is None: return False, "It was gone already."
    uid = whose(db, kind, x)
    if kind == "user":
        if quiet: return False, "They weren't told, because this is about children. Use Child safety."
        tell(db, uid, "A heads-up from the LoopVib team", "Your account was reported and something on it goes against the House Rules. Repeat issues can lead to a suspension.", "AccountStanding")
        return True, "They were warned. To suspend the account, open it under Users."
    if kind == "campaign": return False, "Nothing was taken down: ads are stopped under Ads."
    if kind == "biz_update":      # as its own route asks (routes_business_buzz.staff_remove)
        from .perms import user_perms
        if "content.write" not in user_perms(db, a): raise HTTPException(403, "Requires permission: content.write")
    again = True
    if kind == "post": take_post(db, x)
    else:
        from . import removed_content as B
        label = NAMES.get(kind, "Something you shared") + ": " + content(db, target)["text"]
        with B.recording(db) as seen:
            if kind == "comment": x.held = True      # only its writer still sees it
            elif kind == "spark": x.include_ids, x.expires_at = [], M.now_ms()      # out of the tray, chains and highlights; its author still has it
            elif kind == "review": x.status = "hidden"
            elif kind == "job": x.status = "removed"
            elif kind == "product": product_off(db, x)      # never deleted: orders, bills and reviews name it
            elif kind == "idea": x.value = {**x.value, "status": "hidden"}
            else:      # a Mood, a sticker, a business update
                if kind == "status": B.close_file(db, x); __import__("app.mood_archive", fromlist=["forget"]).forget(db, x.id)      # kept by its owner: an appeal that succeeds puts that back too
                db.delete(x)
        again = B.save(db, uid, label, kind, a.id, seen, quiet)
    if not quiet: taken_down(db, uid, again)
    return True, ""

def decide(db: Session, a: M.User, r: M.Report, status: str, code: str) -> str:
    """One decision for every open report about the same thing. Caller commits."""
    kind, x = found(db, r.target); done, note = False, ""
    if x is not None and whose(db, kind, x) == a.id and a.role != "owner": raise HTTPException(403, "Somebody else has to handle a report about you")
    rows = [r] if status == "escalated" else [r, *db.scalars(select(M.Report).where(M.Report.target.in_(same_target(r.target)), M.Report.status.in_(("open", "escalated")), M.Report.id != r.id).limit(5000))]
    for q in rows: q.status, q.reason_code = status, code
    if status == "removed": done, note = remove(db, a, kind, x, r.target, bool(CHILDREN.search(code))) if kind or ":" not in r.target and r.target != "general" else (False, "Nothing was taken down: it has its own page.")
    if kind == "status" and (x is None or status != "removed"):
        from .moods import decided; decided(db, r, a.handle)      # one its writer deleted meanwhile: what was held back for staff can go
    if status == "approved" and kind == "post" and x: kept(db, x)
    if status != "escalated" and r.target != "general":
        who = {q.reporter_id for q in rows} - {whose(db, kind, x)}
        for uid in who: db.add(M.Notice(user_id=uid, kind="system", title="We looked at your report", route="SpeakUp",
                                        body="It went against the House Rules and we acted. Thanks for speaking up." if done else "Thanks for speaking up. We looked into it." if status == "removed" else "It's within the House Rules, so it stays. You can mute or block the person anytime."))
    audit(db, a.handle, f"moderation.{status}", f"{r.id} {code} {r.target}"); return note


# ---------- what waits ----------
def ticket_order():
    """Open ones first: urgent before high before normal, then who has waited longest. Closed ones: the newest."""
    from .routes_speakup import DONE
    done = M.Ticket.status.in_(DONE)
    return (case((done, 1), else_=0), case((done, 0), (M.Ticket.priority == "urgent", 0), (M.Ticket.priority == "high", 1), else_=2), case((done, -M.Ticket.at), else_=M.Ticket.at))

def report_order():
    live = M.Report.status.in_(("open", "escalated"))
    return (case((live, 0), else_=1), case((live, M.Report.at), else_=-M.Report.at), M.Report.id)

def payout_order():
    """Payouts to decide first, then those approved or on their way, who has waited longest on top; then the newest of the rest."""
    s, t = M.Payout.status, M.Payout.at; ask, go = s == "pending_review", s.in_(("approved", "processing"))
    return (case((ask, 0), (go, 1), else_=2), case((or_(ask, go), t), else_=-t), M.Payout.id)

def privacy_order():
    """The same for requests about a person's data: to do, then with a day set, then done."""
    s, t = M.PrivacyRequest.status, M.PrivacyRequest.at; ask, dated = s == "pending", s == "scheduled"
    return (case((ask, 0), (dated, 1), else_=2), case((or_(ask, dated), t), else_=-t), M.PrivacyRequest.id)

def seen_by(db: Session, a: M.User) -> list:
    """The reports this staff member may see, in the list and in every count: only their states, and none about themselves (who reported them stays unknown to them)."""
    from .report_target import of_person
    from .staff_security import report_in_zones, staff_zones
    out = [report_in_zones(z)] if (z := staff_zones(db, a)) else []
    return out if a.role == "owner" else [*out, *(M.Report.target.not_in(q) for q in of_person(a.id))]

def _beside(db: Session, before: int) -> dict[str, int]:
    """Reports that lie on a desk of their own and that nobody closed since `before`: by the name of the desk."""
    from .biz_api import REPORTS
    from .models_hiring import Job
    from .pay_direct import PROBLEM
    old = lambda x: isinstance(x, dict) and (x.get("at") or 0) < before      # noqa: E731
    jobs = db.scalars(select(Job.reports).where(Job.status.in_(("open", "paused")), cast(Job.reports, Text).not_in(("[]", "null"))).limit(500))
    cheers = db.get(M.KV, ("cheer", "reports"))
    n = lambda *w: sum(old(v) for v in db.scalars(select(M.KV.value).where(*w).limit(1000)))      # noqa: E731
    return {"about jobs (Work desk)": sum(any(old(x) for x in j or []) for j in jobs), "about secret cheers": sum(old(x) for x in ((cheers.value if cheers else None) or {}).get("items") or []),
            "about businesses (Business API)": n(M.KV.ns == REPORTS), "about payments (My UPI)": n(M.KV.ns == PROBLEM, M.KV.value["state"].as_string() == "open")}

def waiting(db: Session) -> list[dict]:
    """For alert_sink, every minute: two counts. "open" = nobody has touched it."""
    now = M.now_ms(); n = lambda *w: db.scalar(select(func.count()).select_from(M.Ticket).where(M.Ticket.status == "open", *w)) or 0      # noqa: E731
    urgent = n(M.Ticket.priority == "urgent", M.Ticket.at < now - HOUR); old = n(M.Ticket.at < now - 20 * HOUR)      # every report is acknowledged within 24 hours (IT Rules 2021)
    plain = db.scalar(select(func.count()).select_from(M.Report).where(M.Report.status == "open", M.Report.at < now - 24 * HOUR)) or 0
    beside = _beside(db, now - 24 * HOUR); more = "".join(f", {k} {name}" for name, k in beside.items() if k)
    book = "Admin → Speak Up Desk, and Moderation"
    return [{"key": "reports_urgent", "firing": urgent > 0, "severity": "high", "title": "Urgent reports are waiting", "detail": f"{urgent} urgent for more than an hour", "runbook": book},
            {"key": "reports_waiting", "firing": old + plain + sum(beside.values()) > 0, "severity": "medium", "title": "Reports nobody has opened", "detail": f"{old} in Speak Up, {plain} in Moderation{more}, for about a day", "runbook": book}]

def tell_staff(db: Session, alerts: list[dict]):
    """Also without a webhook: who decides gets a notice, once a day for each kind while it lasts. Caller commits."""
    from .perms import staff_with
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    if db.get_bind().dialect.name == "postgresql":      # two runs at once (the alerts job on two servers, or a request beside it): one row, taken in turn, never two inserts
        db.execute(pg_insert(M.KV).values(ns="ops", key="reports_told", value={}).on_conflict_do_nothing())
    row = db.get(M.KV, ("ops", "reports_told"), with_for_update=True, populate_existing=True); told = dict((row.value if row else None) or {}); now = M.now_ms()
    if (told.get("swept") or 0) < now - 24 * HOUR:
        from .removed_content import sweep; sweep(db); told["swept"] = now; db.merge(M.KV(ns="ops", key="reports_told", value=dict(told)))
    due = [a for a in alerts if a["key"].startswith("reports_") and a["firing"] and (told.get(a["key"]) or 0) < now - 24 * HOUR]
    if not due: return
    for u in staff_with(db, "moderation.write", "support.write"):
        for a in due: db.add(M.Notice(user_id=u.id, kind="system", title=a["title"], body=a["detail"] + ". Open the admin console.", route="Notifications"))
    for a in due: told[a["key"]] = now
    db.merge(M.KV(ns="ops", key="reports_told", value=told))
