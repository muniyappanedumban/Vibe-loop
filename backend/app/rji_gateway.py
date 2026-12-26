"""RAJI command 05 and 07: the one door in front of our own free model server (rji_models._call). Not a second engine: rji_models still decides
what is asked and checks what comes back; here is how many at once, who waits, who shares, when to stop trying, and the counts.

* Queue: limits.maxAtOnce answers at a time in each server process; the rest wait at most queueSec, paid plans first; more than queueMax waiting = no answer.
* Same question: two identical requests of the SAME person at the same time are asked once. Never shared between people.
* Private cache: for rewording, translating and spelling only (the same input should give the same answer), per person, in this process's memory, 5 minutes.
* Circuit breaker: after BREAK_AFTER failures in a row the server is left alone for BREAK_SEC. No answer = the caller's rules answer, never a paid service.
* Idle unload: keepAliveMin goes to Ollama with each request.
* Counts by day, model, feature and plan (KV rji_figs, 90 days). Never a person, a question or an answer.
  GET    /admin/rji/models/figures?days=7
  POST   /admin/rji/models/install {model}   only a model of the checked list whose licence allows business use; Ollama checks every file's SHA-256 itself
  DELETE /admin/rji/models/install {model}   not the one in use, the fallback, or one chosen for a language, feature or plan"""
import datetime as dt, hashlib, heapq, itertools, json, logging, os, shutil, threading, time
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit

router = APIRouter(tags=["rji-ai"])
log = logging.getLogger("vibeloop.rji")
STAFF = perm("config")
FIGS, PULLS, KEEP_DAYS = "rji_figs", "rji_pulls", 90
BREAK_AFTER, BREAK_SEC, CACHE_SEC, CACHE_MAX = 5, 60, 300, 500
CACHED = {"support", "translate", "agent", "zero", "magic_edit", "editor"}
PRIORITY = {"staff": -1, "enterprise": 0, "business": 1, "pro": 2, "plus": 3, "free": 4}


class _Queue:
    def __init__(self): self.c = threading.Condition(); self.running = 0; self.waiting: list = []; self.n = itertools.count()
    def enter(self, most: int, longest: int, sec: float, prio: int) -> bool:
        end = time.monotonic() + sec
        with self.c:
            if len(self.waiting) >= longest and self.running >= most: return False
            me = (prio, next(self.n)); heapq.heappush(self.waiting, me)
            while self.running >= most or self.waiting[0] != me:
                left = end - time.monotonic()
                if left <= 0: self.waiting.remove(me); heapq.heapify(self.waiting); self.c.notify_all(); return False
                self.c.wait(left)
            heapq.heappop(self.waiting); self.running += 1; self.c.notify_all(); return True
    def leave(self):
        with self.c: self.running -= 1; self.c.notify_all()

_q = _Queue(); _lock = threading.Lock(); _flight: dict = {}; _cache: dict = {}; _bad: dict = {}

def reset():
    global _q
    with _lock: _q = _Queue(); _flight.clear(); _cache.clear(); _bad.clear()

def resting(url: str) -> bool: n, until = _bad.get(url, (0, 0.0)); return until > time.monotonic()

def _mark(url: str, ok: bool):
    with _lock:
        if ok: _bad.pop(url, None); return
        n = _bad.get(url, (0, 0.0))[0] + 1; _bad[url] = (n, time.monotonic() + BREAK_SEC if n >= BREAK_AFTER else 0.0)
    if n == BREAK_AFTER: log.error("ALARM the RAJI model server failed %s times in a row: RAJI answers by rules until it is back", n)      # once per outage, for the error page and the admin

