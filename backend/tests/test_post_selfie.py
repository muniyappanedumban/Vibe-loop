"""L1159: react to a friend's Drop with a selfie (features.postReactionSelfie, OFF): one photo, privately to the author in Hush."""
from tests.test_v4 import upload
from tests.test_v5 import set_features
from tests.test_v6 import u

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_selfie_reaction_to_a_drop(client, riya, admin):
    pic = upload(client, riya, "me.png", PNG)["url"]
    assert client.post("/posts/p1/selfie", headers=riya, json={"url": pic}).status_code == 403          # OFF
    set_features(client, admin, postReactionSelfie=True, reactionSelfie=True)
    try:
        r = client.post("/posts/p1/selfie", headers=riya, json={"url": pic}); assert r.status_code == 200, r.text
        m = r.json(); assert m["kind"] == "file" and m.get("selfie") is True and "Reacted to your Drop" in m["text"]
        a1 = u(client, "u1")
        own = upload(client, a1, "me1.png", PNG)["url"]
        assert client.post("/posts/p1/selfie", headers=a1, json={"url": own}).status_code == 400        # never your own Drop
        assert client.post("/posts/nope/selfie", headers=riya, json={"url": pic}).status_code == 404     # only a Drop you may see
    finally:
        set_features(client, admin, postReactionSelfie=False, reactionSelfie=False)
