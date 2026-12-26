"""Post once everywhere and One inbox (ideas26 #11 crossPost, #12 crossInbox; one switch for each app: crossTelegram, crossInstagram, crossFacebook, crossThreads, crossYoutube). All OFF.
A person links THEIR OWN account on that app's own sign-in page. LoopVib never asks for a password; tokens are kept encrypted and never leave the server.
  GET  /me/cross · GET /me/cross/{svc}/start · GET /cross/{svc}/back?code&state · PUT /me/cross/{svc}/place {id} · POST /me/cross/telegram/check {channel} · DELETE /me/cross/{svc}
  GET  /posts/{pid}/cross · POST /posts/{pid}/cross {to, text?} · POST /posts/{pid}/cross/{svc}/again
  GET  /me/cross/inbox · POST /me/cross/inbox/draft {text, by} · POST /me/cross/inbox/reply {svc, kind, id, text}
  GET|PUT /admin/cross                the app ids and secrets (write only), the switches' state, numbers of posts sent and failed
Only a public post that is out goes, chosen each time, at most limits.crossPostsDay a day for each app. "Sent" is written only after the other app gave its own number for the post.
Other apps' comments and messages are read when the person opens the page and are not stored here; Hush chats are never part of it. RAJI only drafts: a person presses Send.
Several accounts of one app (features.crossAccounts, OFF, limits.crossAccounts): the first is {uid}:{svc} as before, each other one has eight letters of its own (acc). ?acc= and ?more=1 at the start,
"svc:acc" when a post is sent. An account is always looked for under the person who is signed in, so nobody reaches somebody else's. The numbers, other accounts, hiding and mentions are in cross_more.py.
KV crossCfg all; crossState {state}; crossLink {uid}:{svc}[:{acc}]; crossJob {pid}:{svc}:{mark} {by, state, tries, next, text, id, url, why, at}; crossday {uid}:{svc}.
mark: a short hash of the outside page or channel itself. A job belongs to that place and not to our link, so a post goes there once, also after unlinking and linking again, and a new page never shows the old one's posts."""
import hashlib, json, logging, secrets
from typing import Annotated, Literal
from urllib.parse import urlencode
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, StringConstraints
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

ACC = r"^([0-9a-f]{8})?$"      # "": the first account of an app
MANY = "crossAccounts"
def _tail(svc: str, acc: str = "") -> str: return f"{svc}:{acc}" if acc else svc
def _link(db: Session, uid: str, svc: str, acc: str = "") -> dict | None:
    v = N.get(db, LINK, f"{uid}:{_tail(svc, acc)}"); return v or None
def _all(db: Session, uid: str, svc: str) -> list[tuple[str, dict]]:
    """Every account this person linked of one app: the first, then the others by their age."""
    one = _link(db, uid, svc); more = [(r.key.rsplit(":", 1)[1], dict(r.value)) for r in N.many(db, LINK, f"{uid}:{svc}:")]
    return ([("", one)] if one else []) + sorted(more, key=lambda x: x[1].get("at") or 0)
def _need_acc(db: Session, u: M.User, acc: str) -> None:
    if acc: N.need(db, u, MANY)
def _place_id(v: dict) -> str | None: return json.loads(decrypt(v["to"])).get("id") if v.get("to") else None
def _mark(svc: str, place: str) -> str: return hashlib.sha256(f"{svc}:{place}".encode()).hexdigest()[:16]
def _job_key(pid: str, svc: str, v: dict | None) -> str | None: p = _place_id(v or {}); return f"{pid}:{svc}:{_mark(svc, p)}" if p else None
def _at(db: Session, uid: str, svc: str, mark: str) -> tuple[str, dict | None]:
    """The account of this person that holds that place now."""
    return next(((a, v) for a, v in _all(db, uid, svc) if (p := _place_id(v)) and _mark(svc, p) == mark), ("", None))
