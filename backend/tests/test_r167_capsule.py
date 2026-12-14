"""R167-08 VibeCapsule (Glow part): admin OFF = 404; own off; to oneself and on one's own Drop (sealed shows no text); minors; erase and export."""
from tests.r167_common import kv, on, own_off, teen, u
from app import models as M, erase_extra as E, export_kv as X
from app.config_resolver import BASE
from app.db import SessionLocal

DAY = 86_400_000


def _on(c, admin): on(c, admin, "vibeCapsule")      # Time Capsules (addons.glow.capsules) are on in the seed


def test_off_by_default(client, riya):
    assert BASE["features"]["vibeCapsule"] is False
    assert client.get("/vibe-capsules", headers=riya).status_code == 404


def test_on_a_drop_sealed_then_open(client, admin, riya, dated):
    _on(client, admin); one = u(client, "u1")
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "later"}).json()["id"]
    r = client.post("/vibe-capsules", headers=riya, json={"title": "Wait", "text": "the secret", "unlockAt": M.now_ms() + DAY, "postId": pid}); assert r.status_code == 200, r.text
    assert client.get("/vibe-capsules", headers=riya).json()["items"][0]["postId"] == pid
    seen = client.get(f"/posts/{pid}/vibe-capsules", headers=one).json()["items"]
    assert seen[0]["title"] == "Wait" and seen[0]["text"] is None and "secret" not in str(seen)
    with SessionLocal() as db:
        c = db.get(M.Capsule, r.json()["id"]); c.unlock_at = M.now_ms() - 1; db.commit()
    assert client.get(f"/posts/{pid}/vibe-capsules", headers=one).json()["items"][0]["text"] == "the secret"
    other = client.post("/posts", headers=one, json={"kind": "thought", "text": "x"}).json()["id"]
    assert client.post("/vibe-capsules", headers=riya, json={"title": "No", "text": "x", "unlockAt": M.now_ms() + DAY, "postId": other}).status_code == 404
    from app.v2common import are_friends
    with SessionLocal() as db: stranger = next(i for i in ("u3", "u4", "u5", "u6", "m1", "m2") if not are_friends(db, "usr_riya", i))
    teen(stranger); assert client.get(f"/posts/{pid}/vibe-capsules", headers=u(client, stranger)).status_code == 404
    with SessionLocal() as db:
        got, _ = X.export(db, "usr_riya"); assert got["capsule_drop"] and got["capsule_drop_of"][0]["post"] == pid
        E.run(db, "usr_riya"); db.commit()
    assert kv("capsule_drop") == [] and kv("capsule_drop_of") == []


def test_to_oneself_and_own_off(client, admin, riya):
    _on(client, admin)
    assert client.post("/vibe-capsules", headers=riya, json={"title": "Me", "text": "hi", "unlockAt": M.now_ms() + DAY}).json()["audience"] == "me"
    assert [c["postId"] for c in client.get("/vibe-capsules", headers=riya).json()["items"]] == [None]
    own_off(client, riya, "vibeCapsule"); assert client.get("/vibe-capsules", headers=riya).status_code == 404
