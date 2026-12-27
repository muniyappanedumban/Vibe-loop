"""Creators' income, the one engine (owner 16 Dec, module 33; .coord/INCOME_API.md). It counts events, closes a month and books it once into the ledger
that payouts already use. No switch goes round it; each way to earn has its own switch, OFF, and without an amount typed by the admin nothing is earned. Nothing is paid here.

One event, one row: income_events.key is unique over all sources, so an event earns under one source and the row says which.
Whole numbers: 1 paisa = 1,000 milli, so one view at X paise for 1,000 views is X milli, never rounded. One person, one source, one month is added up in milli and
cut down to whole paise once, when it is booked; what is below one paisa isn't paid and isn't carried over.
A row never changes its amount: what was booked is put right by a new row with a minus (take_back) in the running month.
States of a row: est (month running) | held | waiting (month closed) | booked (ledger row) | out (no amount; why says the reason).
Locks, always in this order: the month, the budgets, the persons. An event is looked up under its person's lock, and the unique key stands behind it."""
import datetime as dt, hashlib, logging
from collections import defaultdict
from fastapi import HTTPException
from sqlalchemy import BigInteger, Index, Integer, String, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import ledger as L, models as M
from .activity import IST, today
from .config_resolver import BASE
from .db import Base
from .feature_registry import META
from .kvutil import kv_lock

log = logging.getLogger("vibeloop.income"); DAY = 86_400_000; MILLI = 1000; CAP = "incomecap"
# what is counted here: key -> (name, switch). vibeloop7 and vibeloop3 add theirs. Orders (tips, memberships, sales ...) stay in the ledger and never go through count.
SOURCES: dict[str, tuple[str, str]] = {"views": ("Video views", "viewIncome"), "ads": ("Share of ads", "adShare"), "referral": ("Invitations", "referralIncome"),
                                       "level": ("Level rewards", "creatorLevels"), "milestone": ("Milestones", "creatorMilestones"), "campaign": ("Campaigns", "creatorSeasons")}
OWN_YES = {"views", "ads"}      # the creator says yes first; it counts from that moment
for _k, _n in (("viewIncome", ["money", "qualifiedViews"]), ("adShare", ["money", "ads"])): BASE["features"].setdefault(_k, False); META.setdefault(_k, ("money", "vibeloop5", "money", _n))
WHO = ("campaign", "person", "group", "level", "plan", "place", "everyone")      # the closest amount wins
KINDS = ("any", "video", "short", "long", "premium", "post", "story", "live", "watch", "reward")
WHY = {"budget": "The budget for this was used up", "day limit": "You reached the most that can be earned in a day", "month limit": "You reached the most that can be earned in a month", "ad": "Counted as a share of ads instead",
       "own": "Your own views", "staff": "Views by our team", "paid": "Views that came from a paid promotion", "short": "Watched too briefly", "repeat": "The same person again on the same day", "robot": "Not a real person",
       "blocked": "Somebody you blocked, or who blocked you", "removed": "The content was removed", "jump": "An unusual jump that wasn't real", "referral": "Came through an invitation that wasn't real", "check": "Not real after a check", "guest": "People who were in the live with you", "account": "Closed or very new accounts", "under18": "People under 18", "promoted": "Views that came from a paid promotion", "too_short_video": "The video is too short", "staff_decision": "Our team looked at it: not real"}
LEVEL_OF = None      # vibeloop3: fn(db, user) -> str


class IncomeEvent(Base):
    __tablename__ = "income_events"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True); key: Mapped[str] = mapped_column(String(64), unique=True)
    creator_id: Mapped[str] = mapped_column(String(40)); source: Mapped[str] = mapped_column(String(14)); kind: Mapped[str] = mapped_column(String(10), default="any")
    category: Mapped[str] = mapped_column(String(30), default=""); campaign: Mapped[str] = mapped_column(String(40), default=""); ref: Mapped[str] = mapped_column(String(80), default="")
    day: Mapped[str] = mapped_column(String(10)); units: Mapped[int] = mapped_column(Integer, default=1); milli: Mapped[int] = mapped_column(BigInteger, default=0)
    rate_id: Mapped[str | None] = mapped_column(String(40), nullable=True); state: Mapped[str] = mapped_column(String(8), default="est"); why: Mapped[str] = mapped_column(String(60), default="")
    month: Mapped[str] = mapped_column(String(7)); ledger_id: Mapped[str | None] = mapped_column(String(40), nullable=True); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (Index("ix_income_creator_day", "creator_id", "day"), Index("ix_income_month_state", "month", "state"), Index("ix_income_ref", "ref"))

