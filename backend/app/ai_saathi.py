"""R71 area 1 (vibeloop2): Saathi finds the right help article more often — our own model, OFF by default (features.ai_saathi).
- Rules (always the fallback): a Hinglish / Tanglish word map turns "paisa wapas", "account band", "password marandhuten" into the
  English words our help articles use, before the existing help search runs.
- Learned: when Saathi suggested articles and the person then says "this helped", the words of their question that also appear in
  our help articles (the articles' own vocabulary only: no names, numbers or anything personal survive) count towards that article.
  Rows: source="saathi_feedback" (no Hush, no chats). Odd/even conversations split learning from testing (held-out).
- Saathi stays read-only and labelled automated; nothing here changes what it may do."""
from __future__ import annotations
import hashlib, json, math, re
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, ai

NAME, NS = "saathi", "saathiLearn"
WORD = re.compile(r"[a-zऀ-ॿ஀-௿]{3,}")
HINGLISH = {   # romanised Hindi / Tamil → the words our help uses (lower case)
    "paisa": "payment", "paise": "payment", "wapas": "refund", "vapas": "refund", "refund": "refund", "kaata": "charged", "kata": "charged",
    "band": "blocked", "bandh": "blocked", "khata": "account", "khaata": "account", "bhool": "forgot", "bhul": "forgot", "gaya": "",
    "chalu": "turn on", "nahi": "not", "nahin": "not", "chal": "working", "raha": "", "kaise": "how", "kyu": "why", "kyun": "why",
    "hatao": "delete", "mitao": "delete", "badlo": "change", "naam": "name", "photo": "photo", "dikh": "visible", "chhupao": "hide",
    "panam": "payment", "kasu": "payment", "thirumba": "refund", "marandhuten": "forgot", "marandhu": "forgot", "maathanum": "change",
    "azhikanum": "delete", "theriyala": "not visible", "varala": "not received", "aagala": "not working", "eppadi": "how", "yen": "why",
    "otp": "code", "msg": "message", "dp": "photo", "pic": "photo", "acc": "account", "pwd": "password", "pass": "password",
}


def expand(text: str) -> str:
    """The question with the word map applied (the original words stay; mapped ones are added)."""
    ws = WORD.findall((text or "").lower()); add = [HINGLISH[w] for w in ws if HINGLISH.get(w)]
    return " ".join([text, *add]).strip()[:200]


_VOCAB: dict = {}


def vocab(db: Session) -> set[str]:
    """Words of our published help articles (titles, summaries, bodies, FAQ items). Cached 10 minutes per process."""
    import time
    if _VOCAB and time.monotonic() - _VOCAB["at"] < 600: return _VOCAB["v"]
    from .help_center import _articles, _ctx
    out: set[str] = set()
    for a in _articles(db, _ctx(None, None, None, None, None, None, None)):
        out |= set(WORD.findall(" ".join([a.get("title", ""), a.get("summary", ""), a.get("body", ""),
                                          *[f"{i.get('q', '')} {i.get('a', '')}" for i in (a.get("items") or [])]]).lower()))
    _VOCAB.update(v=out, at=time.monotonic()); return out


def words_of(db: Session, text: str) -> list[str]:
    v = vocab(db); return sorted({w for w in WORD.findall(expand(text).lower()) if w in v})[:30]


def rule(x: dict) -> dict: return {}            # no learned weights: the help search's own order stands


def _who(uid: str) -> str:
    """A keyed person hash. Key: AI_HASH_KEY (env, set once and never rotated); falls back to JWT_SECRET. If that key is ever rotated,
    clear KV saathiLearn first (the old rows could no longer be erased per person)."""
    import hmac, os
    from .config import JWT_SECRET
    return hmac.new(f"vl-saathi:{os.environ.get('AI_HASH_KEY') or JWT_SECRET}".encode(), uid.encode(), hashlib.sha256).hexdigest()[:16]


PER_DAY, PER_PERSON_KEEP = 5, 3   # a person teaches at most 5 times a day, and at most 3 rows of theirs stay in each side


