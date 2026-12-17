"""Growth Suite 08 and 09 (owner's yes 16 Dec; extends ad_tools, ad_review, biz_plan). Both OFF, nothing is sent or published from here.

bizWeek      GET /business/week?from=ms       one week of a business on one page: planned posts, ads, message plans, booked banners and checked festivals, each with who must still say yes.
adPreCheck   GET /business/campaigns/{id}/check     before sending an ad: words that need a proof, easy reading, picture that fits, link that answers. Advice, with what staff would refuse;
             it stops nobody and decides nothing (the review stays with people)."""
import datetime as dt, os, re
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import current_user

for _k, _n in (("bizWeek", []), ("adPreCheck", [])): BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop3", "normal", _n)
router = APIRouter(tags=["ads"])
DAY = 86_400_000; IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
LOOPVIB, PERSON, YOU = "LoopVib", "second", "you"      # who must still say yes


def _seat(db: Session, u: M.User, key: str) -> A.Advertiser:
    from .realtime import feature
    from .routes_advertisers import my_adv
    if feature(db, u, key) is not True: raise HTTPException(404, "Not available")
    return my_adv(db, u)

def week_start(ms: int) -> int:
    d = dt.datetime.fromtimestamp(ms / 1000, IST); return int((d.replace(hour=0, minute=0, second=0, microsecond=0) - dt.timedelta(days=d.weekday())).timestamp() * 1000)

@router.get("/business/week")
def week(at: int | None = Query(None, alias="from", ge=0, le=4_102_444_800_000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .routes_archive import ARCHIVED
    a = _seat(db, u, "bizWeek"); start = week_start(at or M.now_ms()); end = start + 7 * DAY; out = []; me = u.id == a.owner_id
    add = lambda kind, i, title, frm, until, state, waits, route, params: out.append({"kind": kind, "id": i, "title": (title or "")[:80], "at": frm, "until": until, "state": state, "waits": waits, "route": route, "params": params})      # noqa: E731
    if me:      # a planned post is seen by its writer only
        for p in db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden.is_(False), M.Post.publish_at.is_not(None), M.Post.publish_at != ARCHIVED, M.Post.publish_at >= start, M.Post.publish_at < end).order_by(M.Post.publish_at).limit(100)):
            add("post", p.id, p.text, p.publish_at, None, "planned", None, "Scheduled", {})
    for c in db.scalars(select(A.Campaign).where(A.Campaign.advertiser_id == a.id, A.Campaign.start_at < end, A.Campaign.end_at >= start, A.Campaign.status.in_(("draft", "changes", "pending", "approved", "active", "paused"))).order_by(A.Campaign.start_at).limit(100)):
        add("ad", c.id, c.name, c.start_at, c.end_at, c.status, {"pending": LOOPVIB, "draft": YOU, "changes": YOU}.get(c.status), "BusinessCampaign", {"id": c.id})
    own = db.get(M.User, a.owner_id)
    if own and feature(db, own, "bizMessagePlan") and feature(db, u, "bizMessagePlan"):
        from . import biz_plan as P
        try: P._seat(db, u); rows = P._rows(db, own.id)
        except HTTPException: rows = []      # their role doesn't write to customers
        for r in rows:
            v = r.value; t = v.get("sentAt") or v.get("at")
            if v["state"] in ("draft", "asked", "yes", "sending", "sent") and t and start <= t < end: add("message", r.key.split(":")[1], v["name"], t, None, v["state"], (PERSON if P._others(db, own, v["askedBy"]) else LOOPVIB) if v["state"] == "asked" else YOU if v["state"] == "draft" else None, "MessagePlans", {})
    if me:
        from . import models_shop as S
        for b in db.scalars(select(S.ShopBanner).where(S.ShopBanner.person_id == u.id, S.ShopBanner.from_at < end, S.ShopBanner.until_at > start, S.ShopBanner.state.in_(("paying", "waiting", "approved"))).order_by(S.ShopBanner.from_at).limit(50)):
            add("banner", b.id, (b.creative or {}).get("title"), b.from_at, b.until_at, b.state, {"waiting": LOOPVIB, "paying": YOU}.get(b.state), "ShopMyBanners", {"id": b.store_id})
    from .ad_tools import _checks, _key, _rows as days
    ok = _checks(db); fest = []
    for x in days(db):
        t = int(dt.datetime.fromisoformat(x["date"]).replace(tzinfo=IST).timestamp() * 1000)
        if start <= t < end and (c := ok.get(_key(x["date"], x["name"]))): fest.append({"name": x["name"], "at": t, "states": c["states"]})      # only dates a person of the staff checked
    return {"from": start, "until": end, "items": sorted(out, key=lambda x: (x["at"], x["kind"], x["id"])), "festivals": fest}


