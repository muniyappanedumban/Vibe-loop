"""R164 snap score (tab vibeloop6): strict OFF, adults only, hidden unless chosen, friends or everyone, never across a block."""
from tests.conftest import login
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal


def _snaps(client, riya):
    from tests.test_addons import friend_conv
    cid, m = friend_conv(client, riya)
    with SessionLocal() as db:
        for i in range(3): db.add(M.ChatMsg(id=f"sn_r{i}", conv_id=cid, sender="usr_riya", kind="snap", text=""))
        db.add(M.ChatMsg(id="sn_u", conv_id=cid, sender=m, kind="snap", text="")); db.add(M.ChatMsg(id="sn_t", conv_id=cid, sender=m, kind="text", text="hi"))
        db.add(M.ChatMsg(id="sn_d", conv_id=cid, sender=m, kind="snap", text="", deleted=True)); db.commit()
    return m


def test_off_by_default(client, riya):
    assert BASE["features"]["snapScore"] is False
    assert client.get("/users/usr_riya/snap-score", headers=riya).status_code == 404


def test_counts_and_who_sees(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "snapScore", True)
    m = _snaps(client, riya); u2 = login(client, f"{m}@demo.vibeloop.app")
    assert client.get("/users/usr_riya/snap-score", headers=riya).json() == {"score": 4, "who": "nobody"}   # 3 sent + 1 received; text and deleted don't count
    assert client.get("/users/usr_riya/snap-score", headers=u2).status_code == 404                       # nobody by default
    assert client.put("/me/snap-score", headers=riya, json={"who": "everyone"}).json() == {"who": "everyone"}
    assert client.get("/users/usr_riya/snap-score", headers=u2).json() == {"score": 4}
    assert client.put("/me/snap-score", headers=riya, json={"who": "all"}).status_code == 422


def test_a_teen_has_none(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "snapScore", True)
    from app import snap_score, routes_trust
    monkeypatch.setattr(routes_trust, "is_teen", lambda u: u.id == "usr_riya")
    assert client.get("/users/usr_riya/snap-score", headers=riya).status_code == 404
