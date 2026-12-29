"""Coming back from a backup. A restored database has forgotten who was erased since, and would do again what the clock has done since.

Outside the database (the private media bucket, or MEDIA_DIR) lies one small list, renewed every minute: ids of accounts erased in the last 60 days, ids and dates of those waiting for it. No names.
It belongs to one database, by a random number kept in both. A list newer than its database knows = the database is an older copy: no background job starts until this has run:

    python -m app.after_restore --check        what it would do; changes nothing, also together with --sign-out
    python -m app.after_restore --accounts N   does it (safe to run again). N is the number of accounts --check shows: an erasure can't be undone, so somebody must have seen it
    ... --list FILE                            a backup from before this existed knows no list: the name of the newest leavers-….json in the bucket
    ... --sign-out                             also ends every sign-in: one that was ended after the backup is valid again otherwise

A restore to a point in time (RDS) loses minutes; a nightly dump loses up to a day of everything, also blocks and privacy settings: take the dump only when the other isn't possible."""
import argparse, json, logging, os, re, secrets, threading
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from fastapi import HTTPException
from . import models as M
from .db import SessionLocal
from .kvutil import kv_lock, kv_put

log = logging.getLogger("vibeloop.restore")
DAY = 86_400_000
KEEP = 60 * DAY      # longer than the oldest backup there is (35 days and 7 of old versions)
EVERY = 60          # seconds between two lists
ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
waiting = False      # this process has seen that it runs on an older copy


def _file(name: str) -> str:
    from .storage import _media_dir
    return os.path.join(_media_dir(), "." + name)


def good(v) -> dict:
    """Only a whole list counts: ids with a time, as many as it says."""
    ok = isinstance(v, dict) and type(v.get("at")) is int and isinstance(v.get("erased"), dict) and isinstance(v.get("leaving"), dict)
    ok = ok and v.get("count") == [len(v["erased"]), len(v["leaving"])] and all(ID.fullmatch(k) for d in (v["erased"], v["leaving"]) for k in d)
    if not ok or any(type(x) is not int for x in v["erased"].values()) or any(x is not None and type(x) is not int for x in v["leaving"].values()):
        raise ValueError("the list of erased accounts is damaged: nobody is erased by it. On the live database, delete the file: a new one is made")
    return v


def read(name: str) -> dict | None:
    """None: there is no such list. An error: it can't be read now or is damaged, which is something else."""
    from . import storage as S
    if not S.is_s3():
        try:
            with open(_file(name), encoding="utf-8") as f: return good(json.load(f))
        except FileNotFoundError: return None
    try: data = S.client().get_object(Bucket=S._bucket(), Key=S._prefix() + name)["Body"].read()
    except Exception as e:
        if ((getattr(e, "response", None) or {}).get("Error") or {}).get("Code") in ("NoSuchKey", "404"): return None
        raise
    return good(json.loads(data))


def _write(name: str, at: int, erased: dict, leaving: dict) -> None:
    from . import storage as S
    data = json.dumps(good({"at": at, "erased": erased, "leaving": leaving, "count": [len(erased), len(leaving)]})).encode()
    if S.is_s3(): S.client().put_object(Bucket=S._bucket(), Key=S._prefix() + name, Body=data, **S._upload_args("leavers", "application/json")); return
    os.makedirs(os.path.dirname(_file(name)), exist_ok=True); tmp = _file(name) + ".part"
    with open(tmp, "wb") as f: f.write(data)
    os.replace(tmp, _file(name))


def _known(db: Session) -> dict:
    row = db.get(M.KV, ("ops", "leavers"), populate_existing=True); return dict((row.value if row else None) or {})


def new_name() -> str: return f"leavers-{secrets.token_hex(16)}.json"


def older(db: Session) -> dict | None:
    """This database's list, when it is newer than the database. A new database has none yet."""
    k = _known(db); v = read(k["list"]) if k.get("list") else None
    return v if v and v["at"] > k["at"] else None


