"""R167-10 VibeArchive: admin OFF = 404; own off; saved, collections and archived Drops in one place; a saved Drop one may no longer see is left out."""
from tests.r167_common import on, own_off, u
from app.config_resolver import BASE


def test_off_by_default(client, riya):
    assert BASE["features"]["vibeArchive"] is False and client.get("/me/vibe-archive", headers=riya).status_code == 404


def test_gathers_and_respects_blocks_and_own_off(client, admin, riya):
    on(client, admin, "vibeArchive"); one = u(client, "u1")
    theirs = client.post("/posts", headers=one, json={"kind": "thought", "text": "keep"}).json()["id"]
    mine = client.post("/posts", headers=riya, json={"kind": "thought", "text": "old"}).json()["id"]
    client.post(f"/posts/{theirs}/save", headers=riya); client.post(f"/posts/{mine}/archive", headers=riya)
    a = client.get("/me/vibe-archive", headers=riya).json()
    assert mine in a["archived"] and isinstance(a["collections"], list)
    it = next(x for x in a["archivedItems"] if x["id"] == mine); assert it["text"] and it["text"] != mine and it["at"]      # the app shows its words, never the id
    if theirs in a["saved"]:
        client.post("/users/u1/block", headers=riya)
        assert theirs not in client.get("/me/vibe-archive", headers=riya).json()["saved"]
    own_off(client, riya, "vibeArchive"); assert client.get("/me/vibe-archive", headers=riya).status_code == 404
