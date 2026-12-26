"""The website page of a business (module 58, 17 Dec 2026), on top of business_site.py. Switch features.bizWebPage (OFF); publicSite.business stays the master.
One page per business: its own address word, title, short text for search, words, share picture with its text, contact line, shown in search yes/no.
A change is a draft first. "Send" gives it to the staff; only what they said yes to is public, at once or at the chosen time. The page that is
public stays as it is while a new draft waits. The last five public versions are kept and can be taken back into the draft.

  GET    /org/web-page               draft, state, public version, older versions, visits a day
  PUT    /org/web-page               save the draft
  POST   /org/web-page/send          to the staff, with publishAt (optional)
  DELETE /org/web-page/send          take it back
  POST   /org/web-page/again/{n}     an older version into the draft
  GET    /admin/business-pages       waiting first        (content)
  POST   /admin/business-pages/{oid} {yes, reason}        (content)
  POST   /admin/business-pages/{oid}/stop {reason}        (content)  takes the public page away; the business hears why and may send a new one
KV, no migration: biz_web/<org> = {owner, draft, state, reason, publishAt, live, next, old}; biz_word/<word> = {org}; biz_visits/<org>:<day> = {n}.
Visits are a number for a day: no person, no address, no tracker."""
import re
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .config_resolver import BASE, resolve
from .db import get_db
from .feature_registry import META
from .kvutil import insert_once, kv_lock
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("bizWebPage", False); META["bizWebPage"] = ("business", "vibeloop10", "normal", ["publicSite.business"])
router = APIRouter(tags=["business"])
NS, WORD, VISITS, OLD, DAY = "biz_web", "biz_word", "biz_visits", 5, 86_400_000
IST = timezone(timedelta(hours=5, minutes=30)); KEEP_DAYS = 90
from .web_views import BOT as BOTS  # noqa: E402
TAKEN = {"admin", "api", "app", "help", "loopvib", "vibeloop", "support", "login", "pay", "payment", "raji", "hush", "glow", "legal", "privacy", "terms", "official", "police", "government", "bank"}


def on(db: Session, u: M.User | None = None) -> bool:
    f = resolve(db, None)["features"]
    if f.get("publicSite.business") is not True or f.get("bizWebPage") is not True: return False
    if u is None: return True
    from .realtime import feature
    return feature(db, u, "bizWebPage")


def _today() -> str: return datetime.now(IST).strftime("%Y-%m-%d")


class Part(BaseModel): title: str = Field(min_length=1, max_length=70); text: str = Field(min_length=1, max_length=600)

class PageIn(BaseModel):
    word: str = Field(default="", max_length=40); title: str = Field(default="", max_length=70); desc: str = Field(default="", max_length=160)
    about: str = Field(default="", max_length=600); image: str | None = Field(default=None, max_length=200); imageText: str = Field(default="", max_length=120)
    contact: str = Field(default="", max_length=80); search: bool = True
    parts: list[Part] = Field(default_factory=list, max_length=8)      # products, services, offers, opening hours: each a title and some words


class SendIn(BaseModel): publishAt: int | None = None
class StopIn(BaseModel): reason: str = Field(min_length=5, max_length=300)
class AnswerIn(BaseModel): yes: bool; reason: str = Field(default="", max_length=300)


def _turn(v: dict) -> dict:
    """A version whose time has come is the public one, whenever somebody asks: no job, no minute lost."""
    if (n := v.get("next")) and n["at"] <= M.now_ms():
        v = {**v, "next": None, "live": n["page"], "old": ([{"page": v["live"], "until": n["at"]}] if v.get("live") else []) + (v.get("old") or [])}; v["old"] = v["old"][:OLD]
    return v


def _row(db: Session, oid: str) -> dict:
    r = db.get(M.KV, (NS, oid)); return _turn(dict(r.value) if r and isinstance(r.value, dict) else {})