def save(db: Session) -> bool:
    """Every minute, also when nothing changed: its time is what tells an older copy. Never from an older copy: it would write over what it has forgotten."""
    if older(db): return False
    from .leaving import LIST
    k = _known(db); old = (read(k["list"]) if k.get("list") else None) or {}
    now = M.now_ms(); ids = list(db.scalars(select(M.KV.key).where(M.KV.ns == LIST))); away = {}
    for i in range(0, len(ids), 1000):
        for uid, s in db.execute(select(M.User.id, M.User.settings).where(M.User.id.in_(ids[i:i + 1000]))): away[uid] = (s or {}).get("deleteAt")
    gone = {uid: at for uid, at in db.execute(select(M.Audit.detail, M.Audit.at).where(M.Audit.action == "privacy.purged", M.Audit.at > now - KEEP)) if ID.fullmatch(uid or "")}
    gone = {u: at for u, at in {**(old.get("erased") or {}), **gone}.items() if at > now - KEEP}
    row = kv_lock(db, "ops", "leavers"); was = dict(row.value or {})      # the time only goes up, whatever a clock or a second process says
    if was.get("list") != k.get("list"): db.rollback(); return False
    name = was.get("list") or new_name(); at = max(now, was.get("at", 0) + 1, old.get("at", 0) + 1)
    row.value = {"list": name, "at": at}; db.commit()      # the database first: a list that fails to arrive never looks newer than it
    _write(name, at, gone, away); return True


def loop(stop, every_sec: int = EVERY):
    while not stop.wait(every_sec):
        try:
            with SessionLocal() as db: save(db)
            with SessionLocal() as db: __import__("app.audit_chain", fromlist=["anchor_if_on"]).anchor_if_on(db)      # R169 6.5: rides this loop, no loop of its own
        except Exception: log.exception("the list of erased accounts wasn't saved")


def when_ready(stop, start) -> None:
    """Starts the background jobs, unless the database is an older copy: then once run() is done. A list that can't be read doesn't stop them."""
    from . import jobs
    if jobs.MODE == "off": start(stop); return
    def wait():
        global waiting
        tries = 0
        while not stop.is_set():
            try:
                with SessionLocal() as db: late = older(db) is not None
                if not late: break
                if not waiting: log.error("This database is older than the list of erased accounts: no background job starts. Run: python -m app.after_restore"); _tell()
                waiting = True; stop.wait(30)
            except Exception as e:
                tries += 1; log.error("can't see whether the database is an older copy (%s)", type(e).__name__)
                if tries >= 3 and not waiting: break
                stop.wait(10)
        waiting = False
        if not stop.is_set(): start(stop)
    threading.Thread(target=wait, daemon=True, name="restore-check").start()


_seen = {"at": 0, "old": False}
def alert(db: Session) -> dict:
    """Also in processes without background jobs. The list is read at most every 5 minutes."""
    from .watch import _a
    if _seen["at"] < M.now_ms() - 300_000: _seen.update(at=M.now_ms(), old=older(db) is not None)
    return _a("restored", _seen["old"], "high", "Background jobs wait: the database was restored", "Run: python -m app.after_restore" if _seen["old"] else "no", "deploy/production/README.md, Coming back from a backup")


def _tell() -> None:
    try:
        from .alert_sink import send, sink
        with SessionLocal() as db: s, a = sink(db), alert(db)
        send(s, a)
    except Exception as e: log.error("nobody was told (%s)", type(e).__name__)


def _keys_fit(db: Session) -> list[str]:
    """Settings of providers are stored encrypted with MASTER_KEY, which is in no backup."""
    from . import crypto_store as C
    from .routes_integrations import SPEC, _raw
    bad = []
    for name, (_, secret, _req) in SPEC.items():
        raw = _raw(db, name)
        for k in secret:
            try: ok = not raw.get(k) or C.decrypt(raw[k]) is not None
            except Exception: ok = False
            if not ok: bad.append(name); break
    return bad


