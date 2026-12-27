"""Trusted contacts (features.trustedContacts OFF): only mutual followers; staff ask; answers recorded; nothing unlocks by itself."""
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


def _mutual(a, b):
    db = SessionLocal()
    for x, y in ((a, b), (b, a)): db.merge(M.Edge(user_id=x, kind="follow", target=y))
    db.commit(); db.close()


def test_trusted_flow(client, riya, admin, monkeypatch):
    assert client.get("/me/trusted-contacts", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "trustedContacts", True)
    db = SessionLocal(); db.query(M.Edge).filter(M.Edge.kind == "follow", ((M.Edge.user_id == "usr_riya") & (M.Edge.target == "usr_admin")) | ((M.Edge.user_id == "usr_admin") & (M.Edge.target == "usr_riya"))).delete(synchronize_session=False); db.commit(); db.close()
    assert client.put("/me/trusted-contacts", headers=riya, json={"ids": ["usr_admin"]}).status_code == 400
    _mutual("usr_riya", "usr_admin")
    assert [c["id"] for c in client.put("/me/trusted-contacts", headers=riya, json={"ids": ["usr_admin", "usr_riya"]}).json()["contacts"]] == ["usr_admin"]
    assert client.post("/admin/recovery/usr_riya/ask-trusted", headers=riya, json={}).status_code in (401, 403)
    rid = client.post("/admin/recovery/usr_riya/ask-trusted", headers=admin, json={"note": "lost phone"}).json()["rid"]
    with SessionLocal() as db:      # grade 27 Dec: support asking a person's friends leaves a history line with the person as its ref
        from sqlalchemy import select
        assert db.scalar(select(M.Audit).where(M.Audit.action == "recovery.ask_trusted")).detail.startswith("usr_riya: ")
    asks = client.get("/me/vouch-asks", headers=admin).json()["asks"]
    assert rid in [a["rid"] for a in asks]
    assert client.post(f"/me/vouch-asks/{rid}", headers=admin, json={"yes": True}).json()["ok"]
    v = client.get("/admin/recovery/usr_riya/vouches", headers=admin).json()["asks"]
    assert any(x["rid"] == rid and x["yes"] == 1 for x in v)
    assert client.post(f"/me/vouch-asks/{rid}", headers=riya, json={"yes": True}).status_code == 404


def test_a_friend_can_be_chosen_and_an_old_one_taken_away(client, monkeypatch):
    """The page offers friends (27 Dec): one who doesn't follow is a friend too. Somebody chosen who is no friend any more stops nothing and can be taken away."""
    from sqlalchemy import select
    from tests.conftest import login
    monkeypatch.setitem(BASE["features"], "trustedContacts", True); h = login(client, "u1@demo.vibeloop.app"); put = lambda *i: client.put("/me/trusted-contacts", headers=h, json={"ids": list(i)})      # noqa: E731
    with SessionLocal() as db:
        f = db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == "u1")).all()[0]; f_ = db.query(M.Edge).filter(M.Edge.kind == "follow", M.Edge.user_id == f, M.Edge.target == "u1"); followed = f_.count() > 0; f_.delete(); db.commit()
    assert [c["id"] for c in put(f).json()["contacts"]] == [f]
    with SessionLocal() as db: rows = [(r.user_id, r.friend_id, r.since) for r in db.query(M.Friend).filter(((M.Friend.user_id == "u1") & (M.Friend.friend_id == f)) | ((M.Friend.user_id == f) & (M.Friend.friend_id == "u1")))]; db.query(M.Friend).filter(((M.Friend.user_id == "u1") & (M.Friend.friend_id == f)) | ((M.Friend.user_id == f) & (M.Friend.friend_id == "u1"))).delete(); db.commit()
    assert put(f).status_code == 200 and put().json()["contacts"] == [] and put(f).status_code == 400
    with SessionLocal() as db: db.add_all([M.Friend(user_id=a, friend_id=b, since=t) for a, b, t in rows] + ([M.Edge(user_id=f, kind="follow", target="u1")] if followed else [])); db.commit()
