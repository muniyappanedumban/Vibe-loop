"""R-ENT-10 / vlq #126: account erasure leaves no rows in any user-linked table except the documented KEEP list."""
from sqlalchemy import text
from app.db import SessionLocal
from app import models as M
from app.routes_trust import purge_user, PURGE_KEEP, PURGE_DELETE, PURGE_EXTRA, _user_fk_columns

def _leftovers(db, uid):
    out = {}
    for t, c in [*_user_fk_columns(), *PURGE_DELETE, *PURGE_EXTRA]:
        if t in PURGE_KEEP or t == "users": continue
        n = db.execute(text(f'SELECT count(*) FROM "{t}" WHERE "{c}" = :u'), {"u": uid}).scalar()
        if n: out[f"{t}.{c}"] = n
    return out

def test_purge_leaves_nothing_but_keep_list(client, riya):
    # give the demo user data across modules: posts, chat, extras (seed already spreads u1/usr_riya across many tables)
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "to be erased"})
    db = SessionLocal(); u = db.get(M.User, "usr_riya")
    before = sum(1 for t, c in _user_fk_columns() if t not in PURGE_KEEP and db.execute(text(f'SELECT 1 FROM "{t}" WHERE "{c}" = :u LIMIT 1'), {"u": u.id}).first())
    assert before >= 5, "seed should give riya rows in several tables"
    purge_user(db, u, "test"); db.commit()
    assert _leftovers(db, "usr_riya") == {}
    u = db.get(M.User, "usr_riya")
    assert u.email.startswith("deleted+") and u.city == "" and u.pronouns == "" and (u.links or []) == [] and u.cover is None
    assert all(not p.active for p in db.query(M.Product).filter_by(creator_id="usr_riya"))
    db.close()

def test_keep_list_only_names_real_tables():
    from app.db import Base
    import app.main  # noqa: F401  (registers every model)
    names = {t.name for t in Base.metadata.sorted_tables}
    assert set(PURGE_KEEP) <= names, set(PURGE_KEEP) - names
