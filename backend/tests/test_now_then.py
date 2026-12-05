"""L1157 Now & Then: two labels on a side-by-side or stacked two-photo Drop, only while nowThen is on; bad labels refused."""
from app import models as M
from app.config_resolver import BASE


def test_labels(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    db = SessionLocal(); p = db.query(M.Post).filter(M.Post.author_id == "usr_riya").first()
    p.media = [{"url": "/media/a.jpg", "kind": "image"}, {"url": "/media/b.jpg", "kind": "image"}]; db.commit(); pid = p.id; db.close()
    monkeypatch.setitem(BASE["features"], "dualFrame", True); cache.clear()
    assert client.put(f"/posts/{pid}/dual", headers=riya, json={"layout": "side", "labels": ["2019", "Today"]}).status_code == 403   # nowThen OFF
    monkeypatch.setitem(BASE["features"], "nowThen", True); cache.clear()
    r = client.put(f"/posts/{pid}/dual", headers=riya, json={"layout": "side", "labels": ["2019", "Today"]}); assert r.status_code == 200, r.text
    db = SessionLocal(); assert db.get(M.Post, pid).canvas["dualLabels"] == ["2019", "Today"]; db.close()
    assert client.put(f"/posts/{pid}/dual", headers=riya, json={"layout": "side", "labels": ["", "x"]}).status_code == 400
    assert client.put(f"/posts/{pid}/dual", headers=riya, json={"layout": "side"}).status_code == 200      # no labels: they are taken off
    db = SessionLocal(); assert "dualLabels" not in db.get(M.Post, pid).canvas; db.close()
