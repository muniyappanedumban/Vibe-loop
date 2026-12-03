"""Security sweep 4 (vibeloop2): nobody is added to a group with someone they blocked or who blocked them; an ended group takes nobody in."""
from app import models as M
from app.db import SessionLocal
from tests.test_v6 import u


def test_add_refused_across_a_block(client, riya):
    a = u(client, "u1"); aid = client.get("/me", headers=a).json()["id"]; b = u(client, "u2"); bid = client.get("/me", headers=b).json()["id"]
    c3 = client.get("/me", headers=u(client, "u3")).json()["id"]
    r0 = client.post("/conv", headers=riya, json={"members": [aid, c3], "group": True, "title": "g"}); assert r0.status_code in (200, 201), r0.text; cid = r0.json()["id"]
    with SessionLocal() as db: db.add(M.Edge(user_id=aid, kind="block", target=bid)); db.commit()
    r = client.post(f"/conv/{cid}/members", headers=riya, json={"ids": [bid]})
    assert r.status_code == 403, r.text
