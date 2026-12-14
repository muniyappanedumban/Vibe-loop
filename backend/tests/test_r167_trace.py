"""R167-07 VibeTrace: admin OFF = 404; own off; own moments only (also archived); keeps nothing."""
from tests.r167_common import on, own_off, u
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal


def test_off_by_default(client, riya):
    assert BASE["features"]["vibeTrace"] is False and client.get("/me/vibe-trace", headers=riya).status_code == 404


def test_own_moments_only_and_own_off(client, admin, riya):
    on(client, admin, "vibeTrace"); one = u(client, "u1")
    mine = client.post("/posts", headers=riya, json={"kind": "thought", "text": "mine"}).json()["id"]
    other = client.post("/posts", headers=one, json={"kind": "thought", "text": "theirs"}).json()["id"]
    client.post(f"/posts/{mine}/archive", headers=riya)
    with SessionLocal() as db: n = db.query(M.KV).count()
    items = client.get("/me/vibe-trace", headers=riya).json()["items"]
    ids = {i["id"] for i in items}
    assert mine in ids and other not in ids and next(i for i in items if i["id"] == mine)["archived"] is True
    with SessionLocal() as db: assert db.query(M.KV).count() == n
    own_off(client, riya, "vibeTrace"); assert client.get("/me/vibe-trace", headers=riya).status_code == 404
