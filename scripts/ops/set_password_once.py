#!/usr/bin/env python3
"""One-off for a server whose build does not have `python -m app.set_password` yet. The OWNER runs it; nobody else.
Same behaviour: asks twice without showing it, takes no password argument, revokes that account's sessions (deletes
nothing), audits without the password, touches no other account. Standalone on purpose. Run inside the api container:
see .coord/RUNBOOK_STAGING_OWNER_PASSWORD.md"""
import getpass, hashlib, sys

RETIRED = {"5ba7b91dcb16111cbe33a108fc900ea8fcebb8ba94a85267a8fcccd764588a67"}

def problem(pw):
    if not pw.strip(): return "A password is required"
    if hashlib.sha256(pw.encode()).hexdigest() in RETIRED: return "That password was published and can't be used again"
    if len(pw) < 14: return "Use at least 14 characters"
    if len(set(pw)) < 6: return "Use more different characters"

def main(argv):
    if len(argv) != 1 or not argv[0].startswith("@"): print("Usage: set_password_once.py @handle"); return 2
    if not (sys.stdin.isatty() and sys.stdout.isatty()): print("Run this in a terminal (docker compose exec -it)."); return 2
    from sqlalchemy import select, update
    from app.db import SessionLocal
    from app import models as M
    from app.security import audit, hash_password
    with SessionLocal() as db:
        u = db.scalar(select(M.User).where(M.User.handle == argv[0].lower()))
        if not u: print("No account with that handle. Nothing changed."); return 1
        n = len(list(db.scalars(select(M.AuthSession.id).where(M.AuthSession.user_id == u.id, M.AuthSession.revoked_at.is_(None)))))
        print(f"Account {u.handle}, role {u.role}, two-factor {'ON' if u.totp_secret else 'OFF'}, {n} open sign-in(s) will be ended.")
        uid = u.id
    if input("Type the handle again to go on: ").strip().lower() != argv[0].lower(): print("Stopped. Nothing changed."); return 1
    a = getpass.getpass("New password (not shown): ")
    if a != getpass.getpass("Again: "): print("They don't match. Nothing changed."); return 1
    if p := problem(a): print(p + ". Nothing changed."); return 1
    with SessionLocal() as db:
        u = db.get(M.User, uid, with_for_update=True)
        u.password_hash = hash_password(a); u.token_version = (u.token_version or 0) + 1
        db.execute(update(M.AuthSession).where(M.AuthSession.user_id == uid, M.AuthSession.revoked_at.is_(None)).values(revoked_at=M.now_ms()))
        audit(db, "server command", "account.password_set", f"{u.handle}: signed out everywhere"); db.commit()
    print("Done. Sign in with the new password, then turn on two-factor sign-in."); return 0

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
