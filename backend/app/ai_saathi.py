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


def vocab(db: Session) -> set[str]:
    """Words of our published help articles (titles, summaries, bodies, FAQ items)."""
    from .help_center import _articles, _ctx
    out: set[str] = set()
    for a in _articles(db, _ctx(None, None, None, None, None, None, None)):
        out |= set(WORD.findall(" ".join([a.get("title", ""), a.get("summary", ""), a.get("body", ""),
                                          *[f"{i.get('q', '')} {i.get('a', '')}" for i in (a.get("items") or [])]]).lower()))
    return out


def words_of(db: Session, text: str) -> list[str]:
    v = vocab(db); return sorted({w for w in WORD.findall(expand(text).lower()) if w in v})[:30]


def rule(x: dict) -> dict: return {}            # no learned weights: the help search's own order stands


def record(db: Session, u: M.User, cid: str, words: list[str], slugs: list[str], helpful: bool):
    """From Saathi's feedback: only while ON; only the help-vocabulary words; the conversation id decides learn/test side."""
    if not (words and slugs and helpful) or not ai.on(db, u, NAME, "glow"): return
    side = "test" if int(hashlib.sha256(cid.encode()).hexdigest(), 16) % 5 == 0 else "learn"
    r = db.get(M.KV, (NS, side), with_for_update=True); v = dict((r.value if r else None) or {"rows": []})
    v["rows"] = (v["rows"] + [{"w": words, "s": slugs[0]}])[-5000:]
    db.merge(M.KV(ns=NS, key=side, value=v))


def build(db: Session) -> tuple[list, list]:
    def rows(side):
        r = db.get(M.KV, (NS, side)); return [{"source": "saathi_feedback", "module": "glow", **x} for x in ((r.value if r else None) or {}).get("rows", [])]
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


def search_text(db: Session, u: M.User, text: str) -> str:
    """What Saathi hands to the help search: with the word map while ON, the question as typed while OFF."""
    try: return expand(text) if ai.on(db, u, NAME, "glow") else text
    except Exception: return text


def reorder(db: Session, u: M.User, text: str, found: list[dict]) -> tuple[list[dict], list[str]]:
    """Learned order of the help search's own results (nothing added). Returns (articles, the help words used)."""
    try:
        if not ai.on(db, u, NAME, "glow"): return found, []
        ws = words_of(db, text); w = ai.answer(db, NAME, "glow", {"w": ws}, u) or {}
        if w: found = sorted(found, key=lambda a: -w.get(a["slug"], -1e9))
        return found, ws
    except Exception as e:
        ai.log.warning("saathi order skipped: %s", type(e).__name__); return found, []
