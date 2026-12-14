"""Staging only: create or reset the owner's staff account (role owner), so the owner can sign in to the staging admin.

  STAGING_OWNER_HANDLE=@name STAGING_OWNER_PASSWORD=... python scripts/staging_owner.py

Both values come from GitHub secrets the owner sets himself; nobody else sees the password. Refuses unless ENV is
dev or staging. Prints the handle only, never the password. An existing account gets the new password and is signed
out everywhere (app.set_password); a new one is made with role owner. Either way an audit row is written."""
import os
import re
import sys
import uuid

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HANDLE = re.compile(r"^@?[a-z0-9._]{3,30}$")


def allowed_env() -> bool:
    return os.environ.get("ENV", "dev").strip().lower() in ("dev", "staging")


def main() -> int:
    if not allowed_env(): print("refused: ENV must be dev or staging"); return 2
    handle = (os.environ.get("STAGING_OWNER_HANDLE") or "").strip().lower(); pw = os.environ.get("STAGING_OWNER_PASSWORD") or ""
    if not HANDLE.fullmatch(handle): print("refused: set STAGING_OWNER_HANDLE (3-30 letters, digits, . or _)"); return 2
    handle = "@" + handle.lstrip("@")
    sys.path.insert(0, HERE)
    from sqlalchemy import select
    from app.db import SessionLocal
    from app import models as M, seed_password as SP
    from app.security import audit, hash_password
    from app.set_password import set_password
    if p := SP.problem(pw): print(f"refused: STAGING_OWNER_PASSWORD: {p}"); return 2
    with SessionLocal() as db:
        u = db.scalar(select(M.User).where(M.User.handle == handle))
        if u:
            u.role = "owner"; set_password(db, handle, pw)      # signs out everywhere, writes its own audit row
            audit(db, "system:staging_owner", "account.role_set", f"{handle}: owner (staging)"); db.commit()
            print(f"reset {handle}: role owner, new password set, signed out everywhere"); return 0
        email = (os.environ.get("STAGING_OWNER_EMAIL") or f"{handle[1:]}@staging.vibeloop.invalid").strip().lower()
        db.add(M.User(id="usr_" + uuid.uuid4().hex[:12], email=email, handle=handle, name="Owner", role="owner", hue=280, password_hash=hash_password(pw), verified=True))
        audit(db, "system:staging_owner", "account.created", f"{handle}: owner (staging)"); db.commit()
        print(f"created {handle}: role owner"); return 0


if __name__ == "__main__":
    sys.exit(main())