def _settle(db: Session, v: dict, check: bool) -> dict:
    from .erasure_hold import held
    from .leaving import LIST, leaving
    now = M.now_ms(); gone, away = v["erased"], v["leaving"]
    here = set(db.scalars(select(M.KV.key).where(M.KV.ns == LIST)))
    todo = {"erase": sorted(gone), "leaving": sorted(set(away) - set(gone)), "kept": sorted(here - set(away) - set(gone))}
    db.rollback(); n = dict.fromkeys(("erased", "erasedLater", "leaving", "kept", "failed"), 0)
    for what, ids in todo.items():
        for uid in ids:
            try:
                u = db.get(M.User, uid)
                if not u or (u.settings or {}).get("deletedAt"): db.rollback(); continue
                from .private_account import fresh_settings
                try: fresh_settings(db, u, staff=True, whole=True)   # the row locked and the settings read anew: the settings_lock rule
                except HTTPException: db.rollback(); continue        # erased meanwhile: nothing left to settle
                s = dict(u.settings or {})
                if s.get("deletedAt"): db.rollback(); continue
                if what == "erase" and not held():
                    if not check:
                        from .routes_trust import purge_user
                        purge_user(db, u, "after a restore")
                    n["erased"] += 1
                elif what in ("erase", "leaving"):      # hidden at once; erased on its day, or when ERASURE_HOLD ends
                    listed = (away.get(uid) or 0) if what == "leaving" else gone[uid]
                    if leaving(u) and (s.get("deleteAt") or 0) >= listed: db.rollback(); continue
                    at = max(listed, now + 7 * DAY) if what == "leaving" else listed      # somebody who took it back after the restore can do so again
                    u.settings = {**s, "deleteRequestedAt": s.get("deleteRequestedAt") or now, "deleteAt": at}; u.token_version = (u.token_version or 0) + 1
                    if not check:      # the same steps as a deletion asked for in the app (routes_trust.request_delete): location shares end, every phone is signed out and its push token goes
                        from .routes_orbit import end_for; end_for(db, u.id)
                        from .session_end import end; end(db, u.id, tell=False, words="deleting")
                    n["erasedLater" if what == "erase" else "leaving"] += 1
                else:      # they took their deletion back after the backup
                    if (s.get("deleteRequestedAt") or 0) > v["at"]: db.rollback(); continue      # they asked after the restore: it stands
                    s.pop("deleteAt", None); s.pop("deleteRequestedAt", None); s.pop("deleteMovedAt", None)
                    u.settings = s; n["kept"] += 1
                db.rollback() if check else db.commit()
            except Exception as e: db.rollback(); n["failed"] += 1; log.error("an account couldn't be settled (%s)", type(e).__name__)
    return n


def _own(db: Session, v: dict) -> None:
    """A list of its own from here on: the database this one was copied from may still be in use, and keeps the old one."""
    name, at = new_name(), max(M.now_ms(), v.get("at", 0) + 1, _known(db).get("at", 0) + 1)
    _write(name, at, v.get("erased") or {}, v.get("leaving") or {}); kv_put(db, "ops", "leavers", {"list": name, "at": at}); db.commit()


