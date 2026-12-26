"""If-then rules (features.ifThen, OFF; owner yes 26 Dec 2026, engine 36): staff write a rule in plain choices, without code: when this happens so often in so many days, then tell these staff,
put it on the risk desk, or hold the payouts until somebody has looked. It adds rules of one's own to what the risk desk already watches (routes_risk) and to the server alerts (alert_sink);
flags, payout holds and their end stay there. A rule can only say "look at this": it never closes an account, hides a post or moves money.
  GET /admin/if-then · PUT /admin/if-then/rules {rule, reason} · DELETE /admin/if-then/rules/{id}?reason=
  POST /admin/if-then/rules/{id}/test      what it would have found on each of the last 30 days; nothing is told and nothing is held
  POST /admin/if-then/rules/{id}/on {on, reason}      only after a test of exactly this rule; a rule that holds payouts is switched on by somebody else than its writer
  POST /admin/if-then/undo {reason}        back to the list before the last change (every rule comes back switched off)
KV ifthen rules {items, version}; ifthen log {items: [{version, at, by, what, before}]}; ifthen hits {items}."""
import hashlib, json, logging
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit

KEY, NS, STAFF = "ifThen", "ifthen", perm("config"); log = logging.getLogger("vibeloop"); router = APIRouter(tags=["admin"])
# kind: (the sentence, who it is about, does the rule count in days or hours, the longest time)
KINDS = {"seller_refunds": ("If a seller or creator gets {n} or more refunds in {t}", "creator", "days", 30), "person_reports": ("If {n} or more people report the same person in {t}", "user", "days", 30),
         "post_reports": ("If {n} or more people report the same post in {t}", "post", "hours", 720), "new_account_posts": ("If an account made in the last 24 hours writes {n} or more posts in {t}", "user", "hours", 24),
         "failed_payments": ("If {n} or more payments don't go through in {t}", "platform", "hours", 72), "new_accounts": ("If {n} or more new accounts are made in {t}", "platform", "hours", 72),
         "help_waiting": ("If {n} or more help requests wait longer than {t} and nobody has opened them", "platform", "hours", 240), "orders_waiting": ("If {n} or more orders of one shop wait longer than {t} for its answer", "store", "hours", 72)}
TEAMS = {"moderation": "Safety staff", "support": "Help staff", "finance": "Money staff", "ops": "Server staff", "config": "Settings staff"}
H = 3_600_000


def find(db: Session, w: dict, now: int) -> list[tuple[str, str, int]]:
    """[(what, its id, how often)] for one moment. `now` can be a day of the past: that is the test."""
    from . import models_shop as S
    from .models_recon import Refund
    k, n, since = w["kind"], w["n"], now - w["time"] * (24 * H if KINDS[w["kind"]][2] == "days" else H); O, T, P = M.Order, M.Ticket, S.ShopOrderPart; c = func.count()
    if k == "seller_refunds": q = select(O.creator_id, c).join(Refund, Refund.order_id == O.id).where(O.creator_id.isnot(None), Refund.at > since, Refund.at <= now, Refund.status != "failed").group_by(O.creator_id).having(c >= n)
    elif k in ("person_reports", "post_reports"): d = func.count(func.distinct(T.reporter_id)); q = select(T.target_id, d).where(T.target_type == ("user" if k == "person_reports" else "post"), T.target_id.isnot(None), T.at > since, T.at <= now).group_by(T.target_id).having(d >= n)
    elif k == "new_account_posts": q = select(M.Post.author_id, c).join(M.User, M.User.id == M.Post.author_id).where(M.Post.at > since, M.Post.at <= now, M.User.created_at > now - 24 * H).group_by(M.Post.author_id).having(c >= n)
    elif k == "orders_waiting": q = select(P.seller_id, c).where(P.state == "placed", P.state_at <= since, P.state_at > since - 720 * H).group_by(P.seller_id).having(c >= n)
    else:
        q1 = {"failed_payments": select(c).select_from(O).where(O.status == "failed", O.at > since, O.at <= now), "new_accounts": select(c).select_from(M.User).where(M.User.created_at > since, M.User.created_at <= now),
              "help_waiting": select(c).select_from(T).where(T.status == "open", T.at <= since)}[k]
        x = db.scalar(q1) or 0; return [("platform", "", x)] if x >= n else []
    return [(KINDS[k][1], str(i), int(x)) for i, x in db.execute(q.order_by(func.max(getattr(P, "state_at") if k == "orders_waiting" else T.at if k.endswith("reports") else M.Post.at if k == "new_account_posts" else Refund.at).desc()).limit(200))]