def _free(db: Session, u: M.User, svc: str) -> str:
    """The name for one more account, or 409 when the person has as many as the admin allows."""
    have = _all(db, u.id, svc)
    if len(have) >= (most := N.count(db, u, "limits.crossAccounts", 5, 1, 20)): raise HTTPException(409, f"{X.NAMES[svc]}: {most} accounts are the most. Unlink one first")
    if not any(a == "" for a, _ in have): return ""
    return secrets.token_hex(4)
def _open_link(v: dict) -> tuple[dict, dict]: return json.loads(decrypt(v["token"])), json.loads(decrypt(v["to"])) if v.get("to") else {}
def _pass_on(db: Session, uid: str, svc: str, acc: str, names: list | None) -> None:
    """The names to compare with stay when the link they stood on goes: another account of the same app takes them."""
    if names and (r := db.get(M.KV, (LINK, f"{uid}:{_tail(svc, acc)}"), with_for_update=True)): r.value = {**r.value, "rivals": list(dict.fromkeys([*(r.value.get("rivals") or []), *names]))[:10]}
def _keep(db: Session, uid: str, svc: str, tok: dict | None, to: dict | None, choices: list[dict] | None = None, acc: str = "") -> None:
    if to:      # the same page or channel linked a second time: the one that is there gets the new sign-in, and no second row stays
        same = next((a for a, v in _all(db, uid, svc) if a != acc and _place_id(v) == to["id"]), None)
        if same is not None:
            names = (_link(db, uid, svc, acc) or {}).get("rivals")
            if r := db.get(M.KV, (LINK, f"{uid}:{_tail(svc, acc)}")): db.delete(r); db.flush()
            _pass_on(db, uid, svc, same, names); acc = same
    old = _link(db, uid, svc, acc) or {}
    kv_put(db, LINK, f"{uid}:{_tail(svc, acc)}", {**{k: old[k] for k in ("biz", "rivals", "hidden") if k in old}, "token": encrypt(json.dumps(tok)) if tok else None, "to": encrypt(json.dumps(to)) if to else None, "name": (to or {}).get("name"), "at": M.now_ms(), "ended": False,
                                      **({"choices": encrypt(json.dumps(choices))} if choices and not to else {})})


def _acc_json(acc: str, v: dict) -> dict:
    ch = json.loads(decrypt(v["choices"])) if v.get("choices") else []
    return {"acc": acc, "account": v.get("name"), "linked": bool(v.get("to") and not v.get("ended")), "again": bool(v.get("ended")), "business": (v.get("biz") or {}).get("name"), "choices": [{"id": c["id"], "name": c["name"]} for c in ch]}
def _business(db: Session, u: M.User) -> dict | None:
    """The business this person owns or runs the ads of, for the name beside an account. The account itself stays the person's own."""
    from .biz_access import role_in
    a, role = role_in(db, u); return {"id": a.id, "name": a.business_name} if a and role in ("owner", "admin", "manager", "campaign_manager", "marketing_manager") else None

@router.get("/me/cross")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); out = []
    from .feature_center import may
    many = may(db, u, MANY); biz = _business(db, u) if many else None
    for svc, name in X.NAMES.items():
        if not may(db, u, KEY[svc]): continue
        v = _link(db, u.id, svc); more = [x for x in _all(db, u.id, svc) if x[0]]; ch = json.loads(decrypt(v["choices"])) if v and v.get("choices") else []
        out.append({"id": svc, "name": name, "note": NOTE[svc], "open": _open(db, svc), "linked": bool(v and v.get("to") and not v.get("ended")), "again": bool(v and v.get("ended")), "account": v.get("name") if v else None, "choices": [{"id": c["id"], "name": c["name"]} for c in ch], **({"accounts": [_acc_json(a, x) for a, x in ([("", v)] if v else []) + more]} if many or more else {})})
    return {"apps": out, "many": many, "business": biz["name"] if biz else None, "perDay": N.count(db, u, "limits.crossPostsDay", 2, 1, 20), "inbox": may(db, u, INBOX), "say": "You sign in on the other app's own page. LoopVib never sees your password."}

