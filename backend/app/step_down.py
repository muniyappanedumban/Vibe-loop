"""Step-down (features.stepDown, OFF; owner yes 26 Dec 2026, engine 33): when the servers are under strain, heavy parts rest by themselves in the order the admin set, one step at a time, and come
back when it is calm. Chats, calls, payments and what protects people can't be put on the list. A rest is an ordinary hold of the feature registry (kind "strain"), so the app, the server and the
holds list of the admin need nothing new, and staff can end one by hand.
  GET /admin/step-down · PUT /admin/step-down {steps, slowMs, errPct, calmMin, reason} · POST /admin/step-down/level {level | null, reason}   null: by itself again
KV stepdown cfg {steps, slowMs, errPct, calmMin}; stepdown now {level, since, strain, calm, manual}; stepdown log {items}."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .kvutil import kv_lock, kv_put
from .perms import perm
from .security import audit

KEY, NS, MIN = "stepDown", "stepdown", 60_000
STEPS = [["travelMap3d", "travelCity3d", "story3d", "mapFlyThrough", "movingWallpaper"], ["playerAutoplay", "vidTrailer", "storyVideo", "videoLooks"], ["callEffects", "callBackground", "signinCinema", "magicLooks", "delight"]]
NEVER = {"messaging", "calls", "push", "payments", "e2ee", "speakUp", "chat", "statusPage", KEY}
RISKY = {"money", "safety", "security", "privacy", "protected", "staff", "legal", "high"}
STAFF = perm("config"); router = APIRouter(tags=["admin"])


def heavy(key: str) -> bool:
    """May this part rest? It is a known switch, and nobody loses a message, money or protection by it."""
    from .config_resolver import BASE
    from .feature_center import essential
    from .feature_registry import META, NEVER_LIFTED
    from .settings_guard import money_switches
    m = META.get(key); return key in BASE["features"] and key not in NEVER and key not in NEVER_LIFTED and not essential(key) and key not in money_switches() and not (m and m[2] in RISKY)

def cfg(db: Session) -> dict:
    v = N.get(db, NS, "cfg"); steps = v.get("steps") or STEPS
    return {"steps": [[k for k in s if heavy(k)] for s in steps], "slowMs": v.get("slowMs", 1500), "errPct": v.get("errPct", 2), "calmMin": v.get("calmMin", 10)}

def state(db: Session) -> dict: return {"level": 0, "since": 0, "strain": 0, "calm": 0, "manual": False, **N.get(db, NS, "now")}

def load() -> dict:
    """The last three whole minutes of all servers: requests a minute, the slowest twentieth, server errors."""
    from . import observability as O
    rows = O._series(4)[:-1]; n = sum(r.get("n", 0) for r in rows); return {"perMin": round(n / 3), "slowMs": O.p95(rows), "errPct": round(100 * sum(r.get("e5", 0) for r in rows) / n, 1) if n else 0.0, "n": n}

def decide(s: dict, c: dict, now_load: dict, now: int) -> tuple[dict, str | None]:
    """(the new state, why the level changed or None). Up after a minute of strain and then every three minutes; down one step for each calm time."""
    bad = now_load["n"] >= 60 and ((now_load["slowMs"] or 0) >= c["slowMs"] or now_load["errPct"] >= c["errPct"]); s = dict(s); top = len(c["steps"])
    if bad:
        s["calm"] = 0; s["strain"] = s["strain"] or now
        if s["level"] < top and now - s["strain"] >= MIN and now - s["since"] >= 3 * MIN: return {**s, "level": s["level"] + 1, "since": now}, f"answers take {now_load['slowMs']} ms, {now_load['errPct']} % errors"
        return s, None
    s["strain"] = 0; s["calm"] = s["calm"] or now
    if s["level"] and now - s["calm"] >= c["calmMin"] * MIN and now - s["since"] >= c["calmMin"] * MIN: return {**s, "level": s["level"] - 1, "since": now, "calm": now}, "calm again"
    return s, None

def apply(db: Session, level: int, steps: list[list[str]], why: str, by: str) -> tuple[list[str], list[str]]:
    """Writes the holds of the steps up to `level` and ends the other ones of this engine. A hold staff put there themselves is never touched. The caller commits."""
    from . import feature_registry as FR
    FR.rollouts_locked(db); hs = FR.holds(db); want = {k for s in steps[:level] for k in s}; on, off = [], []
    for k in sorted(want):
        if k not in hs: hs[k] = {"kind": "strain", "reason": f"Resting: {why}"[:200], "by": by, "at": M.now_ms()}; on.append(k)
    for k in [k for k, h in hs.items() if isinstance(h, dict) and h.get("kind") == "strain" and k not in want]: hs.pop(k); off.append(k)
    if on or off: FR._put(db, "featureHolds", hs)
    r = kv_lock(db, NS, "log", {"items": []}); r.value = {"items": [{"at": M.now_ms(), "level": level, "why": why, "by": by, "rest": on, "back": off}, *(r.value.get("items") or [])][:100]}
    return on, off

def sweep(db: Session) -> int:
    """The clock, twice a minute. Switched off: whatever still rests comes back."""
    from .config_resolver import resolve
    on = resolve(db, None, narrow=False)["features"].get(KEY) is True; s = state(db)
    if not on and not s["level"] and not s["strain"]: return 0
    r = kv_lock(db, NS, "now", {}); s = {**state(db), **(r.value or {})}
    if not on: r.value = {"level": 0}; apply(db, 0, [], "the step-down switch is off", "system"); db.commit(); return 1
    if s["manual"]: db.rollback(); return 0
    c = cfg(db); new, why = decide(s, c, load(), M.now_ms())
    if new != s: r.value = new
    if why: apply(db, new["level"], c["steps"], why, "system"); audit(db, "system", "stepdown.level", f"{s['level']} to {new['level']}: {why}")
    db.commit(); return int(bool(why))


@router.get("/admin/step-down")
def look(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .feature_center import switch_lines
    from .feature_registry import holds
    names = switch_lines(); c = cfg(db); s = state(db); hs = holds(db); f = __import__("app.config_resolver", fromlist=["resolve"]).resolve(db, None, narrow=False)["features"]
    one = lambda k: {"id": k, "name": (names.get(k) or {}).get("name") or k, "on": f.get(k) is True, "rests": (hs.get(k) or {}).get("kind") == "strain"}
    return {**c, "steps": [[one(k) for k in x] for x in c["steps"]], "level": s["level"], "since": s["since"], "manual": s["manual"], "load": load(), "log": (N.get(db, NS, "log").get("items") or [])[:30],
            "never": "Chats, calls, payments, sign-in and what protects people never rest.", "choices": [{"id": k, "name": (names.get(k) or {}).get("name") or k} for k in sorted(f) if heavy(k)]}

class CfgIn(BaseModel): steps: list[list[str]] = Field(min_length=1, max_length=5); slowMs: int = Field(1500, ge=300, le=20_000); errPct: float = Field(2, ge=0.5, le=50); calmMin: int = Field(10, ge=3, le=120); reason: str = Field(min_length=5, max_length=200)

@router.put("/admin/step-down")
def put(b: CfgIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    flat = [k for s in b.steps for k in s]
    if bad := [k for k in flat if not heavy(k)]: raise HTTPException(422, f"{bad[0][:40]} can't rest: people would lose messages, money or protection")
    if len(set(flat)) != len(flat) or any(not s for s in b.steps): raise HTTPException(422, "Each step needs a part, and each part stands in one step")
    r = kv_lock(db, NS, "now", {}); kv_put(db, NS, "cfg", {"steps": b.steps, "slowMs": b.slowMs, "errPct": b.errPct, "calmMin": b.calmMin}); lv = min((r.value or {}).get("level", 0), len(b.steps))
    if lv: r.value = {**r.value, "level": lv}; apply(db, lv, b.steps, "the order was changed", a.handle)
    audit(db, a.handle, "stepdown.settings", b.reason); db.commit(); return look(a, db)

class LevelIn(BaseModel): level: int | None = Field(None, ge=0, le=5); reason: str = Field(min_length=5, max_length=200)

@router.post("/admin/step-down/level")
def by_hand(b: LevelIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    c = cfg(db); r = kv_lock(db, NS, "now", {})
    if b.level is None: r.value = {**state(db), **(r.value or {}), "manual": False, "calm": 0, "strain": 0}
    else:
        if b.level > len(c["steps"]): raise HTTPException(422, f"There are {len(c['steps'])} steps")
        r.value = {**state(db), **(r.value or {}), "level": b.level, "since": M.now_ms(), "manual": True}; apply(db, b.level, c["steps"], b.reason, a.handle)
    audit(db, a.handle, "stepdown.by_hand", f"{b.level}: {b.reason}"); db.commit(); return look(a, db)
