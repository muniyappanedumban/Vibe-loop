"""Launch control (owner 16 Dec, yes to "LoopVib before we build"): one simple list of what is ready, and a button that turns on everything that is.
It extends the feature centre: the same features, names and switches, the same guards and the same history (config layers).

  GET  /admin/launch                 every feature: on | ready | needs | no, with the reason in words
  GET  /admin/launch/server          which server this is, and what is open or locked on it (words and yes/no only)
  GET  /admin/launch/report.csv      the completion report as a file: every feature, its mark, its proof, by whom and when
  PUT  /admin/launch/{key}           {state, words, reason, mark?}: staff record a proof (ready) or what is missing (needs, no)
  POST /admin/launch/on              {reason, dryRun, keys?}: turns on what is Ready, and only that
  POST /admin/launch/undo            {reason}: turns off what the last run turned on, where nobody changed it since

What the builders can show for a feature (which tests name it, seen on a screen or not tried yet) stands in data/launch_proofs/<session>.json and is
shown beside it. It is only told: the mark and Ready still come from a person who recorded a test.

Ready is never a guess: without a recorded proof a feature says "No test recorded yet". Money, ads, what guards people, unlicensed and unbuilt
parts are never part of the button, whatever is recorded: each is switched on alone, on its own page, with its own guards."""
import copy, json, re
from functools import lru_cache
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy.orm import Session
from . import feature_center as FC, feature_registry as FR, models as M
from .db import get_db
from .perms import perm
from .security import audit

# The completion report (owner's list, 27 Dec): the mark stands on the same record as the proof. No proof = Pending, also when the feature is on.
MARKS = {"verified": "Existing and verified", "modified": "Modified and tested", "new": "Newly developed and tested", "pending": "Pending"}
STAFF = perm("config")      # the same right as the Feature Center

router = APIRouter(tags=["admin"])
PROOF, LAST, MOST = "launchProof", "launchLast", 300
ALONE_RISK = {"money", "privacy", "security", "protected", "safety", "staff", "high"}
ALONE_SIDE = {"money", "reach", "ads", "security", "admin", "trust"}
ALONE_NAME = re.compile(r"^ads?([A-Z.]|$)|Ads|^adworks|[pP]ay|[wW]allet|[uU]pi|[mM]oney|^earn|[pP]aid|[sS]hop(?!List)|[gG]ift|[bB]oost|[pP]rice")
LICENCE = re.compile(r"[mM]usic|[sS]ong(?!s?Link)|[fF]ilm|[lL]icen")