def public(db: Session, key: str) -> tuple[str, dict | None]:
    """(business id, its public version) for an address: its own word, or its id."""
    if re.fullmatch(r"[a-z0-9][a-z0-9-]{2,39}", key) and (w := db.get(M.KV, (WORD, key))): key = (w.value or {}).get("org", key)
    return key, _row(db, key).get("live")


def seen(db: Session, oid: str, req: Request) -> None:
    if BOTS.search(req.headers.get("user-agent") or "bot"): return
    r = kv_lock(db, VISITS, f"{oid}:{_today()}", {"n": 0})
    r.value = {"n": int((r.value or {}).get("n", 0)) + 1, "owner": (r.value or {}).get("owner") or (db.get(M.KV, (NS, oid)).value or {}).get("owner")}; db.commit()


def sweep(db: Session) -> int:
    """Hourly with business_site.sweep: the numbers of a day go after 90 days."""
    old = (datetime.now(IST) - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
    rows = [k for k in db.scalars(select(M.KV.key).where(M.KV.ns == VISITS)) if k.rsplit(":", 1)[-1] < old]
    for i in range(0, len(rows), 500): db.execute(delete(M.KV).where(M.KV.ns == VISITS, M.KV.key.in_(rows[i:i + 500])).execution_options(synchronize_session=False))
    db.commit(); return len(rows)


def listed(db: Session) -> list[tuple[str, int | None]]:
    """For the sitemap: the address of every business page that may be found, with the time it last changed."""
    if not on(db): return []
    from . import business_site as B
    shown = {r.key for r in db.scalars(select(M.KV).where(M.KV.ns == B.NS)) if (r.value or {}).get("on")}
    ok = set(db.scalars(B.businesses("").with_only_columns(A.Advertiser.id))) & shown
    out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS).order_by(M.KV.key).limit(20_000)):
        p = _turn(dict(r.value or {})).get("live")
        if r.key in ok and p and p.get("search"): out.append((f"/b/{p.get('word') or r.key}", p.get("at")))
    return out


def _mine(db: Session, u: M.User, write: bool = False) -> A.Advertiser:
    from .routes_org import _need, my_org
    if not on(db, u): raise HTTPException(404, "Not available")
    adv, _, role = my_org(db, u, write=write); _need(role)
    if write:
        from .routes_trust import assert_not_restricted
        assert_not_restricted(u)
    return adv


