"""L1706: draw on a photo before sending it in a chat (features.chatMarkup, OFF). Only the sender's own photo; a new private copy."""
import os
from PIL import Image
from app import config, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_layer_export_api import media, ME, OTHER

STROKE = {"tool": "line", "color": "#FF0000", "width": 0.05, "opacity": 1, "points": [[0.1, 0.5], [0.9, 0.5]]}


def test_off_by_default(client, riya):
    assert BASE["features"]["chatMarkup"] is False
    url = media("mk_off", ME, Image.new("RGB", (200, 200), "white"))
    assert client.post("/media/markup", json={"url": url, "strokes": [STROKE]}, headers=riya).status_code == 404


def test_drawing_is_burned_into_a_new_private_copy(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatMarkup", True)
    url = media("mk_base", ME, Image.new("RGB", (400, 300), "white"))
    r = client.post("/media/markup", json={"url": url, "strokes": [STROKE]}, headers=riya); assert r.status_code == 200, r.text
    new = r.json()["url"]; assert new != url
    from app.routes_media import MEDIA_DIR
    with Image.open(os.path.join(MEDIA_DIR, new.split("/")[-1])) as im:
        assert im.size == (400, 300)
        px = im.convert("RGB").getpixel((200, 150)); assert px[0] > 200 and px[1] < 80, px   # the red line through the middle
        assert im.convert("RGB").getpixel((200, 20))[1] > 240                                 # the rest stays white
    with SessionLocal() as db:
        f = db.get(M.MediaFile, new.split("/")[-1].split(".")[0]); assert f.owner_id == ME and f.public is False
    other = media("mk_other", OTHER, Image.new("RGB", (100, 100), "white"))      # never another person's picture
    assert client.post("/media/markup", json={"url": other, "strokes": [STROKE]}, headers=riya).status_code == 400
    bad = {**STROKE, "color": "red"}
    assert client.post("/media/markup", json={"url": url, "strokes": [bad]}, headers=riya).status_code == 422
