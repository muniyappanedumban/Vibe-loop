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
  PRD-187 loop conversion     GET /me/loop-conversion  share of your Loops that were released publicly
  L1645/1647/1651 memory      GET/POST /me/creator-memory {kind: worked|failed, text, reason, neverRepeat} · DELETE /me/creator-memory/{id}
                              what worked, failed ideas with their reason kept, and a "never repeat this" flag that idea-check warns about
                              (features.creatorMemory, OFF; also needs creatorTools). Private to the person; deleting works with the switch off."""
import re, time
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .leaving import gone_for
from .config_resolver import BASE
from .db import get_db
from . import models as M
from .kvutil import kv_by
from .security import current_user, audit

BASE["features"].setdefault("creatorTools", False)
BASE["features"].setdefault("creatorMemory", False)
from .feature_registry import META as _META; _META["creatorMemory"] = ("glow", "vibeloop5", "normal", ["creatorTools"])   # L1645/1647/1651 (vibeloop5 bg): what worked, failed ideas and never-repeat flags, OFF
BASE["features"].setdefault("exportCheck", False); _META["exportCheck"] = ("glow", "vibeloop9", "normal", ["creatorTools"])   # L1640: a post export answers only when every file is there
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


def _items(db, key) -> tuple[M.KV, list]:
    """A list row held until commit, and its items as a copy: two phones never lose each other's entry."""
    import copy
    from .kvutil import kv_lock
    row = kv_lock(db, "ctool", key, {"items": []}); v = (row.value or {}).get("items")
    return row, copy.deepcopy(v) if isinstance(v, list) else []


def _take_out(db, key, iid, what):
    row, items = _items(db, key); left = [x for x in items if x["id"] != iid]
    if len(left) == len(items): raise HTTPException(404, f"{what} not found")
    row.value = {"items": left}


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


def _readable(db: Session, u: M.User, pid: str) -> M.Post:
    """A Drop this person may read (authors always reach their own); every refusal is the same 404."""
    p = db.get(M.Post, pid)
    if p and p.author_id == u.id: return p
    from .routes_feed import viewable_post
    try: p = viewable_post(db, pid, u)
    except HTTPException: raise HTTPException(404, "Drop not found")
    a = db.get(M.User, p.author_id)
    if gone_for(u, a): raise HTTPException(404, "Drop not found")
    return p


@router.get("/posts/{pid}/creator-tags")
def creator_tags(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); p = _readable(db, u, pid)
    ser = next((s for s in _series_list(db, p.author_id) if pid in s["posts"]), None)      # the Drop's readers may read the name of its series too
    return {"experimental": is_experimental(db, pid), "realVoice": bool(_kv(db, f"voice:{pid}", {}).get("on")), "series": ser and {"id": ser["id"], "title": ser["title"]}, "mine": p.author_id == u.id}


# ---- saved creator settings ----
def _settings(name, validate):
    def get(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
        _gate(db, u); v = _kv(db, f"{name}:{u.id}", validate(None, None, None))
        from .media_links import view
        return {**v, "view": view(db, v, u.id)} if isinstance(v, dict) else v
    def put(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
        _gate(db, u); v = validate(b, db, u); _put(db, f"{name}:{u.id}", v); db.commit(); return v
    return get, put


def _v_locks(b, db, u):
    if b is None: return {"locks": {}}
    locks = b.get("locks") or {}
    if not isinstance(locks, dict) or len(locks) > 20: raise HTTPException(400, "Up to 20 campaign style locks")
    out = {}
    for k, v in locks.items():
        if not re.fullmatch(r"[\wऀ-෿ -]{2,40}", str(k)) or not isinstance(v, dict): raise HTTPException(400, f"{k}: bad lock")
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
            "method": "your last 200 posts with text"}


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
            "caveat": "Based only on your own past posts; fewer than 10 posts in a slot is a weak signal."}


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
    hits.sort(key=lambda x: -x["similarity"]); out = {"repeats": hits[:5], "method": "shared words with your past posts (Jaccard ≥ 0.25)"}
    if _memory_on(db, u):      # L1651: what you said never to repeat comes back when an idea looks like it
        warn = []
        for m in _kv(db, f"memory:{u.id}", {"items": []}).get("items", []):
            t = _toks(m.get("text"))
            if m.get("neverRepeat") and t and (j := len(q & t) / len(q | t)) >= 0.25: warn.append({"id": m["id"], "text": m["text"][:160], "reason": m.get("reason", ""), "similarity": round(j, 2)})
        out["neverRepeat"] = sorted(warn, key=lambda x: -x["similarity"])[:5]
    return out


# ---- L1645/1647/1651 creator memory: what worked, failed ideas with reasons, never repeat ----
MEM_KINDS = ("worked", "failed")

def _memory_on(db, u) -> bool:
    from .realtime import feature
    return bool(feature(db, u, "creatorMemory"))

def _mem_gate(db, u):
    _gate(db, u)
    if not _memory_on(db, u): raise HTTPException(404, "Not available")