def free_ram_mb() -> int | None:
    try:
        with open("/proc/meminfo") as f: return next(int(l.split()[1]) // 1024 for l in f if l.startswith("MemAvailable"))
    except (OSError, StopIteration, ValueError): return None      # not Linux: unknown, so no limit by it

def fit(messages: list[dict], num_ctx: int) -> list[dict]:
    """Only as much of the talk as the model can hold: the newest messages, about 2 characters a token (Indian scripts), half of it left for the answer and the rules."""
    room, out = num_ctx, []
    for m in reversed(messages):
        room -= len(m["text"])
        if out and room < 0: break
        out.append(m)
    return out[::-1]

def run(cfg: dict, model: str, system: str, messages: list[dict], call) -> str | None:
    """call() asks the model once. None = no answer (off, full, resting, failed): the caller falls back to rules."""
    url, asker, feat, tier = cfg["serverUrl"], cfg.get("_who"), cfg.get("_feature") or "other", cfg.get("_tier") or "free"
    if resting(url): _count(cfg, model, feat, tier, refused=1); return None
    local = any(h in url for h in ("127.0.0.1", "localhost"))
    if local and cfg.get("minFreeRamMb") and (ram := free_ram_mb()) is not None and ram < int(cfg["minFreeRamMb"]): _count(cfg, model, feat, tier, refused=1); return None
    key = hashlib.sha256(json.dumps([asker, model, system, messages], ensure_ascii=False, sort_keys=True).encode()).hexdigest() if asker else None
    mine = other = None
    if key:
        with _lock:
            hit = _cache.get(key)
            if hit and hit[0] > time.monotonic(): kept = hit[1]
            else:
                kept = None; _cache.pop(key, None); other = _flight.get(key)
                if other is None: mine = _flight[key] = {"done": threading.Event(), "text": None}
        if kept is not None: _count(cfg, model, feat, tier, shared=1); return kept
        if mine is None:
            other["done"].wait(float(cfg["timeoutSec"]) + float(cfg.get("queueSec") or 0)); _count(cfg, model, feat, tier, shared=1); return other["text"]
    text = None; t0 = time.monotonic(); t1 = None; q = _q; ok = False
    try:
        if not q.enter(int(cfg.get("maxAtOnce") or 2), int(cfg.get("queueMax") or 20), float(cfg.get("queueSec") or 0), PRIORITY.get(tier, 4)): _count(cfg, model, feat, tier, refused=1, wait=time.monotonic() - t0); return None
        t1 = time.monotonic()
        try: text = call(); ok = text is not None
        finally:
            q.leave(); _mark(url, ok); _count(cfg, model, feat, tier, asked=1, failed=0 if ok else 1, wait=t1 - t0, took=time.monotonic() - t1)
        if text and key and feat in CACHED:
            with _lock:
                if len(_cache) >= CACHE_MAX: _cache.clear()
                _cache[key] = (time.monotonic() + CACHE_SEC, text)
        return text
    finally:
        if mine:
            with _lock: _flight.pop(key, None)
            mine["text"] = text; mine["done"].set()

def _count(cfg: dict, model: str, feat: str, tier: str, asked=0, failed=0, refused=0, shared=0, wait=0.0, took=0.0):
    """Its own short transaction; a count that can't be written never changes the answer. Only for real requests (generate), not for a bare call."""
    if "_feature" not in cfg: return
    from .db import SessionLocal
    try:
        with SessionLocal() as db:
            r = kv_lock(db, FIGS, dt.date.today().isoformat(), {}); v = dict(r.value or {}); k = f"{model}|{feat}|{tier}"; x = dict(v.get(k) or {})
            if not r.value: db.execute(delete(M.KV).where(M.KV.ns == FIGS, M.KV.key < (dt.date.today() - dt.timedelta(days=KEEP_DAYS)).isoformat()))      # the first of a day clears what is past 90 days
            for n, a in (("asked", asked), ("failed", failed), ("refused", refused), ("shared", shared), ("waitMs", round(wait * 1000)), ("tookMs", round(took * 1000))): x[n] = int(x.get(n) or 0) + a
            v[k] = x; r.value = v; db.commit()
    except Exception: log.warning("rji figures not written", exc_info=True)


@router.get("/admin/rji/models/figures")
def figures(days: int = Query(7, ge=1, le=KEEP_DAYS), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .rji_models import config
    cfg = config(db); since = (dt.date.today() - dt.timedelta(days=days - 1)).isoformat(); names = ("asked", "failed", "refused", "shared", "waitMs", "tookMs")
    by = {"model": {}, "feature": {}, "plan": {}}; total = dict.fromkeys(names, 0)
    for r in db.query(M.KV).filter(M.KV.ns == FIGS, M.KV.key >= since):
        for k, x in (r.value or {}).items():
            for part, name in zip(by, k.split("|")):
                d = by[part].setdefault(name, dict.fromkeys(names, 0))
                for n in names: d[n] += int(x.get(n) or 0)
            for n in names: total[n] += int(x.get(n) or 0)
    def out(d): n = max(1, d["asked"]); return {k: d[k] for k in ("asked", "failed", "refused", "shared")} | {"avgMs": round(d["tookMs"] / n) if d["asked"] else None, "avgWaitMs": round(d["waitMs"] / n) if d["asked"] else None}
    disk = shutil.disk_usage("/"); cpus = os.cpu_count() or 1; load = os.getloadavg()[0]; ram = free_ram_mb()
    warn = [w for c, w in ((load > cpus, "The processor is full."), (ram is not None and ram < 500, "Less than 500 MB of memory is free."), (disk.free / disk.total < .1, "The disk is over 90% full."),
                           (resting(cfg["serverUrl"]), "The model server failed several times, so it rests for a minute. RAJI answers by rules."), (total["asked"] > 4 and total["failed"] * 2 > total["asked"], "More than half of RAJI's requests failed: the model server may be off or too small. RAJI answers by rules."), (total["refused"] > total["asked"] * .1 and total["refused"] > 9, "More than 1 in 10 requests got no place in the queue.")) if c]
    return {"days": days, "paidSpendInr": 0, "total": out(total), **{p: [{"name": k, **out(d)} for k, d in sorted(by[p].items(), key=lambda x: -x[1]["asked"])] for p in by},
            "now": {"answering": _q.running, "waiting": len(_q.waiting), "resting": resting(cfg["serverUrl"]), "load": round(load, 2), "processors": cpus, "freeRamMb": ram, "freeDiskGb": round(disk.free / 1e9, 1)},
            "warnings": warn, "installs": {r.key: r.value for r in db.query(M.KV).filter(M.KV.ns == PULLS)}, "note": "Queue, load, memory and disk are of the server process that answered this page."}


class ModelIn(BaseModel): model: str = Field(min_length=3, max_length=80)

def _note(model: str, value: dict):
    from .db import SessionLocal
    with SessionLocal() as db: r = kv_lock(db, PULLS, model, {}); r.value = {**(r.value or {}), **value, "at": M.now_ms()}; db.commit()

def _pull(url: str, model: str):
    import httpx
    last = 0.0
    try:
        with httpx.stream("POST", url.rstrip("/") + "/api/pull", json={"model": model}, timeout=httpx.Timeout(120, connect=5), trust_env=False) as r:
            if r.status_code != 200: raise RuntimeError(f"the model server answered {r.status_code}")
            for line in r.iter_lines():
                x = json.loads(line) if line.strip() else {}
                if x.get("error"): raise RuntimeError(str(x["error"])[:200])
                if x.get("status") == "success": _note(model, {"state": "done", "pct": 100, "error": None}); return
                if x.get("total") and time.monotonic() - last > 3: last = time.monotonic(); _note(model, {"state": "downloading", "pct": round(100 * int(x.get("completed") or 0) / int(x["total"]))})
        raise RuntimeError("it stopped before the end")
    except Exception as e: log.warning("model install %s: %s", model, type(e).__name__); _note(model, {"state": "failed", "error": str(e)[:200] or type(e).__name__})

@router.post("/admin/rji/models/install")
def install(b: ModelIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .paid_ai import url_allowed
    from .rji_models import config, must_allow
    must_allow(b.model); cfg = config(db)
    if not url_allowed(cfg["serverUrl"]): raise HTTPException(409, "Choose one of the listed model servers first")
    r = kv_lock(db, PULLS, b.model, {}); v = r.value or {}
    if v.get("state") in ("starting", "downloading") and int(v.get("at") or 0) > M.now_ms() - 300_000: raise HTTPException(409, "This model is being downloaded already")
    r.value = {"state": "starting", "pct": 0, "error": None, "at": M.now_ms(), "by": a.handle}; audit(db, a.handle, "rji.models.install", b.model); db.commit()
    threading.Thread(target=_pull, args=(cfg["serverUrl"], b.model), daemon=True, name="rji-pull").start(); return r.value

@router.delete("/admin/rji/models/install")
def uninstall(b: ModelIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    import httpx
    from .paid_ai import url_allowed
    from .rji_models import chosen, config
    cfg = config(db)
    if b.model in chosen(cfg): raise HTTPException(409, "This model is in use. Choose another one first.")
    if not url_allowed(cfg["serverUrl"]): raise HTTPException(409, "Choose one of the listed model servers first")
    try: r = httpx.request("DELETE", cfg["serverUrl"].rstrip("/") + "/api/delete", json={"model": b.model}, timeout=10, trust_env=False)
    except httpx.HTTPError: raise HTTPException(503, "The model server did not answer")
    if r.status_code not in (200, 404): raise HTTPException(502, f"The model server answered {r.status_code}")
    db.execute(delete(M.KV).where(M.KV.ns == PULLS, M.KV.key == b.model)); audit(db, a.handle, "rji.models.uninstall", b.model); db.commit(); return {"ok": True}
