"""R21 chat PDF export: a member downloads their own copy of a Hush conversation as a PDF. Reuses the one PDF writer
(lead_billing.export_bytes, reportlab) — no second PDF code. features.chatExport (default OFF).
What goes in: messages visible to this person (not their "delete for me" ones, not view-once/snaps, not scheduled-not-yet-
sent, not faded/expired). End-to-end encrypted messages are NOT readable by the server and are listed as
"[encrypted message]" (the honest limit; a device-side export is the E2EE plan's job). Deleted ones show "message deleted".
FONTS (R21-font, owner OK 1 Dec): Noto Sans + Tamil/Devanagari/Telugu (OFL) in app/assets/fonts via app/pdf_fonts.py.
Glyphs render, and conjuncts are shaped: the free `uharfbuzz` package is in requirements.txt (R48), and reportlab uses it.
Limits: 5000 newest messages; 3 exports per person per hour; audited (who, which chat, how many)."""
import re
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .ratelimit import write_limit
from .routes_chat import CARD_RE, STICKER_RE, get_conv, my_state
from .private_chats import reading

router = APIRouter(tags=["chat"])
MAX_MSGS = 5000
SKIP_KINDS = {"viewonce", "snap", "ping", "system"}

def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "chatExport"): raise HTTPException(403, "Chat export is turned off")

def rows_for(db: Session, c: M.Conv, u: M.User) -> list[list[str]]:
    import datetime as dt
    hidden = set(my_state(c, u.id).get("hidden") or []); now = M.now_ms()
    from .chat_story_extras import since
    q = select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.at >= since(db, c, u.id))      # groupHistory
    if hidden: q = q.where(M.ChatMsg.id.notin_(hidden))   # CE2: before the limit, like get_messages
    from .user_app import setting
    mx = setting(db, "limits.chatExportMaxMsgs", u); mx = MAX_MSGS if mx is None else max(100, min(20000, int(mx)))   # R96: admin value
    msgs = db.scalars(q.order_by(M.ChatMsg.at.desc()).limit(mx)).all()
    names = {x.id: x.name for x in db.scalars(select(M.User).where(M.User.id.in_(list(c.members) or [""])))}
    out = []
    for m in reversed(msgs):
        if m.id in hidden or m.kind in SKIP_KINDS: continue
        if m.send_at and m.send_at > now: continue
        if m.expires_at and m.expires_at <= now: continue
        text = "message deleted" if m.deleted else "[encrypted message]" if m.enc else (m.text or (f"[{(m.attachment or {}).get('name') or m.kind}]" if m.kind != "text" else ""))
        if STICKER_RE.fullmatch(text.strip()): text = "[sticker]"      # words, never the code a sticker or card travels as
        elif CARD_RE.fullmatch(text.strip()): text = "[card]"
        when = dt.datetime.fromtimestamp(m.at / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%d %b %Y %H:%M")
        out.append([when, "You" if m.sender == u.id else names.get(m.sender, "Former member"), text])
    return out

@router.get("/conv/{cid}/export.pdf")
def export_pdf(cid: str, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = get_conv(db, cid, u); reading(db, u, c); _on(db, u)    # members only (404 otherwise)
    if my_state(c, u.id).get("request"): raise HTTPException(409, "Accept the message request first")
    from .more_chat import refuse_private; refuse_private(c, "exported")
    write_limit("chat_export")(req, u, db)      # counted (and asked of under-18s) only once it is allowed: a locked or switched-off try costs no export
    rows = rows_for(db, c, u)
    from .lead_billing import export_bytes
    other = None if c.group else db.get(M.User, next((i for i in c.members if i != u.id), u.id))
    name = c.title if c.group else (other.name if other else "") or "conversation"      # a chat of two has no title of its own: the other person's name
    title = f"Hush chat — {name or 'conversation'} — exported for you ({len(rows)} messages, times in IST)"
    data, ctype = export_bytes("pdf", title, ["When (IST)", "From", "Message"], rows)
    audit(db, u.handle, "chat.export", f"{c.id} {len(rows)}"); db.commit()
    slug = re.sub(r"[^A-Za-z0-9]+", "-", name or "").strip("-")[:40] or M.now_ms()
    return Response(data, media_type=ctype, headers={"Content-Disposition": f'attachment; filename="hush-chat-{slug}.pdf"', "Cache-Control": "no-store"})
