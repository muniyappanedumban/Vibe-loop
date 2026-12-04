"""The conversation list says which group a room belongs to, only to people in that group."""
from types import SimpleNamespace as N
import pytest
from app import models as M
from app.routes_chat import conv_json, room_parent

ME = N(id="u1")
def room(members=("u1", "u2"), parent="cv_g"): return N(id="cv_r", members=list(members), state={"u1": {}, **({"_g": {"parent": parent}} if parent else {})})
def db(members): return N(get=lambda model, i: N(id="cv_g", members=list(members)) if i == "cv_g" and members is not None else None)

@pytest.mark.parametrize("r,group,want", [
    (room(), ("u1",), "cv_g"),            # in both
    (room(), ("u2",), None),              # in the room only
    (room(), None, None),                 # the group is gone
    (room(members=("u2",)), ("u1",), None),   # not in the room
    (room(parent=None), ("u1",), None),   # not a room
])
def test_single(r, group, want): assert room_parent(db(group), r, ME) == want

@pytest.mark.parametrize("r,parents,want", [(room(), {"cv_g"}, "cv_g"), (room(), set(), None), (room(members=("u2",)), {"cv_g"}, None), (room(parent=None), {"cv_g"}, None)])
def test_list_uses_the_prefetched_set_and_asks_nothing(r, parents, want): assert room_parent(None, r, ME, {"parents": parents}) == want

def test_odd_state():
    for st in (None, {}, {"_g": None}, {"_g": {}}): assert room_parent(None, N(id="c", members=["u1"], state=st), ME) is None

def test_it_is_in_the_json(client):
    c = M.Conv(id="cv_r", title="Plans", group=True, members=["u1"], state={"u1": {}, "_g": {"parent": "cv_g"}})
    pre = {"users": {}, "last": {}, "unread": {}, "keys": set(), "seals": {}, "parents": {"cv_g"}}
    from app.db import SessionLocal
    with SessionLocal() as db:      # the chat-privacy line asks the switches once per request: a real session
        me = db.get(M.User, "u1")      # a real person: the switches are resolved for them
        assert conv_json(db, c, me, pre)["parent"] == "cv_g" and conv_json(db, c, me, {**pre, "parents": set()})["parent"] is None


def test_a_hidden_groups_room_is_never_named():
    """Notices and pushes of a room are blank for the one who hid its group, and only for them."""
    from contextlib import nullcontext
    from app.vault_privacy import in_vault
    g = N(id="cv_g", state={"u1": {"vault": True}, "u2": {}, "_g": {"rooms": ["cv_r"]}})
    rows = {"cv_g": g, "cv_r": room(), "cv_x": room(parent=None)}
    d = N(get=lambda model, i: rows.get(i), no_autoflush=nullcontext())
    assert [in_vault(d, who, {"convId": c}) for who in ("u1", "u2") for c in ("cv_g", "cv_r", "cv_x")] == [True, True, False, False, False, False]
    del rows["cv_g"]; assert not in_vault(d, "u1", {"convId": "cv_r"})


# ---- HTTP (need a database)
def _of(client, h, cid): return next((c for c in client.get("/conv", headers=h).json() if c["id"] == cid), None)

def test_http_list(client, riya):
    from tests.test_addons_b7 import group_conv, hdr
    from app.db import SessionLocal
    from app import routes_chat as RC
    cid, (a, b) = group_conv(client, riya); ua = hdr(client, a)
    rid = client.post(f"/conv/{cid}/rooms", headers=riya, json={"title": "Plans", "members": [a]}).json()["id"]
    assert _of(client, riya, rid)["parent"] == cid and _of(client, ua, rid)["parent"] == cid and _of(client, riya, cid)["parent"] is None
    assert _of(client, hdr(client, b), rid) is None
    with SessionLocal() as db:            # list and single give the same answer
        me = db.get(M.User, "usr_riya"); convs = RC.my_convs(db, me); pre = RC.prefetch_convs(db, convs, me)
        assert [RC.conv_json(db, c, me, pre)["parent"] for c in convs] == [RC.conv_json(db, c, me)["parent"] for c in convs]
    with SessionLocal() as db:            # in the room but not in the group: no id
        g = db.get(M.Conv, cid); g.members = [i for i in g.members if i != a]; db.commit()
    assert _of(client, ua, rid)["parent"] is None
