"""Set one account's password, run on the server by the person who will use it: python -m app.set_password @handle

Asks for the password twice without showing it (never as an argument, so it isn't in shell history or the process list),
signs that account out everywhere, and writes an audit row without the password. Changes nothing else."""
import getpass, sys
from sqlalchemy import select, update
from .db import SessionLocal
from . import models as M, seed_password as SP
from .security import audit, hash_password

def set_password(db, handle: str, pw: str) -> M.User:
    if p := SP.problem(pw): raise ValueError(p)
    u = db.scalar(select(M.User).where(M.User.handle == "@" + handle.lstrip("@").lower()).with_for_update())
    if not u: raise ValueError("No account with that handle")
    u.password_hash = hash_password(pw)
    u.token_version = (u.token_version or 0) + 1                       # ends access tokens
    db.execute(update(M.AuthSession).where(M.AuthSession.user_id == u.id, M.AuthSession.revoked_at.is_(None)).values(revoked_at=M.now_ms()))   # and refresh
    audit(db, "server command", "account.password_set", f"{u.handle}: signed out everywhere"); db.commit(); return u

def main(argv):
    if len(argv) != 1 or not argv[0].startswith("@"): print(__doc__); return 2
    if not sys.stdin.isatty(): print("Run this in a terminal: it asks for the password itself."); return 2
    a = getpass.getpass("New password: ")
    if a != getpass.getpass("Again: "): print("They don't match. Nothing changed."); return 1
    with SessionLocal() as db:
        try: u = set_password(db, argv[0], a)
        except ValueError as e: print(f"{e}. Nothing changed."); return 1
        print(f"Password set for {u.handle}. It was signed out everywhere." + ("" if u.totp_secret else " Two-factor sign-in is OFF: turn it on next.")); return 0

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