@router.get("/admin/launch/server")
def server(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """One look at the server itself. Nothing here can be changed from this page: each line says where it is changed. Never a key or a secret."""
    from sqlalchemy import text
    from . import config as C, first_release as F1, money_pauses as MP, rji_models as RM
    locked = F1.no_payments(); ways = MP._f(db, None, MP.MAIN); m = RM.config(db)
    def line(key, name, ok, says, page=None, want=True): return {"key": key, "name": name, "ok": bool(ok), "attention": bool(ok) is not want, "says": says, "page": page}
    v = db.scalar(text("SELECT version_num FROM alembic_version LIMIT 1")) if db.scalar(text("SELECT to_regclass('alembic_version')")) else None
    return {"environment": "live" if C.IS_PROD else "test", "lines": [
        line("lock", "Payments lock on the server", locked, "Closed: nobody can pay, whatever the switches say" if locked else "Open: the switches decide", "myupi", want=locked),
        line("payments", "Payments switch", ways, "On" if ways else "Off", "myupi", want=ways),
        line("sandbox", "Pretend payments", C.SANDBOX_MONEY, "Allowed: only for testing" if C.SANDBOX_MONEY else "Not allowed", want=not C.IS_PROD),
        line("otp", "Test codes at sign-in", C.DEMO_OTP, "Shown on the screen: only for testing" if C.DEMO_OTP else "Not shown", want=not C.IS_PROD),
        line("raji", "RAJI's model", m["serverOn"], f"{m['serverModel']}" if m["serverOn"] else "Off", "rjiai", want=m["serverOn"]),
        line("database", "Database version", bool(v), v or "Unknown", want=True)]}

def _kv(db: Session, key: str) -> dict:
    r = db.get(M.KV, ("appcfg", key), populate_existing=True); return dict(r.value) if r and isinstance(r.value, dict) else {}

def own_risk(key: str, money: set) -> str | None:
    """Money, ads, a licence or protection in this switch itself; what it needs is not looked at."""
    side, _, risk, _n = (*FR.META.get(key, ("core", "", "normal", [])), None, None, None, None)[:4]
    if key in money or risk == "money" or side in ("money", "reach", "ads") or ALONE_NAME.search(key.split(".")[-1]) or key.startswith("adworks"): return "Money or ads: switched on alone, on its own page"
    if LICENCE.search(key): return "Needs a licence: switched on alone"
    if FC.essential(key) or key in FC.QUIET or risk in ALONE_RISK or side in ALONE_SIDE: return "Protects people or data: switched on alone"
    return None

def alone(key: str, seen: tuple = (), money: set | None = None) -> str | None:
    """Why this one is never part of the button, or None. What it needs counts too. A list of switches passes the money switches once (money)."""
    if money is None:
        from .settings_guard import money_switches
        money = money_switches()
    if w := own_risk(key, money): return w
    for n in (*FR.META.get(key, ("", "", "", [])), [])[3] or []:
        if n not in seen and (w := alone(n, (*seen, key), money)): return f"Works only with {FC.about(n)['name']}. {w}"
    return None

@lru_cache(maxsize=1)
def _hold() -> dict: return json.loads((Path(__file__).parent / "data" / "launch_hold.json").read_text())

def held(key: str) -> str | None:
    """Kept out of every button that turns on many (data/launch_hold.json, the one list). hold: why it waits. go: the engines that were tried and may go on."""
    from .engines26 import NEW_KEYS as E26
    from .engines27 import NEW_KEYS as E27
    from .social_engines import NEW_KEYS as SE
    h = _hold()
    return h["hold"].get(key) or ("An engine that nobody has tried on a phone yet" if key in {*E26, *E27, *SE} and key not in h["go"] else None)

BUILT = Path(__file__).parent / "data" / "launch_proofs"

def _said(f: str) -> str:
    """A test file's name as words: test_abuse_radar.py -> abuse radar, clearSound.test.ts -> clear sound."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", f.split(".")[0].removeprefix("test_").replace("_", " ")).lower()

@lru_cache(maxsize=1)
def built() -> dict[str, str]:
    """switch -> what its builders can show, in words. One file per session: {switch: {"server": [test files], "app": [test files], "also": [tests of its code that don't name the switch], "seen": "where and when"}}; what isn't there is said."""
    out = {}
    for f in sorted(BUILT.glob("*.json")):
        for k, v in json.loads(f.read_text()).items():
            t = [*v.get("server", []), *v.get("app", [])]
            out[k] = f"{'Tests: ' + ', '.join(dict.fromkeys(map(_said, t))) if t else 'No test names it'}.{' Its code is also tested in: ' + ', '.join(map(_said, v['also'])) + '.' if v.get('also') else ''} On a screen: {v.get('seen') or 'not tried yet'}."
    return out

def rows(db: Session) -> list[dict]:
    from .config_resolver import resolve
    from .settings_guard import money_switches
    from .shop_admin import MASTER, PARTS
    from .shop_opening import waits as shop_waits
    SHOP = {MASTER, *PARTS}; cfg = resolve(db, None, narrow=False); proof = _kv(db, PROOF); holds, modes = FR.holds(db), FR.modes(db); ids = FC.ids(); money = money_switches(); out = {}
    def is_on(k):
        b = k.split("."); return (((cfg.get("addons") or {}).get(b[1]) or {}).get(b[2]) if k.startswith("addons.") else cfg["features"].get(k)) is True
    def one(k, seen=()):
        if k in out: return out[k]
        a = FC.about(k); p = proof.get(k) if isinstance(proof.get(k), dict) else {}; why = alone(k, money=money)
        r = {"id": k, "name": a["name"], "line": a["purpose"], "module": FC.side(k) or "core", "proof": p.get("words") if p.get("state") == "ready" else None, "by": p.get("by"), "at": p.get("at"), "alone": bool(why),
             "mark": p["mark"] if p.get("state") == "ready" and p.get("mark") in MARKS else "pending", "built": built().get(k)}
        blocks = True      # it would not work now, also when somebody presses the switch: the sign on the switch pages stands only then
        if is_on(k): s, w, blocks = "on", "On", False
        elif a.get("notReady"): s, w = "no", "Not built yet, or no screen uses it"
        elif k in holds: s, w = "no", "Held by staff"
        elif (modes.get(k) or {}).get("mode") in ("off", "maintenance"): s, w, blocks = "no", "Closed in All switches", False      # pressing it on opens that too
        elif p.get("state") in ("needs", "no"): s, w = p["state"], p["words"]
        elif k in SHOP and (open_ := shop_waits(db, k)): s, w = "needs", f"Before the shop opens: {', '.join(open_)}"
        elif why: s, w, blocks = "needs", why, False
        elif p.get("state") != "ready": s, w, blocks = "needs", "No test recorded yet", False
        else:
            s, w, blocks = "ready", p["words"], False
            for n in (*FR.META.get(k, ("", "", "", [])), [])[3] or []:
                if n in ids and n not in seen and one(n, (*seen, k))["state"] not in ("on", "ready"): s, w = "needs", f"Works only with {FC.about(n)['name']}, which is not ready"; break
        if not blocks and s != "on":      # one press brings what it needs; a needed part that can't work itself is a real stop
            for n in (*FR.META.get(k, ("", "", "", [])), [])[3] or []:
                if n in ids and n not in seen and (x := one(n, (*seen, k)))["blocks"]: blocks = f"It needs {x['name']}: {x['blocks']}"; break
        blocks = w if blocks is True else blocks or None
        out[k] = {**r, "state": s, "why": w, "blocks": blocks, "page": "shop" if blocks and w.startswith("Before the shop") else None}; return out[k]
    return [one(k) for k in sorted(ids)]

@router.get("/admin/launch")
def page(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    items = rows(db); last = _kv(db, LAST)
    return {"items": items, "counts": {s: sum(i["state"] == s for i in items) for s in ("on", "ready", "needs", "no")}, "marks": {m: sum(i["mark"] == m for i in items) for m in MARKS},
            "last": {"at": last["at"], "by": last["by"], "reason": last["reason"], "n": len(last["keys"])} if last.get("keys") else None}

@router.get("/admin/launch/report.csv")
def report_file(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    import csv, io
    from datetime import datetime
    from fastapi import Response
    from .connect import IST
    f = io.StringIO(); w = csv.writer(f); w.writerow(["Feature", "Switch", "Part", "Mark", "Now", "Proof, or what is missing", "By", "Date", "What the builders can show"])
    cell = lambda x: f"'{x}" if str(x)[:1] in ("=", "+", "-", "@", "\t") else x  # noqa: E731  a word is never read as a formula
    for r in rows(db): w.writerow([cell(x) for x in (r["name"], r["id"], r["module"], MARKS[r["mark"]], r["state"], r["proof"] or r["why"], r["by"] or "", datetime.fromtimestamp(r["at"] / 1000, IST).strftime("%Y-%m-%d %H:%M") if r["at"] else "", r["built"] or "")])
    audit(db, a.handle, "launch.report", "completion report as a file"); db.commit()
    return Response("\ufeff" + f.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="completion-report.csv"', "Cache-Control": "no-store"})

class ProofIn(FC.Strict):
    state: Literal["ready", "needs", "no", "clear"]; words: str = Field(default="", max_length=300); reason: str = FC.REASON; mark: Literal["verified", "modified", "new"] | None = None

@router.put("/admin/launch/{key}")
def record(key: str, b: ProofIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .settings_guard import hold_settings
    if key not in FC.ids(): raise HTTPException(404, "Unknown feature")
    words = b.words.strip(); hold_settings(db)
    if b.state == "ready" and len(words) < 15: raise HTTPException(422, "Write what was tested, by whom and the result (15 characters or more)")
    if b.state == "ready" and FC.about(key).get("notReady"): raise HTTPException(409, "This part is not built yet, so it can't be ready")
    if b.state in ("needs", "no") and len(words) < 5: raise HTTPException(422, "Write what is missing")
    if b.mark and b.state != "ready": raise HTTPException(422, "A mark needs a proof: write what was tested")
    v = _kv(db, PROOF); v.pop(key, None)
    if b.state != "clear": v[key] = {"state": b.state, "words": words, "by": a.handle, "at": M.now_ms(), **({"mark": b.mark} if b.mark else {})}
    db.merge(M.KV(ns="appcfg", key=PROOF, value=v)); audit(db, a.handle, "launch.record", f"{key} {b.state}{f' ({b.mark})' if b.mark else ''}: {words} · {b.reason}"[:300]); db.commit()
    return next(r for r in rows(db) if r["id"] == key)

def _box(base: dict, key: str) -> tuple[dict, str]:
    box = base; b = key.split(".")
    for part in b[:2] if key.startswith("addons.") else ["features"]: box = box.setdefault(part, {})
    return box, b[2] if key.startswith("addons.") else key

def _save(db: Session, a: M.User, base: dict, why: str):
    """Through the one door of every settings change: its guards, its history and, where the owner asked for it, a second person."""
    from .routes_config import save_layer
    return save_layer(db, a, "base", base, commit=False, why=why)

def _done(r) -> bool: return isinstance(r, dict) and r.get("ok") is True

class OnIn(FC.Strict):
    reason: str = FC.REASON; dryRun: bool = False; keys: list[str] | None = Field(default=None, min_length=1, max_length=MOST)      # keys: what the page showed; anything that stopped being ready since is refused

@router.post("/admin/launch/on")
def turn_on(b: OnIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .settings_guard import hold_settings
    hold_settings(db); items = rows(db); ready = {r["id"]: r for r in items if r["state"] == "ready"}
    if b.keys and (bad := [k for k in b.keys if k not in ready]): raise HTTPException(409, f"Not ready any more: {', '.join(bad)[:200]}. Nothing was changed")
    want = sorted(set(b.keys or ready))
    for k in [*want]:      # what it needs comes with it
        stack = [k]
        while stack:
            for n in (*FR.META.get(stack.pop(), ("", "", "", [])), [])[3] or []:
                if n in ready and n not in want: want.append(n); stack.append(n)
    if b.dryRun: return {"dryRun": True, "on": [{"id": k, "name": ready[k]["name"], "why": ready[k]["why"]} for k in sorted(want)], "left": sum(r["state"] in ("needs", "no") for r in items)}
    if not want: raise HTTPException(409, "Nothing is ready to turn on")
    if len(want) > MOST: raise HTTPException(422, f"At most {MOST} at a time")
    r = db.get(M.KV, ("config", "base"), populate_existing=True); base = copy.deepcopy(r.value) if r and isinstance(r.value, dict) else {}; was = {}
    for k in want: box, n = _box(base, k); was[k] = box.get(n); box[n] = True
    got = _save(db, a, base, b.reason)
    if not _done(got): return got      # waits for a second person: nothing is on yet, so there is nothing to undo
    db.merge(M.KV(ns="appcfg", key=LAST, value={"keys": was, "by": a.handle, "at": M.now_ms(), "reason": b.reason})); audit(db, a.handle, "launch.on", f"{len(want)} features: {b.reason} · {', '.join(want)}"[:300]); db.commit()
    return {"dryRun": False, "on": [{"id": k, "name": ready[k]["name"]} for k in sorted(want)], "version": got["version"]}

class UndoIn(FC.Strict): reason: str = FC.REASON

@router.post("/admin/launch/undo")
def undo(b: UndoIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .settings_guard import hold_settings
    hold_settings(db); last = _kv(db, LAST)
    if not last.get("keys"): raise HTTPException(409, "There is nothing to undo")
    r = db.get(M.KV, ("config", "base"), populate_existing=True); base = copy.deepcopy(r.value) if r and isinstance(r.value, dict) else {}; off, left = [], []
    for k, was in last["keys"].items():
        box, n = _box(base, k)
        if box.get(n) is not True: left.append(k); continue      # somebody changed it since: theirs stays
        if was is None: box.pop(n)
        else: box[n] = was
        off.append(k)
    if off and not _done(got := _save(db, a, base, b.reason)): return got
    db.merge(M.KV(ns="appcfg", key=LAST, value={})); audit(db, a.handle, "launch.undo", f"{len(off)} features: {b.reason}"[:300]); db.commit(); return {"off": sorted(off), "left": sorted(left)}
