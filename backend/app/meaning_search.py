"""Meaning search (owner yes 22 Dec, features.meaningSearch OFF): Glow post results are re-ordered by what the words mean,
not only by spelling, using a free multilingual text model (MIT) on our own server. The admin registers the python (bin)
and the model folder; until both exist nothing changes. Nothing leaves the server; no paid service.
A second step (features.answerSorter, OFF; needs meaningSearch): the first posts of the answer are read together with the question once more and put in order by a small free program, BAAI bge-reranker-v2-m3
(Apache 2.0, read 26 Dec 2026 at huggingface.co/BAAI/bge-reranker-v2-m3). Staff place its files as for the first step. One at a time on this server: when it is busy, slow or fails, the order stays."""
import contextlib, fcntl, json, os, subprocess
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit

BASE["features"].setdefault("meaningSearch", False); META["meaningSearch"] = ("discovery", "vibeloop10", "low", [])
BASE["features"].setdefault("answerSorter", False); META["answerSorter"] = ("discovery", "LoopVib15", "low", ["meaningSearch"])
router = APIRouter(tags=["search"])
STAFF = perm("config")
DEFAULTS = {"bin": "", "model": "", "most": 40, "weight": 0.6, "sorterBin": "", "sorterModel": "", "sorterMost": 10}
SCRIPT = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "meaning_rank.py")
SORT = os.path.join(os.path.dirname(SCRIPT), "answer_sort.py")


def config(db: Session) -> dict:
    r = db.get(M.KV, ("search", "meaning")); v = (r.value if r else None) or {}
    return {**DEFAULTS, **{k: v[k] for k in v if k in DEFAULTS}}


def ready(cfg: dict) -> bool:
    return bool(cfg["bin"] and cfg["model"] and os.path.exists(cfg["bin"]) and os.path.exists(cfg["model"]))


def scores(cfg: dict, q: str, texts: list[str]) -> list[float]:
    r = subprocess.run([cfg["bin"], "-I", SCRIPT, cfg["model"]], input=json.dumps({"q": q, "texts": texts}).encode(), capture_output=True, timeout=20)
    if r.returncode != 0: raise RuntimeError("meaning engine failed")
    out = [float(x) for x in json.loads(r.stdout)]
    if len(out) != len(texts): raise RuntimeError("meaning engine answered wrong")
    return out


def sorter_ready(cfg: dict) -> bool:
    from .rji_avatar import allowed_path
    b, m = cfg["sorterBin"], cfg["sorterModel"]
    return bool(b and m and allowed_path(b) and allowed_path(m) and os.path.isfile(b) and os.access(b, os.X_OK) and os.path.isfile(os.path.join(m, "config.json")))


def sorter_waits(cfg: dict) -> str:
    """What staff still have to do, in plain words; empty when all is there."""
    if sorter_ready(cfg): return ""
    from .rji_avatar import allowed_path
    b, m = cfg["sorterBin"], cfg["sorterModel"]
    if not (b and m): return "Waits for its files: put the folder of bge-reranker-v2-m3 and the Python that reads it on the server, then fill in both paths."
    if not (allowed_path(b) and allowed_path(m)): return "Both paths must be inside the server's folder for such programs (RJI_ENGINES_DIR)."
    return "Waits for its files: " + ("the program is not at this path or can't be started." if not (os.path.isfile(b) and os.access(b, os.X_OK)) else "the folder is not there or has no config.json.")


@contextlib.contextmanager
def _turn():
    """It takes gigabytes of memory: one at a time over all workers of this server. False: somebody else has it."""
    from .render import media_dir
    f = open(os.path.join(media_dir(), ".answer_sorter.lock"), "a")
    try:
        try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); got = True
        except OSError: got = False
        yield got
    finally: f.close()


