import datetime as dt
from app.db import SessionLocal
from app import models as M
from app.models_signals import PostView
from tests.conftest import login
from app.perms import STAFF_ROLES
PLAIN = lambda q: q.filter(M.User.role.not_in(STAFF_ROLES), M.User.suspended == False, M.User.id != "usr_riya")  # noqa: E712,E731


def _seed():
    db = SessionLocal(); now = M.now_ms(); day = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    viewers = [u.id for u in PLAIN(db.query(M.User)).order_by(M.User.id).limit(4)]
    for v in viewers: db.get(M.User, v).state = "ZQ"
    p1 = M.Post(id="p_rt1", author_id="usr_riya", kind="thought", text="pongal", tags=["#Pongal", "Kolam"], sound="snd_x", audience="public", at=now)
    p2 = M.Post(id="p_rt2", author_id="usr_riya", kind="thought", text="quiet", tags=["#Secret"], audience="circle", at=now)
    db.add_all([p1, p2]); db.flush()
    for v in viewers:
        for p in (p1, p2): db.add(PostView(post_id=p.id, viewer_id=v, day=day, last_at=now, first_at=now))
    db.commit(); db.close(); return viewers

def test_compute_and_curation(client, admin):
    vs = _seed()
    r = client.get("/admin/trends/regional?state=ZQ", headers=admin).json()
    tags = {t["key"]: t["viewers"] for t in r["tags"]}
    assert tags.get("pongal") == len(vs) and "kolam" in tags and "secret" not in tags  # circle-only post never counts
    assert r["sounds"][0]["key"] == "snd_x" and r["posts"][0]["postId"] == "p_rt1"
    assert client.get("/admin/trends/regional?state=QQ", headers=admin).json()["tags"] == []
    assert client.put("/admin/trends/curation", json={"blocked": ["bad tag!"]}, headers=admin).status_code == 400
    c = client.put("/admin/trends/curation", json={"pinned": [{"tag": "#Diwali", "states": ["ZQ"]}], "blocked": ["Kolam"]}, headers=admin).json()
    assert c["blocked"] == ["kolam"] and c["pinned"][0]["tag"] == "diwali"
    db = SessionLocal(); email = db.get(M.User, vs[0]).email; db.close()
    pub = client.get("/trends/regional", headers=login(client, email)).json()  # defaults to the viewer's state
    keys = [t["key"] for t in pub["tags"]]
    assert pub["state"] == "ZQ" and keys[0] == "diwali" and "pongal" in keys and "kolam" not in keys
    db = SessionLocal(); assert db.query(M.Audit).filter_by(action="trends.curation").count() == 1; db.close()

def test_k_anonymity(client, admin):
    db = SessionLocal(); now = M.now_ms(); day = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    u = PLAIN(db.query(M.User)).order_by(M.User.id.desc()).first(); u.state = "ZK"
    db.add(M.Post(id="p_rt3", author_id="usr_riya", kind="thought", text="x", tags=["Lonely"], audience="public", at=now)); db.flush()
    db.add(PostView(post_id="p_rt3", viewer_id=u.id, day=day, last_at=now, first_at=now)); db.commit(); db.close()
    r = client.get("/admin/trends/regional?state=ZK", headers=admin).json()
    assert r["viewers"] == 1 and r["tags"] == [] and r["posts"] == []  # one viewer → nothing listed

def test_rbac(client, riya):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "support"; db.commit(); email = u.email; db.close()
    h = login(client, email)
    for hd in (h, riya):
        assert client.get("/admin/trends/regional", headers=hd).status_code == 403
        assert client.put("/admin/trends/curation", json={}, headers=hd).status_code == 403
    assert client.get("/trends/regional").status_code == 401