@router.get("/me/creator-memory")
def creator_memory(kind: str | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _mem_gate(db, u); items = _kv(db, f"memory:{u.id}", {"items": []}).get("items", [])
    return {"items": [x for x in items if not kind or x.get("kind") == kind][::-1]}

@router.post("/me/creator-memory")
def add_memory(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _mem_gate(db, u)
    kind = str(b.get("kind", "")); text = " ".join(str(b.get("text", "")).split())[:500]; reason = " ".join(str(b.get("reason", "")).split())[:500]
    if kind not in MEM_KINDS: raise HTTPException(400, "Say whether it worked or failed")
    if len(text) < 5: raise HTTPException(400, "Write what it was (5–500 characters)")
    if kind == "failed" and len(reason) < 5: raise HTTPException(400, "A failed idea keeps its reason: write why it didn't work")
    pid = b.get("postId")
    if pid is not None: _own_post(db, u, str(pid))
    row, items = _items(db, f"memory:{u.id}")
    if len(items) >= 1000: raise HTTPException(409, "Your memory is full (1000 entries): remove some first")
    it = {"id": M.nid("cm"), "kind": kind, "text": text, "reason": reason, "neverRepeat": kind == "failed" and b.get("neverRepeat") is True, "postId": pid, "at": M.now_ms()}
    row.value = {"items": [*items, it]}; db.commit(); return it

@router.delete("/me/creator-memory/{mid}")
def remove_memory(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _take_out(db, f"memory:{u.id}", mid, "Memory entry"); db.commit(); return {"ok": True}      # deleting one's own words works with the switch off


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
    row, items = _items(db, f"research:{u.id}")
    it = {"id": M.nid("rs"), "claim": c, "sourceUrl": s, "sourceDate": d, "at": M.now_ms()}
    row.value = {"items": [*items, it][-500:]}; db.commit(); return it


@router.delete("/me/research/{rid}")
def remove_research(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _take_out(db, f"research:{u.id}", rid, "Research note"); db.commit(); return {"ok": True}      # deleting one's own words works with the tools off too


# ---- removal requests ----
REASONS = ("i_am_in_it", "private_info", "my_content", "outdated", "other")


def _rr_box(db, owner: str, *others):
    """The requests to this person, under the row's lock and read again, as a copy. The people first: an erasure holds the person and then wants what is theirs, and the Notices point at them."""
    import copy
    from .kvutil import kv_lock
    db.scalars(select(M.User.id).where(M.User.id.in_({owner, *others})).order_by(M.User.id).with_for_update(read=True, key_share=True)).all()
    row = kv_lock(db, "ctool", f"rr:{owner}", {"items": []}); v = row.value.get("items") if isinstance(row.value, dict) else None
    return row, copy.deepcopy(v) if isinstance(v, list) else []


@router.post("/posts/{pid}/removal-request")
def removal_request(pid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); p = db.get(M.Post, pid)
    if not p or p.hidden or p.publish_at is not None or p.author_id == u.id or p.audience == "quiet" or (p.audience == "chosen" and not __import__("app.routes_feed", fromlist=["x"]).can_see(db, p, u)): raise HTTPException(404, "Drop not found")      # "Only me": nobody else learns it is there; out already
    from .v2common import blocked_between
    if blocked_between(db, u.id, p.author_id): raise HTTPException(404, "Drop not found")
    r = b.get("reason"); note = str(b.get("note", "")).strip()[:300]
    if r not in REASONS: raise HTTPException(400, "reason: " + "|".join(REASONS))
    row, box = _rr_box(db, p.author_id, u.id)
    if not db.get(M.Post, pid, populate_existing=True) or (db.get(M.User, p.author_id).settings or {}).get("deletedAt"): db.rollback(); raise HTTPException(404, "Drop not found")      # erased while this waited
    if any(x["postId"] == pid and x["from"] == u.id and x["status"] == "open" for x in box): raise HTTPException(409, "You already asked about this Drop")
    it = {"id": M.nid("rr"), "postId": pid, "from": u.id, "reason": r, "note": note, "status": "open", "at": M.now_ms()}
    row.value = {"items": [*box, it][-500:]}
    db.add(M.Notice(user_id=p.author_id, kind="system", title="Someone asked you to remove a post", body=note[:120] or r, route="RemovalRequests"))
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
    asker = next((x["from"] for x in _kv(db, f"rr:{u.id}", {"items": []})["items"] if x["id"] == rid), u.id)
    row, box = _rr_box(db, u.id, asker); x = next((x for x in box if x["id"] == rid), None)
    if not x or x["status"] != "open": raise HTTPException(404, "Request not found")
    x["status"] = st; x["decidedAt"] = M.now_ms()
    if st == "removed":
        p = db.get(M.Post, x["postId"])
        if p and p.author_id == u.id: from .routes_archive import taken_away; taken_away(db, p); from .loop_battles import forget_post; forget_post(db, p.id)
    row.value = {"items": box}
    db.add(M.Notice(user_id=x["from"], kind="system", title="Your removal request was answered", body="The post was taken down" if st == "removed" else "The creator kept the post up", route="Notifications"))
    audit(db, u.handle, "removal." + st, x["postId"]); db.commit(); return {"status": st}


@router.get("/me/loop-conversion")
def loop_conversion(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    rows = dict(db.execute(select(M.Loop.status, func.count()).where(M.Loop.owner_id == u.id, M.Loop.demo == False).group_by(M.Loop.status)).all())  # noqa: E712
    total = sum(rows.values()); rel = rows.get("released", 0)
    return {"loops": total, "released": rel, "rate": round(rel / total, 2) if total else None, "byStatus": rows}


# ================= batch 2: release, series and relationships (rules only) =================
# PRD-170/052 series   POST /me/series {title, plan:[{title, note}]} · PUT /me/series/{sid} {title?, plan?, posts?[pid…]}
#                      GET /me/series · GET /series/{sid} (public: title + the author's public Drops in order)
# PRD-055 lineage      PUT /posts/{pid}/source {fromPostId|null} (both yours) · GET /posts/{pid}/lineage (chain back + reuses)
# PRD-172 captions     PUT /posts/{pid}/surface-captions {glow?, flicks?, blink?, share?} · read via GET /posts/{pid}/surface-captions
# PRD-169 export       GET /posts/{pid}/export   your Drop as plain JSON + media links (manual fallback when publishing fails)
# PRD-168 proof        GET /me/publishes         every Loop release with approver, approval token id, visibility, time
# PRD-067/176 calendar GET /me/proven-formats · GET/POST /me/calendar {date, format, title}  only formats that worked before
# PRD-080/116 gaps     GET /me/content-gaps      tags you used to post about but haven't in 60 days
# PRD-117 festivals    GET /me/festival-memory   your Drops tagged with a festival, by festival
# PRD-127/134 fans     GET /me/top-fans          relationship strength = reactions + 3×comments on your last 200 Drops
# PRD-132 collabs      GET /me/collab-memory     who you co-created with, how often, last time
# PRD-124 next         GET /me/next-experiments  three plain suggestions from the above (gap, best time, proven format)
FESTIVALS = ("diwali", "deepavali", "pongal", "onam", "holi", "eid", "christmas", "navratri", "durgapuja", "ganeshchaturthi", "rakhi", "rakshabandhan",
             "lohri", "bihu", "ugadi", "vishu", "makarsankranti", "baisakhi", "karvachauth", "janmashtami", "dussehra", "newyear", "independenceday", "republicday")
DAY = 86_400_000


def _tags(p): return [str(t).lower().lstrip("#") for t in (p.tags or [])]


def _series_list(db, uid): return _kv(db, f"series:{uid}", {"items": []})["items"]


@router.post("/me/series")
def new_series(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); t = str(b.get("title", "")).strip()
    if not 2 <= len(t) <= 80: raise HTTPException(400, "Series title 2–80 characters")
    plan = _plan(b.get("plan")); row, items = _items(db, f"series:{u.id}")
    if len(items) >= 50: raise HTTPException(429, "Up to 50 series")
    s = {"id": M.nid("ser"), "title": t, "plan": plan, "posts": [], "at": M.now_ms()}
    row.value = {"items": [*items, s]}; _put(db, f"seriesowner:{s['id']}", {"owner": u.id}); db.commit(); return s


def _plan(p):
    if p is None: return []
    if not isinstance(p, list) or len(p) > 100: raise HTTPException(400, "Plan: up to 100 episodes")
    return [{"title": str((x or {}).get("title", "")).strip()[:80] or f"Episode {i + 1}", "note": str((x or {}).get("note", "")).strip()[:500]} for i, x in enumerate(p)]


@router.put("/me/series/{sid}")
def edit_series(sid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); row, items = _items(db, f"series:{u.id}"); s = next((x for x in items if x["id"] == sid), None)
    if not s: raise HTTPException(404, "Series not found")
    if "title" in b:
        t = str(b["title"]).strip()
        if not 2 <= len(t) <= 80: raise HTTPException(400, "Series title 2–80 characters")
        s["title"] = t
    if "plan" in b: s["plan"] = _plan(b["plan"])
    if "posts" in b:
        ids = list(dict.fromkeys(b.get("posts") or []))[:200]
        ids = [i for i in ids if i not in s["posts"] or db.get(M.Post, i)]      # a deleted Drop leaves by itself and doesn't block the others
        for pid in ids: _own_post(db, u, pid)
        s["posts"] = ids
    row.value = {"items": items}; db.commit(); return s


@router.delete("/me/series/{sid}")
def remove_series(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The series goes, its Drops stay."""
    _take_out(db, f"series:{u.id}", sid, "Series")
    if o := db.get(M.KV, ("ctool", f"seriesowner:{sid}")): db.delete(o)
    db.commit(); return {"ok": True}


@router.get("/me/series")
def my_series(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); return {"items": _series_list(db, u.id)}


@router.get("/series/{sid}")
def public_series(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); o = _kv(db, f"seriesowner:{sid}", {}).get("owner")
    s = next((x for x in _series_list(db, o) if x["id"] == sid), None) if o else None
    if not s: raise HTTPException(404, "Series not found")
    from .v2common import blocked_between
    from .private_account import is_private
    from .routes_feed import viewable_posts
    a = db.get(M.User, o)
    if o != u.id and (a is None or a.suspended or (a.settings or {}).get("deletedAt") or blocked_between(db, u.id, o) or gone_for(u, a) or (is_private(a) and not db.get(M.Edge, (u.id, "follow", o)))): raise HTTPException(404, "Series not found")      # its name too is theirs to show
    ids = s["posts"]; may = viewable_posts(db, ids, u); by = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(ids or [""])))}
    vis = [{"id": p.id, "text": (p.text or "")[:120], "at": p.at} for p in (by[i] for i in ids if i in may and i in by) if o == u.id or (p.audience == "public" and p.author_id == o)]
    return {"id": sid, "title": s["title"], "episodes": vis, "planned": len(s["plan"]) if o == u.id else None}


@router.put("/posts/{pid}/source")
def set_source(pid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); _own_post(db, u, pid); src = b.get("fromPostId")
    if src is not None:
        _own_post(db, u, src)
        if src == pid: raise HTTPException(400, "A Drop can't be its own source")
        seen, cur = {pid}, src                                  # no cycles
        while cur:
            if cur in seen: raise HTTPException(400, "That would make a loop")
            seen.add(cur); cur = _kv(db, f"src:{cur}", {}).get("from")
    _put(db, f"src:{pid}", {"from": src}); db.commit(); return {"fromPostId": src}


@router.get("/posts/{pid}/lineage")
def lineage(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); p = _own_post(db, u, pid); chain, cur, guard = [], _kv(db, f"src:{pid}", {}).get("from"), 0
    while cur and guard < 50:
        chain.append(cur); cur = _kv(db, f"src:{cur}", {}).get("from"); guard += 1
    reuses = [r.key[4:] for r in db.scalars(select(M.KV).where(*kv_by("ctool", "from", pid), M.KV.key.like("src:%")))]
    return {"postId": p.id, "cameFrom": chain, "reusedIn": reuses}


SURFACES = ("glow", "flicks", "blink", "share")


@router.put("/posts/{pid}/surface-captions")
def set_surface_captions(pid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); _own_post(db, u, pid)
    v = {k: str(b[k]).strip()[:2200] for k in SURFACES if k in b and b[k] is not None}
    _put(db, f"capt:{pid}", v); db.commit(); return v


@router.get("/posts/{pid}/surface-captions")
def surface_captions(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); p = _readable(db, u, pid)
    return {"default": p.text, **_kv(db, f"capt:{pid}", {})}


def _file_ok(db, p, url) -> bool:
    """L1640: the link ends in one of our own media names (relative, or behind a CDN/host), its row belongs to the post's author, and the file itself is in storage."""
    from . import storage
    m = re.search(r"/media/([\w.-]+)(?:\?.*)?$", url) if isinstance(url, str) else None
    if not m: return False
    name = m.group(1); mf = db.get(M.MediaFile, name.split(".")[0])
    if not mf or mf.owner_id != p.author_id: return False
    return storage.present(name)


@router.get("/posts/{pid}/export")
def export_post(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); p = _own_post(db, u, pid)
    media = [m.get("url") for m in (p.media or []) if isinstance(m, dict)] or ([p.media_url] if p.media_url else [])
    from .realtime import feature
    if feature(db, u, "exportCheck") and (bad := [x for x in media if not _file_ok(db, p, x)]):      # L1640: never an export with a link that leads nowhere
        raise HTTPException(409, {"detail": "Some of this post's files are missing, so it can't be exported", "missing": bad})
    return {"id": p.id, "kind": p.kind, "text": p.text, "tags": p.tags, "at": p.at, "audience": p.audience,
            "media": media,
            "captions": _kv(db, f"capt:{pid}", {}), "note": "Download the media links while signed in; post them yourself if publishing fails."}


@router.get("/me/publishes")
def my_publishes(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    rows = db.execute(select(M.Publish, M.Loop.title).join(M.Loop, M.Loop.id == M.Publish.loop_id).where(M.Loop.owner_id == u.id).order_by(M.Publish.at.desc()).limit(100)).all()
    return {"items": [{"loopId": p.loop_id, "title": t, "visibility": p.visibility, "status": p.status, "approver": p.approver, "approvalTokenId": p.token_id, "at": p.at} for p, t in rows]}


def _scores(db, ps):
    ids = [p.id for p in ps]
    if not ids: return {}, {}
    rc = dict(db.execute(select(M.PostReaction.post_id, func.count()).where(M.PostReaction.post_id.in_(ids)).group_by(M.PostReaction.post_id)).all())
    cc = dict(db.execute(select(M.Comment.post_id, func.count()).where(M.Comment.post_id.in_(ids)).group_by(M.Comment.post_id)).all())
    return rc, cc


@router.get("/me/proven-formats")
def proven_formats(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); ps = _my_posts(db, u); rc, cc = _scores(db, ps); by = {}
    for p in ps:
        k = p.media_kind or p.kind or "post"; s = by.setdefault(k, [0, 0]); s[0] += 1; s[1] += rc.get(p.id, 0) + 2 * cc.get(p.id, 0)
    if not by: return {"formats": [], "proven": []}
    avg = sum(e for _, e in by.values()) / max(1, sum(n for n, _ in by.values()))
    fm = sorted(({"format": k, "drops": n, "avgEngagement": round(e / n, 1)} for k, (n, e) in by.items()), key=lambda x: -x["avgEngagement"])
    return {"formats": fm, "proven": [f["format"] for f in fm if f["drops"] >= 2 and f["avgEngagement"] >= avg], "rule": "≥ 2 posts and at or above your average engagement"}


@router.get("/me/calendar")
def calendar(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); return _kv(db, f"cal:{u.id}", {"items": []})


@router.post("/me/calendar")
def add_calendar(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); d = str(b.get("date", "")); f = str(b.get("format", "")); t = str(b.get("title", "")).strip()[:80]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d): raise HTTPException(400, "date YYYY-MM-DD")
    proven = proven_formats(u, db)["proven"]
    if f not in proven: raise HTTPException(409, f"Only formats that worked for you can go on the calendar: {', '.join(proven) or 'none yet'}")
    row, items = _items(db, f"cal:{u.id}")
    it = {"id": M.nid("cal"), "date": d, "format": f, "title": t}
    row.value = {"items": sorted([*items, it], key=lambda x: x["date"])[-300:]}; db.commit(); return it


@router.delete("/me/calendar/{cid}")
def remove_calendar(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _take_out(db, f"cal:{u.id}", cid, "Plan"); db.commit(); return {"ok": True}


@router.get("/me/content-gaps")
def content_gaps(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); now = M.now_ms(); last, count = {}, {}
    for p in _my_posts(db, u, 500):
        for t in _tags(p): count[t] = count.get(t, 0) + 1; last[t] = max(last.get(t, 0), p.at)
    gaps = [{"tag": t, "drops": count[t], "daysSince": int((now - last[t]) / DAY)} for t in count if count[t] >= 2 and now - last[t] > 60 * DAY]
    return {"gaps": sorted(gaps, key=lambda x: -x["drops"])[:10], "rule": "tags you used in ≥ 2 posts but not in the last 60 days"}


@router.get("/me/festival-memory")
def festival_memory(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); out = {}
    for p in _my_posts(db, u, 500):
        for t in _tags(p):
            if t in FESTIVALS: out.setdefault(t, []).append({"postId": p.id, "at": p.at, "text": (p.text or "")[:80]})
    return {"festivals": out}


@router.get("/me/top-fans")
def top_fans(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); ids = [p.id for p in _my_posts(db, u)]
    if not ids: return {"items": []}
    score = {}
    for uid, n in db.execute(select(M.PostReaction.user_id, func.count()).where(M.PostReaction.post_id.in_(ids)).group_by(M.PostReaction.user_id)).all(): score[uid] = score.get(uid, 0) + n
    for uid, n in db.execute(select(M.Comment.by, func.count()).where(M.Comment.post_id.in_(ids)).group_by(M.Comment.by)).all(): score[uid] = score.get(uid, 0) + 3 * n
    score.pop(u.id, None); top = sorted(score.items(), key=lambda x: -x[1])[:20]; users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([k for k, _ in top])))} if top else {}
    return {"items": [{"id": k, "handle": users[k].handle, "name": users[k].name, "strength": v} for k, v in top if not gone_for(u, users.get(k))], "rule": "reactions + 3×comments on your last 200 posts"}


@router.get("/me/collab-memory")
def collab_memory(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); out = {}
    for p in _my_posts(db, u, 500):
        if p.collab: c = out.setdefault(p.collab, {"partner": p.collab, "drops": 0, "last": 0}); c["drops"] += 1; c["last"] = max(c["last"], p.at)
    return {"items": sorted(out.values(), key=lambda x: -x["drops"])}


@router.get("/me/next-experiments")
def next_experiments(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); s = []
    g = content_gaps(u, db)["gaps"]
    if g: s.append(f"Come back to #{g[0]['tag']} — you posted it {g[0]['drops']} times, last {g[0]['daysSince']} days ago.")
    bt = best_times(u, db).get("slots") or []
    if bt and bt[0]['avgEngagement'] > 0: s.append(f"Try posting on {bt[0]['day']} around {bt[0]['hour']:02d}:00 IST, your best slot so far.")
    pf = proven_formats(u, db)
    if pf["proven"]: s.append(f"Your {pf['proven'][0]} posts do best; plan the next one in that format.")
    if not s: s.append("Post a little more first. Suggestions need some history.")
    return {"items": s[:3], "method": "plain rules on your own posts"}


# ================= batch 3 =================
# PRD-046 human review   POST /posts/{pid}/review-request {reviewer handle, note} · GET /me/reviews (to me / by me)
#                        POST /reviews/{rid} {status: approved|changes, note}   reviewer only; the author is told
# PRD-072 outline        GET/PUT /me/outlines/{oid} {title, sections:[{heading, notes, researchIds[]}]} · GET /me/outlines
#                        research ids must be your own cited research (PRD-118), so claims keep their source
# PRD-133 languages      GET /me/audience-languages   writing system of comments on your Drops, overall and per top fan
# PRD-174 learnings      PUT /posts/{pid}/learned-from {loopId|null} · GET /posts/{pid}/learnings (author: the Loop's notes,
#                        fail reason and reaction summary that led to this public Drop)


# A review lies in the row of its two people, rev:<author>:<reviewer>, and goes with either of them; revs:<person> says whom to look at.
def _rev_rows(db, uid: str) -> list[tuple[str, str, list]]:
    w = _kv(db, f"revs:{uid}", {}); pairs = [(uid, x) for x in w.get("asked", [])] + [(x, uid) for x in w.get("asks", [])]
    rows = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "ctool", M.KV.key.in_([f"rev:{a}:{r}" for a, r in pairs] or [""])))}
    return [(a, r, (rows.get(f"rev:{a}:{r}") or {}).get("items") or []) for a, r in pairs]


def _people(db, *ids):
    """The people before their rows: an erasure takes them in that order, and the Notices point at them."""
    db.scalars(select(M.User.id).where(M.User.id.in_(set(ids))).order_by(M.User.id).with_for_update(read=True, key_share=True)).all()


@router.post("/posts/{pid}/review-request")
def review_request(pid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); _own_post(db, u, pid); h = str(b.get("reviewer", "")).strip()
    h = h if h.startswith("@") else "@" + h
    rv = db.scalar(select(M.User).where(M.User.handle == h))
    if not rv or rv.id == u.id: raise HTTPException(404, "Reviewer not found")
    from .kvutil import kv_lock
    from .v2common import blocked_between
    if blocked_between(db, u.id, rv.id) or gone_for(u, rv): raise HTTPException(404, "Reviewer not found")
    from .routes_feed import viewable_post
    try: viewable_post(db, pid, rv)
    except HTTPException: raise HTTPException(409, "They can't see this Drop. Change who can see it first.")
    _people(db, u.id, rv.id)
    row, items = _items(db, f"rev:{u.id}:{rv.id}")
    if any(x["postId"] == pid and x["status"] == "open" for x in items): raise HTTPException(409, "Already waiting for this reviewer")
    if sum(x["status"] == "open" for x in items) >= 10: raise HTTPException(429, "This person has 10 of your posts to look at already")
    it = {"id": M.nid("rv"), "postId": pid, "author": u.id, "reviewer": rv.id, "note": str(b.get("note", "")).strip()[:500], "status": "open", "reply": "", "at": M.now_ms()}
    row.value = {"items": [*items, it][-50:]}
    for who, side, other in sorted([(u.id, "asked", rv.id), (rv.id, "asks", u.id)]):
        k = kv_lock(db, "ctool", f"revs:{who}"); v = k.value or {}; k.value = {**v, side: [*(x for x in v.get(side, []) if x != other), other][-200:]}
    db.add(M.Notice(user_id=rv.id, kind="system", title=f"{u.name or u.handle} asked you to review a post", body=it["note"][:120], route="CreatorPlan", params={"tab": "reviews"}))
    db.commit(); return it


@router.get("/me/reviews")
def my_reviews(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); rows = _rev_rows(db, u.id); ppl = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({i for a, r, _ in rows for i in (a, r)} or {""})))}
    def side(mine):      # mine: 0 = what I asked, 1 = what I am asked
        out = []
        for a, r, items in rows:
            o = ppl.get((r, a)[mine])
            if (a, r)[mine] == u.id and o and not gone_for(u, o): out += [{**x, "with": o.name or o.handle} for x in items]
        return sorted(out, key=lambda x: x["at"])[-100:]
    return {"toMe": side(1), "byMe": side(0)}


