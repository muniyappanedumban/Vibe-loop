"""RJI AI admin Insights (R192, audit row 17). features.rjiInsights OFF; config perm. Read-only, counts only, never one person's rows.
Everything comes from rows already kept: RJI use counters (KV rji "use:<uid>:<day>"), posts (lang, author's state from the profile) and
RJI subscriptions. A group smaller than MIN_GROUP is folded into "other", so a count never points at one person.
  GET /admin/rji/insights?days=7&write=0
    features : per RJI feature: uses and people this period and the one before, and the drop-off (people who used it before, not now)
    content  : posts of the period by language and by state
    segments : people who used RJI AI, by tier; new, returning and lapsed
    improve  : this week's "what to improve" list, worked out by fixed rules from the numbers above (source "rules").
               With write=1 and the free server model (Ollama) on, the same list is also put into plain words by that model (source
               "model"); with no model it says so. The model sees only the totals, never a person's text. No outside AI spend."""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm

BASE["features"].setdefault("rjiInsights", False); META["rjiInsights"] = ("core", "vibeloop-rji", "low", ["rji"])
router = APIRouter(tags=["rji"])
NS = "rji"
STAFF = perm("config")
MIN_GROUP = 5


def _uses(db: Session, start: dt.date, days: int) -> dict[str, dict[str, int]]:
    """{featureId: {uid: uses}} over `days` days from `start`."""
    out: dict[str, dict[str, int]] = {}
    for i in range(days):
        day = (start + dt.timedelta(days=i)).isoformat()
        for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("use:%:" + day))):
            uid = r.key[4:-11]
            for fid, n in (r.value or {}).items(): out.setdefault(fid, {})[uid] = out.setdefault(fid, {}).get(uid, 0) + int(n or 0)
    return out

def _fold(counts: dict[str, int]) -> list[dict]:
    big = {k: n for k, n in counts.items() if n >= MIN_GROUP}; rest = sum(n for k, n in counts.items() if n < MIN_GROUP)
    out = [{"key": k, "count": n} for k, n in sorted(big.items(), key=lambda x: -x[1])]
    if rest: out.append({"key": "other", "count": rest})
    return out

def build(db: Session, days: int, a: M.User) -> dict:
    from .rji_ai import CATALOGUE, entitlements
    from .rji_plans import tier_of
    today = dt.datetime.now(dt.timezone.utc).date(); a0 = today - dt.timedelta(days=days - 1); b0 = a0 - dt.timedelta(days=days)
    now, before = _uses(db, a0, days), _uses(db, b0, days)
    feats = []
    for fid in sorted(set(now) | set(before)):
        n, p = now.get(fid, {}), before.get(fid, {}); gone = len(set(p) - set(n))
        feats.append({"feature": fid, "name": CATALOGUE[fid][0] if fid in CATALOGUE else fid, "uses": sum(n.values()), "people": len(n), "usesBefore": sum(p.values()), "peopleBefore": len(p),
                      "droppedOff": gone, "dropOffPct": round(100 * gone / len(p)) if p else None})
    feats.sort(key=lambda x: -x["uses"])
    act = set().union(*[set(v) for v in now.values()]) if now else set(); old = set().union(*[set(v) for v in before.values()]) if before else set()
    tiers: dict[str, int] = {}; hit = 0; free_chat = entitlements(db)["chat"]["free"]
    for uid in list(act)[:5000]:
        x = db.get(M.User, uid)
        if not x: continue
        t = tier_of(db, x); tiers[t] = tiers.get(t, 0) + 1
    if isinstance(free_chat, int) and free_chat > 0:                         # people who reached the free chat limit on some day of the period
        full = set()
        for i in range(days):
            day = (a0 + dt.timedelta(days=i)).isoformat()
            for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("use:%:" + day))):
                if int((r.value or {}).get("chat") or 0) >= free_chat: full.add(r.key[4:-11])
        hit = len(full)
    t0 = int(dt.datetime.combine(a0, dt.time(), dt.timezone.utc).timestamp() * 1000)
    by_lang = {(k or "unknown"): n for k, n in db.execute(select(M.Post.lang, func.count()).where(M.Post.at >= t0).group_by(M.Post.lang))}
    by_state: dict[str, int] = {}
    for prof, n in db.execute(select(M.User.profile, func.count()).join(M.Post, M.Post.author_id == M.User.id).where(M.Post.at >= t0).group_by(M.User.id)):
        st = str((prof or {}).get("state") or "unknown").strip().title()[:40] or "unknown"; by_state[st] = by_state.get(st, 0) + n
    improve = []
    for f in sorted([f for f in feats if f["peopleBefore"] >= MIN_GROUP and (f["dropOffPct"] or 0) >= 40], key=lambda f: -(f["dropOffPct"] or 0))[:3]:
        improve.append({"rule": "drop-off", "text": f"{f['name']}: {f['droppedOff']} of {f['peopleBefore']} people who used it in the earlier {days} days did not use it now ({f['dropOffPct']}%). Look at where they stop."})
    used = {f["feature"] for f in feats if f["uses"]}
    from .realtime import feature
    for fid, (name, sw, _r, _v) in CATALOGUE.items():
        if fid not in used and feature(db, a, sw) is True and feature(db, a, "rji") is True and len(improve) < 8:
            improve.append({"rule": "unused", "text": f"{name} is switched on but nobody used it in {days} days. Check that people can find it, or switch it off."})
    if hit >= MIN_GROUP: improve.append({"rule": "limit", "text": f"{hit} people reached the free chat limit of {free_chat} a day. Consider a higher free limit or a clearer Plus offer."})
    top = max(by_lang.items(), key=lambda x: x[1], default=None)
    if top and top[0] not in ("en", "unknown") and top[1] >= MIN_GROUP: improve.append({"rule": "language", "text": f"Most posts of the period are in “{top[0]}” ({top[1]}). Check that RJI AI's replies and lessons read well in that language."})
    if not feats: improve.append({"rule": "no-data", "text": f"Nobody used RJI AI in the last {days} days, so there is nothing to compare yet."})
    return {"days": days, "from": a0.isoformat(), "to": today.isoformat(), "features": feats,
            "content": {"byLanguage": _fold(by_lang), "byState": _fold(by_state)},
            "segments": {"byTier": _fold(tiers) if sum(tiers.values()) >= MIN_GROUP else [], "active": len(act), "new": len(act - old), "returning": len(act & old), "lapsed": len(old - act), "reachedFreeChatLimit": hit},
            "improve": improve, "source": "rules", "minGroup": MIN_GROUP,
            "note": "Counts only. Groups under 5 are folded into “other”. The list is worked out by fixed rules from these numbers."}


@router.get("/admin/rji/insights")
def insights(days: int = Query(7, ge=1, le=31), write: bool = False, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, a, "rjiInsights") is not True: raise HTTPException(404, "RJI Insights is off")
    out = build(db, days, a)
    if write:
        from . import rji_models
        facts = "\n".join(f"- {x['text']}" for x in out["improve"])
        got = rji_models.generate(db, a, "enterprise", [{"from": "system", "text": "You are a product analyst. Rewrite these findings as a short, plain to-do list for the admin. Use only the facts given. Do not add numbers or claims."},
                                                        {"from": "user", "text": facts}], prefer="server")
        out["written"] = ({"text": got["text"].strip()[:3000], "model": got.get("model"), "source": "model"} if got else
                          {"text": None, "source": "none", "note": "No server model answered, so only the rule-based list is shown. Nothing is made up."})
    return out
