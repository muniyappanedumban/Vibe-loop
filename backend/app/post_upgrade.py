"""After `alembic upgrade head`, before the new code takes traffic: steps that are safe to run again and again (bg vibeloop2, 5 Dec).
  python -m app.post_upgrade            run them; prints what it did (no secrets, no personal data)
  python -m app.post_upgrade --check    say what would change, change nothing
1. convs.last_at: chats still without it (a migration run that was cut off) are filled the same way migration e6f8b0d2c4a5 does it,
   in batches of 500 chats, each its own transaction. Chats with no message stay NULL (they sort by their creation time).
2. Switches that must start OFF on a server whatever was saved before (once per switch, then the owner's) (the owner's rule, RELEASE_NOTES_deploy_steps): Game Rewards
   (gameRewards, rewardBadge, rewardSkin: a lawyer checks them first) and adsOutcomeBilling (pay per lead / install). They are set OFF
   in the saved base layer only when something there says otherwise (validated, versioned, in the config history and the audit as
   "system"), and only the first time: kv deploy/keep_off_done remembers, so a later deploy never undoes an admin's ON."""
import sys
import time
from sqlalchemy import inspect, text
from .db import SessionLocal, engine
from . import models as M

# KEEP_OFF is applied ONCE per switch (vibeloop3's read): kv deploy/keep_off_done records when each one was handled, and later deploys
# leave it alone, so it is the owner's switch from then on (an ON after the lawyer's or the owner's yes stays ON). Writing the base layer
# here skips settings_guard's second person: the one sanctioned exception (a deploy step, audited and in the config history as "system").
KEEP_OFF = ("gameRewards", "rewardBadge", "rewardSkin", "adsOutcomeBilling")
BATCH = 500
FILL = ("UPDATE convs SET last_at = (SELECT max(m.at) FROM chat_messages m WHERE m.conv_id = convs.id AND m.at <= :now) "
        "WHERE id = ANY(:ids) AND last_at IS NULL")


def backfill_last_at(check: bool) -> int:
    """Chats with a message and no last_at. Returns how many were (or would be) filled."""
    with engine.connect() as c:
        if "last_at" not in {col["name"] for col in inspect(c).get_columns("convs")}: return 0      # this code has no last_at: nothing to do
    n, after, now = 0, "", int(time.time() * 1000)
    while True:
        with engine.begin() as c:
            ids = [r[0] for r in c.execute(text("SELECT id FROM convs c WHERE last_at IS NULL AND id > :a AND EXISTS "
                                                "(SELECT 1 FROM chat_messages m WHERE m.conv_id = c.id AND m.at <= :now) ORDER BY id LIMIT :b"),
                                           {"a": after, "now": now, "b": BATCH})]
            if not ids: return n
            if not check: c.execute(text(FILL), {"ids": ids, "now": now})
            n += len(ids); after = ids[-1]


def keep_off(check: bool) -> list[str]:
    """The switches of KEEP_OFF that the saved base layer has ON (or not OFF). Sets them OFF unless check."""
    from . import config_resolver as R
    db = SessionLocal()
    try:
        done_row = db.get(M.KV, ("deploy", "keep_off_done")); done = dict((done_row.value or {}) if done_row else {})
        todo = [k for k in KEEP_OFF if k not in done]
        layers = R.layers(db); before = layers.get("base") or {}; base = dict(before); feats = dict(base.get("features") or {})
        on = [k for k in todo if k in feats and feats[k] is not False]
        if check or not todo: return on
        now = M.now_ms()
        if on:
            base["features"] = {**feats, **dict.fromkeys(on, False)}
            if err := R.validate_layer("base", base, layers): raise SystemExit(f"post_upgrade: the base layer did not validate: {err}")
            db.merge(M.KV(ns="config", key="base", value=base))
            from types import SimpleNamespace
            from .routes_config import _snapshot, bump
            from .security import audit
            v = bump(db); _snapshot(db, "base", before, base, SimpleNamespace(handle="system"), v, "deploy.keep_off")      # in the config history, so it can be rolled back
            audit(db, "system", "deploy.keep_off", f"{', '.join(on)} OFF v{v}")
        db.merge(M.KV(ns="deploy", key="keep_off_done", value={**done, **dict.fromkeys(todo, now)})); db.commit()      # once per switch: the owner's from now on
        return on
    finally: db.close()


def main(argv: list[str]) -> int:
    check = "--check" in argv
    filled = backfill_last_at(check); off = keep_off(check)
    word = "would fill" if check else "filled"
    print(f"post_upgrade: convs.last_at {word} {filled} chat(s); switches {'to set' if check else 'set'} OFF: {', '.join(off) or 'none (already off)'}")
    return 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
