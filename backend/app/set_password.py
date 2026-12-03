"""Set one account's password, run on the server by the person who will use it: python -m app.set_password @handle

Asks for the password twice without showing it (never as an argument, so it isn't in shell history or the process list),
signs that account out everywhere, and writes an audit row without the password. Changes nothing else."""
import getpass, logging, re, sys, threading
from sqlalchemy import select
from .db import SessionLocal
from . import models as M, seed_password as SP
from .security import audit, hash_password

def set_password(db, handle: str, pw: str) -> M.User:
    if p := SP.problem(pw): raise ValueError(p)
    u = db.scalar(select(M.User).where(M.User.handle == "@" + handle.lstrip("@").lower()).with_for_update())
    if not u: raise ValueError("No account with that handle")
    u.password_hash = hash_password(pw)
    u.token_version = (u.token_version or 0) + 1                       # ends access tokens
    from .session_end import end; db.flush(); end(db, u.id)            # refresh, and every phone's push messages
    audit(db, "server command", "account.password_set", f"{u.handle}: signed out everywhere"); db.commit(); return u

SEEDED = re.compile(r"usr_admin|usr_riya|[um]\d{1,2}")      # the ids seed.py gives its accounts
def unchanged(db) -> int:
    """Staff accounts made by the demo seed, with a password and no recorded change of it. Whether it IS the old one can't be asked: only its hash is kept, and stored passwords are salted."""
    from .perms import STAFF_ROLES
    us = [u for u in db.scalars(select(M.User).where(M.User.role.in_(STAFF_ROLES))) if SEEDED.fullmatch(u.id) and u.password_hash and not u.password_hash.startswith("!")]
    def changed(u):
        mine = (M.Audit.actor == u.handle) & M.Audit.action.in_(("account.password_changed", "account.password_reset"))
        return db.scalar(select(M.Audit.id).where(mine | (M.Audit.action == "account.password_set") & M.Audit.detail.startswith(u.handle + ":", autoescape=True)).limit(1))
    return sum(not changed(u) for u in us)

def _warn():
    try:
        with SessionLocal() as db: n = unchanged(db)
        if n: logging.getLogger("vibeloop").warning("ACTION NEEDED: %d demo staff account(s) may still have the old published sign-in, which is refused now. The owner sets a new one on this server: python -m app.set_password @handle", n)
    except Exception as e: logging.getLogger("vibeloop").warning("the check for old demo staff accounts didn't run: %s", type(e).__name__)

def warn_at_start():
    """Says it in the log at every start until it is done. In its own thread: a slow or missing database never holds up the server. Tests and local work set SEED_PASSWORD: nothing to say there."""
    if not SP.from_env(): threading.Thread(target=_warn, daemon=True, name="old_demo_staff").start()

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
