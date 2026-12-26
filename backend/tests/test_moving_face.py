"""The drawn Glow photo that moves on a profile (moving_face.py, avatarMoods OFF): five choices beside the photo they belong to, nothing else."""
from app.config_resolver import BASE
from tests.conftest import login
from tests.test_v4 import upload

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
YOU = {"hair": "Curls", "colour": 5, "skin": 2, "extra": "Glasses", "mood": "Happy"}


def test_the_face_belongs_to_its_photo(client, riya, monkeypatch):
    arjun = login(client, "u1@demo.vibeloop.app")
    save = lambda **b: client.patch("/me/profile", headers=riya, json=b); me = lambda: client.get("/me/profile", headers=riya).json(); uid = me()["id"]; seen = lambda h=arjun: client.get(f"/users/{uid}/posts", headers=h).json()["user"].get("movingFace")
    a, b = (upload(client, riya, f"{n}.png", PNG)["url"] for n in "ab")
    assert save(avatar_social=a, moving_face=YOU).status_code == 200 and me()["moving_face"] is None and seen() is None      # the switch is off: nothing is even kept
    monkeypatch.setitem(BASE["features"], "avatarMoods", True); assert me()["moving_face"] is None
    r = save(avatar_social=a, moving_face=YOU); assert r.status_code == 200, r.text
    assert r.json()["moving_face"] == me()["moving_face"] == seen() == seen(riya) == YOU
    assert save(avatar_social=a, name="Riya").json()["moving_face"] == YOU and save(tagline="Hello").json()["moving_face"] == YOU      # the same photo: it stays
    monkeypatch.setitem(BASE["features"], "avatarMoods", False); assert seen() is None and me()["moving_face"] is None; monkeypatch.setitem(BASE["features"], "avatarMoods", True)
    assert save(moving_face=None).json()["moving_face"] is None and seen() is None; assert save(moving_face=YOU).json()["moving_face"] == YOU
    assert save(avatar_social=b).json()["moving_face"] is None and seen() is None and save(avatar_social=a).json()["moving_face"] is None      # another photo ends it for good
    assert save(avatar_social=None, moving_face=YOU).json()["moving_face"] is None


def test_only_what_can_be_drawn_is_taken(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "avatarMoods", True)
    for bad in ({**YOU, "hair": "Mohawk"}, {**YOU, "colour": 6}, {**YOU, "skin": -1}, {**YOU, "note": "x"}, {k: v for k, v in YOU.items() if k != "mood"}): assert client.patch("/me/profile", headers=riya, json={"moving_face": bad}).status_code == 422
    import re; from pathlib import Path
    from app.moving_face import MovingFace
    s = (Path(__file__).resolve().parents[2] / "mobile/src/lib/moods.ts").read_text(); names = lambda n: re.findall(r"'(\w+)'", re.search(rf"\b{n} = \[(.*?)\] as const", s)[1]); from typing import get_args
    for f, n in (("hair", "HAIRS"), ("extra", "EXTRAS"), ("mood", "MOODS")): assert list(get_args(MovingFace.model_fields[f].annotation)) == names(n)
