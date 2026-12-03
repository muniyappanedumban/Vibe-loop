"""LifeReel: your VibeLoop story so far. Personal history and stats across Glow and Hush, shareable as a card or a
designed PDF.

Private by default: only the owner can see their LifeReel. Sharing makes a SNAPSHOT that holds only the sections the
owner picked (Hush is off unless chosen). It contains counts, never message text, and never another person's private
content. Snapshots are stored in KV ns "lifereel", expire after 90 days, and can be deleted at any time.

  GET    /me/lifereel?period=all|year|month          live numbers (owner only)
  GET    /me/lifereel.pdf?period=…                   designed PDF of the live numbers
  POST   /me/lifereel/share {period, sections[], audience: friends|link}   → {id, url}
  GET    /me/lifereel/shares · DELETE /me/lifereel/shares/{id}
  GET    /lifereel/{id} · /lifereel/{id}.pdf         snapshot (owner; friends if audience=friends; any signed-in user
                                                     with the link if audience=link)
  POST   /me/lifereel/shares/{id}/send {convId, note?}  drop the snapshot card into a Hush chat
Switch: features.lifeReel (default on).
"""
import io, secrets, time
from collections import Counter
from datetime import datetime, timezone, timedelta
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter()
IST = timezone(timedelta(hours=5, minutes=30))
SECTIONS = ("glow", "moods", "places", "friends", "hush", "creator", "bucket")
SHARE_TTL_MS = 90 * 86_400_000
CREDIT = "Crafted in Dharmapuri, Tamil Nadu"   # R111: no company name


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "lifeReel"): raise HTTPException(403, "LifeReel is switched off")


