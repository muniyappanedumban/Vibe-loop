from sqlalchemy import select, func
from app.db import SessionLocal
from app import models as M


def _add(**kw):
    db = SessionLocal()
    try: db.add(M.Notice(**kw)); db.commit()
    finally: db.close()


def _rows(uid, kind):
    db = SessionLocal()
    try: return db.scalars(select(M.Notice).where(M.Notice.user_id == uid, M.Notice.kind == kind).order_by(M.Notice.at.desc())).all()
    finally: db.close()


def test_reactions_on_same_post_collapse(client):
    for name in ["Aanya Rao", "Kabir Shah", "Meera Iyer"]:
        _add(user_id="usr_riya", kind="reaction", title=f"{name} left an Echo on your Drop", body="10-second voice reaction", route="Comments", params={"id": "p1"})
    rows = _rows("usr_riya", "reaction")
    assert len(rows) == 1
    n = rows[0]
    assert n.params["_count"] == 3 and n.params["_actors"][0] == "Meera Iyer"
    assert n.title == "Meera Iyer and 2 others left an Echo on your Drop"


def test_different_targets_and_read_notices_stay_separate(client):
    _add(user_id="usr_riya", kind="reaction", title="Aanya Rao left an Echo on your Drop", route="Comments", params={"id": "p1"})
    _add(user_id="usr_riya", kind="reaction", title="Kabir Shah left an Echo on your Drop", route="Comments", params={"id": "p2"})
    assert len(_rows("usr_riya", "reaction")) == 2
    db = SessionLocal(); db.query(M.Notice).filter(M.Notice.kind == "reaction").update({"read": True}); db.commit(); db.close()
    _add(user_id="usr_riya", kind="reaction", title="Meera Iyer left an Echo on your Drop", route="Comments", params={"id": "p1"})
    assert len(_rows("usr_riya", "reaction")) == 3          # read ones are history, a new unread one starts a new group


def test_actionable_kinds_never_grouped(client):
    for i in range(2):
        _add(user_id="usr_riya", kind="follow_request", title=f"User{i} wants to follow you", route="FollowRequests", params={"requestId": f"r{i}"})
    assert len(_rows("usr_riya", "follow_request")) >= 2


def test_admin_switch_off(client, admin):
    client.put("/admin/config/base", headers=admin, json={"features": {"noticeGrouping": False}})
    for name in ["Aanya Rao", "Kabir Shah"]:
        _add(user_id="usr_riya", kind="reaction", title=f"{name} left an Echo on your Drop", route="Comments", params={"id": "p9"})
    assert len([n for n in _rows("usr_riya", "reaction") if (n.params or {}).get("id") == "p9"]) == 2


def test_notices_api_shows_grouped_item(client, riya):
    for name in ["Aanya Rao", "Kabir Shah"]:
        _add(user_id="usr_riya", kind="reaction", title=f"{name} left an Echo on your Drop", route="Comments", params={"id": "p7"})
    items = [n for n in client.get("/notices", headers=riya).json()["items"] if (n.get("params") or {}).get("id") == "p7"]
    assert len(items) == 1 and items[0]["params"]["_count"] == 2