def record(db: Session, u: M.User, cid: str, words: list[str], slugs: list[str], helpful: bool):
    """From Saathi's feedback: only while ON; only help-vocabulary words. Each row carries a keyed hash of the person (never the id):
    one count per person per (words, article), 5 a day, and no person can hold more than 3 rows per side, so one account can't
    push out everyone else's (vibeloop5)."""
    import hmac
    from .config import JWT_SECRET
    if not (words and slugs and helpful) or not ai.on(db, u, NAME, "glow"): return
    who = _who(u.id)
    day = M.now_ms() // 86_400_000; sig = hashlib.sha256(f"{who}|{','.join(words)}|{slugs[0]}".encode()).hexdigest()[:16]
    side = "test" if int(sig, 16) % 5 == 0 else "learn"                                         # by the row itself: never on both sides
    from .search_v3 import _insert_ignore
    _insert_ignore(db, NS, side, {"rows": []})                                                  # two first feedbacks can't race
    r = db.get(M.KV, (NS, side), with_for_update=True, populate_existing=True); v = dict((r.value if r else None) or {"rows": []})
    rows = list(v.get("rows") or [])
    if any(x.get("sig") == sig for x in rows): return                                          # counted already
    if sum(1 for x in rows if x.get("who") == who and x.get("day") == day) >= PER_DAY: return
    mine = [i for i, x in enumerate(rows) if x.get("who") == who]
    if len(mine) >= PER_PERSON_KEEP: rows.pop(mine[0])                                          # their oldest goes, not someone else's
    v["rows"] = (rows + [{"w": words, "s": slugs[0], "who": who, "day": day, "sig": sig}])[-5000:]
    db.merge(M.KV(ns=NS, key=side, value=v))


def erase(db: Session, uid: str) -> None:
    """Account erasure: the person's rows (by their keyed hash) leave both sides."""
    import hmac
    from .config import JWT_SECRET
    who = _who(uid)
    for side in ("learn", "test"):
        r = db.get(M.KV, (NS, side), with_for_update=True)
        if r and r.value: r.value = {**r.value, "rows": [x for x in r.value.get("rows", []) if x.get("who") != who]}


def build(db: Session) -> tuple[list, list]:
    def rows(side):
        r = db.get(M.KV, (NS, side))
        return [{"source": "saathi_feedback", "module": "glow", "w": x["w"], "s": x["s"]} for x in ((r.value if r else None) or {}).get("rows", [])]
    a, b = rows("learn"), rows("test"); ai.no_hush(a); ai.no_hush(b); return a, b


def train(rows: list) -> bytes:
    if len(rows) < 20: raise ValueError("not enough helpful answers to learn from yet (20)")
    c: dict = {}; n: dict = {}
    for r in rows:
        n[r["s"]] = n.get(r["s"], 0) + 1
        for w in r["w"]: c.setdefault(w, {}); c[w][r["s"]] = c[w].get(r["s"], 0) + 1
    tot = sum(n.values())
    w = {word: {s: round(math.log((k + 1) / (n[s] + 2)) - math.log(1 / 2), 3) for s, k in d.items()} for word, d in c.items()}
    return json.dumps({"v": 1, "w": w, "prior": {s: round(math.log(k / tot), 3) for s, k in n.items()}}, separators=(",", ":")).encode()


def predict(blob: bytes, x: dict) -> dict:
    m = json.loads(blob); sc: dict = {}
    for word in x.get("w") or []:
        for s, v in (m["w"].get(word) or {}).items(): sc[s] = sc.get(s, m["prior"].get(s, 0)) + v
    return {s: round(v, 3) for s, v in sc.items()}


def score(blob: bytes, held: list) -> float:
    if not held: return 0.0
    hit = sum(1 for h in held if h["s"] in sorted((p := predict(blob, h)), key=p.get, reverse=True)[:3])
    return round(hit / len(held), 3)


ai.register(ai.Spec(NAME, ("glow",), 0.5, rule, build, train, predict, score))


def search_text(db: Session, u: M.User, text: str, module: str = "glow") -> str:
    """What Saathi hands to the help search: with the word map while ON (Glow-side Saathi only), the question as typed otherwise."""
    try: return expand(text) if module == "glow" and ai.on(db, u, NAME, "glow") else text
    except Exception: return text


def reorder(db: Session, u: M.User, text: str, found: list[dict], module: str = "glow") -> tuple[list[dict], list[str]]:
    """Learned order of the help search's own results (nothing added; Glow-side only). Returns (articles, the help words used)."""
    try:
        if module != "glow" or not ai.on(db, u, NAME, "glow"): return found, []
        ws = words_of(db, text); w = ai.answer(db, NAME, "glow", {"w": ws}, u) or {}
        if w: found = sorted(found, key=lambda a: -w.get(a["slug"], -1e9))
        return found, ws
    except Exception as e:
        ai.log.warning("saathi order skipped: %s", type(e).__name__); return found, []