class IncomeRate(Base):
    """An amount from a moment on. amount: paise for 1,000 units (views: 1,000 views; watch: 1,000 minutes); for ads: basis points of the ad's price before GST. A new amount is a new row."""
    __tablename__ = "income_rates"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("inr")); source: Mapped[str] = mapped_column(String(14))
    who: Mapped[str] = mapped_column(String(10), default="everyone"); who_id: Mapped[str] = mapped_column(String(60), default=""); kind: Mapped[str] = mapped_column(String(10), default="any")
    category: Mapped[str] = mapped_column(String(30), default=""); campaign: Mapped[str] = mapped_column(String(40), default=""); amount: Mapped[int] = mapped_column(BigInteger)
    starts_at: Mapped[int] = mapped_column(BigInteger, index=True); ends_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); version: Mapped[int] = mapped_column(Integer, default=1)
    supersedes: Mapped[str | None] = mapped_column(String(40), nullable=True); note: Mapped[str] = mapped_column(String(300), default=""); by: Mapped[str] = mapped_column(String(120)); approved_by: Mapped[str] = mapped_column(String(120)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

def _guard():
    from sqlalchemy import event
    from .journal import Immutable, _changed
    @event.listens_for(IncomeEvent, "before_update")
    def _e(mapper, conn, o):
        if (bad := _changed(o, ("key", "creator_id", "source", "units", "milli", "rate_id", "day"))): raise Immutable(f"an income row never changes ({', '.join(bad)}): add one with a minus")
    @event.listens_for(IncomeRate, "before_update")
    def _r(mapper, conn, o):
        if (bad := _changed(o, ("source", "who", "who_id", "kind", "category", "campaign", "amount", "starts_at", "version"))): raise Immutable(f"an amount never changes ({', '.join(bad)}): add a new version")
_guard()


# ---------------------------------------------------------------- what the admin typed
RULES = {"dayMax": None, "monthMax": None, "first": "ads", "pay": "views"}      # paise for one person; first: an ad share or the views, when one view could be both; pay: views or minutes, never both for the same viewing
def _kv(db: Session, ns: str, key: str) -> dict: r = db.get(M.KV, (ns, key)); return dict(r.value) if r and isinstance(r.value, dict) else {}
def rules(db: Session) -> dict: return {**RULES, **_kv(db, "income", "rules")}

def rates_at(db: Session, source: str, at: int) -> list[IncomeRate]:
    R = IncomeRate; return list(db.scalars(select(R).where(R.source == source, R.starts_at <= at, (R.ends_at.is_(None)) | (R.ends_at > at)).order_by(R.starts_at.desc(), R.version.desc())))
def who_of(db: Session, u: M.User) -> dict:
    from .config_resolver import plan_of
    def inside(keys: list[str]) -> set[str]:
        from .people_groups import any_of
        return set(any_of(db, u.id, keys))
    return {"person": u.id, "level": str(LEVEL_OF(db, u) or "") if LEVEL_OF else "", "plan": plan_of(db, u), "place": (u.state or "").strip(), "everyone": "", "in": inside}
def pick(rs: list[IncomeRate], mine: dict, kind: str, category: str = "", campaign: str = "") -> IncomeRate | None:
    """The closest: campaign, person, group, level, plan, state, everyone; inside each the category and kind, the category, the kind, any; then the newest start."""
    kinds = [kind, *(["video"] if kind in ("short", "long", "premium") else []), "any"]
    for w in WHO:
        me = campaign if w == "campaign" else mine.get(w, "")
        if w == "group":
            gs = sorted({r.who_id for r in rs if r.who == w} - mine.get("seen", {}).keys()) if "in" in mine else []      # asked once for each person, all groups together
            if gs: ok = mine["in"](gs); mine.setdefault("seen", {}).update({g: g in ok for g in gs})  # noqa: E702
            here = [r for r in rs if r.who == w and mine.get("seen", {}).get(r.who_id)]
        elif not me and w != "everyone": continue
        else: here = [r for r in rs if r.who == w and r.who_id.lower() == me.lower()]
        for c in dict.fromkeys((category.lower(), "")):
            for k in kinds:
                if (r := next((r for r in here if r.category.lower() == c and r.kind == k), None)): return r
    return None
def rate_at(db: Session, u: M.User, source: str, kind: str, at: int, category: str = "", campaign: str = "") -> IncomeRate | None: return pick(rates_at(db, source, at), who_of(db, u), kind, category, campaign)

def said_yes(db: Session, uid: str, source: str) -> dict: return _kv(db, "income_yes", f"{uid}:{source}")
def may(db: Session, u: M.User | None, source: str) -> str:
    """'' when this person may earn this way now (their own yes aside), otherwise why not, in their words."""
    from . import monetize_eligibility as ME
    from .adult import is_known_adult
    from .leaving import gone_for
    from .realtime import feature
    from .routes_earn import can_earn
    if not u or u.suspended or gone_for(u, u): return "This account can't earn now"
    if feature(db, u, SOURCES[source][1]) is not True or feature(db, u, "money") is not True: return "This way to earn isn't open"
    if not is_known_adult(u): return "Earning is for people of 18 and older"
    if not can_earn(db, u, "tips"): return "Apply for Earn first"
    return "" if ME.eligible(db, u) else next((r["fix"] for r in ME.check(db, u)["rules"] if not r["ok"]), "Not everything that is needed is there yet")


# ---------------------------------------------------------------- budgets and limits: kv rows, locked before any row is written
def budget(db: Session, name: str) -> dict: return _kv(db, CAP, f"budget:{name}")      # {title, source, total (paise), spent (milli), from, to}
def _day_ms(day: str) -> int: return int(dt.datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=IST).timestamp() * 1000)
def _month_row(db: Session) -> M.KV: return kv_lock(db, CAP, "month", {"closed": []})
def _in_month(closed: list, day: str) -> str: m = day[:7]; return today()[:7] if m in closed or m > today()[:7] else m
def _free(db: Session, rows: list) -> None:
    """Give back what rows that earn nothing any more had taken from the budgets and limits. Under the month's lock."""
    bs: dict = defaultdict(int); ps: dict = defaultdict(int)
    for r in rows: bs[r.campaign or r.source] += r.milli; ps[f"who:{r.creator_id}:{r.day}"] += r.milli; ps[f"who:{r.creator_id}:{r.day[:7]}"] += r.milli
    for k, n in sorted(bs.items()): b = kv_lock(db, CAP, f"budget:{k}"); b.value = {**(b.value or {}), "spent": max(0, (b.value or {}).get("spent", 0) - n)}
    for k, n in sorted(ps.items()): b = kv_lock(db, CAP, k); b.value = {"milli": max(0, (b.value or {}).get("milli", 0) - n)}
    db.flush()      # sessions don't flush by themselves: the next lock of the same row would read the old number again