def closeness(cfg: dict, q: str, texts: list[str]) -> list[float]:
    env = {**{k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "TMPDIR", "LD_LIBRARY_PATH")}, "HF_HUB_OFFLINE": "1"}      # none of the server's keys, and nothing is fetched
    r = subprocess.run([cfg["sorterBin"], "-I", SORT, cfg["sorterModel"]], input=json.dumps({"q": q, "texts": texts}).encode(), capture_output=True, timeout=20, env=env)
    out = [float(x) for x in json.loads(r.stdout)] if r.returncode == 0 else []
    if len(out) != len(texts) or any(x != x for x in out): raise RuntimeError("the sorter answered wrong")
    return out


def sort_answers(db: Session, u, q: str, out: dict) -> dict:
    """The second step: only the first posts, only among their own places. Any failure: unchanged."""
    from .ai_stop import own_off, stopped
    from .realtime import feature
    res = out.get("results") or []; idx = [i for i, x in enumerate(res) if x.get("type") == "posts"]
    if len(idx) < 2 or feature(db, u, "answerSorter") is not True or stopped(db) or (u is not None and own_off(u)): return out
    cfg = config(db)
    if not sorter_ready(cfg): return out
    idx = idx[: int(cfg["sorterMost"])]; rows = [res[i] for i in idx]
    try:
        db.commit()      # no database connection is held while it reads
        with _turn() as mine:
            if not mine: return out
            s = closeness(cfg, q, [f'{x.get("title") or ""} {x.get("sub") or ""}'.strip()[:1000] for x in rows])
    except Exception: return out
    new = list(res)
    for slot, k in zip(idx, sorted(range(len(rows)), key=lambda k: -s[k])): new[slot] = rows[k]
    return {**out, "results": new, "sorted": True}


def rerank(db: Session, u, q: str, out: dict) -> dict: return sort_answers(db, u, q, _by_meaning(db, u, q, out))


def _by_meaning(db: Session, u, q: str, out: dict) -> dict:
    """Post rows keep their places among other rows; only their order among themselves changes. Any failure: unchanged."""
    from .realtime import feature
    res = out.get("results") or []
    idx = [i for i, x in enumerate(res) if x.get("type") == "posts"]
    from .ai_stop import own_off, stopped
    if len(idx) < 2 or feature(db, u, "meaningSearch") is not True or stopped(db) or (u is not None and own_off(u)): return out
    cfg = config(db)
    if not ready(cfg): return out
    idx = idx[: int(cfg["most"])]; rows = [res[i] for i in idx]; w = float(cfg["weight"])
    try: s = scores(cfg, q, [f'{x.get("title") or ""} {x.get("sub") or ""}'.strip() for x in rows])
    except Exception: return out
    n = len(rows); order = sorted(range(n), key=lambda k: -(w * s[k] + (1 - w) * (1 - k / n)))
    new = list(res)
    for slot, k in zip(idx, order): new[slot] = rows[k]
    return {**out, "results": new, "meaning": True}


class MeaningIn(BaseModel):
    bin: str | None = Field(default=None, max_length=300)
    model: str | None = Field(default=None, max_length=300)
    most: int | None = Field(default=None, ge=2, le=100)
    weight: float | None = Field(default=None, ge=0, le=1)
    sorterBin: str | None = Field(default=None, max_length=300)
    sorterModel: str | None = Field(default=None, max_length=300)
    sorterMost: int | None = Field(default=None, ge=2, le=30)


@router.get("/admin/search/meaning")
def admin_get(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    cfg = config(db); return {**cfg, "ready": ready(cfg), "sorterReady": sorter_ready(cfg), "sorterWaits": sorter_waits(cfg), "note": "Free model on our own server. Switch: features.meaningSearch (main + per person)."}


@router.put("/admin/search/meaning")
def admin_put(b: MeaningIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .rji_avatar import allowed_path
    if any(p and not allowed_path(p) for p in (b.sorterBin, b.sorterModel)): raise HTTPException(422, "Both paths must be inside the server's folder for such programs (RJI_ENGINES_DIR)")
    row = kv_lock(db, "search", "meaning", {}); d = b.model_dump(exclude_none=True)
    row.value = {**(row.value or {}), **d}; audit(db, a.handle, "search.meaning", ",".join(sorted(d))); db.commit()
    return admin_get(a, db)
