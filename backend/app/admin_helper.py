"""Find helper of the admin panel (owner, 24 Dec 2026: "there are more settings, hard to find … I will not know the exact names").

A staff member asks in their own words; the answer is a page, a switch or a setting that really exists. It is chosen from the panel's own
lists and never written by a model, so it cannot invent a setting. It changes nothing: the panel shows the real switch beside the answer.
  POST /admin/helper/find   {q}             (config.read) up to 8 answers, best first; `sure` false = only the nearest ones
  POST /admin/helper/right  {q, kind, id}   (config.write) this was the right one: the same words find it first from now on, for all staff (or kind "none")
  GET  /admin/helper        (config.read) how it is doing: phrases learned, questions nobody found an answer to, whether search by meaning is ready

How it ranks: the words (names first, rarer words count more), other ways to say them in English, Tamil and Tamil in English letters
(data/admin_words.txt), one spelling slip, what staff taught it, and the meaning, from a free text model on our own AI server (nomic-embed-text,
Apache-2.0). Without that server everything but the meaning still works. Nothing leaves our servers.
data/admin_pages.json is made from the panel's menu: `npm run helper:pages` in admin/."""
import base64, difflib, hashlib, json, logging, math, re, threading, time
from functools import lru_cache
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import SessionLocal, get_db
from .kvutil import kv_lock, kv_put
from .perms import perm
from .raji_meaning import stem, words
from .security import audit

router = APIRouter(tags=["admin"])
log = logging.getLogger("vibeloop.helper")
READ = perm("config.read")       # asking changes nothing, but the answers show what is on and off
WRITE = perm("config.write")     # what one person teaches it, all staff get
DATA = Path(__file__).parent / "data"
MODEL = "nomic-embed-text"
NS = "adminHelper"
MOST_LEARNED, MOST_MISSED = 500, 100
FAR, NEAR = 0.55, 0.75      # measured with this model on our 2,820 rows (24 Dec): an unrelated row is about 0.5, a right one 0.65 to 0.75
SMALL = set("""a an the is are was were be am i me my we our you your it its of to in on at for and or with from by this that these those what when where which who how do does did
can could will would should please show find want need tell about there here have has get getting got coming doing being give make let any some all if so want settings setting option options button page switch enable
disable turn off open change set edit manage put go one app loopvib vibeloop enga irukku iruku enna eppadi epdi venum vendum pannanum panna pannu panrathu ku la oda antha intha naan enakku podu pannunga
எங்கே இருக்கு என்ன எப்படி வேண்டும் பண்ண""".split())
ON_WORDS, OFF_WORDS = {"on", "enable", "start", "activate", "allow"}, {"off", "disable", "stop", "deactivate", "hide", "niruthu"}