def _json(db: Session, adv: A.Advertiser, raji: bool = False) -> dict:
    from . import business_site as B
    v = _row(db, adv.id); days = {k.rsplit(":", 1)[-1]: int((x or {}).get("n", 0)) for k, x in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == VISITS, M.KV.key.startswith(adv.id + ":", autoescape=True)))}
    last = [(datetime.now(IST) - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(27, -1, -1)]
    live = v.get("live"); about = B.mine(db, adv.id)
    return {"raji": raji, "name": adv.business_name, "shown": about["on"], "state": v.get("state") or ("live" if live else "empty"), "reason": v.get("reason"), "publishAt": v.get("publishAt"),
            "draft": v.get("draft") or live or PageIn(about=about["about"]).model_dump(), "live": live, "next": v.get("next"), "path": f"/b/{(live or {}).get('word') or adv.id}",
            "ads": [{"name": c.name, "path": f"/b/{(live or {}).get('word') or adv.id}/ad/{c.id}"} for c in B.ad_pages(db, adv.id, M.now_ms())] if live and about["on"] else [],      # a page for each running campaign
            "old": [{"n": i, "until": x["until"], "title": x["page"].get("title") or adv.business_name} for i, x in enumerate(v.get("old") or [])],
            "visits": [{"day": d, "n": days.get(d, 0)} for d in last]}


def _checked(db: Session, u: M.User, adv: A.Advertiser, b: PageIn) -> dict:
    from .job_board import _clean
    p = {k: (" ".join(v.split()) if isinstance(v, str) and k != "about" else v.strip() if isinstance(v, str) else v) for k, v in b.model_dump().items()}
    p["word"] = p["word"].lower()
    if p["word"]:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,39}", p["word"]) or p["word"].endswith("-"): raise HTTPException(422, "The address word has 3 to 40 small letters, digits or dashes")
        if p["word"] in TAKEN or re.match(r"(loopvib|vibeloop)", p["word"]): raise HTTPException(409, "This address word can't be used")
        w = db.get(M.KV, (WORD, p["word"]))
        if w and (w.value or {}).get("org") != adv.id: raise HTTPException(409, "Another business has this address word")
    p["parts"] = [{"title": " ".join(x["title"].split()), "text": x["text"].strip()} for x in p["parts"]]
    if any(not x["title"] or not x["text"] for x in p["parts"]): raise HTTPException(422, "Every part needs a title and some words")
    _clean(p["title"], p["desc"], p["about"], p["imageText"], *[t for x in p["parts"] for t in (x["title"], x["text"])])
    if p["contact"]:
        digits = re.sub(r"[\s()-]", "", p["contact"])
        if not re.fullmatch(r"(\+91|0)?[1-9]\d{9}", digits) and not re.fullmatch(r"[^@\s]{1,60}@[^@\s.]+(\.[^@\s.]+)+", p["contact"]): raise HTTPException(422, "Contact is one phone number or one e-mail address")
    if p["image"]:
        f = db.get(M.MediaFile, p["image"].split("/")[-1].split(".")[0]) if re.match(r"^/media/[\w.-]+$", p["image"]) else None
        was = {x.get("image") for x in (_row(db, adv.id).get("live"), _row(db, adv.id).get("draft")) if x}
        if not f or f.kind != "image" or (f.owner_id != u.id and p["image"] not in was): raise HTTPException(400, "Use a picture you uploaded")
        if not p["imageText"]: raise HTTPException(422, "Say in a few words what the picture shows, for people who can't see it")
    return p


@router.get("/org/web-page")
def get_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _json(db, _mine(db, u), raji_on(db, u))


class WordsIn(BaseModel): what: str = Field(pattern="^(title|desc|about|part)$"); points: str = Field(min_length=8, max_length=600); lang: str | None = Field(default=None, max_length=10)
BASE["features"].setdefault("rajiSiteWords", False); META["rajiSiteWords"] = ("business", "vibeloop15", "low", ["rji", "bizWebPage"])
MOST = {"title": ("title", 70), "desc": ("description", 160), "about": ("description", 600), "part": ("promo", 600)}

def raji_on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    from .rji_ai import on_for
    return on_for(db, u) and feature(db, u, "rajiSiteWords") is True

