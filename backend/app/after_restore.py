"""Coming back from a backup. A restored database has forgotten who was erased since, and would do again what the clock has done since.

Outside the database (the private media bucket, or MEDIA_DIR) lies one small list: ids of accounts erased in the last 60 days, ids and dates of those waiting for it. No names.
The database keeps the time of that list. A list newer than the database knows = the database is an older copy: no background job starts until this has run:

    python -m app.after_restore --check     what it would do
    python -m app.after_restore             does it (safe to run again)
    ... --sign-out                          also ends every sign-in: one that was ended after the backup is valid again otherwise

A restore to a point in time (RDS) loses minutes; a nightly dump loses up to a day of everything, also blocks and privacy settings: take the dump only when the other isn't possible."""
import argparse, json, logging, os, threading
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from . import models as M
from .db import SessionLocal
from .kvutil import kv_put

log = logging.getLogger("vibeloop.restore")
DAY = 86_400_000
KEEP = 60 * DAY      # longer than the oldest backup there is (35 days and 7 of old versions)
NAME = "restore/leavers.json"
waiting = False      # this process has seen that it runs on an older copy


def _file() -> str:
    from .storage import _media_dir
    return os.path.join(_media_dir(), ".leavers.json")


def read() -> dict | None:
    """None: there is no list yet. An error: it can't be read now, which is something else."""
    from . import storage as S
    if not S.is_s3():
        try:
            with open(_file(), encoding="utf-8") as f: return json.load(f)
        except FileNotFoundError: return None
    try: return json.loads(S.client().get_object(Bucket=S._bucket(), Key=NAME)["Body"].read())
    except Exception as e:
        if ((getattr(e, "response", None) or {}).get("Error") or {}).get("Code") in ("NoSuchKey", "404"): return None
        raise


def _write(v: dict) -> None:
    from . import storage as S
    data = json.dumps(v).encode()
    if S.is_s3(): S.client().put_object(Bucket=S._bucket(), Key=NAME, Body=data, **S._upload_args("leavers", "application/json")); return
    os.makedirs(os.path.dirname(_file()), exist_ok=True); tmp = _file() + ".part"
    with open(tmp, "wb") as f: f.write(data)
    os.replace(tmp, _file())


def _known(db: Session) -> int:
    row = db.get(M.KV, ("ops", "leavers"), populate_existing=True); return int(((row.value if row else None) or {}).get("at") or 0)


def older(db: Session) -> dict | None:
    """The list, when it is newer than this database."""
    v = read(); return v if v and v["at"] > _known(db) else None


def save(db: Session) -> bool:
    """Every 10 minutes. Never from an older copy: it would write over what it has forgotten."""
    old = read() or {}
    if old.get("at", 0) > _known(db): return False
    from .leaving import LIST
    now = M.now_ms(); ids = list(db.scalars(select(M.KV.key).where(M.KV.ns == LIST))); away = {}
    for i in range(0, len(ids), 1000):
        for uid, s in db.execute(select(M.User.id, M.User.settings).where(M.User.id.in_(ids[i:i + 1000]))): away[uid] = (s or {}).get("deleteAt")
    gone = {uid: at for uid, at in db.execute(select(M.Audit.detail, M.Audit.at).where(M.Audit.action == "privacy.purged", M.Audit.at > now - KEEP))}
    gone = {k: v for k, v in {**(old.get("erased") or {}), **gone}.items() if v > now - KEEP}
    if old and (old.get("erased"), old.get("leaving")) == (gone, away): return False      # nothing new: the list in place still holds
    kv_put(db, "ops", "leavers", {"at": now}); db.commit()      # the database first: a list that fails to arrive never looks newer than it
    _write({"at": now, "erased": gone, "leaving": away}); return True


def loop(stop, every_sec: int = 600):
    while not stop.wait(every_sec):
        try:
            with SessionLocal() as db: save(db)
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


