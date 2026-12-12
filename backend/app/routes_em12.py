"""EM-12 Hush gaps (vlq #208, task 80).

  GET  /handles/check?h=      EM-12-008 live @ID availability while typing (same rules as sign-up / change; rate limited per IP)
  POST /status/{sid}/react    EM-12-083 react to a friend's Vibe (status) with a BubbleMoji; arrives as a DM like a reply, once per Vibe
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import models as M
from .db import get_db
from .ratelimit import enforce
from .security import current_user
from .v2common import TAKEN, handle_problem, bare_handle

router = APIRouter()


@router.get("/handles/check")
def check_handle(req: Request, h: str = Query(min_length=1, max_length=40), db: Session = Depends(get_db)):
    from .ratelimit import client_ip; enforce("handle_check", ip=client_ip(req))
    p = handle_problem(db, h)
    if p and p[1] == TAKEN and "handle" in __import__("app.signup_proof", fromlist=["begun_again"]).begun_again(db, req, h): p = None      # their own sign-up, left halfway
    out = {"handle": "@" + bare_handle(h), "available": p is None, "reason": p[1] if p else None}
    if p and p[0] == 409: out["suggestions"] = suggest_handles(db, h)      # taken or reserved: three free ones near it
    return out


ALNUM = "abcdefghjkmnpqrstuvwxyz23456789"      # no 0/o, 1/l/i: read aloud and typed without mistakes

def suggest_handles(db: Session, raw: str, n: int = 3) -> list[str]:
    """Free @IDs close to the one asked for: the same word with a short ending. Each is checked by the sign-up's own rule (handle_problem)."""
    import secrets
    base = "".join(c for c in bare_handle(raw) if c.isalnum() or c in "._")[:16].rstrip("._") or "user"
    out: list[str] = []
    for i in range(12):
        tail = (f"{secrets.randbelow(90) + 10}", f"_{secrets.randbelow(90) + 10}", f".{secrets.choice(ALNUM)}{secrets.choice(ALNUM)}")[i % 3]
        c = base + tail
        if c not in out and handle_problem(db, c) is None: out.append(c)
        if len(out) >= n: break
    return ["@" + c for c in out]

@router.get("/handles/random")
def random_handle(req: Request, db: Session = Depends(get_db)):
    """A free @ID of 5 letters and digits, to take as it is (owner, 12 Dec). Always starts with a letter."""
    import secrets
    from .ratelimit import client_ip; enforce("handle_check", ip=client_ip(req))
    for _ in range(20):
        c = secrets.choice(ALNUM[:23]) + "".join(secrets.choice(ALNUM) for _ in range(4))
        if handle_problem(db, c) is None: return {"handle": "@" + c}
    raise HTTPException(503, "Try again")


class ReactIn(BaseModel): moji: int = Field(ge=0, le=10000)

@router.post("/status/{sid}/react")
def react_status(sid: str, b: ReactIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_chat import status_visible, mood_ttl, open_dm, check_can_send, add_message, publish_msg, conv_json, msg_json, my_state, set_state
    s = db.get(M.Status, sid)
    if not s or s.at <= M.now_ms() - __import__("app.moments", fromlist=["mood_life_ms"]).mood_life_ms(db, s.id, mood_ttl(db, u)) or not status_visible(db, s, u): raise HTTPException(404, "Vibe not found")
    if s.user_id == u.id: raise HTTPException(400, "That's your own Vibe")
    from .moods import need
    need(db, s, u, "react")
    c = open_dm(db, u, db.get(M.User, s.user_id)); check_can_send(db, c, u)
    done = list(my_state(c, u.id).get("vibeReacts") or [])
    if sid in done: raise HTTPException(409, "You already reacted to this Vibe")
    set_state(c, u.id, vibeReacts=(done + [sid])[-50:])
    snippet = s.text[:60] if s.text else {"photo": "photo", "video": "video"}.get(s.kind, "mood")
    m = add_message(db, c, u, "text", f"Reacted to your Vibe “{snippet}”"); m.reactions = [{"moji": b.moji, "by": u.id}]  # shown with the normal reaction chip
    v = db.get(M.StatusView, (s.id, u.id)) or M.StatusView(status_id=s.id, viewer_id=u.id, at=M.now_ms()); v.moji = b.moji; db.add(v)   # and beside who viewed it
    db.commit(); publish_msg(db, c, m)
    return {"conv": conv_json(db, c, u), "message": msg_json(db, m, u)}
