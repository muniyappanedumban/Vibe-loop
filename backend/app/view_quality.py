"""Which views count for a creator's income (owner 16 Dec, module 33; features.qualifiedViews, OFF). Counts only: this file knows nothing of money.

The one signal is the one that is there: POST /me/views (a batch about every 10 s) and, for a live, the app's own "I am still here" every 30 s.
  1. credit(): how much of the reported time the server's clock allows. "60 seconds" two seconds after the start is two seconds.
  2. decide(): THE function that says about one view: ("ok" | "out" | "short", reason). Asked once, at the ping with which the view becomes long enough.
  3. close_day(): after midnight in India each video's day becomes one row of numbers (view_days). What looks odd waits there for staff.
  4. qualified(): what the income engine asks (INCOME_API.md); totals(): the creator's page.
Who watched is in no list: view_marks holds a keyed mark that is different for every video. Clearing one's history changes no count.
Posts (pictures, words, sound) count like videos by their time on screen; a Blink (story) counts when it is opened (POST /sparks/{id}/view), under the same checks. Each kind
waits for its own rules: a post needs minSec typed (it has no length for a share). Admin's rate for "post" and "story" earns on these (vibeloop10's check, 27 Dec).
Not recorded at all, so without a number: the creator's own views, people under 18, people without an account, posts the person may not see (blocked pairs too).
Every limit is typed in admin. While one that is needed is missing, nothing counts."""
import datetime as dt
import hashlib, hmac
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, StringConstraints
from sqlalchemy import delete, exists, func, select, true, update
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .kvutil import insert_once, kv_lock
from .models_signals import PostView as V
from .models_views import ViewDay as D, ViewMark as K
from .perms import is_staff, perm
from .security import audit, current_user

Why = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]      # blanks are no reason
router = APIRouter(tags=["views"])
BASE["features"].setdefault("qualifiedViews", False)
NS = "counted_views"
BEAT, GAP, LIVE_GAP = 15_000, 600_000, 60_000      # how the app reports: a batch each 10 s, after a break at most this much; a live each 30 s. Not rules: admin's rules are below.
LATE = 10 * 60_000                                 # a batch that is still on its way at midnight
PAGE = 200
# name: (from, to). None in the stored rules = not set.
RULES = {"minSec": (1, 3600), "share": (1, 100), "minLen": (1, 3600), "againDays": (1, 365), "liveMinSec": (1, 86_400),
         "newDays": (1, 365), "newShare": (1, 100), "sameNet": (1, 1_000_000), "sameDevice": (1, 1000), "dayNet": (1, 1_000_000), "dayDevice": (1, 10_000), "linkShare": (1, 100),
         "jumpTimes": (2, 1000), "jumpFrom": (1, 100_000_000), "jumpDays": (1, 365), "longFrom": (1, 86_400)}
CHECKS = ("againDays", "newDays", "newShare", "sameNet", "sameDevice", "dayNet", "dayDevice", "linkShare", "jumpTimes", "jumpFrom", "jumpDays")      # the checks for false views: no switch goes round them
REASONS = ("short", "own", "staff", "guest", "account", "under18", "promoted", "repeat", "too_short_video", "removed", "staff_decision")


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "qualifiedViews")      # asked once per request

def rules(db: Session) -> dict:
    r = db.get(M.KV, (NS, "rules")); v = (r.value if r else None) or {}
    return {**{k: (v.get("set") or {}).get(k) for k in RULES}, "v": int(v.get("v") or 0)}

def missing(r: dict, kind: str) -> list[str]:
    """The rules still to be typed before anything of this kind counts."""
    first = [] if kind == "live" or r["minSec"] or (r["share"] and kind == "video") else ["minSec"]      # a post or a Blink has no length: only seconds can be asked
    if kind == "live" and not r["liveMinSec"]: first = ["liveMinSec"]
    return first + [k for k in CHECKS if r[k] is None]