def _since(period: str) -> int:
    now = datetime.now(IST)
    if period == "month": return int(now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
    if period == "year": return int(now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
    return 0


def _month(ms: int) -> str: return datetime.fromtimestamp(ms / 1000, IST).strftime("%Y-%m")


def build(db: Session, u: M.User, period: str) -> dict:
    s = _since(period); now = M.now_ms()
    posts = db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.at >= s)).all()  # noqa: E712
    pids = [p.id for p in posts] or [""]
    reacts = db.execute(select(M.PostReaction.key, func.count()).where(M.PostReaction.post_id.in_(pids), M.PostReaction.user_id != u.id).group_by(M.PostReaction.key)).all()
    by_post = dict(db.execute(select(M.PostReaction.post_id, func.count()).where(M.PostReaction.post_id.in_(pids)).group_by(M.PostReaction.post_id)).all())
    comments_in = db.scalar(select(func.count()).select_from(M.Comment).where(M.Comment.post_id.in_(pids), M.Comment.by != u.id, M.Comment.held == False)) or 0  # noqa: E712
    comments_out = db.scalar(select(func.count()).select_from(M.Comment).where(M.Comment.by == u.id, M.Comment.at >= s)) or 0
    top = max(posts, key=lambda p: (by_post.get(p.id, 0), p.views), default=None)
    months = Counter(_month(p.at) for p in posts)
    tags = Counter(t.lower() for p in posts for t in (p.tags or []))
    places = Counter(p.place for p in posts if p.place)
    moods_posted = Counter(p.mood for p in posts if p.mood)
    blinks = db.scalar(select(func.count()).select_from(M.Spark).where(M.Spark.author_id == u.id, M.Spark.at >= s)) or 0
    statuses = db.scalars(select(M.Status).where(M.Status.user_id == u.id, M.Status.at >= s)).all()
    followers = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == u.id, M.Edge.at >= s)) or 0
    following = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.user_id == u.id, M.Edge.at >= s)) or 0
    from .v2common import friends_of
    friends = db.execute(select(M.Friend, M.User).join(M.User, M.User.id == M.Friend.friend_id).where(M.Friend.user_id == u.id, M.Friend.friend_id.in_(friends_of(db, u.id)), M.Friend.since >= s).order_by(M.Friend.since.desc())).all()
    flame = max((f.flame or 0 for f, _ in friends), default=0)
    msgs = db.scalar(select(func.count()).select_from(M.ChatMsg).where(M.ChatMsg.sender == u.id, M.ChatMsg.at >= s, M.ChatMsg.at <= M.now_ms())) or 0
    calls = db.scalars(select(M.Call).where(or_(M.Call.caller_id == u.id, M.Call.callee_id == u.id), M.Call.started_at >= s)).all()
    call_min = round(sum(((c.ended_at or c.answered_at or 0) - (c.answered_at or 0)) for c in calls if c.answered_at and c.ended_at) / 60000)
    days = max(1, (now - (u.created_at or now)) // 86_400_000)
    reactions_total = sum(n for _, n in reacts)
    return {
        "period": period, "from": s or (u.created_at or 0), "to": now, "generatedAt": now,
        "you": {"name": u.name, "handle": u.handle, "hue": u.hue, "memberDays": int(days), "since": u.created_at},
        "glow": {"drops": len(posts), "videos": sum(1 for p in posts if p.media_kind == "video"), "views": sum(p.views or 0 for p in posts),
                 "reactions": reactions_total, "topReaction": max(reacts, key=lambda r: r[1])[0] if reacts else None,
                 "commentsReceived": comments_in, "commentsWritten": comments_out, "shares": sum(p.shares or 0 for p in posts), "blinks": blinks,
                 "followersGained": followers, "followed": following,
                 "byMonth": [{"month": m, "drops": n} for m, n in sorted(months.items())][-12:],
                 "topTags": [t for t, _ in tags.most_common(5)],
                 "topDrop": {"id": top.id, "text": (top.text or "")[:140], "reactions": by_post.get(top.id, 0), "at": top.at} if top else None,
                 "busiestMonth": months.most_common(1)[0][0] if months else None},
        "moods": {"shared": len(statuses), "topPostMood": moods_posted.most_common(1)[0][0] if moods_posted else None},
        "places": {"count": len(places), "top": [p for p, _ in places.most_common(5)]},
        "friends": {"new": len(friends), "newest": [{"name": x.name, "handle": x.handle, "hue": x.hue} for _, x in friends[:5]], "bestFlame": flame},
        "hush": {"messagesSent": msgs, "calls": len(calls), "callMinutes": call_min},
        "creator": {"giftsReceived": db.scalar(select(func.count()).select_from(M.Notice).where(M.Notice.user_id == u.id, M.Notice.kind == "gift", M.Notice.at >= s)) or 0},
        "bucket": _bucket(db, u, s),
        "credit": CREDIT,
    }


def _bucket(db: Session, u: M.User, since: int) -> dict:
    """Bucket Board (add-on B11) in the LifeReel: goals set, goals ticked off, the latest ones done. Empty when the add-on table is absent."""
    try:
        from .addons.routes_addons_b11 import B11BucketItem as B
        items = db.scalars(select(B).where(B.user_id == u.id)).all()
    except Exception:
        db.rollback(); return {"total": 0, "done": 0, "doneInPeriod": 0, "recentDone": []}
    done = sorted((i for i in items if i.done_at), key=lambda i: i.done_at, reverse=True)
    return {"total": len(items), "done": len(done), "doneInPeriod": sum(1 for i in done if i.done_at >= since),
            "recentDone": [{"text": i.text, "at": i.done_at} for i in done[:5]]}


@router.get("/me/lifereel")
def mine(period: Literal["all", "year", "month"] = "all", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); return build(db, u, period)


# ---------------------------------------------------------------- PDF
def pdf(d: dict, sections: tuple = SECTIONS) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from reportlab.lib.colors import HexColor, white
    W, H = A4; buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=A4)
    navy, ink, soft, line, glow, teal, green = (HexColor(x) for x in ("#1B2A7A", "#0E1838", "#69718C", "#E2E6F0", "#C13CA8", "#0E8C8C", "#0E7A4F"))
    you = d["you"]; per = {"all": "All time", "year": "This year", "month": "This month"}[d["period"]]
    c.setTitle(f"LifeReel · {you['name']}"); c.setAuthor("VibeLoop"); c.setSubject(CREDIT)
    # cover band
    c.setFillColor(navy); c.rect(0, H - 220, W, 220, stroke=0, fill=1)
    c.setFillColor(glow); c.circle(W - 70, H - 60, 90, stroke=0, fill=1); c.setFillColor(teal); c.circle(W - 150, H - 170, 55, stroke=0, fill=1)
    c.setFillColor(white); c.setFont("Helvetica-Bold", 34); c.drawString(40, H - 90, "LifeReel")
    c.setFont("Helvetica", 14); c.drawString(40, H - 116, "your story on VibeLoop")
    c.setFont("Helvetica-Bold", 20); c.drawString(40, H - 165, you["name"][:40])
    c.setFont("Helvetica", 12); c.drawString(40, H - 185, f"{you['handle']} · {per} · {you['memberDays']} days on VibeLoop")
    y = H - 260

    def card(x, y, w, label, value, color):
        c.setFillColor(HexColor("#F3F4F8")); c.roundRect(x, y - 62, w, 62, 12, stroke=0, fill=1)
        c.setFillColor(color); c.setFont("Helvetica-Bold", 22); c.drawString(x + 14, y - 32, str(value))
        c.setFillColor(soft); c.setFont("Helvetica", 9.5); c.drawString(x + 14, y - 50, label)

    def heading(t, y, color=ink):
        c.setFillColor(color); c.setFont("Helvetica-Bold", 15); c.drawString(40, y, t); return y - 14

    def need(y, h):
        if y - h < 70:
            footer(); c.showPage(); return H - 60
        return y

    def footer():
        c.setFillColor(soft); c.setFont("Helvetica", 8.5)
        c.drawString(40, 34, CREDIT); c.drawRightString(W - 40, 34, datetime.fromtimestamp(d["generatedAt"] / 1000, IST).strftime("Made %d %b %Y, %H:%M IST"))

    g = d["glow"]; cw = (W - 80 - 3 * 12) / 4
    if "glow" in sections:
        y = heading("Glow", y, glow)
        for i, (lab, v) in enumerate([("Drops", g["drops"]), ("Reactions", g["reactions"]), ("Comments received", g["commentsReceived"]), ("Views", g["views"])]):
            card(40 + i * (cw + 12), y, cw, lab, v, navy)
        y -= 76
        for i, (lab, v) in enumerate([("Blinks", g["blinks"]), ("New followers", g["followersGained"]), ("Shares", g["shares"]), ("Comments written", g["commentsWritten"])]):
            card(40 + i * (cw + 12), y, cw, lab, v, navy)
        y -= 84
        if g["byMonth"]:
            y = need(y, 150); y = heading("Drops by month", y); top_n = max(m["drops"] for m in g["byMonth"]) or 1
            bw = min(36, (W - 80) / len(g["byMonth"]) - 8)
            for i, m in enumerate(g["byMonth"]):
                h = 90 * m["drops"] / top_n; x = 40 + i * (bw + 8)
                c.setFillColor(glow); c.roundRect(x, y - 110 + (90 - h), bw, max(h, 2), 4, stroke=0, fill=1)
                c.setFillColor(soft); c.setFont("Helvetica", 7.5); c.drawCentredString(x + bw / 2, y - 122, m["month"][2:])
                c.setFillColor(ink); c.drawCentredString(x + bw / 2, y - 112 + (90 - h) + max(h, 2) + 2, str(m["drops"]))
            y -= 140
        if g["topDrop"]:
            y = need(y, 70); y = heading("Your top Drop", y)
            c.setFillColor(ink); c.setFont("Helvetica-Oblique", 11); c.drawString(40, y - 6, f"“{g['topDrop']['text'][:95]}”")
            c.setFillColor(soft); c.setFont("Helvetica", 9.5); c.drawString(40, y - 22, f"{g['topDrop']['reactions']} reactions"); y -= 44
        if g["topTags"]:
            y = need(y, 40); c.setFillColor(ink); c.setFont("Helvetica-Bold", 11); c.drawString(40, y, "Top tags  "); c.setFont("Helvetica", 11)
            c.drawString(110, y, "  ".join("#" + t for t in g["topTags"])); y -= 26
    if "moods" in sections:
        y = need(y, 60); y = heading("Moods", y, teal)
        card(40, y, cw, "Moods shared", d["moods"]["shared"], teal); card(40 + cw + 12, y, cw * 2 + 12, "Most posted mood", d["moods"]["topPostMood"] or "—", teal); y -= 84
    if "places" in sections:
        y = need(y, 60); y = heading("Places", y, green)
        card(40, y, cw, "Places tagged", d["places"]["count"], green)
        c.setFillColor(ink); c.setFont("Helvetica", 10.5); c.drawString(40 + cw + 20, y - 30, ", ".join(d["places"]["top"])[:80] or "No places yet"); y -= 84
    if "friends" in sections:
        y = need(y, 60); y = heading("Friends", y, navy)
        card(40, y, cw, "New friends", d["friends"]["new"], navy); card(40 + cw + 12, y, cw, "Best flame (days)", d["friends"]["bestFlame"], navy)
        c.setFillColor(ink); c.setFont("Helvetica", 10.5); c.drawString(40 + 2 * (cw + 12) + 8, y - 30, ", ".join(f["name"] for f in d["friends"]["newest"])[:60]); y -= 84
    if "hush" in sections:
        y = need(y, 60); y = heading("Hush", y, teal); h = d["hush"]
        for i, (lab, v) in enumerate([("Messages sent", h["messagesSent"]), ("Calls", h["calls"]), ("Call minutes", h["callMinutes"])]):
            card(40 + i * (cw + 12), y, cw, lab, v, teal)
        y -= 84
    if "bucket" in sections and d.get("bucket"):
        y = need(y, 90); y = heading("Bucket list", y, green); b = d["bucket"]
        for i, (lab, v) in enumerate([("Goals", b["total"]), ("Done", b["done"]), ("Done this period", b["doneInPeriod"])]):
            card(40 + i * (cw + 12), y, cw, lab, v, green)
        y -= 76
        for it in b["recentDone"]:
            y = need(y, 18); c.setFillColor(ink); c.setFont("Helvetica", 10.5); c.drawString(48, y, "- " + it["text"][:90]); y -= 16
        y -= 10
    footer(); c.save(); return buf.getvalue()