@router.post("/reviews/{rid}")
def answer_review(rid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); st = b.get("status")
    if st not in ("approved", "changes"): raise HTTPException(400, "status approved|changes")
    author = next((a for a, r, items in _rev_rows(db, u.id) if r == u.id and any(x["id"] == rid for x in items)), None)
    if not author: raise HTTPException(404, "Review not found")
    _people(db, u.id, author); row, items = _items(db, f"rev:{author}:{u.id}"); x = next((x for x in items if x["id"] == rid), None)
    if not x or x["status"] != "open" or not db.get(M.User, author): raise HTTPException(404, "Review not found")
    x["status"] = st; x["reply"] = str(b.get("note", "")).strip()[:1000]; x["answeredAt"] = M.now_ms()
    row.value = {"items": items}
    db.add(M.Notice(user_id=author, kind="system", title="Your post was reviewed", body=("Approved" if st == "approved" else "Changes asked") + (f": {x['reply'][:100]}" if x["reply"] else ""), route="CreatorPlan", params={"tab": "reviews"}))
    db.commit(); return x


@router.get("/me/outlines")
def outlines(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); return {"items": [{"id": k, "title": v.get("title")} for k, v in _kv(db, f"outlines:{u.id}", {}).items()]}


@router.get("/me/outlines/{oid}")
def get_outline(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); o = _kv(db, f"outlines:{u.id}", {}).get(oid)
    if not o: raise HTTPException(404, "Outline not found")
    res = {r["id"]: r for r in _kv(db, f"research:{u.id}", {"items": []})["items"]}
    return {**o, "sections": [{**s, "research": [res[i] for i in s.get("researchIds", []) if i in res]} for s in o["sections"]]}


