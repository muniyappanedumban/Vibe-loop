"""Feature registry (India-only Admin Control §04): one typed list of every `features.<key>` switch, plus staged
percentage rollouts, safety/legal holds and rollback, on top of the existing config layers (config_resolver).

It does not add a second config system. Layers (base → country → zone → slab → lang) still decide a switch; this module
only *narrows* the result, after the layers, in this order (deny wins):
  1. protected keys (security / consent / E2EE / safety reporting) are always on — no layer, hold or rollout turns them off;
  2. a hold (kind safety | legal | parent) turns a key off everywhere;
  3. a key whose dependency is off is off;
  4. a published or paused rollout keeps the key on only for a stable cohort (sha256(salt:key:user) % 100 < pct);
     signed-out viewers count as outside the cohort until the rollout reaches 100 %.
Rollout lifecycle: draft → review → published ⇄ paused → archived → (restore) draft. Publishing needs a second staff
member (maker ≠ checker). Every publish is versioned; rollback restores the previous published version and
"last known good" is the version staff marked good. Stored in KV (appcfg / featureRollouts, featureHolds): no migration.
"""
import hashlib, re, secrets, time
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["feature-registry"])
STAFF = perm("config")

# key → (module, owner lane, sensitivity, depends on). Anything in BASE["features"] not listed is module "core",
# sensitivity "normal". Sensitivity: normal | money | protected.
# Money sub-switches have no dependsOn here on purpose: app-config mirrors each admin setting as stored, and the
# money master switch is enforced server-side by the money gate ("Not enabled"), see tests/test_v3.py.
PROTECTED = {"e2ee", "speakUp"}  # E2EE and safety reporting can never be switched off (spec §04)
META = {
    "e2ee": ("hush", "vibeloop4", "protected", []), "speakUp": ("core", "vibeloop6", "protected", []),
    "money": ("money", "vibeloop3", "money", []), "tips": ("money", "vibeloop3", "money", []),
    "subscriptions": ("money", "vibeloop3", "money", []), "store": ("money", "vibeloop3", "money", []),
    "payouts": ("money", "vibeloop3", "money", []), "paidLoops": ("money", "vibeloop3", "money", []),
    "platformFees": ("money", "vibeloop3", "money", []), "ads": ("reach", "vibeloop3", "money", []),
    "promos": ("reach", "vibeloop3", "normal", []),
    "calls": ("hush", "vibeloop2", "normal", []), "callsV2": ("hush", "vibeloop2", "normal", ["calls"]),
    "groupCalls": ("hush", "vibeloop2", "normal", ["calls"]), "chatLock": ("hush", "vibeloop2", "normal", []),
    "hiddenVault": ("hush", "vibeloop2", "normal", []), "chatMedia": ("hush", "vibeloop2", "normal", []),
    "viewOnce": ("hush", "vibeloop2", "normal", []), "sendLater": ("hush", "vibeloop2", "normal", []),
    "fadeChat": ("hush", "vibeloop2", "normal", []), "readReceipts": ("hush", "vibeloop2", "normal", []),
    "typing": ("hush", "vibeloop2", "normal", []), "voiceNotes": ("hush", "vibeloop2", "normal", []),
    "hushSettings": ("hush", "vibeloop2", "normal", []), "chatBackup": ("hush", "vibeloop2", "normal", ["e2ee"]),
    "live": ("glow", "vibeloop1", "normal", []), "liveCamera": ("glow", "vibeloop1", "normal", ["live"]),
    "watchParty": ("glow", "vibeloop1", "normal", ["live"]), "searchV2": ("glow", "vibeloop2", "normal", []),
    "highlights": ("glow", "vibeloop2", "normal", []), "blinkStickers": ("glow", "vibeloop2", "normal", []),
    "commentsV2": ("glow", "vibeloop2", "normal", []), "echoes": ("glow", "vibeloop2", "normal", []),
    "autoCaptions": ("glow", "vibeloop6", "normal", ["videoRender"]), "cutroomMix": ("glow", "vibeloop6", "normal", ["videoRender"]),
    "orbit": ("glow", "vibeloop4", "normal", ["places"]), "qrTokens": ("core", "vibeloop4", "normal", []),
}
STATES = ("draft", "review", "published", "paused", "archived")
HOLD_KINDS = ("safety", "legal", "parent")
KEY_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9]{1,39}$")
MAX_HISTORY = 20


def _now() -> int: return int(time.time() * 1000)

def registry() -> list[dict]:
    """Every feature key the app knows, typed. Default = BASE value; allowed scopes = the config layer kinds."""
    from .config_resolver import BASE
    out = []
    for k in sorted(BASE["features"]):
        mod, owner, sens, deps = META.get(k, ("core", "", "normal", []))
        out.append({"key": k, "module": mod, "platform": "all", "owner": owner, "default": bool(BASE["features"][k]),
                    "allowed": [True] if k in PROTECTED else [True, False], "scopes": ["base", "country", "zone", "slab", "lang"],
                    "dependsOn": deps, "sensitivity": sens, "testId": f"FR-{k}"})
    return out