def _pdf_response(data: dict, sections, name: str) -> Response:
    try: body = pdf(data, tuple(sections))
    except ImportError: raise HTTPException(503, "PDF export needs the reportlab package on the server")
    return Response(body, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}.pdf"', "Cache-Control": "private, no-store"})


@router.get("/me/lifereel.pdf")
def mine_pdf(period: Literal["all", "year", "month"] = "all", hush: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); secs = [x for x in SECTIONS if x != "hush" or hush]
    return _pdf_response(build(db, u, period), secs, f"LifeReel-{u.handle.lstrip('@')}-{period}")


# ---------------------------------------------------------------- sharing
class ShareIn(BaseModel):
    period: Literal["all", "year", "month"] = "all"
    sections: list[Literal["glow", "moods", "places", "friends", "hush", "creator", "bucket"]] = Field(default_factory=lambda: ["glow", "moods", "places", "friends"], min_length=1, max_length=7)
    audience: Literal["friends", "link"] = "friends"


def _snap(db: Session, sid: str) -> M.KV | None:
    k = db.get(M.KV, ("lifereel", sid))
    if not k or (k.value or {}).get("expiresAt", 0) < M.now_ms(): return None
    return k


def _filter(d: dict, sections: list) -> dict:
    keep = {"period", "from", "to", "generatedAt", "you", "credit"} | set(sections)
    return {k: v for k, v in d.items() if k in keep}


