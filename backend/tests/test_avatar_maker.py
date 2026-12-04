"""R164 avatar maker (tab vibeloop6): strict OFF, every part checked, the same spec gives the same picture, the file is the person's own."""
import pytest
from app import models as M
from app.avatar_maker import Spec, draw
from app.config_resolver import BASE
from app.db import SessionLocal


def test_off_by_default(client, riya):
    assert BASE["features"]["avatarMaker"] is False
    assert client.post("/me/avatar-maker", headers=riya, json={}).status_code == 404


def test_same_spec_same_png_and_a_real_png():
    a, b = draw(Spec(skin=3, hair="bun", eyes="wide", extra="bindi", bg=2)), draw(Spec(skin=3, hair="bun", eyes="wide", extra="bindi", bg=2))
    assert a == b and a[:8] == b"\x89PNG\r\n\x1a\n" and a != draw(Spec())


@pytest.mark.parametrize("bad", [{"skin": 99}, {"hairColour": -1}, {"bg": 6}, {"hair": "mohawk"}, {"words": "hi"}])
def test_unknown_parts_are_refused(client, riya, monkeypatch, bad):
    monkeypatch.setitem(BASE["features"], "avatarMaker", True)
    assert client.post("/me/avatar-maker", headers=riya, json=bad).status_code in (400, 422)


def test_on_it_makes_my_own_picture(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "avatarMaker", True)
    r = client.post("/me/avatar-maker", headers=riya, json={"skin": 1, "hair": "curly", "mouth": "grin"})
    assert r.status_code == 200, r.text
    mid = r.json()["url"].split("/")[-1].split(".")[0]
    with SessionLocal() as db: f = db.get(M.MediaFile, mid); assert f.owner_id == "usr_riya" and f.mime == "image/png" and f.kind == "image"
    assert client.get(r.json()["url"], headers=riya).status_code == 200


def test_preview_saves_nothing(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "avatarMaker", True)
    with SessionLocal() as db: n = db.query(M.MediaFile).count()
    r = client.post("/me/avatar-maker/preview", headers=riya, json={"hair": "long"})
    assert r.status_code == 200 and r.json()["image"].startswith("data:image/png;base64,")
    with SessionLocal() as db: assert db.query(M.MediaFile).count() == n


def test_unused_ones_are_tidied_and_the_file_is_private(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "avatarMaker", True)
    urls = [client.post("/me/avatar-maker", headers=riya, json={"bg": i % 6}).json()["url"] for i in range(6)]
    with SessionLocal() as db:
        mine = db.query(M.MediaFile).filter(M.MediaFile.owner_id == "usr_riya", M.MediaFile.name == "avatar.png").all()
        assert len(mine) == 3 and not any(f.public for f in mine) and urls[-1].split("/")[-1].split(".")[0] in {f.id for f in mine}