def _split(key: str) -> str: return re.sub(r"[_.\-:]+", " ", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", key))
def toks(text: str) -> list[str]: return [stem(w) for w in words(text) if w not in SMALL and (len(w) > 1 or not w.isascii())]


@lru_cache(maxsize=1)
def ideas() -> tuple[dict, list]:
    """{other word: the panel's words}, and the same for phrases of several words."""
    one: dict[str, set] = {}; many: list = []
    for line in (DATA / "admin_words.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"): continue
        ours, other = line.split("|"); mean = {stem(w) for w in ours.split()}
        for w in ours.split() + other.split():
            p = tuple(stem(x) for x in w.split("-"))
            if len(p) > 1: many.append((tuple(x for x in p if x != "the"), mean))
            else: one.setdefault(p[0], set()).update(mean - {p[0]})
    many.sort(key=lambda x: -len(x[0]))      # "2 step verification" before "2 step": the longest phrase says most
    return one, many


@lru_cache(maxsize=1)
def catalogue() -> dict:
    """Everything that can be an answer. Loaded once: it only changes with the code."""
    from . import feature_center as FC, user_app as UA
    panel = json.loads((DATA / "admin_pages.json").read_text(encoding="utf-8")); said = panel["settings"]
    rows = [{"kind": "page", "id": p["key"], "name": p["name"], "text": p["help"], "extra": f'{p["key"]} {p["section"]} {p["sub"]} {p["words"]}'} for p in panel["pages"]]
    for k in sorted(FC.ids()):
        a = FC.about(k); rows.append({"kind": "switch", "id": k, "name": a["name"] if a["name"] != k else _split(k), "text": a["purpose"] or "", "extra": _split(k), "ready": not a.get("notReady")})
    for s in UA.SETTINGS:
        if s["path"].startswith("addons."): continue
        name, note = said.get(s["path"]) or ("", "")      # the name staff read on the page; the server's own label stays findable
        rows.append({"kind": "setting", "id": s["path"], "name": name or s["label"], "text": note or s.get("help") or "", "extra": f'{_split(s["path"])} {s["label"]}', "yes_no": isinstance(s.get("default"), bool)})
    df: dict[str, int] = {}
    for r in rows:
        r["n"], r["x"], r["t"] = set(toks(r["name"])), set(toks(r["extra"])), set(toks(r["text"]))
        for w in r["n"] | r["x"] | r["t"]: df[w] = df.get(w, 0) + 1
    n = len(rows); sig = hashlib.sha256("\n".join(_meant(r) for r in rows).encode()).hexdigest()[:16]
    return {"rows": rows, "idf": {w: math.log(1 + n / c) for w, c in df.items()}, "top": math.log(1 + n), "sig": f"{MODEL}:{sig}"}


def _meant(r: dict) -> str: return f'{r["name"]}. {r["text"]}'[:220]


# ---------------------------------------------------------------- the words
def ask(q: str) -> list[tuple[str, set]]:
    """Each word that was asked, with the panel's words for it. A phrase counts as one word."""
    one, many = ideas(); plain = [w for w in words(q) if w not in ("the", "a", "an")]; ws = [stem(w) for w in plain]; out: list = []; used: set = set()
    for p, mean in many:
        for i in range(len(ws) - len(p) + 1):
            if tuple(ws[i:i + len(p)]) == p and not used & set(range(i, i + len(p))): out.append((" ".join(p), set(mean))); used |= set(range(i, i + len(p)))
    for i, w in enumerate(ws):
        if i in used or plain[i] in SMALL or (len(w) < 2 and w.isascii()): continue
        out.append((w, set(one.get(w, ()))))
    return out[:12]


def by_words(asked: list, cat: dict) -> list[float]:
    """0 to 1 for each row: how much of what was asked it answers, in its name (1), its place and other words (0.7) or its description (0.45)."""
    idf, want = cat["idf"], []
    for w, mean in asked:
        alts = {w: 1.0, **{m: 0.8 for m in mean if m != w}}
        if w not in idf and not mean and w.isascii() and len(w) >= 4:
            alts.update({m: 0.75 for m in difflib.get_close_matches(w, [x for x in idf if x[0] == w[0]], 2, 0.8)})
        known = [idf[a] for a in alts if a in idf]; want.append((alts, max(known) if known else cat["top"] * 0.6))
    total = sum(v for _, v in want) or 1.0; out = []
    for r in cat["rows"]:
        got = 0.0
        for alts, v in want:
            got += v * max((s * (1.0 if a in r["n"] else 0.7 if a in r["x"] else 0.45 if a in r["t"] else 0.0) for a, s in alts.items()), default=0.0)
        s = got / total
        if s and r["n"]:      # of two that fit, the one whose name says little else
            hit = sum(1 for n in r["n"] if any(n in alts for alts, _ in want)); s += 0.12 * hit / len(r["n"])
        out.append(s)
    return out


# ---------------------------------------------------------------- the meaning
_lock = threading.Lock(); _have: dict = {}; _busy = threading.Event()


def _server(db: Session) -> str | None:
    from .ai_stop import stopped
    from .paid_ai import url_allowed
    from .rji_models import config
    cfg = config(db)
    return cfg["serverUrl"].rstrip("/") if cfg["serverOn"] and not stopped(db) and url_allowed(cfg["serverUrl"]) else None


def _embed(url: str, texts: list[str], timeout: float):
    import httpx
    import numpy as np
    r = httpx.post(url + "/api/embed", json={"model": MODEL, "input": texts, "keep_alive": "30m"}, timeout=timeout, trust_env=False); r.raise_for_status()
    v = np.asarray(r.json()["embeddings"], dtype=np.float32)
    if v.ndim != 2 or len(v) != len(texts): raise ValueError("the model answered something else")
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


def _load(db: Session, sig: str):
    """The meaning of every row, kept in the database so it is worked out once for all servers."""
    import numpy as np
    if _have.get("sig") == sig: return _have["v"]
    if _have.get("looked", 0) > time.monotonic() - 20: return None
    _have["looked"] = time.monotonic(); r = db.get(M.KV, (NS, "meaning"), populate_existing=True); v = (r.value if r else None) or {}
    if v.get("sig") != sig: return None
    m = np.frombuffer(base64.b64decode(v["b"]), dtype=np.int8).reshape(-1, v["dim"]).astype(np.float32); m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
    _have.update(sig=sig, v=m); return m


def _mark(r: dict) -> str: return hashlib.sha256(_meant(r).encode()).hexdigest()[:12]


def _work_out(url: str, cat: dict) -> None:
    """About a third of a second a row on a small server, so what is done is saved as it goes and a row whose words did not change is never done again."""
    import numpy as np
    marks = [_mark(r) for r in cat["rows"]]
    def keep(done: dict) -> None:
        full = all(k in done for k in marks); have = [k for k in dict.fromkeys(marks) if k in done] if not full else marks; v = np.stack([done[k] for k in have])
        with SessionLocal() as db:
            kv_put(db, NS, "meaning", {"sig": cat["sig"] if full else "", "marks": have, "dim": int(v.shape[1]), "b": base64.b64encode(v.tobytes()).decode()}); kv_put(db, NS, "working", {"sig": cat["sig"], "at": 0 if full else M.now_ms()}); db.commit()
    try:
        with SessionLocal() as db: r = db.get(M.KV, (NS, "meaning")); v = dict((r.value if r else None) or {})
        done = {k: x.copy() for k, x in zip(v["marks"], np.frombuffer(base64.b64decode(v["b"]), dtype=np.int8).reshape(-1, v["dim"]))} if v.get("marks") else {}
        todo = [(k, r) for k, r in zip(marks, cat["rows"]) if k not in done]
        for i in range(0, len(todo), 16):
            m = _embed(url, ["search_document: " + _meant(r) for _, r in todo[i:i + 16]], 120)
            done.update(zip((k for k, _ in todo[i:i + 16]), np.round(m / np.abs(m).max(axis=1, keepdims=True) * 127).astype(np.int8)))
            if i % 320 == 304: keep(done)
        keep(done); _have.pop("looked", None); log.info("helper: the meaning of %s rows is ready", len(marks))
    except Exception as e: log.info("helper: meaning not worked out: %s", type(e).__name__)
    finally: _busy.clear()


def _start(db: Session, url: str, cat: dict) -> None:
    """Works the meanings out once, in the background; one server at a time (a try that saved nothing for 10 minutes counts as given up)."""
    with _lock:
        if _busy.is_set(): return
        row = kv_lock(db, NS, "working", {}); now = M.now_ms()
        if (row.value or {}).get("sig") == cat["sig"] and now - int((row.value or {}).get("at") or 0) < 10 * 60_000: db.commit(); return
        row.value = {"sig": cat["sig"], "at": now}; db.commit(); _busy.set()
    threading.Thread(target=_work_out, args=(url, cat), daemon=True, name="admin-helper-meaning").start()


def by_meaning(db: Session, q: str, cat: dict):
    """How near each row is in meaning, or None while that is not ready."""
    try:
        url = _server(db)
        if not url: return None
        m = _load(db, cat["sig"])
        if m is None: _start(db, url, cat); return None
        db.commit()      # no database connection is held while the AI server answers
        return (m @ _embed(url, ["search_query: " + q], 4)[0]).tolist()
    except Exception as e:
        db.rollback(); log.info("helper: meaning not used: %s", type(e).__name__); return None


# ---------------------------------------------------------------- what staff taught it
def _phrase(q: str) -> list[str]:
    """What is kept of a question: its words, never a number, an address or a name with @."""
    return sorted({t for w in re.split(r"\s+", q) if not re.search(r"[\d@]", w) for t in toks(w)})[:12]


def _doc(db: Session) -> dict:
    r = db.get(M.KV, (NS, "taught")); return (r.value if r else None) or {}


def taught(doc: dict, asked: list[str]) -> dict:
    """{(kind, id): how alike} for questions staff already said the answer to."""
    a, out = set(asked), {}
    for x in doc.get("right") or []:
        b = set(x["w"]); like = len(a & b) / len(a | b) if a | b else 0
        if like >= 0.6: out[(x["kind"], x["id"])] = max(like, out.get((x["kind"], x["id"]), 0))
    return out


# ---------------------------------------------------------------- the answers
def rank(q: str, cat: dict, near=None, known: dict | None = None, on: dict | None = None, want: str | None = None) -> list[tuple[float, dict]]:
    asked = ask(q); w = by_words(asked, cat) if asked else [0.0] * len(cat["rows"]); known = known or {}; on = on or {}; out = []
    for i, r in enumerate(cat["rows"]):
        m = min(1.0, max(0.0, (near[i] - FAR) / (NEAR - FAR))) if near else 0.0
        # the meaning fills in where the words say little; it never shuffles rows whose words already fit ("ads off")
        s = w[i] + (0.45 * m * (1 - min(1.0, w[i])) if asked else 0.0) + (0.06 if r["kind"] == "page" and w[i] else 0.0) + 1.5 * known.get((r["kind"], r["id"]), 0.0) - (0.25 if r.get("ready") is False else 0.0)
        if w[i] and r["kind"] == "switch" and on.get(r["id"]) is True: s += 0.08      # what people use now comes before what nobody has seen
        if w[i] and want and (r["kind"] == "switch" or r.get("yes_no")): s += 0.15      # "turn off …": what can be turned on and off comes before its page
        if s > 0.2: out.append((s, r))
    return sorted(out, key=lambda x: (-x[0], x[1]["kind"] != "page", x[1]["name"]))


class FindIn(BaseModel):
    q: str = Field(min_length=1, max_length=300)


@router.post("/admin/helper/find")
def find(b: FindIn, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from .config_resolver import resolve
    from .user_app import BY_PATH, get
    cat = catalogue(); near = by_meaning(db, b.q, cat)
    cfg = resolve(db, None, narrow=False); f = cfg.get("features") or {}
    said = set(words(b.q)); want = "off" if said & OFF_WORDS else "on" if said & ON_WORDS else None
    got = rank(b.q, cat, near, taught(_doc(db), _phrase(b.q)), f, want)[:8]
    items = []
    for s, r in got:
        x = {"kind": r["kind"], "id": r["id"], "name": r["name"], "purpose": r["text"], "score": round(s, 3)}
        if r["kind"] == "switch": x["on"] = (get(cfg, r["id"]) if r["id"].startswith("addons.") else f.get(r["id"])) is True; x["ready"] = r["ready"]
        if r["kind"] == "setting": v = get(cfg, r["id"]); x["value"] = BY_PATH[r["id"]]["default"] if v is None else v; x["type"] = BY_PATH[r["id"]]["type"]
        items.append(x)
    return {"items": items, "sure": bool(got) and got[0][0] >= 0.62, "want": want, "meaning": near is not None}


class RightIn(BaseModel):
    q: str = Field(min_length=1, max_length=300)
    kind: Literal["page", "switch", "setting", "none"]
    id: str = Field(default="", max_length=120)


@router.post("/admin/helper/right")
def right(b: RightIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    ws = _phrase(b.q)
    if b.kind != "none" and not any(r["kind"] == b.kind and r["id"] == b.id for r in catalogue()["rows"]): raise HTTPException(404, "There is no such page, switch or setting")
    if not ws: return {"ok": True, "kept": False}      # nothing but small words or numbers
    row = kv_lock(db, NS, "taught", {}); v = dict(row.value or {}); now = M.now_ms()
    if b.kind == "none": v["missed"] = ([{"w": ws, "at": now}] + [x for x in v.get("missed") or [] if x["w"] != ws])[:MOST_MISSED]
    else:
        v["right"] = ([{"w": ws, "kind": b.kind, "id": b.id, "by": a.handle, "at": now}] + [x for x in v.get("right") or [] if x["w"] != ws])[:MOST_LEARNED]
        v["missed"] = [x for x in v.get("missed") or [] if x["w"] != ws]
    row.value = v; audit(db, a.handle, "helper.taught", f"{' '.join(ws)} -> {b.kind} {b.id}"[:300]); db.commit()
    return {"ok": True, "kept": True}


@router.get("/admin/helper")
def about(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    d = _doc(db); cat = catalogue(); r = db.get(M.KV, (NS, "meaning"))
    return {"answers": len(cat["rows"]), "learned": len(d.get("right") or []), "missed": [" ".join(x["w"]) for x in d.get("missed") or []][:20], "meaning": bool(r and (r.value or {}).get("sig") == cat["sig"])}