@router.put("/me/outlines/{oid}")
def put_outline(oid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    if not re.fullmatch(r"[\w-]{2,40}", oid): raise HTTPException(400, "Outline id: 2–40 letters, digits, - or _")
    t = str(b.get("title", "")).strip(); secs = b.get("sections") or []
    if not 2 <= len(t) <= 120 or not isinstance(secs, list) or len(secs) > 60: raise HTTPException(400, "Title 2–120 and up to 60 sections")
    mine = {r["id"] for r in _kv(db, f"research:{u.id}", {"items": []})["items"]}; clean = []
    for s in secs:
        ids = [i for i in (s or {}).get("researchIds", []) if isinstance(i, str)][:20]
        if any(i not in mine for i in ids): raise HTTPException(400, "Link only your own cited research notes")
        clean.append({"heading": str((s or {}).get("heading", "")).strip()[:120] or "Section", "notes": str((s or {}).get("notes", "")).strip()[:4000], "researchIds": ids})
    from .kvutil import kv_lock
    row = kv_lock(db, "ctool", f"outlines:{u.id}"); allo = dict(row.value or {})
    if oid not in allo and len(allo) >= 50: raise HTTPException(429, "Up to 50 outlines")
    allo[oid] = {"title": t, "sections": clean, "at": M.now_ms()}; row.value = allo; db.commit(); return {"id": oid, **allo[oid]}


@router.delete("/me/outlines/{oid}")
def remove_outline(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    row = kv_lock(db, "ctool", f"outlines:{u.id}"); allo = dict(row.value or {})
    if allo.pop(oid, None) is None: raise HTTPException(404, "Outline not found")
    row.value = allo; db.commit(); return {"ok": True}


@router.get("/me/audience-languages")
def audience_languages(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); ids = [p.id for p in _my_posts(db, u)]
    if not ids: return {"overall": {}, "topFans": []}
    from .text_script import script_lang
    overall, per = {}, {}
    for by, text in db.execute(select(M.Comment.by, M.Comment.text).where(M.Comment.post_id.in_(ids), M.Comment.by != u.id).limit(5000)).all():
        k = script_lang(text)
        if k == "none": continue
        overall[k] = overall.get(k, 0) + 1; per.setdefault(by, {}); per[by][k] = per[by].get(k, 0) + 1
    top = sorted(per.items(), key=lambda x: -sum(x[1].values()))[:10]; users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([k for k, _ in top])))} if top else {}
    return {"overall": overall, "topFans": [{"handle": users[k].handle, "prefers": max(v, key=v.get), "comments": sum(v.values())} for k, v in top if not gone_for(u, users.get(k))],
            "method": "writing system of their comments on your posts (hi = Devanagari, ur = Arabic script)"}