def says(r: dict) -> str:
    """The rule as one plain sentence."""
    w = r["when"]; words, _, unit, _ = KINDS[w["kind"]]; do = [f"tell {', '.join(TEAMS[x].lower() for x in r['tell'])}"] if r["tell"] else []
    if r["flag"]: do.append("put it on the risk desk")
    if r["hold"]: do.append("hold the payouts until somebody has looked")
    return words.replace("{n}", str(w["n"])).replace("{t}", f"{w['time']} {unit if w['time'] != 1 else unit[:-1]}") + ", then " + " and ".join(do) + "."

def mark(r: dict) -> str: return hashlib.sha256(json.dumps([r["when"], r["tell"], r["flag"], r["hold"]], sort_keys=True).encode()).hexdigest()[:16]
def rules(db: Session) -> list[dict]: return list(N.get(db, NS, "rules").get("items") or [])

def _change(db: Session, a: M.User, what: str, reason: str, f) -> None:
    """One change of the list, with the list before it in the history. The caller commits."""
    r = kv_lock(db, NS, "rules", {"items": [], "version": 0}); old = list(r.value.get("items") or []); new = f([dict(x) for x in old]); v = r.value.get("version", 0) + 1; r.value = {"items": new, "version": v}
    h = kv_lock(db, NS, "log", {"items": []}); h.value = {"items": [{"version": v, "at": M.now_ms(), "by": a.handle, "what": what, "reason": reason, "before": old}, *(h.value.get("items") or [])][:30]}; audit(db, a.handle, "ifthen.change", f"{what}: {reason}"[:300])

def fire(db: Session, r: dict, now: int) -> int:
    """What a rule does when it finds something: once a day for each subject."""
    from . import routes_risk as RR
    k = 0; day = N.today()
    for what, i, n in find(db, r["when"], now)[:50]:
        key = f"{r['id']}:{i or 'all'}"; h = kv_lock(db, NS, "hits", {"items": []}); items = list(h.value.get("items") or [])
        if any(x["key"] == key and x["day"] == day for x in items): db.rollback(); continue
        h.value = {"items": [{"key": key, "day": day, "at": now, "rule": r["id"], "name": r["name"], "what": what, "id": i, "n": n}, *items][:500]}; k += 1
        if (r["flag"] or r["hold"]) and i: RR.flag(db, "own_rule", "high" if r["hold"] and what in ("creator", "store") else "medium", "creator" if what == "store" else what, i, {"rule": r["name"], "count": n, "time": r["when"]["time"]}, {**RR.settings(db), "autoHoldOnHigh": r["hold"]}, f"{r['id']}:{day}")
        _tell(db, r, what, i, n); db.commit()
    if k and r["hold"]: RR._holds(db)
    return k

def _tell(db: Session, r: dict, what: str, i: str, n: int) -> None:
    from .perms import STAFF_ROLES, user_perms
    if not r["tell"]: return
    want = {f"{t}.{x}" for t in r["tell"] for x in ("read", "write")}
    for u in db.scalars(select(M.User).where(M.User.role.in_({"owner", *STAFF_ROLES}), M.User.suspended.is_(False)).limit(500)):
        if u.role == "owner" or set(user_perms(db, u)) & want: db.add(M.Notice(user_id=u.id, kind="system", title=f"Rule: {r['name']}"[:120], body=f"{says(r)} Now: {n}" + (f" ({what} {i})" if i else "") + ". Open the admin console.", route="Notifications"))


class When(BaseModel): kind: str = Field(max_length=20); n: int = Field(ge=1, le=100_000); time: int = Field(ge=1, le=720)
class RuleIn(BaseModel):
    id: str | None = Field(None, max_length=40); name: str = Field(min_length=3, max_length=60); when: When; tell: list[Literal["moderation", "support", "finance", "ops", "config"]] = Field(default_factory=list, max_length=5); flag: bool = False; hold: bool = False
class PutIn(BaseModel): rule: RuleIn; reason: str = Field(min_length=5, max_length=200)
class OnIn(BaseModel): on: bool; reason: str = Field(min_length=5, max_length=200)
class Why(BaseModel): reason: str = Field(min_length=5, max_length=200)

def _need(db: Session, a: M.User) -> None: N.need(db, a, KEY)
def _find(items: list[dict], i: str) -> dict:
    x = next((x for x in items if x["id"] == i), None)
    if not x: raise HTTPException(404, "This rule isn't there any more")
    return x

