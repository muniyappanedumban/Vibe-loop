"""Creator Passport (owner spec 28 Nov §15; port of 084765c5f + 2950aebc8): a card to share one's profile: Glow, Hush or both.
  GET /me/profile-card?variant=glow|hush|combined      the card's data
  GET /me/profile-card.pdf?variant=                    the same card to print, with a QR code to the public profile
features.creatorPassport is OFF. It must never look like an ID or an official verification: no number, no seal on paper, and the card says so.
In the app the trust seals are shown as everywhere else. Never phone, email, place or chats. Link and QR only when others can open the profile."""
import io
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .security import current_user

BASE["features"].setdefault("creatorPassport", False)
router = APIRouter(tags=["profile"])
Variant = Literal["glow", "hush", "combined"]
TITLE = {"glow": "Glow creator card", "hush": "Hush card", "combined": "Hush + Glow card"}
NOTE = "Profile card. Not an identity document or official verification."


def card_link(db: Session, u: M.User) -> str | None:
    """The public profile's address, only when others can open it."""
    from .config_resolver import resolve
    from .public_site import _visible_user
    site = ((resolve(db, u).get("links") or {}).get("site") or "").rstrip("/"); return f"{site}/@{u.handle.lstrip('@')}" if site and _visible_user(u) else None

def card(db: Session, u: M.User, variant: str) -> dict:
    from .realtime import feature
    from .trust import add_seals
    if feature(db, u, "creatorPassport") is not True: raise HTTPException(404, "Not available")
    p = u.profile or {}
    n = lambda *w: db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", *w)) or 0  # noqa: E731
    d = {"id": u.id, "variant": variant, "title": TITLE[variant], "name": u.name, "handle": u.handle, "memberSince": u.created_at, "note": NOTE, "bio": "",
         "link": card_link(db, u)}
    if variant != "hush":
        d["bio"] = (u.bio or "")[:160]; d["tagline"] = (p.get("tagline") or "")[:80]
        from .profile_parts import shown_numbers
        if shown_numbers(u): d["glow"] = {"followers": n(M.Edge.target == u.id), "following": n(M.Edge.user_id == u.id),
                     "posts": db.scalar(select(func.count()).select_from(M.Post).where(M.Post.author_id == u.id, M.Post.hidden.is_(False), M.Post.publish_at.is_(None), M.Post.audience.not_in(("quiet", "chosen", "trial")))) or 0}
    if variant != "glow": d["chatBio"] = (p.get("chat_bio") or "")[:120]
    return add_seals(db, [d], "hush" if variant == "hush" else "glow")[0]


def pdf(d: dict) -> bytes:
    from reportlab.graphics import renderPDF
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib.colors import HexColor, white
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.platypus import Paragraph
    from .pdf_fonts import BASE as FONT, markup, ready
    W, H = 340, 520; buf = io.BytesIO(); c = Canvas(buf, pagesize=(W, H)); c.setTitle(f"LoopVib card {d['handle']}")
    font = FONT if ready() else "Helvetica"; y = H - 28
    c.setFillColor(HexColor("#0E1838")); c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setFillColor(HexColor({"glow": "#C13CA8", "hush": "#0E8C8C", "combined": "#5B3FD6"}[d["variant"]])); c.rect(0, H - 10, W, 10, stroke=0, fill=1)
    def line(text: str, size: int, colour=white, gap: int = 6, width: int = W - 56):
        nonlocal y
        if not text: return
        p = Paragraph(markup(text), ParagraphStyle("x", fontName=font, fontSize=size, leading=size * 1.35, textColor=colour)); _, h = p.wrap(width, 200)
        y -= h; p.drawOn(c, 28, y); y -= gap
    grey = HexColor("#C9CEE0")
    line("LoopVib", 18, gap=0); line(d["title"], 10, grey, 40); line(d["name"], 24); line(d["handle"], 12, grey, 12)
    for k in ("tagline", "bio", "chatBio"): line(d.get(k) or "", 10, grey)
    if "glow" in d: line(" · ".join(f"{d['glow'][k]:,} {w}" for k, w in (("followers", "followers"), ("following", "following"), ("posts", "Drops"))), 11)
    if d["link"]:
        q = QrCodeWidget(d["link"], barWidth=96, barHeight=96); g = Drawing(96, 96); g.add(q)
        c.setFillColor(white); c.rect(W - 130, 44, 102, 102, stroke=0, fill=1); renderPDF.draw(g, c, W - 127, 47)
        y = 100; line(d["link"].split("://")[-1], 8, grey, width=W - 170)
    y = 34; line(d["note"], 7, grey)
    c.save(); return buf.getvalue()


@router.get("/me/profile-card")
def get_card(variant: Variant = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)): return card(db, u, variant)


@router.get("/me/profile-card.pdf")
def get_pdf(variant: Variant = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return Response(pdf(card(db, u, variant)), media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="loopvib-card.pdf"', "Cache-Control": "private, no-store"})
