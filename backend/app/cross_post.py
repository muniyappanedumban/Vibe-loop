"""Post once everywhere and One inbox (ideas26 #11 crossPost, #12 crossInbox; one switch for each app: crossTelegram, crossInstagram, crossFacebook, crossThreads, crossYoutube). All OFF.
A person links THEIR OWN account on that app's own sign-in page. LoopVib never asks for a password; tokens are kept encrypted and never leave the server.
  GET  /me/cross · GET /me/cross/{svc}/start · GET /cross/{svc}/back?code&state · PUT /me/cross/{svc}/place {id} · POST /me/cross/telegram/check {channel} · DELETE /me/cross/{svc}
  GET  /posts/{pid}/cross · POST /posts/{pid}/cross {to, text?} · POST /posts/{pid}/cross/{svc}/again
  GET  /me/cross/inbox · POST /me/cross/inbox/draft {text, by} · POST /me/cross/inbox/reply {svc, kind, id, text}
  GET|PUT /admin/cross                the app ids and secrets (write only), the switches' state, numbers of posts sent and failed
Only a public post that is out goes, chosen each time, at most limits.crossPostsDay a day for each app. "Sent" is written only after the other app gave its own number for the post.
Other apps' comments and messages are read when the person opens the page and are not stored here; Hush chats are never part of it. RAJI only drafts: a person presses Send.
KV crossCfg all; crossState {state}; crossLink {uid}:{svc}; crossJob {pid}:{svc} {by, state, tries, next, text, id, url, why, at}; crossday {uid}:{svc}."""
import json, logging, secrets
from typing import Literal
from urllib.parse import urlencode
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import cross_net as X, models as M, near_base as N
from .crypto_store import decrypt, encrypt
from .db import get_db
from .kvutil import kv_lock, kv_ms, kv_put
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["cross-post"]); log = logging.getLogger("vibeloop")
POST, INBOX, CFG, STATE, LINK, JOB = "crossPost", "crossInbox", "crossCfg", "crossState", "crossLink", "crossJob"
KEY = {"telegram": "crossTelegram", "instagram": "crossInstagram", "facebook": "crossFacebook", "threads": "crossThreads", "youtube": "crossYoutube"}
Svc = Literal["telegram", "instagram", "facebook", "threads", "youtube"]
NOTE = {"telegram": "Your own channel.", "instagram": "Business and creator accounts only.", "facebook": "Pages only, not a personal profile.", "threads": "Comments can be answered. Private messages are not given to other apps.", "youtube": "Videos only. Private messages do not exist there."}
WAITS = (60_000, 5 * 60_000, 30 * 60_000, 3 * N.HOUR)


def _cfg(db: Session, svc: str) -> dict: return dict((N.get(db, CFG, "all")).get(svc) or {})
def _open(db: Session, svc: str) -> bool: c = _cfg(db, svc); return bool(c.get("secret") and (c.get("clientId") or svc == "telegram"))
def _need(db: Session, u: M.User, svc: str | None = None, key: str = POST) -> None:
    N.need(db, u, POST); N.adult(u, "Linking other apps")
    if key != POST: N.need(db, u, key)
    if svc: N.need(db, u, KEY[svc])
    if svc and not _open(db, svc): raise HTTPException(409, f"{X.NAMES[svc]} is not connected yet")

def _back(svc: str) -> str:
    from .config import PUBLIC_API_URL
    return f"{PUBLIC_API_URL}/cross/{svc}/back"

def _link(db: Session, uid: str, svc: str) -> dict | None:
    v = N.get(db, LINK, f"{uid}:{svc}"); return v or None
def _open_link(v: dict) -> tuple[dict, dict]: return json.loads(decrypt(v["token"])), json.loads(decrypt(v["to"])) if v.get("to") else {}
def _keep(db: Session, uid: str, svc: str, tok: dict, to: dict | None, choices: list[dict] | None = None) -> None:
    kv_put(db, LINK, f"{uid}:{svc}", {"token": encrypt(json.dumps(tok)), "to": encrypt(json.dumps(to)) if to else None, "name": (to or {}).get("name"), "at": M.now_ms(), "ended": False,
                                      **({"choices": encrypt(json.dumps(choices))} if choices and not to else {})})