def run(check: bool = False, sign_out: bool = False, accounts: int | None = None, name: str | None = None) -> dict:
    from .campaigns import Campaign
    from .chat_due import HOLD, NOT_SENT, hold
    from .deadletter import URGENT, DeadLetter as D
    out: dict = {}
    with SessionLocal() as db:
        if name and not _known(db).get("list"): v = read(name)      # a backup from before the list existed; never the list of another database
        else: v = older(db)
        out["olderCopy"] = v is not None; out["keysDontFit"] = _keys_fit(db)
        def end() -> int:
            """Everybody signed out after a restore, through session_end.end (sessions, known phones and push tokens together), one person at a time
            in batches of 500 people, committed per batch: a big database never holds one huge transaction."""
            from .session_end import end as end_sessions
            n, last = 0, ""
            while True:
                who = list(db.scalars(select(M.AuthSession.user_id).where(M.AuthSession.revoked_at.is_(None), M.AuthSession.user_id > last).distinct().order_by(M.AuthSession.user_id).limit(500)))
                if not who: return n
                for uid in who: n += len(end_sessions(db, uid, tell=False, words="out"))
                db.commit(); last = who[-1]
        if v is None:
            k = _known(db)
            if sign_out and not check: out["signInsEnded"] = end(); db.commit()
            if not k.get("list"): out["note"] = "This database knows no list. If it is a restored backup, name the list: --list"; return out
            out["note"] = "Nothing to do: this database is as new as its list."
            if not check: _own(db, read(k["list"]) or {}); out["note"] += " It has a list of its own now."      # a copy made while the other one stood still
            return out
        since = _known(db).get("at"); n = _settle(db, v, True); total = sum(n.values()); out["accounts"] = n; out["accountsInAll"] = total
        db.rollback()
        if not check:
            if accounts != total and (total or accounts is not None):
                out["note"] = f"Nothing was changed. Look at --check; if {total} accounts is right, add --accounts {total}"; out["done"] = False; return out
            out["accounts"] = n = _settle(db, v, False)
        now = M.now_ms(); till = min(now, v["at"] + EVERY * 1000)      # the old server was still at work until about then; what was due or made later hasn't happened yet
        # what the clock did after the backup is not done a second time
        bulk = lambda q: db.execute(q.execution_options(synchronize_session=False)).rowcount      # noqa: E731
        out["plannedMessagesNotSent"] = bulk(update(M.ChatMsg).where(M.ChatMsg.send_at >= HOLD, M.ChatMsg.send_at <= hold(till)).values(send_at=M.ChatMsg.send_at - HOLD + NOT_SENT, at=M.ChatMsg.send_at - HOLD + NOT_SENT))
        out["oldPushesDropped"] = sum(bulk(update(D).where(D.id == d.id).values(status="dropped", error="the database was restored")) for d in db.scalars(select(D).where(D.status == "open", D.at <= till)).all()
                                      if ((d.payload or {}).get("data") or {}).get("route") not in URGENT)      # a call for help twice is better than never
        out["campaignsStopped"] = bulk(update(Campaign).where(Campaign.at <= till, (Campaign.status == "sending") | ((Campaign.status == "scheduled") & (Campaign.send_at <= till))).values(status="cancelled", note="The database was restored: it may have gone out already."))
        out["payoutsToCheck"] = len(db.scalars(select(M.Payout.id).where(M.Payout.status.not_in(("paid", "rejected", "failed"))).limit(10_000)).all())
        kv_put(db, "money", "livePayouts", {"on": False})      # a payout made since is unknown here and would be paid again: the owner allows it again after comparing with the provider
        out["livePayouts"] = "off, until the owner allows them again"
        out["backupFrom"] = since
        if check and sign_out: out["signInsToEnd"] = db.scalar(select(func.count()).select_from(M.AuthSession).where(M.AuthSession.revoked_at.is_(None)))
        if check or n["failed"]:
            db.rollback(); out["done"] = False; return out      # an account that failed: run it again, the jobs keep waiting
        if sign_out: out["signInsEnded"] = end()      # after the look: end() commits, so with --check it signed everybody out
        _own(db, v); out["done"] = True
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--check", action="store_true"); ap.add_argument("--sign-out", action="store_true"); ap.add_argument("--accounts", type=int); ap.add_argument("--list"); a = ap.parse_args()
    import app.main  # noqa: F401  every table and every hook
    from app.after_restore import run as go
    r = go(a.check, a.sign_out, a.accounts, a.list); print(json.dumps(r, indent=1)); raise SystemExit(0 if a.check or r.get("done") or not r["olderCopy"] else 1)