# ---------------------------------------------------------------- the writer's own check
SAY = {"blocked_term": "“{d}” is not allowed in an ad.", "claim_term": "“{d}” is read closely by our team. Say exactly what people get.", "shouting": "Mostly capital letters. Small letters are easier to read.", "gambling": "{d}", "restricted_category": "{d}",
       "insecure_url": "The link must start with https://", "blocked_domain": "Links to {d} are not allowed.", "media_not_clean": "The picture is still being checked."}
SHAPE = {"blink": (0.5, 0.65), "flick": (0.5, 0.65), "banner_ad": (1.7, 7)}; USUAL = (0.75, 2.0); SMALL = 600      # width to height

def words(title: str, body: str) -> list[tuple[str, str]]:
    from .shop_banners import CLAIM
    t = f"{title}. {body}".strip(" ."); out = [("stop", f"“{w}” needs a proof. Without one our team says no.") for w in list(dict.fromkeys(m[0] for m in CLAIM.finditer(t)))[:3]]
    if any(len(s.split()) > 25 for s in re.split(r"[.!?\n।]+", t)): out.append(("look", "One sentence is very long. Two short ones are easier to read."))
    if re.search(r"([!?])\1{1,}", t): out.append(("look", "One ! or ? is enough."))
    if len(re.findall(r"[\U0001F300-\U0001FAFF☀-➿]", t)) > 4: out.append(("look", "Many small pictures in the text make it hard to read."))
    return out

def picture(db: Session, mid: str, fmt: str) -> list[tuple[str, str]]:
    from PIL import Image
    from .render import media_dir
    f = db.get(M.MediaFile, mid.split("/")[-1].split(".")[0])
    if not f or f.kind != "image": return []
    from .routes_ad_creatives import media_url
    try:
        with Image.open(os.path.join(media_dir(), media_url(f).split("/")[-1])) as im: w, h = im.size
    except Exception: return []      # kept elsewhere: nothing is said rather than something wrong
    lo, hi = SHAPE.get(fmt, USUAL); out = [("look", f"The picture is small ({w} x {h}). It will look soft on big phones.")] if w < SMALL else []
    if not lo <= w / h <= hi: out.append(("look", "The picture is " + ("very tall" if w / h < lo else "very wide") + " for this place. Its edges will be cut."))
    return out

def link(db: Session, url: str) -> list[tuple[str, str]]:
    from . import link_preview as LP
    from .ad_link_recheck import problem_of
    from .routes_ad_creatives import safety_settings
    if not url.startswith("http"): return []
    if p := problem_of(url, safety_settings(db)["blockedDomains"]): return [("stop", p)]
    try: LP.fetch(db, url); return []
    except LP.Gone: return [("stop", "The page behind the link isn't there.")]
    except HTTPException: return [("look", "The page behind the link didn't answer. Open it yourself once.")]

@router.get("/business/campaigns/{cid}/check")
def check(cid: str, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    from . import routes_ad_creatives as RC
    a = _seat(db, u, "adPreCheck"); c = db.get(A.Campaign, cid)
    if not c or c.advertiser_id != a.id: raise HTTPException(404, "Campaign not found")
    parts = list(db.scalars(select(RC.AdCreative).where(RC.AdCreative.campaign_id == c.id, RC.AdCreative.status != "rejected").limit(20))); own = c.creative or {}; got: dict[str, list] = {"words": [], "picture": [], "link": []}; urls = {str(own.get("url") or "")}
    for p in parts:
        got["words"] += words(p.title, p.body); urls |= {p.url, *[str((m or {}).get("url") or "") for m in p.media or []]}
        for f in RC.check(db, p, c):
            k = "link" if f["code"] in ("insecure_url", "blocked_domain") else "picture" if f["code"] == "media_not_clean" else "words"; got[k].append(("stop" if f["level"] == "block" else "look", SAY.get(f["code"], "{d}").format(d=f["detail"])))
        for m in p.media or []: got["picture"] += picture(db, str((m or {}).get("mediaId") or ""), p.format)
    if own.get("title") or own.get("body"): got["words"] += words(str(own.get("title") or ""), str(own.get("body") or ""))
    if own.get("mediaUrl"): got["picture"] += picture(db, str(own["mediaUrl"]), "image")
    if c.post_id and (post := db.get(M.Post, c.post_id)):
        got["words"] += words("", post.text or "")
        if any(isinstance(m, dict) and m.get("url") and not m.get("alt") for m in post.media or []) and _alts(db, u): got["picture"].append(("look", "Say in a few words what the picture shows, for people who can't see it."))
    for x in sorted(filter(None, urls))[:3]: got["link"] += link(db, x)
    return {"items": [{"key": k, "level": "stop" if any(l == "stop" for l, _ in v) else "look" if v else "ok", "say": list(dict.fromkeys(s for _, s in v))} for k, v in got.items()], "note": "This is advice. Our team still looks at every ad."}

def _alts(db: Session, u: M.User) -> bool:
    from .routes_schedule import alts_on
    return alts_on(db, u)