def _known() -> set[str]:
    from .config_resolver import BASE
    return set(BASE["features"])

def _kv(db: Session, key: str) -> dict:
    row = db.get(M.KV, ("appcfg", key)); return dict(row.value) if row and isinstance(row.value, dict) else {}

def _put(db: Session, key: str, value: dict):
    db.merge(M.KV(ns="appcfg", key=key, value=value))
    from .routes_config import bump
    bump(db)

def rollouts(db: Session) -> dict: return _kv(db, "featureRollouts")
def holds(db: Session) -> dict: return _kv(db, "featureHolds")

def in_cohort(salt: str, key: str, uid: str | None, pct: int) -> bool:
    if pct >= 100: return True
    if not uid or pct <= 0: return False
    return int(hashlib.sha256(f"{salt}:{key}:{uid}".encode()).hexdigest()[:8], 16) % 100 < pct

def apply(features: dict, rolls: dict, hs: dict, uid: str | None) -> tuple[dict, dict]:
    """Narrow resolved layer values. Returns (features, why) where why[key] says what changed it (for the inspector)."""
    f, why = dict(features), {}
    for k, h in hs.items():
        if k in f and k not in PROTECTED and f[k]: f[k] = False; why[k] = f"hold:{h.get('kind')}"
    for k, r in rolls.items():
        if k in f and k not in PROTECTED and f[k] and r.get("state") in ("published", "paused") and not in_cohort(r["salt"], k, uid, int(r["pct"])):
            f[k] = False; why[k] = f"rollout:{r['pct']}%"
    changed = True
    while changed:  # dependencies, to a fixed point (chains like cutroomMix → videoRender)
        changed = False
        for k, (_, _, _, deps) in META.items():
            if f.get(k) and any(f.get(d) is False for d in deps): f[k] = False; why[k] = "dependency:" + ",".join(d for d in deps if f.get(d) is False); changed = True
    for k in PROTECTED:
        if k in f and not f[k]: why[k] = "protected (forced on)"
        if k in f: f[k] = True
    return f, why


# ---------------------------------------------------------------- admin API

def _key(key: str) -> str:
    if not KEY_RE.match(key) or key not in _known(): raise HTTPException(404, "Unknown feature key")
    return key

def _reason(b: dict) -> str:
    r = str(b.get("reason") or "").strip()
    if not 5 <= len(r) <= 300: raise HTTPException(422, "A reason (5–300 characters) is required")
    return r

def _snap(r: dict) -> dict: return {k: r[k] for k in ("pct", "version", "publishedBy", "publishedAt") if k in r}

