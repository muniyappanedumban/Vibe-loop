"""The account Google's reviewers sign in with, and its test friends. NOT used until the owner has approved it (see docs/operations/PLAY_READY_389.md, 5).
It is an ordinary account with a password (POST /auth/login, which exists already). No code is skipped anywhere and nothing here signs anybody in.
What these accounts may change is a short list: everything that isn't on it is refused (guard), also routes that are added later. They only reach each other.
The mark stays when the sign-in is switched off, so the limits stay too. They can read what any account can read.

Run by the owner on the server, inside the api container:
  python -m app.review_account create     asks for the address; makes the account and two test friends, WITHOUT a password
  python -m app.review_account password   asks for the password twice (hidden; never shown, logged or taken from the command line) and ends all its sign-ins
  python -m app.review_account off        takes the password away and ends all its sign-ins
  python -m app.review_account status"""
import re, sys
from fastapi import Depends, Header, HTTPException
from fastapi.requests import HTTPConnection
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import audit, decode_access, hash_password, password_ok

NS, REVIEWER, FRIENDS, MIN_LEN = "review_account", "@play.review", ("@play.friend1", "@play.friend2"), 16
NO = "This test account can't do that"

def marked(db: Session, uid: str | None) -> bool: return bool(uid) and db.get(M.KV, (NS, uid)) is not None
def _conv(db: Session, cid: str) -> bool:
    c = db.get(M.Conv, cid); return bool(c and c.members) and all(marked(db, m) for m in c.members)
def _post(db: Session, pid: str) -> bool: p = db.get(M.Post, pid); return bool(p) and marked(db, p.author_id)

# method, path, and what the part in brackets must be. What a post or comment itself says is asked by names_nobody (the guard sees no body).
ALLOW = (
    ("POST", r"/auth/(?:logout|refresh)", None), ("POST", r"/push/token", None), ("DELETE", r"/push/token", None), ("POST", r"/me/consents", None),
    ("POST", r"/reports", None), ("POST", r"/speakup", None),
    ("POST", r"/posts", None), ("DELETE", r"/posts/([^/]+)", _post), ("POST", r"/posts/([^/]+)/(?:react|comments)", _post), ("POST", r"/media", None),
    ("POST", r"/conv/([^/]+)/(?:messages|read)", _conv), ("POST", r"/edges/(?:follow|block|restrict)/([^/]+)", marked),
)
def allowed(db: Session, method: str, path: str) -> bool:
    for m, p, ask in ALLOW:
        if m == method and (x := re.fullmatch(p, path)): return ask is None or ask(db, x.group(1))
    return False

def guard(request: HTTPConnection, authorization: str = Header(default=""), db: Session = Depends(get_db)) -> None:
    """App-wide, before every route. Only somebody whose token is valid and whose account is marked is asked; the route's own sign-in check still follows."""
    if request.scope.get("type") != "http" or request.scope.get("method") in ("GET", "HEAD", "OPTIONS") or not authorization.startswith("Bearer "): return
    try: uid = str(decode_access(authorization[7:]).get("sub") or "")
    except Exception: return
    if marked(db, uid) and not allowed(db, request.scope["method"], request.url.path): raise HTTPException(403, NO)

def frame_ok(db: Session, uid: str, msg: dict) -> bool:
    """The live connection: typing and receipts in this group's chats, calls inside the group. Everybody else isn't asked anything."""
    if not marked(db, uid): return True
    t = msg.get("type")
    if t in ("typing", "read", "delivered"): return _conv(db, str(msg.get("convId", ""))[:40])
    if t == "call.invite": return marked(db, str(msg.get("to", ""))[:40])
    if t in ("call.answer", "call.ice", "call.reject", "call.end"):
        c = db.get(M.Call, str(msg.get("callId", ""))[:40]); return bool(c) and marked(db, c.caller_id) and marked(db, c.callee_id)
    return False

def names_nobody(db: Session, u: M.User, body) -> None:
    """For a new post or comment: no @name anywhere (it would reach that person), no partner and nothing taken from somebody's post. Only plain fields may be filled."""
    if not marked(db, u.id): return
    d = body.model_dump(exclude_unset=True) if hasattr(body, "model_dump") else dict(body or {})
    plain = {"kind", "text", "hue", "mood", "media", "mediaUrl", "audience", "id"}
    if any(v for k, v in d.items() if k not in plain) or "@" in str(d) or "\uff20" in str(d): raise HTTPException(403, NO)

