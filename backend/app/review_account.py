"""The account Google's reviewers sign in with, and its test friends. NOT used until the owner has approved it (see docs/operations/PLAY_READY_389.md, 5).
It is an ordinary account with a password (POST /auth/login, which exists already). No code is skipped anywhere and nothing here signs anybody in.
Write requests of these accounts are limited to a short list: everything that isn't on it is refused (guard), also routes that are added later. Reading isn't limited
(it can still write read marks and counters). Only the reviewer signs in, only by password, and only while one is set (sign_in). The mark stays when that is off.
The @ID is random, so that nobody can use up its sign-in tries: don't publish it. Use a mailbox that has no other account.
A live connection (/ws) that is open when `off` or `password` runs can stay open until it drops or the API restarts: nothing closes it yet.

Run by the owner on the server, inside the api container:
  python -m app.review_account create     asks for the address; makes the account and two test friends, WITHOUT a password, and shows its @ID
  python -m app.review_account password   asks for the password twice (hidden; never shown, logged or taken from the command line) and ends all its sign-ins
  python -m app.review_account off        takes the password away and ends all its sign-ins
  python -m app.review_account status"""
import re, secrets, sys, warnings
from fastapi import Depends, Header, HTTPException
from fastapi.requests import HTTPConnection
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import audit, decode_access, hash_password, password_ok

NS, MIN_LEN, URGENT_A_DAY = "review_account", 16, 5
NO, NOT_THIS_WAY = "This test account can't do that", "This account can't be signed in to this way"

def marked(db: Session, uid: str | None) -> bool: return bool(uid) and db.get(M.KV, (NS, uid)) is not None
def _conv(db: Session, cid: str) -> bool:
    c = db.get(M.Conv, cid); return bool(c and c.members) and all(marked(db, m) for m in c.members)
def _post(db: Session, pid: str) -> bool: p = db.get(M.Post, pid); return bool(p) and marked(db, p.author_id)

# method, path, and what the part in brackets must be. What a post or comment itself says is asked by names_nobody (the guard sees no body).
ALLOW = (
    ("POST", r"/auth/(?:logout|refresh)", None), ("POST", r"/push/token", None), ("DELETE", r"/push/token", None), ("POST", r"/me/consents", None),
    ("POST", r"/reports", None), ("POST", r"/speakup", None),
    ("POST", r"/posts", None), ("DELETE", r"/posts/([^/]+)", _post), ("POST", r"/posts/([^/]+)/(?:react|comments)", _post),      # no uploads: anybody with the link can open a post's file
    ("POST", r"/conv/([^/]+)/(?:messages|read)", _conv), ("POST", r"/edges/(?:block|restrict)/([^/]+)", marked),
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
    if not marked(db, uid): return
    u = db.get(M.User, uid)      # the path the routes are chosen by (route_path: a proxy's root_path taken off exactly as Starlette does; nothing from the Host header)
    from .route_path import route_path
    if not u or u.role != "creator" or not allowed(db, request.scope["method"], route_path(request.scope)): raise HTTPException(403, NO)

def sign_in(db: Session, u: M.User, how: str, tv: int | None = None) -> None:
    """In the one function every sign-in ends in, and in the second step (tv: its ticket's version). A code, Google or another device never opens a marked account; a test friend is
    opened by nothing. The person's row is then held until the sign-in is saved, and what was checked before the wait (the password, the version) must still be what stands there:
    otherwise an old password would end in a sign-in with the new version."""
    k = db.get(M.KV, (NS, u.id))
    if k is None: return
    if how != "password" or (k.value or {}).get("kind") != "reviewer" or db.is_modified(u): raise HTTPException(403, NOT_THIS_WAY)      # modified: reading again would lose it
    seen = u.password_hash, ((u.token_version or 0) if tv is None else tv)
    db.refresh(u, with_for_update={"key_share": True})
    if u.password_hash.startswith("!") or u.role != "creator": raise HTTPException(403, NOT_THIS_WAY)
    if (u.password_hash, u.token_version or 0) != seen or u.suspended or (u.settings or {}).get("deletedAt"): raise HTTPException(401, "Sign in again")

def report_ok(db: Session, u: M.User, kind: str, target: str | None, urgent: bool = False) -> None:
    """A report of a marked account is about its own group or nothing, so it never counts against a real person. Nothing is hidden from staff."""
    if not marked(db, u.id): return
    if kind == "report":
        kind, sep, i = (target or "").partition(":")
        if not sep: kind, i = ("none", "") if kind == "general" else ("post", kind)      # exactly the word; "none:" or "general:" in front of something isn't it
        elif kind in ("none", "general"): raise HTTPException(403, NO)
    else: i = target or ""
    ok = kind == "none" or (kind == "user" and marked(db, i)) or (kind == "post" and _post(db, i))
    if kind == "message" and not ok: m = db.get(M.ChatMsg, i); ok = bool(m) and _conv(db, m.conv_id)
    if not ok: raise HTTPException(403, NO)
    if urgent:
        from sqlalchemy import func
        if (db.scalar(select(func.count()).select_from(M.Ticket).where(M.Ticket.reporter_id == u.id, M.Ticket.priority == "urgent", M.Ticket.at > M.now_ms() - 86_400_000)) or 0) >= URGENT_A_DAY:
            raise HTTPException(429, "That's enough test reports for today")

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
    plain = {"kind", "text", "hue", "mood", "audience", "id"}
    if any(v for k, v in d.items() if k not in plain) or "@" in str(d) or "\uff20" in str(d): raise HTTPException(403, NO)

# ---------- the owner's commands ----------
def _one_at_a_time(db: Session) -> None:
    from sqlalchemy import text
    if db.get_bind().dialect.name != "postgresql": return      # SQLite (never production) writes one at a time anyway
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended('review_account', 0))"))