@router.get("/admin/features/registry")
def get_registry(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from . import config_resolver as R
    base = R.resolve(db, None)["features"]
    rs, hs = rollouts(db), holds(db)
    return [{**e, "baseValue": base.get(e["key"]), "rollout": rs.get(e["key"]), "hold": hs.get(e["key"])} for e in registry()]

@router.get("/admin/features/inspect")
def inspect(uid: str | None = None, country: str | None = None, lang: str | None = None, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Effective-config inspector: the value one viewer gets for each key and what decided it."""
    from . import config_resolver as R
    u = db.get(M.User, uid) if uid else None
    if uid and not u: raise HTTPException(404, "No such user")
    layered = R.resolve(db, u, country=country, lang=lang, narrow=False)
    eff, why = apply(layered["features"], rollouts(db), holds(db), u.id if u else None)
    return {"resolvedFor": layered["resolvedFor"], "features": {k: {"value": v, "layers": layered["features"][k], "decidedBy": why.get(k, "layers")} for k, v in eff.items()}}

@router.put("/admin/features/rollouts/{key}")
def draft(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    key = _key(key)
    if key in PROTECTED: raise HTTPException(400, "This feature is protected and cannot be rolled out partially")
    pct = b.get("pct")
    if not isinstance(pct, int) or isinstance(pct, bool) or not 0 <= pct <= 100: raise HTTPException(422, "pct must be a whole number 0–100")
    reason = _reason(b); rs = rollouts(db); cur = rs.get(key) or {}
    if cur.get("state") == "review": raise HTTPException(409, "A change is waiting for review; approve or withdraw it first")
    nxt = {**cur, "salt": cur.get("salt") or secrets.token_hex(8), "state": "draft" if cur.get("state") not in ("published", "paused") else cur["state"],
           "pending": {"pct": pct, "by": a.id, "reason": reason, "at": _now()}}
    nxt.setdefault("pct", 0); nxt.setdefault("version", 0); nxt.setdefault("history", [])
    rs[key] = nxt; _put(db, "featureRollouts", rs); audit(db, a.id, "feature.rollout.draft", f"{key} → {pct}% ({reason})"); db.commit()
    return nxt

def _transition(db, a, key, b, allowed_from, fn, action):
    key = _key(key); reason = _reason(b); rs = rollouts(db); r = rs.get(key)
    if not r: raise HTTPException(404, "No rollout for this feature")
    if r.get("state") not in allowed_from: raise HTTPException(409, f"Not allowed from state {r.get('state')}")
    fn(r, a, reason); rs[key] = r; _put(db, "featureRollouts", rs)
    audit(db, a.id, f"feature.rollout.{action}", f"{key} v{r.get('version')} {r.get('pct')}% {r.get('state')} ({reason})"); db.commit()
    return r

@router.post("/admin/features/rollouts/{key}/submit")
def submit(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    def fn(r, a, reason):
        if not r.get("pending"): raise HTTPException(409, "Nothing to submit")
        r["review"] = {"from": r["state"], "by": a.id, "at": _now()}; r["state"] = "review"
    return _transition(db, a, key, b, ("draft", "published", "paused"), fn, "submit")

@router.post("/admin/features/rollouts/{key}/withdraw")
def withdraw(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    def fn(r, a, reason): r["state"] = r.pop("review", {}).get("from", "draft")
    return _transition(db, a, key, b, ("review",), fn, "withdraw")

@router.post("/admin/features/rollouts/{key}/publish")
def publish(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    def fn(r, a, reason):
        p = r.get("pending") or {}
        if p.get("by") == a.id: raise HTTPException(403, "A second staff member must approve this rollout")
        if r.get("version"): r["history"] = ([_snap(r)] + r.get("history", []))[:MAX_HISTORY]
        r.update(pct=p["pct"], version=r.get("version", 0) + 1, publishedBy=a.id, publishedAt=_now(), state="published")
        r.pop("pending", None); r.pop("review", None)
    return _transition(db, a, key, b, ("review",), fn, "publish")

@router.post("/admin/features/rollouts/{key}/pause")
def pause(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Pause: the cohort stays where it is (no further widening) until resumed."""
    return _transition(db, a, key, b, ("published",), lambda r, a, why: r.update(state="paused"), "pause")

@router.post("/admin/features/rollouts/{key}/resume")
def resume(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return _transition(db, a, key, b, ("paused",), lambda r, a, why: r.update(state="published"), "resume")

@router.post("/admin/features/rollouts/{key}/archive")
def archive(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Archive: the rollout stops narrowing; the key is whatever the layers say."""
    return _transition(db, a, key, b, ("draft", "published", "paused"), lambda r, a, why: (r.update(state="archived"), r.pop("pending", None)), "archive")

@router.post("/admin/features/rollouts/{key}/restore")
def restore(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return _transition(db, a, key, b, ("archived",), lambda r, a, why: r.update(state="draft"), "restore")

@router.post("/admin/features/rollouts/{key}/mark-good")
def mark_good(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return _transition(db, a, key, b, ("published", "paused"), lambda r, a, why: r.update(lastKnownGood=_snap(r)), "mark-good")

@router.post("/admin/features/rollouts/{key}/rollback")
def rollback(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """to = "previous" (default) or "good" (last known good). Rollback is a safety action: one person, audited."""
    to = b.get("to", "previous")
    if to not in ("previous", "good"): raise HTTPException(422, "to must be previous or good")
    def fn(r, a, reason):
        tgt = r.get("lastKnownGood") if to == "good" else (r.get("history") or [None])[0]
        if not tgt: raise HTTPException(409, "No last-known-good version" if to == "good" else "No earlier version to roll back to")
        r["history"] = ([_snap(r)] + [h for h in r.get("history", []) if h is not tgt])[:MAX_HISTORY]
        r.update(pct=tgt["pct"], version=r["version"] + 1, publishedBy=a.id, publishedAt=_now(), state="published", rolledBackTo=tgt.get("version"))
    return _transition(db, a, key, b, ("published", "paused"), fn, "rollback")

@router.put("/admin/features/holds/{key}")
def put_hold(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    key = _key(key)
    if key in PROTECTED: raise HTTPException(400, "This feature is protected and cannot be held off")
    if b.get("kind") not in HOLD_KINDS: raise HTTPException(422, "kind must be safety, legal or parent")
    reason = _reason(b); hs = holds(db); hs[key] = {"kind": b["kind"], "reason": reason, "by": a.id, "at": _now()}
    _put(db, "featureHolds", hs); audit(db, a.id, "feature.hold", f"{key} {b['kind']} ({reason})"); db.commit()
    return hs[key]

@router.delete("/admin/features/holds/{key}")
def drop_hold(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    key = _key(key); reason = _reason(b); hs = holds(db)
    if key not in hs: raise HTTPException(404, "No hold on this feature")
    hs.pop(key); _put(db, "featureHolds", hs); audit(db, a.id, "feature.hold.release", f"{key} ({reason})"); db.commit()
    return {"ok": True}