@router.put("/posts/{pid}/learned-from")
def learned_from(pid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); _own_post(db, u, pid); lid = b.get("loopId")
    if lid is not None:
        l = db.get(M.Loop, lid)
        if not l or l.owner_id != u.id: raise HTTPException(404, "Loop not found")
    _put(db, f"learn:{pid}", {"loopId": lid}); db.commit(); return {"loopId": lid}


@router.get("/posts/{pid}/learned-from")   # was /learnings; renamed — vibeloop3's loop_release (#473) owns GET /posts/{pid}/learnings
def learnings(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); _own_post(db, u, pid); lid = _kv(db, f"learn:{pid}", {}).get("loopId")
    if not lid: return {"loopId": None}
    l = db.get(M.Loop, lid)
    if not l: return {"loopId": None}
    kinds = dict(db.execute(select(M.Reaction.kind, func.count()).where(M.Reaction.loop_id == lid).group_by(M.Reaction.kind)).all())
    return {"loopId": lid, "title": l.title, "status": l.status, "notes": l.notes[:20], "failReason": l.fail_reason, "reactions": kinds}


# PRD-189 cost per verified relationship: your logged creation costs for a month (Earn → costs, vibeloop3 #405, KV
# creator/costs:<uid>, paise) ÷ fans who engaged with you that month at least 3 times (reactions + comments).
#   GET /me/cost-per-relationship?month=YYYY-MM
@router.get("/me/cost-per-relationship")
def cost_per_relationship(month: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month or ""): raise HTTPException(400, "month must be YYYY-MM")
    import calendar as _cal
    y, mo = int(month[:4]), int(month[5:]); a = (_cal.timegm((y, mo, 1, 0, 0, 0)) - IST) * 1000
    b = (_cal.timegm((y + (mo == 12), mo % 12 + 1, 1, 0, 0, 0)) - IST) * 1000
    r = db.get(M.KV, ("creator", f"costs:{u.id}")); costs = sum(int(x.get("amount", 0)) for x in ((r.value if r else None) or []) if x.get("month") == month)
    ids = select(M.Post.id).where(M.Post.author_id == u.id)      # inside the two queries: never every Drop of a creator in memory
    n = {}
    for uid, c in db.execute(select(M.PostReaction.user_id, func.count()).where(M.PostReaction.post_id.in_(ids), M.PostReaction.at >= a, M.PostReaction.at < b).group_by(M.PostReaction.user_id)).all(): n[uid] = n.get(uid, 0) + c
    for uid, c in db.execute(select(M.Comment.by, func.count()).where(M.Comment.post_id.in_(ids), M.Comment.at >= a, M.Comment.at < b).group_by(M.Comment.by)).all(): n[uid] = n.get(uid, 0) + c
    n.pop(u.id, None); rel = sum(1 for v in n.values() if v >= 3)
    return {"month": month, "costs": costs, "relationships": rel, "costPerRelationship": round(costs / rel) if rel else None,
            "rule": "fans with ≥ 3 reactions/comments on your posts that month; costs are what you logged in Earn → costs (IST month)"}


