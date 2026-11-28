"""Creator PRD tools without AI (vlq #225/#226/#227/#229/#230), behind features.creatorTools (OFF by default).
No migration: KV ns "ctool" + existing posts/comments/reactions/loops. Everything is computed from the creator's own data
with plain rules; nothing is guessed by a model.

  PRD-071 experimental flag   PUT /posts/{pid}/experimental {on}   · GET /me/experimental      is_experimental(db, pid) for money code
  PRD-123 real-voice tag      PUT /posts/{pid}/real-voice {on}     · shown on the post via GET /posts/{pid}/creator-tags
  PRD-057 style lock          GET/PUT /me/style-locks {locks: {campaign: {lens, look, font, color}}}   (≤ 20)
  PRD-106 watermark memory    GET/PUT /me/watermark {corner: tl|tr|bl|br, opacity 0.2–1, text ≤ 40}
  PRD-107 intro/outro library GET/PUT /me/intro-outro {intros:[{title, mediaUrl}], outros:[…]}   own /media uploads only, ≤ 10 each
  PRD-066 prompt templates    GET/PUT /me/prompt-templates {items:[{title, text}]}   ≤ 50
  PRD-075 education templates GET /creator/templates/education   (built-in structures)
  PRD-043/120 caption memory  GET /me/caption-style   length / emoji / hashtag habits from your last 200 Drops
  PRD-068 best times          GET /me/best-times      IST weekday × hour of your Drops ranked by reactions + comments
  PRD-078 repeated ideas      POST /me/idea-check {text}   your most similar past Drops (word overlap)
  PRD-129 private notes       GET/PUT /me/notes/{node}     a private note on any of your graph nodes (post/loop/fan id)
  PRD-118 cited research      GET/POST /me/research {claim, sourceUrl https, sourceDate YYYY-MM-DD}  citation + date required
  PRD-184 removal requests    POST /posts/{pid}/removal-request {reason}  · GET /me/removal-requests · POST /me/removal-requests/{rid} {status}
  PRD-187 loop conversion     GET /me/loop-conversion  share of your Loops that were released publicly"""
import re, time
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from . import models as M
from .security import current_user, audit

BASE["features"].setdefault("creatorTools", False)
router = APIRouter()
IST = 19800
WORD = re.compile(r"[\wऀ-෿]+", re.U)
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")
EDU = [{"key": "explain", "title": "Explain a concept", "steps": ["Hook: the question", "Why it matters", "The idea in one line", "Example", "Common mistake", "Recap"]},
       {"key": "howto", "title": "How-to", "steps": ["What you'll make", "What you need", "Step 1–3", "Check it worked", "Next step"]},
       {"key": "myth", "title": "Myth vs fact", "steps": ["The myth", "Why people believe it", "The fact + source", "What to do instead"]},
       {"key": "compare", "title": "Compare two things", "steps": ["A vs B", "Where A wins", "Where B wins", "Which to pick when"]},
       {"key": "lesson", "title": "Mini lesson", "steps": ["Goal", "Warm-up question", "Teach", "Practice", "Quiz"]}]


def _gate(db, u):
    from .realtime import feature
    if not feature(db, u, "creatorTools"): raise HTTPException(404, "Not available")


def _kv(db, key, default):
    r = db.get(M.KV, ("ctool", key)); return r.value if r and r.value is not None else default


def _put(db, key, value):
    r = db.get(M.KV, ("ctool", key))
    if r: r.value = value
    else: db.add(M.KV(ns="ctool", key=key, value=value))
    db.flush()


def _own_post(db, u, pid):
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Drop not found")
    return p


def is_experimental(db: Session, post_id: str) -> bool:
    """For monetisation code: an author-flagged experiment must not earn (tips, boosts, paid placement)."""
    return bool(_kv(db, f"exp:{post_id}", {}).get("on"))


