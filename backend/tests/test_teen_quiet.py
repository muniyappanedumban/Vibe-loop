import datetime as dt
from types import SimpleNamespace as NS
import pytest
from fastapi import HTTPException
from app import teen_quiet as TQ
from app.config_resolver import BASE


def test_night_window():
    at = lambda h: dt.datetime(2026, 12, 22, h, 0, tzinfo=TQ.IST)
    assert TQ.night(at(23), 22, 6) and TQ.night(at(2), 22, 6) and not TQ.night(at(12), 22, 6) and TQ.night(at(13), 12, 14)


def test_only_minor_non_mutual_at_night(monkeypatch):
    from app.db import SessionLocal
    from app import models as M, adult
    db = SessionLocal(); t = db.get(M.User, "usr_admin"); c = NS(group=False, members=["usr_riya", "usr_admin"]); u = NS(id="usr_riya")
    late = dt.datetime(2026, 12, 22, 23, 0, tzinfo=TQ.IST)
    monkeypatch.setitem(BASE["features"], "teenQuiet", True); monkeypatch.setattr(adult, "is_minor", lambda x: True)
    __import__("app.config_resolver", fromlist=["x"]).invalidate(db)
    db.query(M.Edge).filter(M.Edge.kind == "follow", M.Edge.user_id.in_(["usr_riya", "usr_admin"]), M.Edge.target.in_(["usr_riya", "usr_admin"])).delete(synchronize_session=False); db.commit()
    with pytest.raises(HTTPException): TQ.check(db, c, u, late)
    TQ.check(db, c, u, dt.datetime(2026, 12, 22, 12, 0, tzinfo=TQ.IST))
    TQ.check(db, NS(group=True, members=c.members), u, late)
    for x, y in (("usr_riya", "usr_admin"), ("usr_admin", "usr_riya")): db.merge(M.Edge(user_id=x, kind="follow", target=y))
    db.commit(); TQ.check(db, c, u, late); db.close()