# PRD-177 soft launch: a public Drop goes to your close circle first and opens to everyone after 1, 6 or 24 hours.
#   POST /posts/{pid}/soft-launch {hours}   (public Drops only) · DELETE /posts/{pid}/soft-launch → open to everyone now
#   GET  /me/soft-launches · the softlaunch job (every 60 s) opens the due ones; promote_due(db) is the same step.
def _words(db: Session, p: M.Post):
    from . import safety_words; safety_words.post(db, db.get(M.User, p.author_id), p)      # R127: public from now on


def promote_due(db: Session) -> int:
    now = M.now_ms(); n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == "ctool", M.KV.key.like("soft:%"), M.KV.value["state"].as_string() == "circle")):
        v = r.value or {}
        if v.get("state") == "circle" and v.get("publicAt", 0) <= now:
            p = db.get(M.Post, r.key[5:])
            if p and p.audience == "circle": p.audience = "public"; _words(db, p)
            r.value = {**v, "state": "public", "openedAt": now}; n += 1
    if n: db.commit()
    return n


def softlaunch_loop(stop, every_sec: int = 60):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        db = SessionLocal()
        try:
            promote_due(db)   # runs even with the switch off, so launches already started still open on time
        except Exception: db.rollback(); __import__("logging").getLogger("vibeloop").exception("soft launches failed")
        finally: db.close()