def _reviewers(db: Session) -> list[M.User]:
    """All that are marked, held by id. There should be one; if there are more, none may be overlooked."""
    _one_at_a_time(db)
    ids = [k.key for k in db.scalars(select(M.KV).where(M.KV.ns == NS).execution_options(populate_existing=True)) if not isinstance(k.value, dict) or k.value.get("kind") != "friend"]
    return list(db.scalars(select(M.User).where(M.User.id.in_(ids)).order_by(M.User.id).with_for_update().execution_options(populate_existing=True)))

def create(db: Session, email: str) -> M.User:
    email = email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email): raise ValueError("That isn't an email address")
    _one_at_a_time(db)
    if db.scalar(select(M.KV.key).where(M.KV.ns == NS).limit(1)): raise ValueError("There is a review account already")
    if db.scalar(select(M.User.id).where(__import__("app.pii", fromlist=["email_is"]).email_is(db, email)).limit(1)): raise ValueError("There is an account with this address. Use a mailbox that has none")
    out = []; tag = secrets.token_hex(5)
    for h, name, mail in ((f"@rv{tag}a", "Review account", email), (f"@rv{tag}b", "Test friend 1", f"rv{tag}b@invalid"), (f"@rv{tag}c", "Test friend 2", f"rv{tag}c@invalid")):
        u = M.User(email=mail, handle=h, name=name, role="creator", password_hash="!off", verified=True, settings={},
                   profile={"birthDate": "1990-01-01", "teen": False, "social_private": True, "hidden": True, "who_can_message": "friends"})
        db.add(u); db.flush(); db.add(M.KV(ns=NS, key=u.id, value={"kind": "friend" if out else "reviewer"})); out.append(u)
    db.flush(); ids = [u.id for u in out]
    for a in ids:
        for b in ids:
            if a != b: db.add(M.Friend(user_id=a, friend_id=b)); db.add(M.Edge(user_id=a, kind="follow", target=b))
    for f in ids[1:]: db.add(M.Conv(members=[ids[0], f], created_by=f, state={ids[0]: {}, f: {}}))
    db.add(M.Conv(title="Test group", group=True, members=ids, created_by=ids[1], state={i: {} for i in ids}))
    for f, words in zip(out[1:], ("Hello from a test account", "A made-up post for the review")): db.add(M.Post(author_id=f.id, text=words, kind="thought"))
    audit(db, "owner console", "review_account.create", out[0].id); db.commit(); return out[0]

def _end(db: Session, u: M.User) -> None:
    from .session_end import end
    end(db, u.id, tell=False); u.token_version = (u.token_version or 0) + 1
    db.execute(update(M.OtpRequest).where(M.OtpRequest.user_id == u.id, M.OtpRequest.used_at.is_(None)).values(used_at=M.now_ms()).execution_options(synchronize_session=False))

def set_password(db: Session, pw: str) -> None:
    us = _reviewers(db)
    if len(us) != 1: raise ValueError("There is no review account" if not us else f"There are {len(us)} review accounts. Use off (it ends all of them) and find out why")
    u = us[0]
    if u.suspended or (u.settings or {}).get("deletedAt") or u.role != "creator": raise ValueError("This account can't be used")
    if len(pw) < MIN_LEN or password_ok(pw): raise ValueError(f"At least {MIN_LEN} characters, with upper and lower case letters and a number")
    u.password_hash = hash_password(pw); _end(db, u); audit(db, "owner console", "review_account.password", u.id); db.commit()

def off(db: Session) -> None:
    us = _reviewers(db)
    if not us: raise ValueError("There is no review account")
    for u in us: u.password_hash = "!off"; _end(db, u); audit(db, "owner console", "review_account.off", u.id)
    db.commit()

def main(argv: list[str]) -> int:
    import getpass
    from .db import SessionLocal
    if len(argv) != 1 or argv[0] not in ("create", "password", "off", "status"): print(__doc__); return 2
    with SessionLocal() as db:
        try:
            if argv[0] == "create": u = create(db, input("Address of the review account (a mailbox with no other account): ")); print(f"Made: {u.handle}. It has no password, so nobody can sign in to it yet. Don't publish the @ID.")
            elif argv[0] == "password":
                if not sys.stdin.isatty(): raise ValueError("Type the password at a terminal (it isn't read from a file or a pipe)")
                with warnings.catch_warnings():
                    warnings.simplefilter("error", getpass.GetPassWarning)      # it would show what is typed: stop before anything is typed
                    try: a, b = getpass.getpass("New password: "), getpass.getpass("Again: ")
                    except getpass.GetPassWarning: raise ValueError("This terminal can't hide what you type")
                if a != b: raise ValueError("They aren't the same. Nothing was changed")
                set_password(db, a); print("Set. All earlier sign-ins have ended; a live connection that is open can stay until the API restarts.")
            elif argv[0] == "off": off(db); print("Off. All sign-ins have ended; a live connection that is open can stay until the API restarts.")
            else:
                us = _reviewers(db); on = [u for u in us if not u.password_hash.startswith("!")]; n = len(us); db.rollback()
                if n > 1: print(f"ERROR: {n} review accounts, {len(on)} on. Use off"); return 1
                print("none" if not n else "on" if on else "off")
        except IntegrityError: db.rollback(); print("Not done: something like it was made at the same moment. Try again"); return 1
        except ValueError as e: db.rollback(); print(f"Not done: {e}"); return 1
    return 0

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
