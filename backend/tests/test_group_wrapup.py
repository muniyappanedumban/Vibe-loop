"""HGV2-12 Wrapup: closing a group stops messages and joins; the owner can reopen; an end time closes it by itself."""
from sqlalchemy import select
from app.db import SessionLocal
from app import models as M
from tests.test_addons_b7 import group_conv, hdr


def test_close_and_reopen(client, riya):
    cid, (a, b) = group_conv(client, riya)
    ua = hdr(client, a)
    assert client.post(f"/conv/{cid}/close", headers=ua).status_code == 403
    g = client.post(f"/conv/{cid}/close", headers=riya).json(); assert g["closed"]
    assert client.post(f"/conv/{cid}/messages", headers=ua, json={"text": "hi"}).status_code in (403, 409)
    assert client.post(f"/conv/{cid}/members", headers=riya, json={"ids": ["u2"]}).status_code == 409
    assert client.post(f"/conv/{cid}/reopen", headers=ua).status_code == 403
    assert not client.post(f"/conv/{cid}/reopen", headers=riya).json()["closed"]
    assert client.post(f"/conv/{cid}/messages", headers=ua, json={"text": "back"}).status_code == 200


def test_end_time_closes(client, riya):
    cid, (a, _) = group_conv(client, riya)
    assert client.put(f"/conv/{cid}/wrapup", headers=riya, json={"endsAt": 1}).status_code == 400
    import time
    client.put(f"/conv/{cid}/wrapup", headers=riya, json={"endsAt": int(time.time() * 1000) + 60_000})
    db = SessionLocal(); c = db.get(M.Conv, cid); st = {k: dict(v) for k, v in c.state.items()}; st["_g"]["endsAt"] = 1; c.state = st; db.commit(); db.close()
    assert client.get(f"/conv/{cid}/group", headers=riya).json()["closed"]
    assert client.post(f"/conv/{cid}/messages", headers=hdr(client, a), json={"text": "late"}).status_code in (403, 409)