@router.get("/me/cross/{svc}/start")
def start(svc: Svc, acc: str = Query("", pattern=ACC), more: bool = False, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    """acc: link that one again. more: one more account (crossAccounts)."""
    _need(db, u, svc); c = _cfg(db, svc)
    if more: N.need(db, u, MANY); acc = _free(db, u, svc)
    elif acc:
        N.need(db, u, MANY)
        if not _link(db, u.id, svc, acc): raise HTTPException(404, "That account is not here")
    elif not _link(db, u.id, svc): _free(db, u, svc)      # the first place is empty, but others may be linked: they count
    if svc == "telegram":
        code = "LoopVib-" + secrets.token_hex(4); kv_put(db, STATE, f"tg:{u.id}", {"uid": u.id, "svc": svc, "acc": acc, "code": code, "at": M.now_ms()}); db.commit()
        return {"code": code, "bot": c.get("bot") or "", "steps": ["Add our bot to your channel as an admin that may post", "Put this code in the channel's description", "Write the channel's @name here and check", "After it says linked, take the code out again"]}
    st = secrets.token_urlsafe(24); kv_put(db, STATE, st, {"uid": u.id, "svc": svc, "acc": acc, "at": M.now_ms()}); db.commit(); o = X.OAUTH[svc]
    from .feature_center import may
    plus = [w[svc] for k, w in X.MORE.items() if svc in w and may(db, u, k)]; scope = ",".join(dict.fromkeys([*o["scope"].split(","), *plus])) if plus else o["scope"]
    return {"url": o["auth"].format(v=c.get("graph") or "v24.0") + "?" + urlencode({"client_id": c["clientId"], "redirect_uri": _back(svc), "response_type": "code", "state": st, "scope": scope, **o.get("extra", {})})}

@router.get("/cross/{svc}/back")
def back(svc: Svc, state: str = Query(min_length=10, max_length=80), code: str = Query("", max_length=2000), db: Session = Depends(get_db)):
    """The other app sends the browser here. Only the one-time state made at the start says who it is."""
    r = db.scalar(select(M.KV).where(M.KV.ns == STATE, M.KV.key == state).with_for_update()); v = (r.value if r else None) or {}
    if not r or state.startswith("tg:") or v.get("svc") != svc or M.now_ms() - int(v.get("at") or 0) > 600_000: raise HTTPException(400, "This sign-in has run out. Start again in LoopVib.")
    uid, acc = v["uid"], v.get("acc") or ""; db.delete(r); db.commit(); u = db.get(M.User, uid)
    if not code: return {"ok": False, "say": "Nothing was linked. You can close this page."}
    _need(db, u, svc); _need_acc(db, u, acc)
    if not _link(db, uid, svc, acc) and _free(db, u, svc) == "": acc = ""      # asked again: other sign-ins may have finished meanwhile
    c = _cfg(db, svc); secret = decrypt(c["secret"]); db.commit()      # no database connection waits for the other app
    try: tok = X.exchange(svc, c, secret, code, _back(svc)); ps = X.places(svc, c, tok)
    except X.Refused as e: raise HTTPException(502, e.why)
    if not ps: raise HTTPException(409, {"instagram": "No business or creator account was found. A personal account can't be linked.", "facebook": "No Page was found. A personal profile can't be linked."}.get(svc, "No channel was found on this account."))
    _keep(db, uid, svc, tok, ps[0] if len(ps) == 1 else None, ps, acc); audit(db, u.handle, "cross.link", svc); db.commit()
    return {"ok": True, "say": f"{X.NAMES[svc]} is linked. Go back to LoopVib." if len(ps) == 1 else "Go back to LoopVib and pick which one to use."}

class PlaceIn(BaseModel): id: str = Field(max_length=60); acc: str = Field("", pattern=ACC)

@router.put("/me/cross/{svc}/place")
def pick(svc: Svc, b: PlaceIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, svc); _need_acc(db, u, b.acc); v = _link(db, u.id, svc, b.acc); x = next((c for c in (json.loads(decrypt(v["choices"])) if v and v.get("choices") else []) if c["id"] == b.id), None)
    if not x: raise HTTPException(404, "Pick one from the list")
    _keep(db, u.id, svc, _open_link(v)[0], x, None, b.acc); db.commit(); return mine(u, db)

class ForIn(BaseModel): acc: str = Field("", pattern=ACC); business: bool

@router.put("/me/cross/{svc}/for")
def whose(svc: Svc, b: ForIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Is this account the person's own or their business's: a name beside it when a post is sent."""
    _need(db, u, svc); N.need(db, u, MANY); biz = _business(db, u) if b.business else None
    if b.business and not biz: raise HTTPException(409, "You have no business here")
    r = db.get(M.KV, (LINK, f"{u.id}:{_tail(svc, b.acc)}"), with_for_update=True)
    if not r: raise HTTPException(404, "That account is not here")
    r.value = {**{k: v for k, v in r.value.items() if k != "biz"}, **({"biz": biz} if biz else {})}; db.commit(); return mine(u, db)

class ChannelIn(BaseModel): channel: str = Field(pattern=r"^@[A-Za-z][A-Za-z0-9_]{3,31}$")

@router.post("/me/cross/telegram/check")
def check(b: ChannelIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _need(db, u, "telegram"); st = N.get(db, STATE, f"tg:{u.id}"); bot = decrypt(_cfg(db, "telegram")["secret"]); acc = (st or {}).get("acc") or ""; _need_acc(db, u, acc); uid, handle = u.id, u.handle
    if not st or M.now_ms() - st["at"] > N.HOUR: raise HTTPException(409, "Start again to get a new code")
    db.commit()
    try: to = X.telegram_channel(bot, b.channel, st["code"])
    except X.Refused as e: raise HTTPException(409, e.why)
    _keep(db, uid, "telegram", None, to, None, acc)
    if r := db.get(M.KV, (STATE, f"tg:{uid}")): db.delete(r)
    audit(db, handle, "cross.link", "telegram"); db.commit(); return mine(db.get(M.User, uid), db)

def _shared(db: Session, uid: str, svc: str, c: dict, tok: dict, rest: list) -> bool:
    """Does another link here live on the same sign-in? Meta ends everything of one person's sign-in at once, also the other of its two apps. A channel of YouTube has its own sign-in, so that one always ends.
    A link from before the person's number was kept counts as the same one."""
    if svc not in X.ONE_SIGN_IN: return False
    more = [x for s in X.ONE_SIGN_IN if s != svc and _cfg(db, s).get("clientId") == c.get("clientId") for _, x in _all(db, uid, s)]
    whos = [_open_link(x)[0].get("signIn") for x in [*(x for _, x in rest), *more] if x.get("token")]
    return any(not w or not tok.get("signIn") or w == tok["signIn"] for w in whos)

@router.delete("/me/cross/{svc}")
def unlink(svc: Svc, acc: str = Query("", pattern=ACC), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always works, also with the switches off. What waits is stopped."""
    tail = _tail(svc, acc); v = _link(db, u.id, svc, acc); r = db.get(M.KV, (LINK, f"{u.id}:{tail}")); handle = u.handle; rest = [(a, x) for a, x in _all(db, u.id, svc) if a != acc]; mark = _mark(svc, p) if (p := _place_id(v or {})) else None
    tok = _open_link(v)[0] if v and v.get("token") else None; c = _cfg(db, svc); shared = bool(tok) and _shared(db, u.id, svc, c, tok, rest)
    if r: db.delete(r); audit(db, handle, "cross.unlink", svc)
    if rest: _pass_on(db, u.id, svc, rest[0][0], (v or {}).get("rivals"))
    for j in db.scalars(select(M.KV).where(M.KV.ns == JOB, M.KV.value["by"].as_string() == u.id, M.KV.value["state"].as_string() == "waiting", M.KV.key.endswith(f":{svc}:{mark}")).with_for_update()) if mark else (): j.value = {**j.value, "state": "failed", "why": "The app was unlinked"}
    db.commit()
    if tok and not shared: X.stop(svc, c, tok)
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
    pic, vid = _file(p); return "Only a video goes to the video site" if svc == "youtube" and not vid else "The photo app needs a photo or a video" if svc == "instagram" and not (pic or vid) else None

@router.get("/posts/{pid}/cross")
def status(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _own(db, pid, u); m = mine(u, db); jobs = {r.key: r.value for r in N.many(db, JOB, f"{p.id}:")}; at = {_tail(s, a): _job_key(p.id, s, v) for s in X.NAMES for a, v in _all(db, u.id, s)}
    job = lambda t: {k: jobs[at[t]].get(k) for k in ("state", "url", "why", "at", "next")} if at.get(t) in jobs else None  # noqa: E731
    return {**m, "public": p.audience == "public" and p.publish_at is None,
            "apps": [{**a, "cant": _kind_ok(a["id"], p), "job": job(a["id"]), **({"accounts": [{**x, "job": job(_tail(a["id"], x["acc"]))} for x in a["accounts"]]} if "accounts" in a else {})} for a in m["apps"]]}

Where = Annotated[str, StringConstraints(pattern=r"^(telegram|instagram|facebook|threads|youtube)(:[0-9a-f]{8})?$")]      # an app, or one more account of it
class SendIn(BaseModel): to: list[Where] = Field(min_length=1, max_length=25); text: str | None = Field(None, max_length=5000)

@router.post("/posts/{pid}/cross")
def send(pid: str, b: SendIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    p = _own(db, pid, u); _need(db, u)
    if p.audience != "public" or p.publish_at is not None: raise HTTPException(409, "Only a post for everybody that is already out can go to other apps")
    for tail in dict.fromkeys(b.to):
        svc, _, acc = tail.partition(":"); _need(db, u, svc); _need_acc(db, u, acc); v = _link(db, u.id, svc, acc)
        if not v or not v.get("to") or v.get("ended"): raise HTTPException(409, f"Link {X.NAMES[svc]} first")
        if why := _kind_ok(svc, p): raise HTTPException(422, why)
        j = kv_lock(db, JOB, _job_key(p.id, svc, v), {})
        if j.value.get("state") in ("waiting", "sending", "sent"): continue      # pressed twice, or linked again since: it still goes there once
        if j.value.get("unsure"): db.rollback(); raise HTTPException(409, f"{X.NAMES[svc]}: it may be there already. Look in the other app first")
        N.once_more(db, "crossday", f"{u.id}:{svc}", N.count(db, u, "limits.crossPostsDay", 2, 1, 20), f"{X.NAMES[svc]}: that is enough for today. Try tomorrow")
        j.value = {"by": u.id, "state": "waiting", "tries": 0, "next": M.now_ms(), "text": (b.text if b.text is not None else p.text or "").strip(), "at": M.now_ms()}
    audit(db, u.handle, "cross.send", f"{p.id} {','.join(b.to)}"); db.commit(); return status(p.id, u, db)

@router.post("/posts/{pid}/cross/{svc}/again")
def again(pid: str, svc: Svc, acc: str = Query("", pattern=ACC), u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    p = _own(db, pid, u); _need(db, u, svc); _need_acc(db, u, acc); key = _job_key(p.id, svc, _link(db, u.id, svc, acc))
    if not key: raise HTTPException(409, f"Link {X.NAMES[svc]} first")
    j = kv_lock(db, JOB, key, {})
    if j.value.get("state") != "failed": db.rollback(); raise HTTPException(409, "There is nothing to try again")
    if j.value.get("unsure"): db.rollback(); raise HTTPException(409, "It may be there already. Look in the other app first")
    j.value = {**j.value, "state": "waiting", "tries": 0, "next": M.now_ms(), "why": None}; db.commit(); return status(p.id, u, db)


def _claim(db: Session) -> M.KV | None:
    j = db.scalar(select(M.KV).where(M.KV.ns == JOB, M.KV.value["state"].as_string() == "waiting", kv_ms("next") <= M.now_ms()).order_by(kv_ms("next")).with_for_update(skip_locked=True).limit(1))
    if j: j.value = {**j.value, "state": "sending", "tries": j.value.get("tries", 0) + 1, "began": M.now_ms()}
    db.commit(); return j

def _do(db: Session, key: str) -> None:
    """One post to one app. Everything is asked again now: the switches, the link, that the post is still public."""
    pid, svc, mark = (key.split(":") + [""])[:3]; j = db.get(M.KV, (JOB, key)); job = dict(j.value); p = db.get(M.Post, pid); u = db.get(M.User, job["by"])
    def over(**kw):
        r = kv_lock(db, JOB, key); r.value = {**r.value, **kw}; db.commit()
    def wait(why):
        n = job["tries"]
        if n > len(WAITS): return over(state="failed", why=why)
        over(state="waiting", why=why, next=M.now_ms() + WAITS[n - 1])
    from .leaving import gone_for
    from .config import PUBLIC_API_URL
    if not p or p.hidden or p.audience != "public" or p.publish_at is not None or not u or u.suspended or gone_for(None, u): return over(state="failed", why="The post is no longer public")
    acc, v = _at(db, u.id, svc, mark); tail = _tail(svc, acc)      # the account that holds this place now, whatever our name for it was then
    try: _need(db, u, svc); _need_acc(db, u, acc)
    except HTTPException as e: return over(state="failed", why=str(e.detail) if e.status_code != 404 else "This is switched off now")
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
            if new is not tok: r = kv_lock(db, LINK, f"{uid}:{tail}"); r.value = {**r.value, "token": encrypt(json.dumps(new))}; db.commit(); tok = new
        if svc == "youtube":
            path = R.path_of(vid or "")
            if not path: return over(state="failed", why="The video file is not here")
        out = X.send(svc, c, tok, to, job["text"], link, full(pic), full(vid), path, title)
        over(state="sent", id=out["id"], url=out.get("url"), why=None, sentAt=M.now_ms())
    except X.Refused as e:
        if e.relink:
            if r := db.get(M.KV, (LINK, f"{uid}:{tail}"), with_for_update=True): r.value = {**r.value, "ended": True}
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
def live(db: Session, u: M.User, skip: tuple = ("telegram",), posts: int = 5) -> list[dict]:
    """The person's accounts that can be asked now, each with its keys opened and the newest posts LoopVib put there [(our post, their number for it)]. Several of one app only while crossAccounts is on."""
    from .feature_center import may
    out = []; many = may(db, u, MANY)
    for svc in X.NAMES:
        if svc in skip or not may(db, u, KEY[svc]) or not _open(db, svc): continue
        for acc, v in _all(db, u.id, svc):
            if (acc and not many) or not v.get("to") or v.get("ended"): continue
            tail = _tail(svc, acc); c = _cfg(db, svc); secret = decrypt(c["secret"]); to = json.loads(decrypt(v["to"]))
            got = [(r.key.split(":")[0], r.value["id"]) for r in db.scalars(select(M.KV).where(M.KV.ns == JOB, M.KV.value["by"].as_string() == u.id, M.KV.value["state"].as_string() == "sent", M.KV.key.endswith(f":{svc}:{_mark(svc, to['id'])}")).order_by(kv_ms("at").desc()).limit(posts))]
            out.append({"svc": svc, "acc": acc, "tail": tail, "name": v.get("name"), "cfg": c, "secret": secret, "tok": {"token": secret} if svc == "telegram" else _open_link(v)[0], "to": to, "posts": got, "rivals": list(v.get("rivals") or []), "hidden": list(v.get("hidden") or [])})
    return out

def ask_all(db: Session, uid: str, links: list[dict], read) -> tuple[list, list[dict]]:
    """read(link, token) for every account at the same time; nothing of the database is held meanwhile. An app that does not answer is named; the others still come."""
    db.commit(); from concurrent.futures import ThreadPoolExecutor
    def one(l):
        try:
            tok = l["tok"] if l["svc"] == "telegram" else X.fresh(l["svc"], l["cfg"], l["secret"], l["tok"]); new = tok if tok is not l["tok"] else None
        except X.Refused as e: return None, {"app": l["svc"], "why": e.why}, None
        try: return read(l, tok), None, new
        except X.Refused as e: return None, {"app": l["svc"], "why": e.why}, new
        except Exception: log.exception("cross read %s", l["svc"]); return None, {"app": l["svc"], "why": "It could not be read now"}, new
    got, bad = [], []
    if links:
        with ThreadPoolExecutor(max_workers=min(len(links), 8)) as pool: res = list(pool.map(one, links))
        for l, (o, e, new) in zip(links, res):
            if e: bad.append({**e, **({"account": l["name"]} if l["acc"] else {})})
            else: got.append((l, o))
            if new and (r := db.get(M.KV, (LINK, f"{uid}:{l['tail']}"), with_for_update=True)): r.value = {**r.value, "token": encrypt(json.dumps(new))}
        db.commit()
    return got, bad

@router.get("/me/cross/inbox")
def inbox(u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    """Read now, for this person, and not stored. An app that does not answer is named; the others still come."""
    _need(db, u, None, INBOX); uid = u.id; links = live(db, u)
    from .feature_center import may
    hide, talk = may(db, u, "crossHide"), may(db, u, "crossMentions")
    def read(l, tok):
        out = []
        for pid, rid in l["posts"]: out += [{**x, "app": l["svc"], "acc": l["acc"], "kind": "comment", "postId": pid} for x in X.comments(l["svc"], l["cfg"], tok, l["to"], rid, set(l["hidden"]) if hide else ())]
        return out + [{**x, "app": l["svc"], "acc": l["acc"], "kind": "message"} for x in X.messages(l["svc"], l["cfg"], l["to"])]
    got, bad = ask_all(db, uid, links, read); gone = {(l["svc"], l["acc"]): set(l["hidden"]) for l in links} if hide else {}
    items = [{**x, **({"hidden": x["id"] in gone[(x["app"], x["acc"])]} if hide and x["kind"] == "comment" else {}), **({"account": l["name"]} if l["acc"] else {})} for l, o in got for x in o]
    return {"items": sorted(items, key=lambda x: -x["at"])[:200], "notRead": bad, "apps": list(dict.fromkeys(l["svc"] for l in links)), "canHide": hide, "mentions": talk, "note": "Your Hush chats are not here. Channel comments are answered in that app."}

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

class ReplyIn(BaseModel): svc: Svc; acc: str = Field("", pattern=ACC); kind: Literal["comment", "message"]; id: str = Field(pattern=r"^[A-Za-z0-9_.\-]{1,120}$"); text: str = Field(min_length=1, max_length=1000)

@router.post("/me/cross/inbox/reply")
def answer(b: ReplyIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    _need(db, u, b.svc, INBOX); _need_acc(db, u, b.acc); v = _link(db, u.id, b.svc, b.acc)
    if b.svc == "telegram": raise HTTPException(409, "Answer this one in that app")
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