# ---------- the owner's commands ----------
def _reviewer(db: Session) -> M.User | None:
    u = db.scalar(select(M.User).where(M.User.handle == REVIEWER).with_for_update()); return u if u and marked(db, u.id) else None

def create(db: Session, email: str) -> M.User:
    email = email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email): raise ValueError("That isn't an email address")
    if db.scalar(select(M.User.id).where(or_(M.User.handle.in_((REVIEWER, *FRIENDS)), M.User.email == email))): raise ValueError("One of these accounts, or an account with this address, is there already")
    out = []
    for h, name, mail in ((REVIEWER, "Review account", email), (FRIENDS[0], "Test friend 1", "play.friend1@invalid"), (FRIENDS[1], "Test friend 2", "play.friend2@invalid")):
        u = M.User(email=mail, handle=h, name=name, role="creator", password_hash="!off", verified=True, settings={},
                   profile={"birthDate": "1990-01-01", "teen": False, "social_private": True, "hidden": True, "who_can_message": "friends"})
        db.add(u); db.flush(); db.add(M.KV(ns=NS, key=u.id, value={"kind": "reviewer" if h == REVIEWER else "friend"})); out.append(u)
    db.flush(); ids = [u.id for u in out]
    for a in ids:
        for b in ids:
            if a != b: db.add(M.Friend(user_id=a, friend_id=b)); db.add(M.Edge(user_id=a, kind="follow", target=b))
    for f in ids[1:]: db.add(M.Conv(members=[ids[0], f], created_by=f, state={ids[0]: {}, f: {}}))
    db.add(M.Conv(title="Test group", group=True, members=ids, created_by=ids[1], state={i: {} for i in ids}))
    for f, words in zip(out[1:], ("Hello from a test account", "A made-up post for the review")): db.add(M.Post(author_id=f.id, text=words, kind="thought"))
    audit(db, "owner console", "review_account.create", REVIEWER); db.commit(); return out[0]

def _end(db: Session, u: M.User) -> None:
    from .session_end import end
    end(db, u.id, tell=False); u.token_version = (u.token_version or 0) + 1

def set_password(db: Session, pw: str) -> None:
    u = _reviewer(db)
    if not u: raise ValueError("There is no review account")
    if u.suspended or (u.settings or {}).get("deletedAt") or u.role != "creator": raise ValueError("This account can't be used")
    if len(pw) < MIN_LEN or password_ok(pw): raise ValueError(f"At least {MIN_LEN} characters, with upper and lower case letters and a number")
    u.password_hash = hash_password(pw); _end(db, u); audit(db, "owner console", "review_account.password", REVIEWER); db.commit()

def off(db: Session) -> None:
    u = _reviewer(db)
    if not u: raise ValueError("There is no review account")
    u.password_hash = "!off"; _end(db, u); audit(db, "owner console", "review_account.off", REVIEWER); db.commit()

def main(argv: list[str]) -> int:
    import getpass
    from .db import SessionLocal
    if len(argv) != 1 or argv[0] not in ("create", "password", "off", "status"): print(__doc__); return 2
    with SessionLocal() as db:
        try:
            if argv[0] == "create": create(db, input("Address of the review account: ")); print("Made, without a password. Nobody can sign in with a password yet.")
            elif argv[0] == "password":
                if not sys.stdin.isatty(): raise ValueError("Type the password at a terminal (it isn't read from a file or a pipe)")
                a, b = getpass.getpass("New password: "), getpass.getpass("Again: ")
                if a != b: raise ValueError("They aren't the same. Nothing was changed")
                set_password(db, a); print("Set. All earlier sign-ins of it have ended.")
            elif argv[0] == "off": off(db); print("Off. All sign-ins of it have ended.")
            else:
                u = _reviewer(db); print("none" if not u else "on" if not u.password_hash.startswith("!") else "off"); db.rollback()
        except ValueError as e: db.rollback(); print(f"Not done: {e}"); return 1
    return 0

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