def run(check: bool = False, sign_out: bool = False) -> dict:
    from .campaigns import Campaign
    from .chat_due import HOLD, NOT_SENT, hold
    from .deadletter import URGENT, DeadLetter as D
    from .erasure_hold import held
    from .leaving import leaving
    now = M.now_ms(); out: dict = {}
    with SessionLocal() as db:
        v = older(db); out["olderCopy"] = v is not None; out["keysDontFit"] = _keys_fit(db)
        if v is None: out["note"] = "Nothing to do: this database is as new as the list."; return out
        since = _known(db); gone, away = v.get("erased") or {}, v.get("leaving") or {}
        from .leaving import LIST
        here = set(db.scalars(select(M.KV.key).where(M.KV.ns == LIST)))
        todo = {"erase": sorted(gone), "leaving": sorted(set(away) - set(gone)), "kept": sorted(here - set(away) - set(gone))}
        db.rollback(); n = dict.fromkeys(("erased", "erasedLater", "leaving", "kept", "failed"), 0)
        for what, ids in todo.items():
            for uid in ids:
                try:
                    u = db.get(M.User, uid, with_for_update=True, populate_existing=True); s = dict((u.settings if u else None) or {})
                    if not u or s.get("deletedAt"): db.rollback(); continue
                    if what == "erase" and not held():
                        n["erased"] += 1
                        if not check:
                            from .routes_trust import purge_user
                            purge_user(db, u, "after a restore")
                    elif what in ("erase", "leaving"):      # hidden at once; erased on its day, or when ERASURE_HOLD ends
                        at = (away.get(uid) or now + 30 * DAY) if what == "leaving" else gone[uid]
                        if leaving(u) and s.get("deleteAt") == at: db.rollback(); continue
                        n["erasedLater" if what == "erase" else "leaving"] += 1
                        u.settings = {**s, "deleteRequestedAt": s.get("deleteRequestedAt") or now, "deleteAt": at}; u.token_version = (u.token_version or 0) + 1
                    else:      # they took their deletion back after the backup
                        n["kept"] += 1
                        for k in ("deleteAt", "deleteRequestedAt", "deleteMovedAt"): s.pop(k, None)
                        u.settings = s
                    db.rollback() if check else db.commit()
                except Exception as e: db.rollback(); n["failed"] += 1; log.error("an account couldn't be settled (%s)", type(e).__name__)
        out["accounts"] = n
        # what the clock did after the backup is not done a second time
        bulk = lambda q: db.execute(q.execution_options(synchronize_session=False)).rowcount      # noqa: E731
        out["plannedMessagesNotSent"] = bulk(update(M.ChatMsg).where(M.ChatMsg.send_at >= HOLD, M.ChatMsg.send_at <= hold(now)).values(send_at=M.ChatMsg.send_at - HOLD + NOT_SENT, at=M.ChatMsg.send_at - HOLD + NOT_SENT))
        out["oldPushesDropped"] = sum(bulk(update(D).where(D.id == d.id).values(status="dropped", error="the database was restored")) for d in db.scalars(select(D).where(D.status == "open")).all()
                                      if ((d.payload or {}).get("data") or {}).get("route") not in URGENT)      # a call for help twice is better than never
        out["campaignsStopped"] = bulk(update(Campaign).where((Campaign.status == "sending") | ((Campaign.status == "scheduled") & (Campaign.send_at <= now))).values(status="cancelled", note="The database was restored: it may have gone out already."))
        out["payoutsToCheck"] = len(db.scalars(select(M.Payout.id).where(M.Payout.status.not_in(("paid", "rejected", "failed"))).limit(10_000)).all())
        kv_put(db, "money", "livePayouts", {"on": False})      # a payout made since is unknown here and would be paid again: the owner allows it again after comparing with the provider
        out["livePayouts"] = "off, until the owner allows them again"
        if sign_out: out["signInsEnded"] = bulk(update(M.AuthSession).where(M.AuthSession.revoked_at.is_(None)).values(revoked_at=now))
        out["backupFrom"] = since
        if check or n["failed"]:
            db.rollback(); out["done"] = False; return out      # an account that failed: run it again, the jobs keep waiting
        kv_put(db, "ops", "leavers", {"at": v["at"]}); db.commit(); out["done"] = True
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--check", action="store_true"); ap.add_argument("--sign-out", action="store_true"); a = ap.parse_args()
    import app.main  # noqa: F401  every table and every hook
    from app.after_restore import run as go
    r = go(a.check, a.sign_out); print(json.dumps(r, indent=1)); raise SystemExit(0 if a.check or r.get("done") or not r["olderCopy"] else 1)