def mark(label: str, *parts: str, n: int = 32) -> str:
    from .hmac_keys import subkey
    return hmac.new(subkey("views." + label), "|".join(parts).encode(), hashlib.sha256).hexdigest()[:n]

def viewer_key(item_id: str, uid: str) -> str: return mark("who", item_id, uid)

def need_ms(r: dict, kind: str, length_ms: int | None) -> int | None:
    """How long this one has to be watched. None: the length isn't known and a share of it is asked."""
    if kind == "live": return r["liveMinSec"] * 1000
    if kind in ("post", "story"): return (r["minSec"] or 0) * 1000
    if r["share"] and not length_ms: return None
    a = max((r["minSec"] or 0) * 1000, (r["share"] or 0) * (length_ms or 0) // 100)
    return min(a, length_ms) if length_ms else a


def credit(gap_ms: int | None, reported: int, most: int = GAP) -> int:
    """The time that can really have passed. gap_ms: since the same person's last report, None = the first one."""
    room = BEAT if gap_ms is None or gap_ms > most else max(0, gap_ms)
    return min(max(0, reported), room)


def decide(db: Session, kind: str, item_id: str, author_id: str, viewer: M.User | None, ms: int, day: str, length_ms: int | None = None, r: dict | None = None, guests: tuple | list = ()) -> tuple[str, str]:
    """One view of one person: ("ok", ""), ("out", reason) or ("short", "short"). ms = the time the server allowed, not what the app says. Writes nothing."""
    from .adult import is_minor
    r = r or rules(db)
    if not on(db) or missing(r, kind): return "out", "not_counting"
    if viewer is None or viewer.suspended: return "out", "account"
    if viewer.id == author_id: return "out", "own"
    if viewer.id in guests: return "out", "guest"
    if is_minor(viewer): return "out", "under18"
    need = need_ms(r, kind, length_ms)
    if kind != "story" and (need is None or ms < need): return "short", "short"      # a Blink is open for its few seconds or not at all: opening it is the view
    if is_staff(viewer): return "out", "staff"
    if kind == "video" and r["minLen"] and length_ms and length_ms < r["minLen"] * 1000: return "out", "too_short_video"
    if kind != "live" and promoted(db, item_id, viewer.id, day): return "out", "promoted"
    since = (dt.date.fromisoformat(day) - dt.timedelta(days=r["againDays"])).isoformat()      # 1 = once a day
    if db.scalar(select(K.id).where(K.item_id == item_id, K.viewer == viewer_key(item_id, viewer.id), K.day > since, K.day != day, K.state == "ok").limit(1)): return "out", "repeat"
    return "ok", ""


def promoted(db: Session, pid: str, uid: str, day: str) -> bool:
    """Shown to this person that day by a boost or an ad, paid or given by staff."""
    from .models_ads import AdEvent as A, Campaign as C
    from .spark_boost import BoostImpression as B, SparkBoost as S
    return bool(db.scalar(select(S.id).join(B, B.boost_id == S.id).where(S.target_id == pid, B.viewer_id == uid, B.day == day).limit(1))
                or db.scalar(select(A.id).join(C, C.id == A.campaign_id).where(A.user_id == uid, A.day == day, C.post_id == pid).limit(1)))


def _from(db: Session, u: M.User, day: str, ip: str, r: dict) -> dict:
    ses = db.get(M.AuthSession, db.info.get("vl_sid") or ""); dev = ses.device_id if ses else ""
    return {"net": mark("net", day, ip, n=16) if ip else "", "dev": mark("dev", day, dev, n=16) if dev else "",
            "fresh": int(bool(r["newDays"]) and M.now_ms() - (u.created_at or 0) < r["newDays"] * 86_400_000)}

def kind_of(p: M.Post) -> str: return "video" if p.media_kind == "video" else "post"

def length_of(db: Session, p: M.Post) -> int | None:
    import re
    m = re.match(r"^/media/([\w-]{3,40})\.", p.media_url or ""); f = db.get(M.MediaFile, m.group(1)) if m else None
    return int(f.duration_sec * 1000) if f and f.duration_sec else None


class Watch:
    """One batch of one person. Made before record() writes; None-like (`live` False) while the switch is off, so nothing costs anything then."""
    def __init__(self, db: Session, u: M.User, ip: str = ""):
        self.live = on(db); self.db, self.u, self.ip = db, u, ip
        if not self.live: return
        self.r = rules(db); self.kinds = {k for k in ("video", "post") if not missing(self.r, k)}; self.live = bool(self.kinds)
        if not self.live: return
        db.execute(select(func.pg_advisory_xact_lock(func.hashtext("views:" + u.id))))      # two phones at the same moment share one clock
        last = db.scalar(select(func.max(V.last_at)).where(V.viewer_id == u.id)); self.now = M.now_ms()
        self.left = credit(None if last is None else self.now - last, 1 << 40)

    def take(self, p: M.Post, reported: int) -> int:
        if not self.live or kind_of(p) not in self.kinds: return 0
        n = min(max(0, reported), self.left); self.left -= n; return n

    def after(self, p: M.Post, day: str, source: str) -> None:
        """The ping is written. Long enough now? Then it is decided, once."""
        if not self.live or (kind := kind_of(p)) not in self.kinds: return
        db, u = self.db, self.u
        row = db.execute(select(V.id, V.ok_ms, V.qual).where(V.post_id == p.id, V.viewer_id == u.id, V.day == day)).one()
        if row.qual: return
        length = length_of(db, p) if kind == "video" else None; state, why = decide(db, kind, p.id, p.author_id, u, row.ok_ms, day, length, self.r)
        if state == "short": return
        new = insert_once(db, K, kind=kind, author_id=p.author_id, item_id=p.id, viewer=viewer_key(p.id, u.id), day=day, state=state, reason=why, ms=0, link=int(source == "share"), last_at=self.now, **_from(db, u, day, self.ip, self.r))
        db.execute(update(V).where(V.id == row.id).values(qual=state if new else "had"))      # had: counted earlier today, the history was cleared since


def story_seen(db: Session, s: M.Spark, u: M.User, ip: str = "") -> None:
    """A Blink was opened (routes_v6.view_spark). Decided at once, once a person a day; writes a mark only. Nothing while the switch or a rule of "story" is missing."""
    if not on(db): return
    r = rules(db)
    if missing(r, "story"): return
    day = _day(); state, why = decide(db, "story", s.id, s.author_id, u, 0, day, None, r)
    insert_once(db, K, kind="story", author_id=s.author_id, item_id=s.id, viewer=viewer_key(s.id, u.id), day=day, state=state, reason=why, ms=0, link=0, last_at=M.now_ms(), **_from(db, u, day, ip, r))

def keep(db: Session, uid: str) -> None:
    """Before a person's history is cleared: the time of days not closed yet stays with the video, without the person."""
    if not db.scalar(select(K.id).limit(1)): return
    first = (dt.date.fromisoformat(_day()) - dt.timedelta(days=2)).isoformat()
    for pid, day, ms in db.execute(select(V.post_id, V.day, V.ok_ms).where(V.viewer_id == uid, V.day >= first, V.qual == "ok")).all():
        p = db.get(M.Post, pid); most = length_of(db, p) if p else None; ms = min(ms, most or ms)
        db.execute(update(K).where(K.item_id == pid, K.viewer == viewer_key(pid, uid), K.day == day).values(ms=K.ms + ms))


def _day(ms: int | None = None) -> str: from .activity import today; return today(ms)

def live_beat(db: Session, v: M.LiveEvent, u: M.User, guests: list, ip: str = "") -> None:
    """A viewer's app says it is still in the live. One row for the person and the live, on the day the live began."""
    from .adult import is_minor
    if not on(db) or u.id == v.author_id or is_minor(u): return
    r = rules(db)
    if missing(r, "live"): return
    day, now = _day(v.started_at or v.at), M.now_ms(); key = dict(item_id=v.id, viewer=viewer_key(v.id, u.id), day=day)
    if insert_once(db, K, kind="live", author_id=v.author_id, state="short", reason="short", ms=0, link=0, last_at=now, **key, **_from(db, u, day, ip, r)): db.commit(); return
    k = db.scalar(select(K).filter_by(**key).with_for_update().execution_options(populate_existing=True)); gap = M.now_ms() - k.last_at
    if 0 < gap <= LIVE_GAP: k.ms += gap      # away for longer: that time isn't counted
    k.last_at = max(k.last_at, M.now_ms())
    if k.state == "short":
        state, why = decide(db, "live", v.id, v.author_id, u, k.ms, day, None, r, guests)
        if state != "short": k.state, k.reason = state, why
    db.commit()


# ---------------- after midnight: each day becomes numbers ----------------
class Creator:
    """All counted views of one creator on one day, over every video and live: many small ones together are looked at like one big one. Asked once for a round."""
    def __init__(self, db: Session, author_id: str, day: str, r: dict):
        w = (K.author_id == author_id, K.day == day, K.state == "ok"); self.why: list[str] = []
        n, fresh, link = db.execute(select(func.count(), func.coalesce(func.sum(K.fresh), 0), func.coalesce(func.sum(K.link), 0)).where(*w)).one()
        over = lambda c, most: set(db.scalars(select(c).where(*w, c != "").group_by(c).having(func.count() > most).limit(1000)))      # noqa: E731
        self.nets, self.devs = over(K.net, r["dayNet"]), over(K.dev, r["dayDevice"])
        if n < r["jumpFrom"]: return      # shares and jumps say nothing about a handful of views
        if fresh * 100 > n * r["newShare"]: self.why.append("new_accounts")
        if link * 100 > n * r["linkShare"]: self.why.append("links")
        since = (dt.date.fromisoformat(day) - dt.timedelta(days=r["jumpDays"])).isoformat()
        before = db.scalar(select(func.coalesce(func.sum(D.ok), 0)).where(D.author_id == author_id, D.day >= since, D.day < day)) or 0
        if n * r["jumpDays"] > r["jumpTimes"] * max(before, r["jumpDays"]): self.why.append("jump")

def odd(db: Session, kind: str, item_id: str, author_id: str, day: str, ok: int, r: dict, seen: dict | None = None) -> list[str]:
    """Why a day waits for staff. Nothing here says that a view is false: a person decides. seen: what this round knows about creators already."""
    if not ok: return []
    seen = {} if seen is None else seen; c = seen.get((author_id, day)) or seen.setdefault((author_id, day), Creator(db, author_id, day, r))
    w = (K.item_id == item_id, K.day == day, K.kind == kind, K.state == "ok"); out = []
    most = lambda col: db.scalar(select(func.count()).where(*w, col != "").group_by(col).order_by(func.count().desc()).limit(1)) or 0      # noqa: E731
    has = lambda col, them: bool(them) and db.scalar(select(K.id).where(*w, col.in_(them)).limit(1)) is not None      # noqa: E731
    if most(K.net) > r["sameNet"] or has(K.net, c.nets): out.append("same_address")
    if most(K.dev) > r["sameDevice"] or has(K.dev, c.devs): out.append("same_phone")
    out += c.why
    if kind == "video":
        from .routes_copyright import CopyrightNotice as N
        if db.scalar(select(N.id).where(N.post_id == item_id, N.status.in_(("open", "countered"))).limit(1)): out.append("copyright_open")
    return out


def close_one(db: Session, kind: str, item_id: str, day: str, r: dict, seen_: dict | None = None) -> bool:
    """One video, post, Blink or live, one day, one time: a second call changes nothing."""
    it = db.get(M.Post if kind in ("video", "post") else M.Spark if kind == "story" else M.LiveEvent, item_id)
    if not it or db.get(D, (item_id, day)): return False
    w = (K.item_id == item_id, K.day == day, K.kind == kind)
    by = {(s, x): (n, int(ms)) for s, x, n, ms in db.execute(select(K.state, K.reason, func.count(), func.coalesce(func.sum(K.ms), 0)).where(*w).group_by(K.state, K.reason))}
    ok, ms = by.pop(("ok", ""), (0, 0)); out = {x: n for (_, x), (n, _) in by.items()}; marks = ok + sum(out.values())
    if kind in ("video", "post"):
        length = length_of(db, it) if kind == "video" else None; one = func.least(V.ok_ms, length) if length else V.ok_ms      # watched twice in one day is once its length
        n, more = db.execute(select(func.count(), func.coalesce(func.sum(one).filter(V.qual == "ok"), 0)).where(V.post_id == item_id, V.day == day)).one()
        seen = max(n, marks); ms += int(more)
        if seen > marks: out["short"] = out.get("short", 0) + seen - marks
        if it.hidden and ok: out["removed"], ok, ms = ok, 0, 0      # taken away by staff, by a rights holder's notice or by its creator
    elif kind == "story": seen, length = marks, None
    else: seen, length = marks, (it.ended_at or 0) - (it.started_at or it.ended_at or 0)
    why = odd(db, kind, item_id, it.author_id, day, ok, r, seen_)
    return insert_once(db, D, item_id=item_id, day=day, kind=kind, author_id=it.author_id, seen=seen, ok=0 if why else ok, ok_ms=0 if why else ms, held=ok if why else 0, held_ms=ms if why else 0, out=out,
                       length_sec=length // 1000 if length else None, state="held" if why else "closed", why=why, rules=r["v"], rev=0, by="", note="", at=M.now_ms(), changed_at=M.now_ms())


def close_day(db: Session) -> int:
    """One round of the hourly job: a page of videos and posts, a page of Blinks, a page of lives. It goes on where it stopped; one server at a time."""
    if not on(db): return 0
    r = rules(db); n = 0; known: dict = {}; today = _day(M.now_ms() - LATE)
    kinds = [k for k in ("video", "post", "story", "live") if not missing(r, k)]
    if not kinds: return 0
    posts = [k for k in kinds if k in ("video", "post")]; which = (M.Post.media_kind == "video") if posts == ["video"] else (M.Post.media_kind.is_distinct_from("video")) if posts == ["post"] else true()
    for _ in range(50):      # at most 50 pages an hour and server; each page is saved
        row = kv_lock(db, NS, "mark", {}); v = dict(row.value or {}); day = v.get("day")
        if not day: row.value = {"day": today, "id": ""}; db.commit(); break      # days before the switch was on are never counted
        if day >= today: db.commit(); break
        ids = [] if not posts else list(db.execute(select(V.post_id, M.Post.media_kind).join(M.Post, M.Post.id == V.post_id).where(V.day == day, V.post_id > v.get("id", ""), which).group_by(V.post_id, M.Post.media_kind).order_by(V.post_id).limit(PAGE)).all())
        # a history cleared since leaves only the mark
        lost = [] if ids or not posts else list(db.execute(select(K.item_id, M.Post.media_kind).join(M.Post, M.Post.id == K.item_id).where(K.day == day, K.kind.in_(posts), ~exists().where(D.item_id == K.item_id, D.day == day)).distinct().limit(PAGE)).all())
        for pid, mk in ids or lost: n += close_one(db, "video" if mk == "video" else "post", pid, day, r, known)
        if ids: row.value = {"day": day, "id": ids[-1][0]}
        elif not lost: row.value = {"day": (dt.date.fromisoformat(day) + dt.timedelta(days=1)).isoformat(), "id": ""}
        db.commit()
    if "story" in kinds:
        for sid, day in db.execute(select(K.item_id, K.day).where(K.kind == "story", K.day < today, ~exists().where(D.item_id == K.item_id, D.day == K.day), exists().where(M.Spark.id == K.item_id)).distinct().limit(PAGE)).all():
            n += close_one(db, "story", sid, day, r, known)
        db.commit()
    if not missing(r, "live"):
        for lid, day in db.execute(select(K.item_id, K.day).join(M.LiveEvent, M.LiveEvent.id == K.item_id).where(K.kind == "live", K.day < today, M.LiveEvent.status != "live", ~exists().where(D.item_id == K.item_id, D.day == K.day)).distinct().limit(PAGE)).all():
            n += close_one(db, "live", lid, day, r, known)
        db.commit()
    if r["againDays"]:      # marks nobody needs any more
        end = (dt.date.fromisoformat(today) - dt.timedelta(days=r["againDays"] + 1)).isoformat()
        gone = select(K.id).where(K.day < end, exists().where(D.item_id == K.item_id, D.day == K.day)).limit(20_000)
        db.execute(delete(K).where(K.id.in_(gone)).execution_options(synchronize_session=False)); db.commit()
    return n


# ---------------- reading ----------------
def days(db: Session, author_id: str | None = None, since: str | None = None, until: str | None = None, changed_after: int | None = None, after: tuple[str, str] | None = None, limit: int = 1000) -> list[D]:
    """Closed days, for the income engine: only state "closed" counts, `ok` views and `ok_ms` watched. A day whose `rev` is higher than the one read before was changed by staff."""
    q = select(D).where(D.state == "closed")
    if author_id: q = q.where(D.author_id == author_id)
    if since: q = q.where(D.day >= since)
    if until: q = q.where(D.day <= until)
    if changed_after is not None: q = q.where(D.changed_at > changed_after)
    if after: q = q.where((D.day > after[0]) | ((D.day == after[0]) & (D.item_id > after[1])))
    return list(db.scalars(q.order_by(D.day, D.item_id).limit(limit)))

def qualified(db: Session, creators: list[str] | None, day: str) -> tuple[list[dict], list[tuple]]:
    """(rows for income.count, left out as (creator, post, why, how many)) of one closed day. A day that waits for staff isn't in it; it comes when staff have said yes (changed()).
    One row is all counted views of one post that day: the engine never hears who watched. The event names the post and the day, so asking twice counts once. `rev` goes up when staff decide: the engine then takes the older row out itself."""
    r = rules(db); q = select(D).where(D.state == "closed", D.day == day)
    if creators is not None: q = q.where(D.author_id.in_(creators or [""]))
    rows, left = [], []; at = int(dt.datetime.fromisoformat(day + "T12:00:00+05:30").timestamp() * 1000)
    for d in db.scalars(q.order_by(D.item_id)):
        kind = d.kind if d.kind in ("live", "post", "story") else "video" if not r["longFrom"] or d.length_sec is None else "long" if d.length_sec >= r["longFrom"] else "short"
        row = {"creator": d.author_id, "ref": d.item_id, "at": at, "rev": d.rev}
        if d.ok: rows.append({**row, "event": f"viewday:{d.item_id}:{day}", "kind": kind, "units": d.ok})
        if d.ok_ms >= 60_000: rows.append({**row, "event": f"watchday:{d.item_id}:{day}", "kind": "watch", "units": d.ok_ms // 60_000})
        left += [(d.author_id, d.item_id, k, n) for k, n in (d.out or {}).items() if n]
    return rows, left

def closed_to(db: Session) -> str:
    """The first India day that isn't closed yet, "" before the first. Only days before it may be asked from qualified(): an earlier look would find a part of the day."""
    r = db.get(M.KV, (NS, "mark")); return ((r.value if r else None) or {}).get("day", "")

def changed(db: Session, after: int, limit: int = 1000) -> list[dict]:
    """What came after its day was closed, oldest first: a decision of staff, and a live that ended later. {day, creator, ref, counted, at}. counted True: ask qualified() for that day and post again. False: what was counted for them goes out.
    The last five seconds are left for the next time: a decision may still be on its way into the database."""
    return [{"day": d.day, "creator": d.author_id, "ref": d.item_id, "counted": d.ok > 0, "at": d.changed_at}
            for d in db.scalars(select(D).where(D.changed_at > after, D.changed_at < M.now_ms() - 5000, D.state == "closed", (D.by != "") | (D.kind == "live")).order_by(D.changed_at, D.item_id).limit(limit))]

def totals(db: Session, author_id: str, since: str, until: str) -> dict:
    """A creator's own numbers. A left-out view is a number with its reason, never who or which check found it."""
    items: dict[str, dict] = {}; t = {"seen": 0, "counted": 0, "watchSec": 0, "waiting": 0, "leftOut": {}}; by_day: dict[str, int] = {}
    for d in db.scalars(select(D).where(D.author_id == author_id, D.day >= since, D.day <= until).order_by(D.day)):
        i = items.setdefault(d.item_id, {"id": d.item_id, "kind": d.kind, "lengthSec": d.length_sec, "seen": 0, "counted": 0, "watchSec": 0, "waiting": 0, "leftOut": {}})
        for x in (t, i):
            x["seen"] += d.seen; x["counted"] += d.ok; x["watchSec"] += d.ok_ms // 1000; x["waiting"] += d.held
            for k, n in (d.out or {}).items(): x["leftOut"][k] = x["leftOut"].get(k, 0) + n
        by_day[d.day] = by_day.get(d.day, 0) + d.ok
    return {**t, "byDay": [{"day": k, "counted": n} for k, n in by_day.items()], "items": sorted(items.values(), key=lambda x: -x["counted"])}


@router.get("/me/counted-views")
def mine(days: int = Query(28, ge=1, le=366), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    r = rules(db); until = _day(); since = (dt.date.fromisoformat(until) - dt.timedelta(days=days - 1)).isoformat()
    return {"since": since, "until": until, "counting": {k: not missing(r, k) for k in ("video", "post", "story", "live")}, "rule": {k: r[k] for k in ("minSec", "share", "minLen", "againDays", "liveMinSec")}, **totals(db, u.id, since, until)}


class RulesIn(BaseModel):
    values: dict[str, int | None]; why: Why

@router.get("/admin/counted-views/rules")
def rules_get(a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, "rules")); v = (r.value if r else None) or {}; now = rules(db)
    return {"on": on(db), "rules": now, "between": RULES, "missing": {k: missing(now, k) for k in ("video", "post", "story", "live")}, "before": list(reversed(v.get("before") or []))[:20]}

@router.put("/admin/counted-views/rules")
def rules_put(b: RulesIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    """Always a second person: an easier rule is the same as a higher rate. New rules count from the next view on; closed days stay as they are."""
    bad = [k for k, x in b.values.items() if k not in RULES or (x is not None and not RULES[k][0] <= x <= RULES[k][1])]
    if bad: raise HTTPException(422, f"Not possible: {', '.join(sorted(bad))}")
    was = rules(db); new = {k: x for k, x in b.values.items() if was[k] != x}
    if not new: return rules_get(a, db)
    from . import makerchecker as MC
    g = MC.gate(db, a, "policy", "views.rules", {"values": new, "was": was["v"], "why": b.why}, 0, f"Views that count for income: {', '.join(f'{k} {was[k]} to {x}' for k, x in new.items())}. {b.why}", always=True)
    return g or _save(db, new, was["v"], b.why, a)

def _save(db: Session, new: dict, was: int, why: str, a: M.User) -> dict:
    row = kv_lock(db, NS, "rules", {}); v = dict(row.value or {}); old = v.get("set") or {}; n = int(v.get("v") or 0)
    if n != was: raise HTTPException(409, "Somebody changed the rules since this was asked. Ask again with what is there now")
    row.value = {"v": n + 1, "set": {**old, **new}, "before": [*(v.get("before") or []), {"v": n + 1, "at": M.now_ms(), "by": a.handle, "why": why, "changed": {k: [old.get(k), x] for k, x in new.items()}}]}
    audit(db, a.handle, "views.rules", f"{n + 1}: {why}"); db.commit(); return rules_get(a, db)

def _second_person():
    from . import makerchecker as MC
    MC.register("views.rules")(lambda db, p, ap: _save(db, p["values"], p["was"], p["why"], ap))
    MC.LOOK["views.rules"] = "Views that count for income: are the rules changed as asked, with this reason?"
_second_person()


def _row(d: D, names: dict) -> dict:
    return {"id": d.item_id, "day": d.day, "kind": d.kind, "by": names.get(d.author_id, ""), "seen": d.seen, "counted": d.ok, "held": d.held, "watchSec": (d.ok_ms + d.held_ms) // 1000, "leftOut": d.out, "state": d.state, "why": d.why, "decidedBy": d.by, "note": d.note, "rules": d.rules}

@router.get("/admin/counted-views")
def held(state: Literal["held", "decided"] = "held", a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    q = select(D).where(D.state == "held").order_by(D.day, D.item_id) if state == "held" else select(D).where(D.state == "closed", D.by != "").order_by(D.changed_at.desc())
    rows = list(db.scalars(q.limit(100))); names = dict(db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_({d.author_id for d in rows} or {""}))).all())
    return {"on": on(db), "waiting": db.scalar(select(func.count()).select_from(D).where(D.state == "held")) or 0, "items": [_row(d, names) for d in rows]}

class DecideIn(BaseModel):
    count: bool; note: Why
    day: bool = False      # all waiting videos of the same creator and day with it

@router.post("/admin/counted-views/{item_id}/{day}")
def decide_day(item_id: str, day: str, b: DecideIn, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """Staff say whether the held views count. A closed day can be taken out, or put back, the same way: always with a reason, always in the audit."""
    d = db.scalar(select(D).where(D.item_id == item_id, D.day == day).with_for_update())
    if not d: raise HTTPException(404, "Not found")
    if d.author_id == a.id: raise HTTPException(403, "Somebody else has to decide about your own videos")
    if d.state == "closed" and (b.count == bool(d.ok) or not (d.ok or (d.out or {}).get("staff_decision"))): raise HTTPException(409, "This is decided like that already")
    more = list(db.scalars(select(D).where(D.author_id == d.author_id, D.day == day, D.state == "held", D.item_id != item_id).order_by(D.item_id).with_for_update())) if b.day and d.state == "held" else []
    for x in [d, *more]: _set(db, x, b.count, b.note, a)
    db.commit(); return {**_row(d, {d.author_id: ""}), "with": len(more)}

def _set(db: Session, d: D, count: bool, note: str, a: M.User) -> None:
    out = dict(d.out or {}); n, ms = d.ok + d.held, d.ok_ms + d.held_ms
    if count:
        n = out.pop("staff_decision", 0) or n; d.ok, d.ok_ms, d.held, d.held_ms = n, ms, 0, 0
    else: out["staff_decision"] = n; d.ok, d.ok_ms, d.held, d.held_ms = 0, 0, 0, ms      # the time stays in held_ms, so that a mistake can be put right
    d.out, d.state, d.by, d.note, d.rev, d.changed_at = out, "closed", a.handle, note, d.rev + 1, M.now_ms()
    audit(db, a.handle, "views.decide", f"{d.item_id} {d.day} {'count' if count else 'leave out'} {n}: {note}")