@router.post("/org/web-page/words")
def words(b: WordsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """RAJI's first draft for one box of the page, from the owner's own points. Nothing is saved: they put it in, and our team checks the page as before."""
    adv = _mine(db, u, True)
    if not raji_on(db, u): raise HTTPException(404, "Not available")
    from .assistant import mask
    from .raji_mind_words import mine, tr
    from .rji_ai import gate
    from .rji_biz import keeps_to_facts
    from .rji_content import _lang_for, draft
    g = gate(db, u, "chat"); points, secret = mask(" ".join(b.points.split())); kind, most = MOST[b.what]
    if secret: raise HTTPException(422, "Leave out passwords, codes and card numbers")
    d = draft(db, u, g["tier"], kind, f"{adv.business_name}: {points}", _lang_for(db, u, points, b.lang)); own = d["source"] != "rules" and keeps_to_facts(d["text"], points + adv.business_name)
    text = d["text"] if own else points if b.what != "title" else " ".join(points.split()[:8]); db.commit()
    return {"text": text if len(text) <= most else text[:most].rsplit(" ", 1)[0].rstrip(" ,;"), "source": d["source"] if own else "rules", "note": tr(mine(db, u), "A draft by RAJI. Check every word." if own else "RAJI can't write more right now. These are your own words, cut to fit.")}

def _change(db: Session, adv: A.Advertiser, **new) -> None:
    r = kv_lock(db, NS, adv.id); r.value = {**_turn(dict(r.value or {})), "owner": adv.owner_id, **new}


@router.put("/org/web-page")
def save(b: PageIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _mine(db, u, True); p = _checked(db, u, adv, b)
    if _row(db, adv.id).get("state") == "waiting": raise HTTPException(409, "This page is being checked. Take it back first, then change it")
    _change(db, adv, draft=p, state="draft", reason=None); db.commit(); return _json(db, adv)


@router.post("/org/web-page/send")
def send(b: SendIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import business_site as B
    adv = _mine(db, u, True); v = _row(db, adv.id)
    if v.get("state") == "waiting": return _json(db, adv)
    if not v.get("draft") or v.get("state") != "draft": raise HTTPException(409, "Save your page first")
    if not db.execute(B.businesses(u.id).where(A.Advertiser.id == adv.id)).first(): raise HTTPException(409, "Only a verified business can show a public page. Get verified first, under Trustcheck.")
    now = M.now_ms()
    if b.publishAt is not None and not now - 60_000 <= b.publishAt <= now + 90 * DAY: raise HTTPException(400, "Pick a time in the next 90 days")
    p = _checked(db, u, adv, PageIn(**v["draft"]))      # asked again: the word may have gone to somebody else since
    if p["word"] and not insert_once(db, M.KV, ns=WORD, key=p["word"], value={"org": adv.id, "owner": adv.owner_id}) and (db.get(M.KV, (WORD, p["word"]), populate_existing=True).value or {}).get("org") != adv.id:
        raise HTTPException(409, "Another business has this address word")
    _change(db, adv, state="waiting", sentAt=now, sentBy=u.id, publishAt=b.publishAt, reason=None); audit(db, u.handle, "org.web_page_sent", adv.id); db.commit(); return _json(db, adv)


def _free_words(db: Session, oid: str) -> None:
    """Words this business no longer uses in its draft, its public page or the next one are free for others."""
    v = _row(db, oid); use = {(x or {}).get("word") for x in (v.get("live"), v.get("draft"), (v.get("next") or {}).get("page"))}
    for r in db.scalars(select(M.KV).where(M.KV.ns == WORD, M.KV.value["org"].as_string() == oid)):
        if r.key not in use: db.delete(r)


@router.delete("/org/web-page/send")
def take_back(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _mine(db, u, True); v = _row(db, adv.id)
    if v.get("state") == "waiting": _change(db, adv, state="draft")
    elif v.get("next"): _change(db, adv, next=None, state="draft")      # said yes to, its time not come
    db.commit(); return _json(db, adv)


@router.post("/org/web-page/again/{n}")
def again(n: int, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _mine(db, u, True); v = _row(db, adv.id); old = v.get("old") or []
    if v.get("state") == "waiting": raise HTTPException(409, "This page is being checked. Take it back first, then change it")
    if not 0 <= n < len(old): raise HTTPException(404, "No such version")
    _change(db, adv, draft=old[n]["page"], state="draft", reason=None); db.commit(); return _json(db, adv)


# ---------------- staff
@router.get("/admin/business-pages")
def waiting(state: str = Query("waiting", pattern="^(waiting|live|refused)$"), a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    rows = [(r.key, _turn(dict(r.value or {}))) for r in db.scalars(select(M.KV).where(M.KV.ns == NS).limit(20_000))]
    rows = sorted(((k, v) for k, v in rows if v.get("state") == state), key=lambda x: x[1].get("sentAt") or 0)[:200]
    names = dict(db.execute(select(A.Advertiser.id, A.Advertiser.business_name).where(A.Advertiser.id.in_([k for k, _ in rows]))).all())
    return {"on": on(db), "items": [{"id": k, "name": names.get(k, ""), "page": v.get("draft") if state != "live" else v.get("live"), "live": v.get("live"), "sentAt": v.get("sentAt"), "publishAt": v.get("publishAt"), "reason": v.get("reason")} for k, v in rows]}


@router.post("/admin/business-pages/{oid}")
def answer(oid: str, b: AnswerIn, a: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, oid); v = _turn(dict(r.value or {})); adv = db.get(A.Advertiser, oid)
    if not adv or v.get("state") != "waiting": db.rollback(); raise HTTPException(409, "This page isn't waiting any more")
    if v.get("sentBy") == a.id or adv.owner_id == a.id: db.rollback(); raise HTTPException(403, "Somebody else has to check your own page")
    if not b.yes and len(b.reason.strip()) < 5: db.rollback(); raise HTTPException(422, "Say in a few words what has to change")
    now = M.now_ms()
    if b.yes:
        page = {**v["draft"], "at": max(now, v.get("publishAt") or 0)}
        if page.get("image"):
            from .routes_media import mark_public
            f = db.get(M.MediaFile, page["image"].split("/")[-1].split(".")[0])
            if f and (o := db.get(M.User, f.owner_id)): mark_public(db, page["image"], o)
        v = _turn({**v, "state": "live", "reason": None, "next": {"page": page, "at": page["at"]}})
    else: v = {**v, "state": "refused", "reason": b.reason.strip()}
    r.value = v; db.flush()
    if b.yes: _free_words(db, oid)
    title, body = ("Your website page was checked", "It is ready." if b.yes else "Please change: " + b.reason.strip())
    db.add(M.Notice(user_id=adv.owner_id, kind="system", title=title, body=body)); audit(db, a.handle, "business_page." + ("yes" if b.yes else "no"), oid); db.commit(); return {"ok": True, "state": v["state"]}


@router.post("/admin/business-pages/{oid}/stop")
def stop(oid: str, b: StopIn, a: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    """Away from the website at once, with what was going to be public next and the older versions. The draft stays: they can put it right and send it again."""
    r = kv_lock(db, NS, oid); v = _turn(dict(r.value or {})); adv = db.get(A.Advertiser, oid)
    if not adv or not (v.get("live") or v.get("next")): db.rollback(); raise HTTPException(409, "This page isn't public")
    if adv.owner_id == a.id: db.rollback(); raise HTTPException(403, "Somebody else has to decide about your own page")
    gone = [p for p in (v.get("live"), (v.get("next") or {}).get("page")) if p]
    r.value = {**v, "draft": v.get("draft") or gone[0], "live": None, "next": None, "old": [], "state": "refused", "reason": b.reason.strip()}
    if k := db.get(M.KV, ("biz_page", oid)): k.value = {**k.value, "on": False}      # the page is not shown until they switch it on again
    db.flush(); _free_words(db, oid)
    from .business_page import _shown
    from .media_scope import _used_elsewhere
    for url in {p["image"] for p in gone if p.get("image")}:
        f = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
        if f and not db.scalar(select(M.MediaUse.media_id).where(M.MediaUse.media_id == f.id).limit(1)) and not _used_elsewhere(db, f.id) and not _shown(db, oid, f.id): f.public = False
    db.add(M.Notice(user_id=adv.owner_id, kind="system", title="Your website page was taken down", body=b.reason.strip())); audit(db, a.handle, "business_page.stop", f"{oid} {b.reason.strip()[:120]}"); db.commit(); return {"ok": True}


def file_ok(db: Session, oid: str, f: M.MediaFile, name: str) -> bool:
    """For the staff who check a page: the picture of the draft, or of the public page (media_cases.py)."""
    v = _row(db, oid); return any((p or {}).get("image", "") and p["image"].split("?")[0] == f"/media/{name}" for p in (v.get("draft"), v.get("live"), (v.get("next") or {}).get("page")))