@router.post("/me/lifereel/share")
def share(b: ShareIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    mine_n = [k for k in db.scalars(select(M.KV).where(M.KV.ns == "lifereel")) if (k.value or {}).get("owner") == u.id]
    if len(mine_n) >= 20: raise HTTPException(409, "You have 20 shared LifeReels. Delete one first.")
    sid = "lr_" + secrets.token_urlsafe(12)
    data = _filter(build(db, u, b.period), list(b.sections))
    db.add(M.KV(ns="lifereel", key=sid, value={"owner": u.id, "audience": b.audience, "sections": list(b.sections), "data": data,
                                                "createdAt": M.now_ms(), "expiresAt": M.now_ms() + SHARE_TTL_MS}))
    db.commit(); return {"id": sid, "url": f"/lifereel/{sid}", "audience": b.audience, "expiresAt": M.now_ms() + SHARE_TTL_MS}


@router.get("/me/lifereel/shares")
def my_shares(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = [k for k in db.scalars(select(M.KV).where(M.KV.ns == "lifereel")) if (k.value or {}).get("owner") == u.id]
    return [{"id": k.key, "audience": k.value["audience"], "sections": k.value["sections"], "period": k.value["data"]["period"],
             "createdAt": k.value["createdAt"], "expiresAt": k.value["expiresAt"]} for k in sorted(rows, key=lambda k: -k.value["createdAt"])]


@router.delete("/me/lifereel/shares/{sid}")
def unshare(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    k = db.get(M.KV, ("lifereel", sid))
    if not k or (k.value or {}).get("owner") != u.id: raise HTTPException(404, "Not found")
    db.delete(k); db.commit(); return {"ok": True}


def _viewable(db: Session, sid: str, u: M.User) -> dict:
    from .first_release import no_lifereel
    if no_lifereel(): raise HTTPException(404, "This LifeReel isn't available")
    from .v2common import are_friends, blocked_between
    k = _snap(db, sid)
    if not k: raise HTTPException(404, "This LifeReel isn't available")
    v = k.value; owner = v["owner"]
    if owner != u.id:
        if blocked_between(db, owner, u.id): raise HTTPException(404, "This LifeReel isn't available")
        from .leaving import gone_for
        o = db.get(M.User, owner)
        if gone_for(None, o) and not (o and not o.suspended and are_friends(db, owner, u.id)): raise HTTPException(404, "This LifeReel isn't available")      # friends keep somebody who is leaving
        if v["audience"] == "friends" and not are_friends(db, owner, u.id): raise HTTPException(404, "This LifeReel isn't available")
    return v


@router.get("/lifereel/{sid}")
def view(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if sid.endswith(".pdf"): return view_pdf(sid[:-4], u, db)
    v = _viewable(db, sid, u); return {"id": sid, "sections": v["sections"], "audience": v["audience"], **v["data"]}


def view_pdf(sid: str, u: M.User, db: Session):
    v = _viewable(db, sid, u)
    return _pdf_response(v["data"], v["sections"], f"LifeReel-{v['data']['you']['handle'].lstrip('@')}")


class SendIn(BaseModel):
    convId: str = Field(min_length=1, max_length=40); note: str | None = Field(None, max_length=300)


@router.post("/me/lifereel/shares/{sid}/send")
def send_to_chat(sid: str, b: SendIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_chat import get_conv, check_can_send, add_message, publish_msg, msg_json
    _on(db, u)      # before anything is read: an older share isn't sent while LifeReel is off
    k = _snap(db, sid)
    if not k or k.value["owner"] != u.id: raise HTTPException(404, "Not found")
    c = get_conv(db, b.convId, u); check_can_send(db, c, u)
    d = k.value["data"]; per = {"all": "all time", "year": "this year", "month": "this month"}[d["period"]]
    ref = {"type": "lifereel", "id": sid, "title": f"{d['you']['name']}'s LifeReel · {per}", "hue": d["you"].get("hue", 200),
           "stats": {"drops": (d.get("glow") or {}).get("drops"), "reactions": (d.get("glow") or {}).get("reactions"), "friends": (d.get("friends") or {}).get("new")}}
    m = add_message(db, c, u, "post", (b.note or "My LifeReel").strip(), ref=ref); db.commit(); publish_msg(db, c, m); return msg_json(db, m, u)
