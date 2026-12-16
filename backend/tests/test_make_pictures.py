"""Pictures and films for "Make and send": OFF by default, staff with the marketing right only, never somebody else's file."""
import base64, io
import pytest
from PIL import Image, features
from app import make_pictures as MP, models as M, render
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login


@pytest.fixture
def on(monkeypatch):
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "makeSend", True); cache.clear()

say = lambda **k: {"title": "Deepavali offers", "text": "From stores near you", "price": "₹45", **k}      # noqa: E731


def test_off_and_only_staff(client, admin, riya):
    assert client.post("/admin/make/draw", headers=admin, json=say()).status_code == 403 and client.post("/admin/make/draw", headers=riya, json=say()).status_code in (401, 403)


def test_a_picture_in_every_size(client, admin, on):
    from app.ad_pictures import SIZES
    for s, (w, h) in SIZES.items():
        r = client.post("/admin/make/draw", headers=admin, json=say(size=s, title="A long first line that has to become smaller to fit in here")); assert r.status_code == 200, r.text
        made = Image.open(io.BytesIO(base64.b64decode(r.json()["png"]))); assert made.size == (w, h)
    if features.check("raqm"): assert client.post("/admin/make/draw", headers=admin, json=say(title="தீபாவளி சலுகை")).status_code == 200


def test_never_somebody_elses_photo(client, admin, on):
    with SessionLocal() as db: db.merge(M.MediaFile(id="makepic01", owner_id="u1", mime="image/png", size=10, kind="image", name="x.png")); db.commit()
    assert client.post("/admin/make/draw", headers=admin, json=say(photo="/media/makepic01.png")).status_code == 404


@pytest.mark.skipif(not render.FFMPEG, reason="no ffmpeg here")
def test_a_film(client, admin, on):
    r = client.post("/admin/make/draw", headers=admin, json=say(size="square", moving="drop", sec=5)); assert r.status_code == 200, r.text
    assert b"ftyp" in base64.b64decode(r.json()["mp4"])[:16] and r.json()["seconds"] == 5