# ---------------------------------------------------------------- counting
def key_of(event: str) -> str: return hashlib.sha256(event.encode()).hexdigest()
def _name(r: dict) -> str: v = int(r.get("rev") or 0); return f"{r['event']}#{v}" if v > 0 else r["event"]
def _older(db: Session, source: str, r: dict) -> None:
    """Staff changed what this event is: its older rows stop counting before the new one is counted. Only while the new one isn't there yet."""
    E = IncomeEvent; k = key_of(_name(r))
    if db.scalar(select(E.id).where(E.key == k)): return
    _back(db, list(db.scalars(select(E).where(E.ref == r["ref"], E.creator_id == r["creator"], E.source == source, E.day == today(int(r.get("at") or M.now_ms())), (E.kind == "watch") == (r.get("kind") == "watch"), E.state != "out", E.milli > 0).order_by(E.id).with_for_update())), "staff_decision")

def count(db: Session, source: str, rows: list[dict]) -> list[dict]:
    """Counts events of one source: {event, creator, kind, ref, at, units=1, category, campaign, paise (a fixed reward), base (ads: the ad's price), hold (words: staff must look), also (events that can't earn another way after this),
    rev (1 and more: this content and day counted again after staff changed it: the older rows of it are out, or gets a minus when it was booked, in the same transaction)}. Many units in one row: as many whole ones as fit are earned, the rest is a second row, out.
    The answer for each, in order: {key, state, milli, why, twice}. state "no": nothing was kept (way off, not eligible, no amount, no budget): it may count later. The caller commits."""
    if source not in SOURCES: raise ValueError(f"{source} isn't counted here")
    E = IncomeEvent; s = rules(db); now = M.now_ms(); out: list[dict | None] = [None] * len(rows); people: dict = {}; rate: dict[int, list] = {}; todo = []
    for n, r in enumerate(rows):
        at = min(int(r.get("at") or now), now); c = r["creator"]; units = int(r.get("units", 1)); kind = r.get("kind") or "any"
        if units < 1 or kind not in KINDS or (r.get("paise") is not None and int(r["paise"]) < 1): raise ValueError("units, kind or paise")
        if c not in people:
            u = db.get(M.User, c); yes = said_yes(db, c, source); no = may(db, u, source) or ("" if source not in OWN_YES or yes.get("on") is True else "You haven't said yes to this")
            people[c] = (u, no, yes.get("at", 0) if source in OWN_YES else 0, who_of(db, u) if u and not no else {})
        u, no, since, mine = people[c]; camp = r.get("campaign") or ""; name = camp or source; rt = None; milli = 0
        if not no and at < since: no = "From before you said yes"
        if not no and not (s["dayMax"] and s["monthMax"]): no = "No limits were set yet"
        if not no:
            if r.get("paise") is not None:
                milli = int(r["paise"]) * MILLI
                if not camp: no = "No campaign"
            elif source == "views" and (kind == "watch") != (s["pay"] == "minutes"): no = f"We pay by {s['pay']}, not both"
            else:
                rs = rate.get(at)
                if rs is None: rs = rate[at] = rates_at(db, source, at)
                rt = pick(rs, mine, kind, r.get("category") or "", camp); milli = (int(r.get("base") or 0) * rt.amount * MILLI // 10_000 if source == "ads" else units * rt.amount) if rt else 0
                if milli < 1: no = "No amount was set"
        if no: out[n] = {"key": key_of(_name(r)), "state": "no", "milli": 0, "why": no, "twice": False}; continue
        todo.append((n, r, at, today(at), name, rt, milli, units, kind, camp))
    if not todo: return out
    closed = (_month_row(db).value or {}).get("closed", [])
    for _, r, *_x in todo:
        if int(r.get("rev") or 0) > 0: _older(db, source, r)
    bs = {k: kv_lock(db, CAP, f"budget:{k}") for k in sorted({t[4] for t in todo})}
    ps = {k: kv_lock(db, CAP, k) for k in sorted({k for t in todo for k in (f"who:{t[1]['creator']}:{t[3]}", f"who:{t[1]['creator']}:{t[3][:7]}")})}
    keys = {key_of(_name(t[1])) for t in todo} | {key_of(x) for t in todo for x in t[1].get("also") or ()}; ks = sorted(keys); have: dict = {}
    for i in range(0, len(ks), 5000): have |= {e.key: {"key": e.key, "state": e.state, "milli": e.milli, "why": e.why} for e in db.scalars(select(E).where(E.key.in_(ks[i:i + 5000])))}
    new = []
    for n, r, at, d, name, rt, milli, units, kind, camp in todo:
        k = key_of(_name(r))
        if k in have: out[n] = {**have[k], "twice": True}; continue
        b = bs[name].value or {}; c = r["creator"]; pd, pm = ps[f"who:{c}:{d}"], ps[f"who:{c}:{d[:7]}"]; used = lambda p: (p.value or {}).get("milli", 0)  # noqa: E731
        if not b.get("total") or (b.get("source") or source) != source or (b.get("from") and at < b["from"]) or (b.get("to") and at >= b["to"]):
            out[n] = {"key": k, "state": "no", "milli": 0, "why": "No budget for this at that time", "twice": False}; continue
        room, why = min((b["total"] * MILLI - b.get("spent", 0), "budget"), (s["dayMax"] * MILLI - used(pd), "day limit"), (s["monthMax"] * MILLI - used(pm), "month limit")); over = 0
        if milli <= room: why = ""
        elif units > 1 and rt and source != "ads" and (fit := max(0, room // rt.amount)): over, units, milli, kept, why = units - fit, fit, fit * rt.amount, why, ""
        if why and r.get("paise") is not None: out[n] = {"key": k, "state": "no", "milli": 0, "why": WHY[why], "twice": False}; continue      # a reward isn't lost: it may be counted when there is room
        hold = (r.get("hold") or "")[:60]; state = "out" if why else "held" if hold else "est"; milli = 0 if why else milli
        if milli: bs[name].value = {**b, "spent": b.get("spent", 0) + milli}; pd.value = {"milli": used(pd) + milli}; pm.value = {"milli": used(pm) + milli}
        base = dict(creator_id=c, source=source, category=(r.get("category") or "")[:30], campaign=camp, ref=(r.get("ref") or "")[:80], day=d, month=_in_month(closed, d), at=at)
        new.append({**base, "key": k, "kind": kind, "units": units, "milli": milli, "rate_id": rt.id if rt else None, "state": state, "why": why or hold}); out[n] = have[k] = {"key": k, "state": state, "milli": milli, "why": why or hold}; out[n] = {**out[n], "twice": False}
        if over: new.append({**base, "key": key_of("over:" + _name(r)), "kind": kind, "units": over, "milli": 0, "rate_id": rt.id, "state": "out", "why": kept})
        for x in (r.get("also") or ()) if milli else ():      # only a share that was earned takes the view
            if (x := key_of(x)) not in have: new.append({**base, "key": x, "kind": kind, "units": 1, "milli": 0, "rate_id": None, "state": "out", "why": "ad"}); have[x] = {"key": x, "state": "out", "milli": 0, "why": "ad"}
    db.flush()
    for i in range(0, len(new), 1000):
        part = new[i:i + 1000]
        if len(list(db.execute(insert(E).values(part).on_conflict_do_nothing(index_elements=[E.key]).returning(E.id)))) != len(part): raise HTTPException(409, "The same event came twice at one moment. Nothing was counted; send it again")      # the same event with another day: the key stands behind the locks
    return out

def left_out(db: Session, source: str, creator: str, ref: str, at: int, why: str, n: int) -> None:
    """How many views of something don't count on a day, and why. The last number sent for that day stays."""
    if n < 1 or why not in WHY: return
    d = today(at); E = IncomeEvent; q = insert(E).values(key=key_of(f"out:{source}:{ref}:{d}:{why}:{creator}"), creator_id=creator, source=source, kind="any", category="", campaign="", ref=ref[:80], day=d, units=n, milli=0, state="out", why=why, month=d[:7], at=at)
    db.execute(q.on_conflict_do_update(index_elements=[E.key], set_={"units": q.excluded.units}))

def activity(db: Session, creator: str, a: str, z: str) -> dict[str, int]:
    """Checked activity of these days, both included: {views, watch (whole minutes)}, from view_quality: also what earned nothing, never raw views."""
    from .view_quality import totals
    t = totals(db, creator, a, z); return {"views": t["counted"], "watch": t["watchSec"] // 60}


# ---------------------------------------------------------------- taking back, holding
def _out(db: Session, rows: list[IncomeEvent], why: str) -> None:
    _free(db, rows); ids = [r.id for r in rows]
    for i in range(0, len(ids), 5000): db.execute(update(IncomeEvent).where(IncomeEvent.id.in_(ids[i:i + 5000])).values(state="out", why=why[:60]).execution_options(synchronize_session=False))
    for r in rows: db.expire(r)      # their amount stays written; a row that is out counts for nothing

def _back(db: Session, rows: list[IncomeEvent], why: str, booked: bool = True) -> int:
    old = [r for r in rows if r.state != "booked"]; n = len(old); d = today(); E = IncomeEvent
    if old: _out(db, old, why)
    for r in (x for x in rows if x.state == "booked" and booked):
        q = insert(E).values(key=key_of("back:" + r.key), creator_id=r.creator_id, source=r.source, kind=r.kind, category=r.category, campaign=r.campaign, ref=r.ref, day=d, units=-r.units, milli=-r.milli, rate_id=r.rate_id, state="est", why=why[:60], month=d[:7], at=M.now_ms())
        n += len(list(db.execute(q.on_conflict_do_update(index_elements=[E.key], set_={"state": "est", "why": why[:60], "day": d, "month": d[:7]}, where=(E.state == "out")).returning(E.id))))
    return n
def take_back(db: Session, ref: str, why: str, creator: str | None = None, booked: bool = True, day: str = "") -> int:
    """This content (or one day of it) was removed or found false. Not booked: out. Booked: a new row with a minus in the running month, once for each row."""
    E = IncomeEvent; _month_row(db); return _back(db, list(db.scalars(select(E).where(E.ref == ref, E.state != "out", E.milli > 0, *([E.creator_id == creator] if creator else []), *([E.day == day] if day else [])).order_by(E.id).with_for_update())), why, booked)

def restore(db: Session, ref: str) -> int:
    """Removed by mistake and back again. Not booked rows count again when the budget and the limits still have room; a minus that isn't booked goes, for a booked one comes a new row with a plus."""
    E = IncomeEvent; s = rules(db); closed = (_month_row(db).value or {}).get("closed", []); n = 0; d = today()
    rows = list(db.scalars(select(E).where(E.ref == ref, E.why == "removed").order_by(E.id).with_for_update())); old = [r for r in rows if r.state == "out" and r.milli > 0]
    bs = {k: kv_lock(db, CAP, f"budget:{k}") for k in sorted({r.campaign or r.source for r in old})}; ps = {k: kv_lock(db, CAP, k) for k in sorted({k for r in old for k in (f"who:{r.creator_id}:{r.day}", f"who:{r.creator_id}:{r.day[:7]}")})}
    for r in old:
        b, pd, pm = bs[r.campaign or r.source], ps[f"who:{r.creator_id}:{r.day}"], ps[f"who:{r.creator_id}:{r.day[:7]}"]; v = b.value or {}; used = lambda p: (p.value or {}).get("milli", 0)  # noqa: E731
        if v.get("spent", 0) + r.milli > (v.get("total") or 0) * MILLI or used(pd) + r.milli > (s["dayMax"] or 0) * MILLI or used(pm) + r.milli > (s["monthMax"] or 0) * MILLI: continue
        b.value = {**v, "spent": v.get("spent", 0) + r.milli}; pd.value = {"milli": used(pd) + r.milli}; pm.value = {"milli": used(pm) + r.milli}
        r.state, r.why, r.month = "est", "", _in_month(closed, r.day); n += 1
    for r in (x for x in rows if x.milli < 0 and x.state != "out"):
        n += 1
        if r.state != "booked": r.state = "out"; continue
        q = insert(E).values(key=key_of("again:" + r.key), creator_id=r.creator_id, source=r.source, kind=r.kind, category=r.category, campaign=r.campaign, ref=r.ref, day=d, units=-r.units, milli=-r.milli, rate_id=r.rate_id, state="est", why="", month=d[:7], at=M.now_ms())
        db.execute(q.on_conflict_do_nothing(index_elements=[E.key])); r.why = "restored"
    db.flush(); return n

def hold(db: Session, creator: str, why: str, by: str, ref: str = "") -> int:
    from .security import audit
    E = IncomeEvent; _month_row(db); n = db.execute(update(E).where(E.creator_id == creator, E.state.in_(("est", "waiting")), *([E.ref == ref] if ref else [])).values(state="held", why=why[:60]).execution_options(synchronize_session=False)).rowcount
    audit(db, by, "income.hold", f"{creator} {ref}: {n} rows · {why}"); return n
def free(db: Session, creator: str, real: bool, why: str, by: str, ref: str = "", day: str = "") -> int:
    """After a look: real views go on, the others are out."""
    from .security import audit
    E = IncomeEvent; closed = (_month_row(db).value or {}).get("closed", []); q = (E.creator_id == creator, E.state == "held", *([E.ref == ref] if ref else []), *([E.day == day] if day else []))
    if not real: rows = list(db.scalars(select(E).where(*q).order_by(E.id).with_for_update())); _out(db, rows, "check"); n = len(rows)
    else: n = sum(db.execute(update(E).where(*q, E.month.in_(closed) if st == "waiting" else E.month.not_in(closed)).values(state=st, why="").execution_options(synchronize_session=False)).rowcount for st in ("waiting", "est"))
    audit(db, by, "income.free", f"{creator} {ref} {day}: {n} rows {'real' if real else 'not real'} · {why}"); return n


# ---------------------------------------------------------------- the month
def removed(db: Session, month: str | None = None) -> int:
    """Content of the rows looked at again. Hidden: not booked rows are out; what we took down ourselves (not the author) is also taken back when it was booked."""
    E, P = IncomeEvent, M.Post; since = today(M.now_ms() - 90 * DAY); n = 0
    for pid, gone in db.execute(select(P.id, M.KV.value).outerjoin(M.KV, (M.KV.ns == "post_deleted") & (M.KV.key == P.id)).where(P.hidden.is_(True), P.id.in_(select(E.ref).where(E.state != "out", E.milli > 0, E.month == month if month else E.day >= since)))).all():
        n += take_back(db, pid, "removed", booked=not gone or bool(gone.get("was")))
    for pid in db.scalars(select(P.id).where(P.hidden.is_(False), P.id.in_(select(E.ref).where(E.why == "removed", E.day >= since, (E.state == "out") | (E.milli < 0))))).all(): n += restore(db, pid)
    return n

def close_month(db: Session, month: str) -> dict:
    """Estimated becomes waiting, for everybody. Only for a month that is over in India; safe to run again (rows that came later)."""
    if month >= today()[:7]: raise HTTPException(409, "This month isn't over yet")
    r = _month_row(db); removed(db, month); E = IncomeEvent
    n = db.execute(update(E).where(E.month == month, E.state == "est").values(state="waiting").execution_options(synchronize_session=False)).rowcount
    if month not in (r.value or {}).get("closed", []): r.value = {"closed": sorted([*(r.value or {}).get("closed", []), month])[-60:]}
    return {"month": month, "rows": n}

def share(db: Session, uid: str, source: str) -> tuple[int, str | None]:
    """LoopVib's commission on a reward: only when a rule was made for this source; basis points and the rule."""
    r = L.resolve_rule(db, source, uid); return (10_000 - r.creator_share_bps, r.id) if r and r.product == source else (0, None)
def paise(milli: int) -> int: return milli // MILLI if milli >= 0 else -(-milli // MILLI)
def waiting(db: Session, month: str) -> list[dict]:
    """What a month's approval would book: one line for each creator and source. Closed accounts stay waiting."""
    E = IncomeEvent; out = []
    for c, s, n, m, h in db.execute(select(E.creator_id, E.source, func.sum(E.units), func.sum(E.milli), M.User.handle).join(M.User, M.User.id == E.creator_id).where(E.month == month, E.state == "waiting", M.User.suspended.is_not(True)).group_by(E.creator_id, E.source, M.User.handle).order_by(E.creator_id, E.source)):
        g = paise(int(m)); bps, rid = share(db, c, s); f = g * bps // 10_000 if g > 0 else 0; out.append({"person": c, "handle": h, "source": s, "units": int(n), "gross": g, "fee": f, "net": g - f, "rule": rid})
    return out

def book_month(db: Session, month: str, total: int, by: str, reason: str) -> dict:
    """After the second person's yes: one ledger row for each creator and source. A row that is booked can't be booked again. total: what both saw."""
    from . import journal
    E = IncomeEvent; _month_row(db); xs = waiting(db, month)
    if sum(x["net"] for x in xs) != total or not xs: raise HTTPException(409, "The amount has changed since it was asked for. Nothing was booked. Look at the month again")
    now = M.now_ms()
    for x in xs:
        c, s = x["person"], x["source"]; pre = f"income:{s}:{month}:{c}:"; n = db.scalar(select(func.count()).select_from(L.LedgerEntry).where(L.LedgerEntry.idem.startswith(pre, autoescape=True))) or 0
        e = L._add(db, account="creator", creator_id=c, kind=s, gross=x["gross"], commission=x["fee"], net=x["net"], status="held" if L.held(db, c) else "pending", rule_id=x["rule"], available_at=now + L.hold_days(db) * DAY, idem=f"{pre}{n + 1}", note=f"{SOURCES.get(s, (s,))[0]}, {month}")
        if not e: raise HTTPException(409, "This month is being booked already")
        db.execute(update(E).where(E.creator_id == c, E.source == s, E.month == month, E.state == "waiting").values(state="booked", ledger_id=e.id).execution_options(synchronize_session=False))
        journal.post(db, "reward", [("creator_rewards", None, x["gross"]), ("creator_payable", c, -x["net"]), ("revenue_commission", None, -x["fee"])], idem=f"{pre}{n + 1}", ref=c, memo=f"{s} {month}: {reason}"[:200], by=by)
    return {"month": month, "total": total, "people": len({x["person"] for x in xs})}


# ---------------------------------------------------------------- once a day
def _without_ads(db: Session, rows: list[dict], day: str) -> tuple[list[dict], list[tuple]]:
    """One view earns once: the views that came with an ad share are taken out of the number of that post and day, and as many of its minutes."""
    E = IncomeEvent; refs = list({r["ref"] for r in rows}); ads = {p: int(n) for p, n in db.execute(select(E.ref, func.count()).where(E.ref.in_(refs), E.day == day, E.source == "ads", E.why == "ad").group_by(E.ref))} if refs else {}
    seen = {r["ref"]: r["units"] for r in rows if r["kind"] != "watch"}; out, left = [], []
    for r in rows:
        n = min(ads.get(r["ref"], 0), seen.get(r["ref"], 0))
        if not n: out.append(r); continue
        u = r["units"] - (n if r["kind"] != "watch" else -(-r["units"] * n // seen[r["ref"]]))
        if r["kind"] != "watch": left.append((r["creator"], r["ref"], "ad", n))
        if u > 0: out.append({**r, "units": u})
    return out, left

def count_day(db: Session, day: str, ids: list[str] | None = None, ref: str = "") -> int:
    """The checked views of one closed day (view_quality decides what a view is). Safe to run again: an event that has a row stays as it is."""
    from .view_quality import qualified
    n = 0; ids = ids or [k.rsplit(":", 1)[0] for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == "income_yes", M.KV.key.like("%:views")).order_by(M.KV.key)) if v.get("on") is True]
    for uid in ids:      # one person, one transaction: a big day never holds the others
        if may(db, db.get(M.User, uid), "views"): continue
        rows, left = qualified(db, [uid], day); rows = [r for r in rows if not ref or r["ref"] == ref]; rows, ads = _without_ads(db, rows, day)
        for i in range(0, len(rows), 1000): n += sum(not x["twice"] and x["state"] != "no" for x in count(db, "views", rows[i:i + 1000])); db.commit()
        for c, p, why, x in [*left, *ads]: left_out(db, "views", c, p, _day_ms(day), why, x)
        db.commit()
    return n

def changes(db: Session) -> None:
    """What staff decided about a day since the last time: counted again, or out."""
    from .view_quality import changed
    while True:
        r = kv_lock(db, "income", "seen"); xs = changed(db, (r.value or {}).get("at", 0)); db.commit()
        for x in xs:
            if x["counted"]: count_day(db, x["day"], [x["creator"]], x["ref"])
            else: take_back(db, x["ref"], "staff_decision", x["creator"], day=x["day"])
            r = kv_lock(db, "income", "seen"); r.value = {"at": max(x["at"], (r.value or {}).get("at", 0))}; db.commit()
        if len(xs) < 1000: return

def due(db: Session) -> int:
    """Hourly: the closed days not counted yet, removed content, and a month that is over."""
    if not db.scalar(select(M.KV.key).where(M.KV.ns == "income_yes").limit(1)) and not db.scalar(select(IncomeEvent.id).limit(1)): return 0
    from .view_quality import closed_to
    n = 0; now = dt.date.fromisoformat(today()); last = _kv(db, "income", "run").get("day"); d = dt.date.fromisoformat(last) + dt.timedelta(days=1) if last else now - dt.timedelta(days=1); end = closed_to(db)      # a day is asked only when view_quality has closed it
    while d < now and d.isoformat() < end: n += count_day(db, d.isoformat()); r = kv_lock(db, "income", "run"); r.value = {"day": d.isoformat()}; db.commit(); d += dt.timedelta(days=1)
    changes(db); removed(db); db.commit(); E = IncomeEvent
    for m in db.scalars(select(E.month).where(E.state == "est", E.month < today()[:7]).distinct()).all(): close_month(db, m); db.commit()
    return n

def count_ad(db: Session, viewer: M.User, after: str, cost: int, event: str) -> None:
    """routes_advertisers.ad_event, once for an ad that was charged: the app says which video came right before it, the server checks that video. One view earns as a view or with its ad: the admin says which comes first."""
    import hmac
    from . import gst
    from .ai_search import AI_HASH_KEY
    from .leaving import gone_for
    from .routes_feed import can_see
    from .tax_rules import rate_for
    p = db.get(M.Post, after) if after and cost > 0 else None; c = db.get(M.User, p.author_id) if p and not p.hidden else None
    if not c or c.id == viewer.id or p.media_kind != "video" or p.audience != "public" or gone_for(viewer, c) or said_yes(db, c.id, "ads").get("on") is not True or not can_see(db, p, viewer): return
    now = M.now_ms(); v = "view:" + hmac.new(AI_HASH_KEY.encode(), f"income:{p.id}:{viewer.id}:{today(now)}".encode(), hashlib.sha256).hexdigest()      # nobody can read from a row who watched
    if rules(db)["first"] == "views" and said_yes(db, c.id, "views").get("on") is True and not may(db, c, "views") and rate_at(db, c, "views", "video", now, p.interest or ""): return
    net = gst.split_inclusive(cost, rate_for(db, "ad_spend") or 0)[0] if gst.on(db) else cost
    count(db, "ads", [{"event": f"ad:{event}", "creator": c.id, "kind": "video", "ref": p.id, "at": now, "base": net, "also": [v]}])
