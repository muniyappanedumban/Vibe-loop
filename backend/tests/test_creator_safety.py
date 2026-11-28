"""CAT10K M099 creator safety: mention permission, slow mode, editable word filter, safety digest + tips, catalogue switches."""
from app import catalog10k as K
from app.db import SessionLocal
from tests.test_social_notify import notices, mkpost
from tests.test_v6 import u

def switch(off_key: str, on: bool):
    with SessionLocal() as db:
        st = K.state(db); K.set_switch(st, off_key, "glow", None if on else False); K.save(db, st); db.commit()

def test_mention_permission(client, riya):
    a1 = u(client, "u1"); p = mkpost(client, a1)
    rh = client.get("/me", headers=riya).json()["handle"].lstrip("@")
    assert client.put("/me/creator-safety", headers=riya, json={"mentionsFrom": "nobody"}).json()["mentionsFrom"] == "nobody"
    client.post(f"/posts/{p['id']}/comments", headers=a1, json={"text": f"hey @{rh}"})
    assert not notices(client, riya, "mention")
    from app import models as M
    with SessionLocal() as db:                                                    # make sure riya doesn't follow u1
        rid = client.get("/me", headers=riya).json()["id"]; uid = client.get("/me", headers=a1).json()["id"]
        e = db.get(M.Edge, (rid, "follow", uid))
        if e: db.delete(e); db.commit()
    client.put("/me/creator-safety", headers=riya, json={"mentionsFrom": "followers"})
    client.post(f"/posts/{p['id']}/comments", headers=a1, json={"text": f"again @{rh}"})
    assert not notices(client, riya, "mention")                                   # riya doesn't follow u1
    client.put("/me/creator-safety", headers=riya, json={"mentionsFrom": "everyone"})
    client.post(f"/posts/{p['id']}/comments", headers=a1, json={"text": f"third @{rh}"})
    assert notices(client, riya, "mention")

def test_slow_mode_and_switch(client, riya):
    a1 = u(client, "u1"); p = mkpost(client, riya)
    client.put("/me/creator-safety", headers=riya, json={"slowModeSec": 60})
    assert client.post(f"/posts/{p['id']}/comments", headers=a1, json={"text": "first"}).status_code == 200
    r = client.post(f"/posts/{p['id']}/comments", headers=a1, json={"text": "second"}); assert r.status_code == 429 and "Retry-After" in r.headers
    assert client.post(f"/posts/{p['id']}/comments", headers=riya, json={"text": "author is exempt"}).status_code == 200
    switch("M099.A08", False)                                                     # staff turn the section off → no slow mode
    assert client.post(f"/posts/{p['id']}/comments", headers=a1, json={"text": "now ok"}).status_code == 200
    assert client.put("/me/creator-safety", headers=riya, json={"slowModeSec": 5}).status_code == 403
    switch("M099.A08", True)

def test_word_filter_digest_and_tips(client, riya):
    a1 = u(client, "u1"); p = mkpost(client, riya)
    assert client.put("/me/creator-safety", headers=riya, json={"guardWords": ["Rude ", "rude", "scam"]}).json()["guardWords"] == ["rude", "scam"]
    assert client.post(f"/posts/{p['id']}/comments", headers=a1, json={"text": "this is a scam"}).json()["held"] is True
    d = client.get("/me/safety-digest", headers=riya).json(); assert d["commentsHeldForReview"] >= 1 and d["days"] == 7
    assert len(client.get("/safety/tips", headers=riya).json()["items"]) >= 3
    switch("M099", False)                                                         # whole module off
    assert client.get("/safety/tips", headers=riya).status_code == 403 and client.get("/me/safety-digest", headers=riya).status_code == 403
    switch("M099", True)
