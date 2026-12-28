"""Vibe Connect (EM-10, vlq #206): one control layer in front of every external provider ("plug").

Policy per plug (kv ns "connect", key = plug name; edited in Admin → All Keys → Vibe Connect, audited):
  enabled · timeoutSec · retries · ratePerMin · dailyCallQuota · dailySpendCapPaise · monthlySpendCapPaise · callCostPaise (what one question costs; used by vibemap) ·
  modules (allow-list, empty = all) · zones (allow-list of zone/state codes, empty = all)
Per capability (kv ns "connect", key "routes"): {capability: {primary: plug, fallback: plug|None}} — e.g. email: smtp → msg91.
Global emergency shutdown (kv ns "connect", key "global": {emergencyOff, reason}) stops every metered external call at once;
essential paths that must keep working without paid providers (FAQ, human support, sign-in with password) never go through here.

Runtime:
  allow(db, plug, module=None, zone=None, cost_paise=0) → None or the reason it's refused (and nothing is called)
  run(db, capability, module, fn_by_plug, ...)          → tries primary then fallback, honouring allow(), timeouts are the
                                                            provider's own; records every attempt
  record(plug, ok, ms, cost_paise)                       → per-day counters (calls, failures, latency samples, spend)
Counters live in Redis when REDIS_URL is set (shared by all API processes), otherwise in this process (labelled so).
"""
import json, threading, time
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from . import models as M

NS = "connect"
IST = timezone(timedelta(hours=5, minutes=30))
DEFAULT = {"enabled": True, "timeoutSec": 15, "retries": 1, "ratePerMin": 0, "dailyCallQuota": 0, "dailySpendCapPaise": 0,
           "monthlySpendCapPaise": 0, "callCostPaise": 0, "modules": [], "zones": []}   # 0 = no limit
CAPABILITIES = {  # capability → plugs that can serve it (order = suggested primary first)
    "sms": ["msg91", "jioTrueConnect"], "email": ["smtp", "msg91"], "push": ["expo"], "maps": ["maps"], "payments": ["razorpay", "cashfree", "phonepe", "paytm", "payu"],
    "payouts": ["razorpayx", "cashfreePayouts"], "calls": ["turn"], "moderation": ["scanner"], "ai": ["ai"]}

_local: dict[str, dict] = {}
_lock = threading.Lock()


def _day(t: float | None = None) -> str: return datetime.fromtimestamp(t or time.time(), IST).strftime("%Y-%m-%d")
def _month(t: float | None = None) -> str: return datetime.fromtimestamp(t or time.time(), IST).strftime("%Y-%m")