@router.post("/posts/{pid}/soft-launch")
def soft_launch(pid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); p = _own_post(db, u, pid); h = b.get("hours")
    if h not in (1, 6, 24): raise HTTPException(400, "hours: 1, 6 or 24")
    if p.audience != "public": raise HTTPException(409, "Only public posts can be soft-launched")
    p.audience = "circle"; at = M.now_ms() + h * 3_600_000
    _put(db, f"soft:{pid}", {"state": "circle", "publicAt": at, "author": u.id}); audit(db, u.handle, "post.softlaunch", f"{pid} {h}h"); db.commit()
    return {"audience": "circle", "publicAt": at}


@router.delete("/posts/{pid}/soft-launch")
def open_now(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); p = _own_post(db, u, pid); v = _kv(db, f"soft:{pid}", None)
    if not v or v.get("state") != "circle": raise HTTPException(404, "Not soft-launched")
    if p.audience == "circle": p.audience = "public"; _words(db, p)
    _put(db, f"soft:{pid}", {**v, "state": "public", "openedAt": M.now_ms()}); db.commit(); return {"audience": "public"}


@router.get("/me/soft-launches")
def my_soft(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    return {"items": [{"postId": r.key[5:], **r.value} for r in db.scalars(select(M.KV).where(*kv_by("ctool", "author", u.id), M.KV.key.like("soft:%")))][-100:]}


# PRD-121 best opening seconds: your video Drops ranked by engagement, each with its first-3-seconds window (and the
# hook line) so you can re-watch what grabbed people. GET /me/best-openings
@router.get("/me/best-openings")
def best_openings(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); ps = [p for p in _my_posts(db, u, 300) if p.media_kind == "video" and p.media_url]
    rc, cc = _scores(db, ps)
    ranked = sorted(ps, key=lambda p: -(rc.get(p.id, 0) + 2 * cc.get(p.id, 0)))[:10]
    return {"items": [{"postId": p.id, "mediaUrl": p.media_url, "opening": {"start": float(((p.edit or {}).get("trimStart") or 0)), "seconds": 3},
                       "hook": (p.text or "").split("\n")[0][:80], "at": p.at, "engagement": rc.get(p.id, 0) + 2 * cc.get(p.id, 0)} for p in ranked],
            "method": "your video posts by reactions + 2×comments; the window is the first 3 s after your trim"}