@router.get("/admin/if-then")
def look(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db, a); h = N.get(db, NS, "log").get("items") or []
    return {"items": [{**x, "says": says(x), "canGoOn": x.get("tested") == mark(x)} for x in rules(db)], "kinds": [{"id": k, "words": w, "about": s, "unit": u, "most": m} for k, (w, s, u, m) in KINDS.items()], "teams": [{"id": k, "name": v} for k, v in TEAMS.items()],
            "hits": (N.get(db, NS, "hits").get("items") or [])[:60], "log": [{k: v for k, v in x.items() if k != "before"} for x in h[:20]]}

@router.put("/admin/if-then/rules")
def put(b: PutIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """A changed rule is switched off until it was tested again."""
    _need(db, a); r = b.rule.model_dump(); k = KINDS.get(r["when"]["kind"])
    if not k: raise HTTPException(422, "Unknown kind of rule")
    if r["when"]["time"] > k[3]: raise HTTPException(422, f"At most {k[3]} {k[2]} for this kind")
    if not r["tell"] and not r["flag"] and not r["hold"]: raise HTTPException(422, "Choose what the rule does")
    if (r["flag"] or r["hold"]) and k[1] == "platform": raise HTTPException(422, "This kind is about the whole app: it can only tell staff")
    if r["hold"] and k[1] not in ("creator", "store"): raise HTTPException(422, "Only a seller's or creator's payouts can be held")
    r["id"] = r["id"] or M.nid("it")
    def f(items):
        if any(x["id"] == r["id"] for x in items): return [{**x, **r, "on": False, "tested": None, "found": None, "by": a.id} if x["id"] == r["id"] else x for x in items]
        if len(items) >= 50: raise HTTPException(409, "Fifty rules are enough. Take one away first")
        return [*items, {**r, "on": False, "tested": None, "found": None, "by": a.id}]
    _change(db, a, f"rule {r['name']}", b.reason, f); db.commit(); return look(a, db)

@router.delete("/admin/if-then/rules/{i}")
def drop(i: str, reason: str = Query(min_length=5, max_length=200), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db, a); x = _find(rules(db), i); _change(db, a, f"took away {x['name']}", reason, lambda items: [y for y in items if y["id"] != i]); db.commit(); return look(a, db)

@router.post("/admin/if-then/rules/{i}/test")
def test(i: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db, a); x = _find(rules(db), i); now = M.now_ms(); days = []; ids: dict = {}
    for d in range(29, -1, -1):
        got = find(db, x["when"], now - d * 24 * H); days.append(len(got))
        for w, s, n in got: ids[(w, s)] = max(n, ids.get((w, s), 0))
    r = kv_lock(db, NS, "rules", {"items": []}); found = {"at": now, "days": days, "subjects": len(ids)}; r.value = {**r.value, "items": [{**y, "tested": mark(y), "found": found} if y["id"] == i else y for y in r.value["items"]]}; audit(db, a.handle, "ifthen.test", x["name"]); db.commit()
    return {**found, "examples": [{"what": w, "id": s, "n": n} for (w, s), n in sorted(ids.items(), key=lambda t: -t[1])[:20]]}

@router.post("/admin/if-then/rules/{i}/on")
def turn(i: str, b: OnIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db, a); x = _find(rules(db), i)
    if b.on and x.get("tested") != mark(x): raise HTTPException(409, "Test this rule first")
    if b.on and x["hold"] and x["by"] == a.id: raise HTTPException(403, "This rule holds money. Somebody else has to switch it on")
    _change(db, a, f"{x['name']} {'on' if b.on else 'off'}", b.reason, lambda items: [{**y, "on": b.on} if y["id"] == i else y for y in items]); db.commit(); return look(a, db)

@router.post("/admin/if-then/undo")
def undo(b: Why, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db, a); h = N.get(db, NS, "log").get("items") or []
    if not h: raise HTTPException(409, "There is nothing to take back")
    _change(db, a, f"back to before: {h[0]['what']}"[:120], b.reason, lambda _: [{**x, "on": False} for x in h[0]["before"]]); db.commit(); return look(a, db)

_last = [0]
def sweep(db: Session) -> int:
    """The clock: every five minutes, each rule that is on."""
    now = M.now_ms()
    if now - _last[0] < 5 * 60_000: return 0
    _last[0] = now
    from .config_resolver import resolve
    if resolve(db, None, narrow=False)["features"].get(KEY) is not True: return 0
    n = 0
    for r in rules(db):
        if not r.get("on"): continue
        try: n += fire(db, r, now)
        except Exception: db.rollback(); log.exception("if-then rule %s failed", r["id"])      # one bad rule doesn't stop the others
    return n