def _kv(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return dict(r.value) if r else {}

# ---------- EM-10-021 admin-added providers ----------
# Staff can register a provider type the code doesn't ship (e.g. text-to-speech, translation, a second AI vendor): a new
# capability and/or a plug with a label, base URL, optional encrypted API key and a per-call cost. It gets the same policy,
# routing, quotas, spend caps, emergency off and monitoring as built-in plugs. Honest status: nothing in the app calls a
# custom plug until code for it is written — the overview says "registered, not wired" so no one mistakes it for live.
def custom(db: Session) -> dict:
    v = _kv(db, "custom"); return {"plugs": dict(v.get("plugs") or {}), "capabilities": dict(v.get("capabilities") or {})}

def capabilities(db: Session) -> dict:
    """Built-in CAPABILITIES plus admin-added ones; admin-added plugs append to their capability."""
    out = {k: list(v) for k, v in CAPABILITIES.items()}
    cu = custom(db)
    for cap in cu["capabilities"]: out.setdefault(cap, [])
    for name, p in cu["plugs"].items():
        if name not in out.setdefault(p["capability"], []): out[p["capability"]].append(name)
    return out

def all_plugs(db: Session) -> list[str]:
    from .routes_integrations import SPEC
    return list(SPEC) + list(custom(db)["plugs"])

def policy(db: Session, plug: str) -> dict: return {**DEFAULT, **_kv(db, plug)}
def routes(db: Session) -> dict:
    saved = _kv(db, "routes")
    out = {}
    for cap, plugs in capabilities(db).items():
        sv = saved.get(cap) or {}
        out[cap] = {"primary": sv.get("primary", plugs[0] if plugs else None), "fallback": sv["fallback"] if "fallback" in sv else (plugs[1] if len(plugs) > 1 else None)}
    return out
def global_state(db: Session) -> dict: return {"emergencyOff": False, "reason": "", **_kv(db, "global")}


# ---------- counters ----------
def _redis():
    try:
        from .observability import _redis as r
        return r()
    except Exception: return None

def record(plug: str, ok: bool, ms: float, cost_paise: int = 0) -> None:
    from .server_bridge import bridge
    bridge.send("plug.use", plug, bool(ok), int(ms), int(cost_paise)); _record_here(plug, ok, ms, cost_paise)

def take(kind: str, plug: str, *x):
    """What another server used (server_bridge): the caps for calls and money are for all servers together."""
    if kind == "plug.use": _record_here(plug, *x)
    elif kind == "plug.sum": _at_least(plug, *x)

def copy(most: int, each: int):
    """Today's and this month's sums, for a server that has just begun."""
    from .db import SessionLocal
    with SessionLocal() as db: plugs = all_plugs(db)
    for p in plugs[:most]:
        u = usage(p)
        if u["calls"] or u["monthSpendPaise"]: yield ("plug.sum", p, _day(), _month(), u["calls"], u["failures"], u["spendPaise"], u["monthSpendPaise"])

def _at_least(plug: str, d: str, mo: str, calls: int, fail: int, spend: int, month: int) -> None:
    now = {"calls": calls, "fail": fail, "spend": spend}; r = _redis()
    if r:
        k, m = f"vl:connect:{plug}:{d}", f"vl:connect:{plug}:m:{mo}"; have = {f.decode(): int(v) for f, v in r.hgetall(k).items()}; p = r.pipeline()
        for f, v in now.items():
            if v > have.get(f, 0): p.hincrby(k, f, v - have.get(f, 0))
        if month > (was := int(r.get(m) or 0)): p.incrby(m, month - was)
        p.expire(k, 40 * 86400); p.expire(m, 70 * 86400); p.execute(); return
    with _lock:
        s = _local.setdefault(f"{plug}:{d}", {"calls": 0, "fail": 0, "spend": 0, "ms": []}); s.update({f: max(v, s[f]) for f, v in now.items()})
        t = _local.setdefault(f"{plug}:m:{mo}", {"spend": 0}); t["spend"] = max(t["spend"], month)

def _record_here(plug: str, ok: bool, ms: float, cost_paise: int = 0) -> None:
    d, mo = _day(), _month()
    r = _redis()
    if r:
        try:
            p = r.pipeline(); k = f"vl:connect:{plug}:{d}"
            p.hincrby(k, "calls", 1); p.hincrby(k, "fail", 0 if ok else 1); p.hincrby(k, "spend", int(cost_paise)); p.expire(k, 40 * 86400)
            p.lpush(k + ":ms", int(ms)); p.ltrim(k + ":ms", 0, 499); p.expire(k + ":ms", 40 * 86400)
            p.incrby(f"vl:connect:{plug}:m:{mo}", int(cost_paise)); p.expire(f"vl:connect:{plug}:m:{mo}", 70 * 86400)
            p.incr(f"vl:connect:{plug}:rpm:{int(time.time() // 60)}"); p.expire(f"vl:connect:{plug}:rpm:{int(time.time() // 60)}", 120)
            p.execute(); return
        except Exception: pass
    with _lock:
        s = _local.setdefault(f"{plug}:{d}", {"calls": 0, "fail": 0, "spend": 0, "ms": []})
        s["calls"] += 1; s["fail"] += 0 if ok else 1; s["spend"] += int(cost_paise); s["ms"] = (s["ms"] + [int(ms)])[-500:]
        m = _local.setdefault(f"{plug}:m:{mo}", {"spend": 0}); m["spend"] += int(cost_paise)
        rk = f"{plug}:rpm:{int(time.time() // 60)}"; _local[rk] = {"n": _local.get(rk, {}).get("n", 0) + 1}

def usage(plug: str) -> dict:
    d, mo = _day(), _month(); r = _redis()
    if r:
        try:
            h = r.hgetall(f"vl:connect:{plug}:{d}") or {}
            g = lambda k: int(h.get(k.encode(), h.get(k, 0)) or 0)
            ms = [int(x) for x in (r.lrange(f"vl:connect:{plug}:{d}:ms", 0, 499) or [])]
            rpm = int(r.get(f"vl:connect:{plug}:rpm:{int(time.time() // 60)}") or 0)
            return _summ(g("calls"), g("fail"), g("spend"), int(r.get(f"vl:connect:{plug}:m:{mo}") or 0), ms, rpm, "shared")
        except Exception: pass
    with _lock:
        s = _local.get(f"{plug}:{d}", {"calls": 0, "fail": 0, "spend": 0, "ms": []})
        return _summ(s["calls"], s["fail"], s["spend"], _local.get(f"{plug}:m:{mo}", {}).get("spend", 0), s["ms"],
                     _local.get(f"{plug}:rpm:{int(time.time() // 60)}", {}).get("n", 0), "this process only")

def days(plug: str, n: int) -> dict:
    """The last n days together, from the same counters (kept 40 days in Redis; in this process only since its start)."""
    t = time.time(); all_ = [_day(t - i * 86400) for i in range(n)]; r = _redis(); rows, scope = None, "this process only"
    if r:
        try: rows = [{(k.decode() if isinstance(k, bytes) else k): int(v or 0) for k, v in (r.hgetall(f"vl:connect:{plug}:{d}") or {}).items()} for d in all_]; scope = "shared"
        except Exception: rows = None
    if rows is None:
        with _lock: rows = [dict(_local.get(f"{plug}:{d}", {})) for d in all_]
    add = lambda k: sum(x.get(k, 0) or 0 for x in rows)  # noqa: E731
    return {"calls": add("calls"), "failures": add("fail"), "spendPaise": add("spend"), "scope": scope}

def _summ(calls, fail, spend, month_spend, ms, rpm, scope) -> dict:
    ms = sorted(ms)
    return {"day": _day(), "calls": calls, "failures": fail, "failureRate": round(fail / calls, 4) if calls else 0.0, "spendPaise": spend,
            "monthSpendPaise": month_spend, "p50Ms": ms[len(ms) // 2] if ms else None, "p95Ms": ms[min(len(ms) - 1, int(len(ms) * 0.95))] if ms else None,
            "callsThisMinute": rpm, "scope": scope}


# ---------- gate ----------
def allow(db: Session, plug: str, module: str | None = None, zone: str | None = None, cost_paise: int = 0) -> str | None:
    g = global_state(db)
    if g.get("emergencyOff"): return "emergency shutdown: " + (g.get("reason") or "all external providers are off")
    p = policy(db, plug)
    if not p["enabled"]: return f"{plug} is switched off"
    if module and p["modules"] and module not in p["modules"]: return f"{plug} is not enabled for {module}"
    if zone and p["zones"] and zone not in p["zones"]: return f"{plug} is not available in {zone}"
    u = usage(plug)
    if p["ratePerMin"] and u["callsThisMinute"] >= p["ratePerMin"]: return f"{plug} rate limit reached"
    if p["dailyCallQuota"] and u["calls"] >= p["dailyCallQuota"]: return f"{plug} daily quota reached"
    if p["dailySpendCapPaise"] and u["spendPaise"] + cost_paise > p["dailySpendCapPaise"]: return f"{plug} daily spend cap reached"
    if p["monthlySpendCapPaise"] and u["monthSpendPaise"] + cost_paise > p["monthlySpendCapPaise"]: return f"{plug} monthly spend cap reached"
    return None

def run(db: Session, capability: str, module: str | None, attempt: dict, zone: str | None = None, cost_paise: int = 0) -> dict:
    """attempt = {plug: callable() -> {"ok": bool, "message": str}}. Primary first, then fallback; each try is gated and
    recorded. Returns the first ok result, else the last failure (with "refused" reasons for plugs that were skipped)."""
    rt = routes(db).get(capability) or {}
    order = [x for x in (rt.get("primary"), rt.get("fallback")) if x and x in attempt]
    last = {"ok": False, "message": "no provider configured", "refused": []}
    for plug in order:
        if (why := allow(db, plug, module, zone, cost_paise)):
            last["refused"].append({"plug": plug, "reason": why}); continue
        tries = 1 + max(0, int(policy(db, plug)["retries"]))
        db.commit()      # nothing is held while the provider is asked. Every caller has saved its code before
        for _ in range(tries):
            t0 = time.perf_counter()
            try: res = attempt[plug]() or {"ok": False, "message": "no result"}
            except Exception as e: res = {"ok": False, "message": type(e).__name__}
            record(plug, bool(res.get("ok")), (time.perf_counter() - t0) * 1000, cost_paise if res.get("ok") else 0)
            if res.get("ok"): return {**res, "plug": plug, "refused": last["refused"]}
            last = {**res, "plug": plug, "refused": last["refused"]}
    return last