# ---- per-Drop flags ----
@router.put("/posts/{pid}/experimental")
def set_experimental(pid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); _own_post(db, u, pid); on = bool(b.get("on"))
    _put(db, f"exp:{pid}", {"on": on, "at": M.now_ms()})
    ids = [x for x in _kv(db, f"explist:{u.id}", {"items": []})["items"] if x != pid] + ([pid] if on else [])
    _put(db, f"explist:{u.id}", {"items": ids[-500:]}); audit(db, u.handle, "post.experimental", f"{pid} {on}"); db.commit(); return {"on": on}


@router.get("/me/experimental")
def my_experimental(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); return {"items": _kv(db, f"explist:{u.id}", {"items": []})["items"]}


@router.put("/posts/{pid}/real-voice")
def set_real_voice(pid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); _own_post(db, u, pid); on = bool(b.get("on")); _put(db, f"voice:{pid}", {"on": on}); db.commit(); return {"on": on}


@router.get("/posts/{pid}/creator-tags")
def creator_tags(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); p = db.get(M.Post, pid)
    if not p or (p.hidden and p.author_id != u.id): raise HTTPException(404, "Drop not found")
    return {"experimental": is_experimental(db, pid), "realVoice": bool(_kv(db, f"voice:{pid}", {}).get("on"))}


