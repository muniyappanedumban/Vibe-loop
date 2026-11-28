"""Creator Passport (owner spec 28 Nov §15, vlq #331): a shareable profile card — Hush, Glow or combined.

  GET /me/passport?variant=glow|hush|combined        card data (server truth) for the app to draw + animate
  GET /me/passport.pdf?variant=…                     printable card with a QR to the public profile
  GET /me/passport.png?variant=…                     image export (same layout, rendered server-side)
Rules: it must never look like a government ID or official verification — no "ID", no card number, no seal, no
photo-ID layout, and the footer says so. The verified tick appears only when the account is really verified
(users.verified). Hush variant shows only what the user already shows publicly in Hush (name, handle, bio);
never phone, email, location or chat data. Off unless features.creatorPassport is on (admin switch)."""
import io
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter()
DISCLAIMER = "Profile card · not an identity document or official verification"
Variant = Literal["glow", "hush", "combined"]

def _site(db: Session, u: M.User) -> str:
    from . import config_resolver as R
    return ((R.resolve(db, u).get("links") or {}).get("site") or "").rstrip("/")

def _public(u: M.User) -> bool:
    """QR/link only when others can actually open the profile (not teen, private, hidden or suspended)."""
    from .public_site import _visible_user
    return _visible_user(u)

def card(db: Session, u: M.User, variant: str) -> dict:
    from .realtime import feature
    if not feature(db, u, "creatorPassport"): raise HTTPException(403, "Creator Passport is switched off")
    p = u.profile or {}
    c = lambda *w: db.scalar(select(func.count()).select_from(M.Edge).where(*w)) or 0
    glow = {"followers": c(M.Edge.kind == "follow", M.Edge.target == u.id), "following": c(M.Edge.kind == "follow", M.Edge.user_id == u.id),
            "posts": db.scalar(select(func.count()).select_from(M.Post).where(M.Post.author_id == u.id, M.Post.hidden.is_(False))) or 0}
    h = u.handle.lstrip("@"); site = _site(db, u)
    out = {"variant": variant, "name": u.name, "handle": u.handle, "bio": (p.get("bio") or "")[:160],
           "verified": bool(u.verified), "link": f"{site}/@{h}" if site and _public(u) else None, "disclaimer": DISCLAIMER,
           "memberSince": u.created_at}
    if variant in ("glow", "combined"): out["glow"] = {**glow, "tagline": (p.get("tagline") or "")[:80]}
    if variant in ("hush", "combined"): out["hush"] = {"chatBio": (p.get("chat_bio") or "")[:120]}
    return out

@router.get("/me/passport")
def get_card(variant: Variant = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)): return card(db, u, variant)

def render(d: dict, fmt: str) -> bytes:
    from reportlab.lib.colors import HexColor, white
    from reportlab.graphics.shapes import Drawing, Rect, String, Circle
    from reportlab.graphics.barcode.qr import QrCodeWidget
    W, H = 340, 520
    accent = {"glow": "#C13CA8", "hush": "#0E8C8C", "combined": "#5B3FD6"}[d["variant"]]
    g = Drawing(W, H)
    g.add(Rect(0, 0, W, H, rx=28, ry=28, fillColor=HexColor("#0E1838"), strokeColor=None))
    g.add(Circle(W - 40, H - 40, 110, fillColor=HexColor(accent), strokeColor=None))
    g.add(String(28, H - 60, "VibeLoop", fontName="Helvetica-Bold", fontSize=20, fillColor=white))
    g.add(String(28, H - 80, {"glow": "Glow creator card", "hush": "Hush card", "combined": "Hush + Glow card"}[d["variant"]], fontName="Helvetica", fontSize=11, fillColor=white))
    g.add(String(28, H - 170, d["name"][:26], fontName="Helvetica-Bold", fontSize=24, fillColor=white))
    g.add(String(28, H - 192, d["handle"] + ("  · verified" if d["verified"] else ""), fontName="Helvetica", fontSize=12, fillColor=white))
    y = H - 222
    for line in [d["bio"][i:i + 44] for i in range(0, min(len(d["bio"]), 132), 44)]:
        g.add(String(28, y, line, fontName="Helvetica", fontSize=10, fillColor=HexColor("#C9CEE0"))); y -= 14
    if "glow" in d:
        x = 28
        for k in ("followers", "following", "posts"):
            g.add(String(x, 200, f"{d['glow'][k]:,}", fontName="Helvetica-Bold", fontSize=16, fillColor=white))
            g.add(String(x, 186, k, fontName="Helvetica", fontSize=9, fillColor=HexColor("#C9CEE0"))); x += 96
    if d.get("link"):
        q = QrCodeWidget(d["link"]); q.barWidth = q.barHeight = 110; q.x, q.y = W - 138, 40
        g.add(Rect(W - 142, 36, 118, 118, rx=10, ry=10, fillColor=white, strokeColor=None)); g.add(q)
        g.add(String(28, 60, d["link"][-38:], fontName="Helvetica", fontSize=8, fillColor=HexColor("#C9CEE0")))
    g.add(String(28, 22, DISCLAIMER, fontName="Helvetica", fontSize=7.5, fillColor=HexColor("#8A91AA")))
    if fmt == "pdf":
        from reportlab.graphics import renderPDF
        return renderPDF.drawToString(g, title=f"VibeLoop card · {d['handle']}")
    from reportlab.graphics import renderPM
    return renderPM.drawToString(g, fmt="PNG", dpi=144)

def _out(d: dict, fmt: str) -> Response:
    try: body = render(d, fmt)
    except ImportError: raise HTTPException(503, f"{fmt.upper()} export isn't available on this server")
    except Exception as e:  # PNG needs a raster backend (rlPyCairo) that may not be installed — say so, don't fake it
        if fmt != "png" or "renderPM" not in type(e).__name__ + str(e): raise
        raise HTTPException(503, "Image export isn't available on this server yet — use the PDF, or save the card from the app")
    mt = "application/pdf" if fmt == "pdf" else "image/png"
    return Response(body, media_type=mt, headers={"Content-Disposition": f'attachment; filename="vibeloop-card.{fmt}"', "Cache-Control": "private, no-store"})

@router.get("/me/passport.pdf")
def get_pdf(variant: Variant = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _out(card(db, u, variant), "pdf")

@router.get("/me/passport.png")
def get_png(variant: Variant = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _out(card(db, u, variant), "png")
