"""A group @mention must not notify someone across a block (either direction) or a suspended member."""
import pytest
from app import models as M
from app.db import SessionLocal


def _mention(client, riya, *uids):
    with SessionLocal() as db:
        names = [db.get(M.User, i).handle for i in uids]
        before = {i: db.query(M.Notice).filter_by(user_id=i, kind="mention").count() for i in uids}
    r = client.post("/conv/cv_weekend/messages", headers=riya, json={"text": "hey " + " ".join(names)})
    assert r.status_code == 200, r.text   # the message itself still goes to the group
    with SessionLocal() as db:
        return {i: db.query(M.Notice).filter_by(user_id=i, kind="mention").count() - before[i] for i in uids}


def _edge(a, b):
    with SessionLocal() as db:
        db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()


def test_control_everyone_mentioned_is_notified(client, riya):
    assert _mention(client, riya, "u1", "u6") == {"u1": 1, "u6": 1}


@pytest.mark.parametrize("a,b", [("u6", "usr_riya"), ("usr_riya", "u6")])
def test_block_either_way_stops_only_that_person(client, riya, a, b):
    _edge(a, b)
    assert _mention(client, riya, "u1", "u6") == {"u1": 1, "u6": 0}


def test_suspended_member_is_not_notified(client, riya):
    with SessionLocal() as db:
        db.get(M.User, "u6").suspended = True; db.commit()
    assert _mention(client, riya, "u1", "u6") == {"u1": 1, "u6": 0}


def test_other_edges_and_other_peoples_blocks_do_not_matter(client, riya):
    _edge("u6", "u1")
    with SessionLocal() as db:
        db.add(M.Edge(user_id="u6", kind="mute_probe", target="usr_riya")); db.commit()
    assert _mention(client, riya, "u6") == {"u6": 1}


def test_muted_still_respected(client, riya):
    with SessionLocal() as db:
        c = db.get(M.Conv, "cv_weekend"); st = {k: dict(v) for k, v in (c.state or {}).items()}
        st["u6"] = {**st.get("u6", {}), "muted": True}; c.state = st; db.commit()
    assert _mention(client, riya, "u1", "u6") == {"u1": 1, "u6": 0}