# ---- saved creator settings ----
def _settings(name, validate):
    def get(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
        _gate(db, u); return _kv(db, f"{name}:{u.id}", validate(None, None, None))
    def put(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
        _gate(db, u); v = validate(b, db, u); _put(db, f"{name}:{u.id}", v); db.commit(); return v
    return get, put


def _v_locks(b, db, u):
    if b is None: return {"locks": {}}
    locks = b.get("locks") or {}
    if not isinstance(locks, dict) or len(locks) > 20: raise HTTPException(400, "Up to 20 campaign style locks")
    out = {}
    for k, v in locks.items():
        if not re.fullmatch(r"[\w -]{2,40}", str(k)) or not isinstance(v, dict): raise HTTPException(400, f"{k}: bad lock")
        c = str(v.get("color", ""))
        if c and not re.fullmatch(r"#[0-9a-fA-F]{6}", c): raise HTTPException(400, f"{k}: color must be #RRGGBB")
        out[str(k)] = {x: str(v.get(x, ""))[:40] for x in ("lens", "look", "font", "color")}
    return {"locks": out}


def _v_wm(b, db, u):
    if b is None: return {"corner": "br", "opacity": 0.6, "text": ""}
    c = b.get("corner", "br"); o = b.get("opacity", 0.6); t = str(b.get("text", "")).strip()
    if c not in ("tl", "tr", "bl", "br") or not isinstance(o, (int, float)) or not 0.2 <= o <= 1 or len(t) > 40: raise HTTPException(400, "corner tl|tr|bl|br, opacity 0.2–1, text ≤ 40")
    return {"corner": c, "opacity": round(float(o), 2), "text": t}


def _v_io(b, db, u):
    if b is None: return {"intros": [], "outros": []}
    out = {}
    for k in ("intros", "outros"):
        items = b.get(k) or []
        if not isinstance(items, list) or len(items) > 10: raise HTTPException(400, f"Up to 10 {k}")
        clean = []
        for it in items:
            url = str((it or {}).get("mediaUrl", "")); title = str((it or {}).get("title", "")).strip()[:60]
            mf = db.get(M.MediaFile, url[7:].split(".")[0]) if url.startswith("/media/") else None
            if not mf or getattr(mf, "owner_id", u.id) != u.id: raise HTTPException(400, f"{k}: use your own uploaded clip")
            clean.append({"title": title or "Untitled", "mediaUrl": url})
        out[k] = clean
    return out


def _v_prompts(b, db, u):
    if b is None: return {"items": []}
    items = b.get("items") or []
    if not isinstance(items, list) or len(items) > 50: raise HTTPException(400, "Up to 50 templates")
    out = []
    for it in items:
        t = str((it or {}).get("title", "")).strip(); x = str((it or {}).get("text", "")).strip()
        if not (2 <= len(t) <= 60 and 3 <= len(x) <= 2000): raise HTTPException(400, "Each template needs a title (2–60) and text (3–2000)")
        out.append({"title": t, "text": x})
    return {"items": out}


for _path, _name, _v in (("/me/style-locks", "locks", _v_locks), ("/me/watermark", "wm", _v_wm), ("/me/intro-outro", "io", _v_io), ("/me/prompt-templates", "prompts", _v_prompts)):
    _g, _p = _settings(_name, _v); router.add_api_route(_path, _g, methods=["GET"]); router.add_api_route(_path, _p, methods=["PUT"])


@router.get("/creator/templates/education")
def edu_templates(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); return {"items": EDU}


# ---- computed from your own Drops ----
def _my_posts(db, u, n=200):
    return db.scalars(select(M.Post).where(M.Post.author_id == u.id).order_by(M.Post.at.desc()).limit(n)).all()


@router.get("/me/caption-style")
def caption_style(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); ps = [p for p in _my_posts(db, u) if (p.text or "").strip()]
    if not ps: return {"drops": 0}
    lens = sorted(len(p.text) for p in ps); words = [len(WORD.findall(p.text)) for p in ps]
    return {"drops": len(ps), "medianChars": lens[len(lens) // 2], "avgWords": round(sum(words) / len(words), 1),
            "withEmoji": round(sum(1 for p in ps if EMOJI.search(p.text)) / len(ps), 2), "avgHashtags": round(sum(p.text.count("#") for p in ps) / len(ps), 1),
            "method": "your last 200 Drops with text"}


@router.get("/me/best-times")
def best_times(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); ps = _my_posts(db, u)
    if not ps: return {"drops": 0, "slots": []}
    ids = [p.id for p in ps]
    rc = dict(db.execute(select(M.PostReaction.post_id, func.count()).where(M.PostReaction.post_id.in_(ids)).group_by(M.PostReaction.post_id)).all())
    cc = dict(db.execute(select(M.Comment.post_id, func.count()).where(M.Comment.post_id.in_(ids)).group_by(M.Comment.post_id)).all())
    slots = {}
    for p in ps:
        t = time.gmtime(p.at / 1000 + IST); k = (t.tm_wday, t.tm_hour); s = slots.setdefault(k, [0, 0]); s[0] += 1; s[1] += rc.get(p.id, 0) + 2 * cc.get(p.id, 0)
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    ranked = sorted(({"day": days[d], "hour": h, "drops": n, "avgEngagement": round(e / n, 1)} for (d, h), (n, e) in slots.items()), key=lambda x: -x["avgEngagement"])
    return {"drops": len(ps), "timezone": "Asia/Kolkata", "slots": ranked[:5], "method": "reactions + 2×comments per Drop, by IST weekday and hour you posted",
            "caveat": "Based only on your own past Drops; fewer than 10 Drops in a slot is a weak signal."}


def _toks(t): return {w.lower() for w in WORD.findall(t or "") if len(w) > 2}


@router.post("/me/idea-check")
def idea_check(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); q = _toks(str(b.get("text", ""))[:2000])
    if len(q) < 2: raise HTTPException(400, "Write a few words about the idea")
    hits = []
    for p in _my_posts(db, u, 500):
        t = _toks(p.text)
        if not t: continue
        j = len(q & t) / len(q | t)
        if j >= 0.25: hits.append({"postId": p.id, "similarity": round(j, 2), "text": (p.text or "")[:120], "at": p.at})
    hits.sort(key=lambda x: -x["similarity"]); return {"repeats": hits[:5], "method": "shared words with your past Drops (Jaccard ≥ 0.25)"}


@router.get("/me/notes/{node}")
def get_note(node: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    if not re.fullmatch(r"[\w-]{2,60}", node): raise HTTPException(400, "Bad node id")
    return _kv(db, f"note:{u.id}:{node}", {"text": "", "at": None})


@router.put("/me/notes/{node}")
def put_note(node: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    if not re.fullmatch(r"[\w-]{2,60}", node): raise HTTPException(400, "Bad node id")
    v = {"text": str(b.get("text", "")).strip()[:2000], "at": M.now_ms()}; _put(db, f"note:{u.id}:{node}", v); db.commit(); return v


@router.get("/me/research")
def research(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); return _kv(db, f"research:{u.id}", {"items": []})


@router.post("/me/research")
def add_research(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); c = str(b.get("claim", "")).strip(); s = str(b.get("sourceUrl", "")).strip(); d = str(b.get("sourceDate", "")).strip()
    if not 5 <= len(c) <= 500: raise HTTPException(400, "Write the claim (5–500 characters)")
    if not re.fullmatch(r"https://\S{4,300}", s): raise HTTPException(400, "Every claim needs a source link (https://)")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d): raise HTTPException(400, "Every claim needs the source date (YYYY-MM-DD)")
    items = _kv(db, f"research:{u.id}", {"items": []})["items"]
    it = {"id": M.nid("rs"), "claim": c, "sourceUrl": s, "sourceDate": d, "at": M.now_ms()}
    _put(db, f"research:{u.id}", {"items": [*items, it][-500:]}); db.commit(); return it


# ---- removal requests ----
REASONS = ("i_am_in_it", "private_info", "my_content", "outdated", "other")


@router.post("/posts/{pid}/removal-request")
def removal_request(pid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); p = db.get(M.Post, pid)
    if not p or p.hidden or p.author_id == u.id: raise HTTPException(404, "Drop not found")
    from .v2common import blocked_between
    if blocked_between(db, u.id, p.author_id): raise HTTPException(404, "Drop not found")
    r = b.get("reason"); note = str(b.get("note", "")).strip()[:300]
    if r not in REASONS: raise HTTPException(400, "reason: " + "|".join(REASONS))
    box = _kv(db, f"rr:{p.author_id}", {"items": []})["items"]
    if any(x["postId"] == pid and x["from"] == u.id and x["status"] == "open" for x in box): raise HTTPException(409, "You already asked about this Drop")
    it = {"id": M.nid("rr"), "postId": pid, "from": u.id, "reason": r, "note": note, "status": "open", "at": M.now_ms()}
    _put(db, f"rr:{p.author_id}", {"items": [*box, it][-500:]})
    db.add(M.Notice(user_id=p.author_id, kind="system", title="Someone asked you to remove a Drop", body=note[:120] or r, route="RemovalRequests"))
    db.commit(); return {"status": "open"}


@router.get("/me/removal-requests")
def my_removal_requests(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); out = []
    for x in reversed(_kv(db, f"rr:{u.id}", {"items": []})["items"]):
        f = db.get(M.User, x["from"]); out.append({**x, "from": {"handle": f.handle, "name": f.name} if f else None})
    return {"items": out}


@router.post("/me/removal-requests/{rid}")
def decide_removal(rid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); st = b.get("status")
    if st not in ("removed", "kept"): raise HTTPException(400, "status removed|kept")
    box = [dict(x) for x in _kv(db, f"rr:{u.id}", {"items": []})["items"]]; x = next((x for x in box if x["id"] == rid), None)
    if not x or x["status"] != "open": raise HTTPException(404, "Request not found")
    x["status"] = st; x["decidedAt"] = M.now_ms()
    if st == "removed":
        p = db.get(M.Post, x["postId"])
        if p and p.author_id == u.id: p.hidden = True
    _put(db, f"rr:{u.id}", {"items": box})
    db.add(M.Notice(user_id=x["from"], kind="system", title="Your removal request was answered", body="The Drop was taken down" if st == "removed" else "The creator kept the Drop up", route="Notifications"))
    audit(db, u.handle, "removal." + st, x["postId"]); db.commit(); return {"status": st}


@router.get("/me/loop-conversion")
def loop_conversion(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    rows = dict(db.execute(select(M.Loop.status, func.count()).where(M.Loop.owner_id == u.id, M.Loop.demo == False).group_by(M.Loop.status)).all())  # noqa: E712
    total = sum(rows.values()); rel = rows.get("released", 0)
    return {"loops": total, "released": rel, "rate": round(rel / total, 2) if total else None, "byStatus": rows}