@router.get("/me/cross")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); out = []
    from .feature_center import may
    for svc, name in X.NAMES.items():
        if not may(db, u, KEY[svc]): continue
        v = _link(db, u.id, svc); ch = json.loads(decrypt(v["choices"])) if v and v.get("choices") else []
        out.append({"id": svc, "name": name, "note": NOTE[svc], "open": _open(db, svc), "linked": bool(v and v.get("to") and not v.get("ended")), "again": bool(v and v.get("ended")), "account": v.get("name") if v else None, "choices": [{"id": c["id"], "name": c["name"]} for c in ch]})
    return {"apps": out, "perDay": N.count(db, u, "limits.crossPostsDay", 2, 1, 20), "inbox": may(db, u, INBOX), "say": "You sign in on the other app's own page. LoopVib never sees your password."}

@router.get("/me/cross/{svc}/start")
def start(svc: Svc, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _need(db, u, svc); c = _cfg(db, svc)
    if svc == "telegram":
        code = "LoopVib-" + secrets.token_hex(4); kv_put(db, STATE, f"tg:{u.id}", {"uid": u.id, "svc": svc, "code": code, "at": M.now_ms()}); db.commit()
        return {"code": code, "bot": c.get("bot") or "", "steps": ["Add our bot to your channel as an admin that may post", "Put this code in the channel's description", "Write the channel's @name here and check", "After it says linked, take the code out again"]}
    st = secrets.token_urlsafe(24); kv_put(db, STATE, st, {"uid": u.id, "svc": svc, "at": M.now_ms()}); db.commit(); o = X.OAUTH[svc]
    return {"url": o["auth"].format(v=c.get("graph") or "v24.0") + "?" + urlencode({"client_id": c["clientId"], "redirect_uri": _back(svc), "response_type": "code", "state": st, "scope": o["scope"], **o.get("extra", {})})}

@router.get("/cross/{svc}/back")
def back(svc: Svc, state: str = Query(min_length=10, max_length=80), code: str = Query("", max_length=2000), db: Session = Depends(get_db)):
    """The other app sends the browser here. Only the one-time state made at the start says who it is."""
    r = db.scalar(select(M.KV).where(M.KV.ns == STATE, M.KV.key == state).with_for_update()); v = (r.value if r else None) or {}
    if not r or state.startswith("tg:") or v.get("svc") != svc or M.now_ms() - int(v.get("at") or 0) > 600_000: raise HTTPException(400, "This sign-in has run out. Start again in LoopVib.")
    uid = v["uid"]; db.delete(r); db.commit(); u = db.get(M.User, uid)
    if not code: return {"ok": False, "say": "Nothing was linked. You can close this page."}
    _need(db, u, svc); c = _cfg(db, svc); secret = decrypt(c["secret"]); db.commit()      # no database connection waits for the other app
    try: tok = X.exchange(svc, c, secret, code, _back(svc)); ps = X.places(svc, c, tok)
    except X.Refused as e: raise HTTPException(502, e.why)
    if not ps: raise HTTPException(409, {"instagram": "No business or creator account was found. A personal account can't be linked.", "facebook": "No Page was found. A personal profile can't be linked."}.get(svc, "No channel was found on this account."))
    _keep(db, uid, svc, tok, ps[0] if len(ps) == 1 else None, ps); audit(db, u.handle, "cross.link", svc); db.commit()
    return {"ok": True, "say": f"{X.NAMES[svc]} is linked. Go back to LoopVib." if len(ps) == 1 else "Go back to LoopVib and pick which one to use."}

class PlaceIn(BaseModel): id: str = Field(max_length=60)

@router.put("/me/cross/{svc}/place")
def pick(svc: Svc, b: PlaceIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, svc); v = _link(db, u.id, svc); x = next((c for c in (json.loads(decrypt(v["choices"])) if v and v.get("choices") else []) if c["id"] == b.id), None)
    if not x: raise HTTPException(404, "Pick one from the list")
    _keep(db, u.id, svc, _open_link(v)[0], x); db.commit(); return mine(u, db)

class ChannelIn(BaseModel): channel: str = Field(pattern=r"^@[A-Za-z][A-Za-z0-9_]{3,31}$")

@router.post("/me/cross/telegram/check")
def check(b: ChannelIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _need(db, u, "telegram"); st = N.get(db, STATE, f"tg:{u.id}"); bot = decrypt(_cfg(db, "telegram")["secret"]); uid, handle = u.id, u.handle
    if not st or M.now_ms() - st["at"] > N.HOUR: raise HTTPException(409, "Start again to get a new code")
    db.commit()
    try: to = X.telegram_channel(bot, b.channel, st["code"])
    except X.Refused as e: raise HTTPException(409, e.why)
    kv_put(db, LINK, f"{uid}:telegram", {"token": None, "to": encrypt(json.dumps(to)), "name": to["name"], "at": M.now_ms(), "ended": False})
    if r := db.get(M.KV, (STATE, f"tg:{uid}")): db.delete(r)
    audit(db, handle, "cross.link", "telegram"); db.commit(); return mine(db.get(M.User, uid), db)

@router.delete("/me/cross/{svc}")
def unlink(svc: Svc, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always works, also with the switches off. What waits is stopped."""
    v = _link(db, u.id, svc); r = db.get(M.KV, (LINK, f"{u.id}:{svc}")); handle = u.handle
    tok = _open_link(v)[0] if v and v.get("token") else None; c = _cfg(db, svc)
    if r: db.delete(r); audit(db, handle, "cross.unlink", svc)
    for j in db.scalars(select(M.KV).where(M.KV.ns == JOB, M.KV.value["by"].as_string() == u.id, M.KV.value["state"].as_string() == "waiting", M.KV.key.endswith(f":{svc}")).with_for_update()): j.value = {**j.value, "state": "failed", "why": "The app was unlinked"}
    db.commit()
    if tok: X.stop(svc, c, tok)
    return {"ok": True}


# ---------------------------------------------------------------- a post goes out
def _own(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, "Post not found")
    return p
def _file(p: M.Post) -> tuple[str | None, str | None]:
    """(picture, video): the first file of the post."""
    f = (p.media or [{}])[0] if p.media else {"url": p.media_url, "kind": p.media_kind}
    return (None, f["url"]) if f.get("url") and f.get("kind") == "video" else (f.get("url"), None)
def _kind_ok(svc: str, p: M.Post) -> str | None:
    pic, vid = _file(p); return "Only a video goes to YouTube" if svc == "youtube" and not vid else "Instagram needs a photo or a video" if svc == "instagram" and not (pic or vid) else None

@router.get("/posts/{pid}/cross")
def status(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _own(db, pid, u); m = mine(u, db); jobs = {r.key.split(":")[1]: r.value for r in N.many(db, JOB, f"{p.id}:")}
    return {**m, "public": p.audience == "public" and p.publish_at is None, "apps": [{**a, "cant": _kind_ok(a["id"], p), "job": {k: jobs[a["id"]].get(k) for k in ("state", "url", "why", "at", "next")} if a["id"] in jobs else None} for a in m["apps"]]}

class SendIn(BaseModel): to: list[Svc] = Field(min_length=1, max_length=5); text: str | None = Field(None, max_length=5000)

@router.post("/posts/{pid}/cross")
def send(pid: str, b: SendIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    p = _own(db, pid, u); _need(db, u)
    if p.audience != "public" or p.publish_at is not None: raise HTTPException(409, "Only a post for everybody that is already out can go to other apps")
    for svc in dict.fromkeys(b.to):
        _need(db, u, svc); v = _link(db, u.id, svc)
        if not v or not v.get("to") or v.get("ended"): raise HTTPException(409, f"Link {X.NAMES[svc]} first")
        if why := _kind_ok(svc, p): raise HTTPException(422, why)
        j = kv_lock(db, JOB, f"{p.id}:{svc}", {})
        if j.value.get("state") in ("waiting", "sending", "sent"): continue      # pressed twice: it still goes once
        N.once_more(db, "crossday", f"{u.id}:{svc}", N.count(db, u, "limits.crossPostsDay", 2, 1, 20), f"{X.NAMES[svc]}: that is enough for today. Try tomorrow")
        j.value = {"by": u.id, "state": "waiting", "tries": 0, "next": M.now_ms(), "text": (b.text if b.text is not None else p.text or "").strip(), "at": M.now_ms()}
    audit(db, u.handle, "cross.send", f"{p.id} {','.join(b.to)}"); db.commit(); return status(p.id, u, db)

@router.post("/posts/{pid}/cross/{svc}/again")
def again(pid: str, svc: Svc, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    p = _own(db, pid, u); _need(db, u, svc); j = kv_lock(db, JOB, f"{p.id}:{svc}", {})
    if j.value.get("state") != "failed": db.rollback(); raise HTTPException(409, "There is nothing to try again")
    if j.value.get("unsure"): db.rollback(); raise HTTPException(409, "It may be there already. Look in the other app first")
    j.value = {**j.value, "state": "waiting", "tries": 0, "next": M.now_ms(), "why": None}; db.commit(); return status(p.id, u, db)


def _claim(db: Session) -> M.KV | None:
    j = db.scalar(select(M.KV).where(M.KV.ns == JOB, M.KV.value["state"].as_string() == "waiting", kv_ms("next") <= M.now_ms()).order_by(kv_ms("next")).with_for_update(skip_locked=True).limit(1))
    if j: j.value = {**j.value, "state": "sending", "tries": j.value.get("tries", 0) + 1, "began": M.now_ms()}
    db.commit(); return j

def _do(db: Session, key: str) -> None:
    """One post to one app. Everything is asked again now: the switches, the link, that the post is still public."""
    pid, svc = key.split(":"); j = db.get(M.KV, (JOB, key)); job = dict(j.value); p = db.get(M.Post, pid); u = db.get(M.User, job["by"])
    def over(**kw):
        r = kv_lock(db, JOB, key); r.value = {**r.value, **kw}; db.commit()
    def wait(why):
        n = job["tries"]
        if n > len(WAITS): return over(state="failed", why=why)
        over(state="waiting", why=why, next=M.now_ms() + WAITS[n - 1])
    from .leaving import gone_for
    from .config import PUBLIC_API_URL
    if not p or p.hidden or p.audience != "public" or p.publish_at is not None or not u or u.suspended or gone_for(None, u): return over(state="failed", why="The post is no longer public")
    try: _need(db, u, svc)
    except HTTPException as e: return over(state="failed", why=str(e.detail) if e.status_code != 404 else "This is switched off now")
    v = _link(db, u.id, svc)
    if not v or not v.get("to") or v.get("ended"): return over(state="failed", why="Link the app again")
    c = _cfg(db, svc); secret = decrypt(c["secret"]); to = json.loads(decrypt(v["to"])); tok = {"token": secret} if svc == "telegram" else _open_link(v)[0]; pic, vid = _file(p); path = None; title = " ".join((job["text"] or "").split())[:95]
    from .routes_media import mark_public
    for f in (pic, vid):
        if f and f.startswith("/media/"): mark_public(db, f, u)      # it is on a public post already
    from .public_site import site_base
    link = f"{site_base()}/p/{p.id}"; full = lambda x: x if not x or x.startswith("http") else PUBLIC_API_URL + x.split("?")[0]  # noqa: E731
    uid = u.id; db.commit()
    from . import render as R
    try:
        if svc != "telegram":
            new = X.fresh(svc, c, secret, tok)
            if new is not tok: r = kv_lock(db, LINK, f"{uid}:{svc}"); r.value = {**r.value, "token": encrypt(json.dumps(new))}; db.commit(); tok = new
        if svc == "youtube":
            path = R.path_of(vid or "")
            if not path: return over(state="failed", why="The video file is not here")
        out = X.send(svc, c, tok, to, job["text"], link, full(pic), full(vid), path, title)
        over(state="sent", id=out["id"], url=out.get("url"), why=None, sentAt=M.now_ms())
    except X.Refused as e:
        if e.relink:
            if r := db.get(M.KV, (LINK, f"{uid}:{svc}"), with_for_update=True): r.value = {**r.value, "ended": True}
            over(state="failed", why=e.why); N.tell(uid, f"Link {X.NAMES[svc]} again", "The link has ended, so a post did not go there.", "CrossPost", {})
        elif e.again: wait(e.why)
        else: over(state="failed", why=e.why); N.tell(uid, f"A post did not go to {X.NAMES[svc]}", e.why, "CrossPost", {"postId": pid})
    except Exception: db.rollback(); log.exception("cross post %s", svc); over(state="failed", why="Something went wrong. Look in the other app before you try again", unsure=True)
    finally:
        if path: R.release(path)

def run(db: Session, most: int = 5) -> int:
    """On the worker's clock. A job whose worker died is never sent again by itself: it may be out there already."""
    for j in db.scalars(select(M.KV).where(M.KV.ns == JOB, M.KV.value["state"].as_string() == "sending", kv_ms("began") < M.now_ms() - 30 * 60_000).with_for_update(skip_locked=True).limit(50)): j.value = {**j.value, "state": "failed", "unsure": True, "why": "It stopped half-way. Look in the other app first"}
    db.commit(); n = 0
    while n < most and (j := _claim(db)): _do(db, j.key); n += 1
    for r in db.scalars(select(M.KV).where(M.KV.ns == STATE, kv_ms("at") < M.now_ms() - N.DAY).limit(200)): db.delete(r)
    db.commit(); return n

def loop(stop, every_sec: float = 15.0):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        try:
            with SessionLocal() as db: run(db)
        except Exception: log.exception("cross posts: the clock failed")


# ---------------------------------------------------------------- one inbox
@router.get("/me/cross/inbox")
def inbox(u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    """Read now, for this person, and not stored. An app that does not answer is named; the others still come."""
    _need(db, u, None, INBOX); links = []; uid = u.id
    from .feature_center import may
    for svc in X.NAMES:
        v = _link(db, uid, svc)
        if svc == "telegram" or not v or not v.get("to") or v.get("ended") or not may(db, u, KEY[svc]) or not _open(db, svc): continue
        posts = [(r.key.split(":")[0], r.value["id"]) for r in db.scalars(select(M.KV).where(M.KV.ns == JOB, M.KV.value["by"].as_string() == uid, M.KV.value["state"].as_string() == "sent", M.KV.key.endswith(f":{svc}")).order_by(kv_ms("at").desc()).limit(5))]
        c = _cfg(db, svc); links.append((svc, c, decrypt(c["secret"]), *_open_link(v), posts))
    db.commit(); from concurrent.futures import ThreadPoolExecutor
    def one(l):
        svc, c, secret, tok, to, posts = l; out, bad, new = [], None, None
        try:
            t2 = X.fresh(svc, c, secret, tok); new, tok = (t2 if t2 is not tok else None), t2
            for pid, rid in posts: out += [{**x, "app": svc, "kind": "comment", "postId": pid} for x in X.comments(svc, c, tok, to, rid)]
            out += [{**x, "app": svc, "kind": "message"} for x in X.messages(svc, c, to)]
        except X.Refused as e: bad = {"app": svc, "why": e.why}
        except Exception: log.exception("cross inbox %s", svc); bad = {"app": svc, "why": "It could not be read now"}
        return out, bad, new
    items, bad = [], []
    if links:
        with ThreadPoolExecutor(max_workers=len(links)) as pool: res = list(pool.map(one, links))
        for (svc, *_), (o, e, new) in zip(links, res):
            items += o; bad += [e] if e else []
            if new and (r := db.get(M.KV, (LINK, f"{uid}:{svc}"), with_for_update=True)): r.value = {**r.value, "token": encrypt(json.dumps(new))}
        db.commit()
    return {"items": sorted(items, key=lambda x: -x["at"])[:200], "notRead": bad, "apps": [l[0] for l in links], "note": "Your Hush chats are not here. Telegram comments are answered in Telegram."}

class DraftIn(BaseModel): text: str = Field(min_length=1, max_length=1000); by: str = Field("", max_length=80)

@router.post("/me/cross/inbox/draft")
def draft(b: DraftIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    """Words to begin with. Nothing is sent. Without RAJI a plain line comes."""
    _need(db, u, None, INBOX); plain = "Thank you for writing. I will come back to you soon."
    from .rji_ai import on_for
    if not on_for(db, u): return {"text": plain, "raji": False}
    from .raji_crew2 import _write
    try: t = _write(db, u, "Write one short friendly reply. Promise nothing, give no price and no date that is not in the text.", b.text)
    except HTTPException: t = None
    return {"text": (t or plain)[:900], "raji": bool(t)}

class ReplyIn(BaseModel): svc: Svc; kind: Literal["comment", "message"]; id: str = Field(pattern=r"^[A-Za-z0-9_.\-]{1,120}$"); text: str = Field(min_length=1, max_length=1000)

@router.post("/me/cross/inbox/reply")
def answer(b: ReplyIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    _need(db, u, b.svc, INBOX); v = _link(db, u.id, b.svc)
    if b.svc == "telegram": raise HTTPException(409, "Answer this one in Telegram")
    if not v or not v.get("to") or v.get("ended"): raise HTTPException(409, f"Link {X.NAMES[b.svc]} first")
    c = _cfg(db, b.svc); tok, to = _open_link(v); secret = decrypt(c["secret"]); text = " ".join(b.text.split()); db.commit()
    if not text: raise HTTPException(422, "Write something first")
    try: X.reply(b.svc, c, X.fresh(b.svc, c, secret, tok), to, b.kind, b.id, text)
    except X.Refused as e: raise HTTPException(502 if e.again else 409, e.why)
    return {"sent": True}


# ---------------------------------------------------------------- admin
class CfgIn(BaseModel):
    svc: Svc; clientId: str = Field("", max_length=200); secret: str | None = Field(None, max_length=400); bot: str = Field("", max_length=64); graph: str = Field("v24.0", pattern=r"^v\d{2}\.\d$"); reason: str = Field(min_length=3, max_length=300)

@router.get("/admin/cross")
def admin_get(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    from .config_resolver import resolve
    f = resolve(db, None)["features"]; week = M.now_ms() - 7 * N.DAY
    n = {(k, s): c for k, s, c in db.execute(select(func.split_part(M.KV.key, ":", 2).label("app"), M.KV.value["state"].as_string().label("how"), func.count()).where(M.KV.ns == JOB, kv_ms("at") > week).group_by("app", "how"))}
    linked = dict(db.execute(select(func.split_part(M.KV.key, ":", 2).label("app"), func.count()).where(M.KV.ns == LINK).group_by("app")).all())
    return {"apps": [{"id": s, "name": X.NAMES[s], "switch": KEY[s], "on": f.get(KEY[s]) is True, "clientId": (c := _cfg(db, s)).get("clientId", ""), "secretSet": bool(c.get("secret")), "bot": c.get("bot", ""), "graph": c.get("graph", "v24.0"), "backUrl": None if s == "telegram" else _back(s),
                      "linked": linked.get(s, 0), "sent7": n.get((s, "sent"), 0), "failed7": n.get((s, "failed"), 0), "waiting": n.get((s, "waiting"), 0), "note": NOTE[s]} for s in X.NAMES],
            "say": "The ids and secrets come from each app's own developer page. A secret is kept encrypted and never shown again. Meta reviews an app before other people can link it."}

@router.put("/admin/cross")
def admin_put(b: CfgIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    r = kv_lock(db, CFG, "all", {}); c = dict(r.value or {}); x = {**(c.get(b.svc) or {}), "clientId": b.clientId.strip(), "bot": b.bot.strip().lstrip("@"), "graph": b.graph}
    if b.secret is not None: x["secret"] = encrypt(b.secret.strip()) if b.secret.strip() else None
    c[b.svc] = x; r.value = c; audit(db, a.handle, "cross.keys", f"{b.svc}{' secret' if b.secret is not None else ''}: {b.reason}"[:300]); db.commit(); return admin_get(a, db)
