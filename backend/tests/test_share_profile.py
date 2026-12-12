"""Forward my own @ID into a Hush chat: /bridge/share type "profile" (own handle only)."""
from tests.test_shared_moods import _card


def test_share_own_profile_card(client, riya):
    me = client.get("/me", headers=riya).json(); h = me.get("handle") or me["user"]["handle"]
    r = client.post("/bridge/share", headers=riya, json={"convId": "cv_u1", "type": "profile", "id": "@" + h.lstrip("@")}); assert r.status_code == 200, r.text
    ref = _card(client, riya, r.json()["id"])
    assert ref["type"] == "profile" and ref["handle"].lstrip("@") == h.lstrip("@")


def test_cannot_share_someone_elses_id(client, riya):
    r = client.post("/bridge/share", headers=riya, json={"convId": "cv_u1", "type": "profile", "id": "somebody_else"})
    assert r.status_code == 403
