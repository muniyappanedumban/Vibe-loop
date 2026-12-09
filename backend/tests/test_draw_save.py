"""R187 (b): the drawing is saved as draw layers per photo when features.drawLayers is ON; with it OFF nothing changes (canvas.drawing).
A photo's shape comes from its photo edit (srcAr = width / height), so the layer keeps the picture's shape. An old R90 drawing is
converted only when the author saves the post again; a photo without its shape keeps its old strokes."""
import pytest
from app import config
from app.config_resolver import BASE
from tests.test_v5 import set_features


@pytest.fixture()
def post(client, riya):
    return client.post("/posts", headers=riya, json={"kind": "thought", "text": "drawn"}).json()["id"]


def flags(client, admin, on: bool):
    set_features(client, admin, darkroom=True, exportLayers=on, drawLayers=on)


def stroke(photo=0, color="#FF3366", width=36):
    return {"color": color, "width": width, "photo": photo, "points": [0.1, 0.5, 0.9, 0.5]}


def test_off_keeps_the_drawing_as_it_was(client, riya, admin, post):
    flags(client, admin, False)
    c = client.put(f"/posts/{post}/canvas", headers=riya, json={"drawing": [stroke()]}).json()["canvas"]
    assert c["drawing"][0]["points"] == [0.1, 0.5, 0.9, 0.5]
    assert not [s for s in c.get("stickers") or [] if s["kind"] == "draw"]


def test_on_saves_one_draw_layer_per_photo_with_the_photo_shape(client, riya, admin, post):
    flags(client, admin, True)
    c = client.put(f"/posts/{post}/canvas", headers=riya, json={"photos": [{"srcAr": 2.0}, {"srcAr": 0.5}],
                                                              "drawing": [stroke(0), stroke(1, "#00FF00", 8)]}).json()["canvas"]
    assert "drawing" not in c
    layers = [s for s in c["stickers"] if s["kind"] == "draw"]
    assert sorted(s["photo"] for s in layers) == [0, 1]
    by = {s["photo"]: s for s in layers}
    assert by[0]["aspect"] == 0.5 and by[1]["aspect"] == 2.0                             # height / width = 1 / srcAr
    assert by[0]["strokes"][0]["width"] == round(36 / 360, 4) and by[1]["strokes"][0]["color"] == "#00FF00"


def test_a_second_save_replaces_the_drawing_and_does_not_add_layers(client, riya, admin, post):
    flags(client, admin, True)
    client.put(f"/posts/{post}/canvas", headers=riya, json={"photos": [{"srcAr": 1.0}], "drawing": [stroke()]})
    c = client.put(f"/posts/{post}/canvas", headers=riya, json={"drawing": [stroke(0, "#0000FF")]}).json()["canvas"]
    layers = [s for s in c["stickers"] if s["kind"] == "draw"]
    assert len(layers) == 1 and layers[0]["strokes"][0]["color"] == "#0000FF"


def test_a_photo_without_its_shape_is_refused(client, riya, admin, post):
    flags(client, admin, True)
    r = client.put(f"/posts/{post}/canvas", headers=riya, json={"drawing": [stroke(0)]})
    assert r.status_code == 400


def test_an_old_r90_drawing_converts_only_when_the_author_saves_again(client, riya, admin, post):
    flags(client, admin, False)
    client.put(f"/posts/{post}/canvas", headers=riya, json={"photos": [{"srcAr": 1.0}], "drawing": [stroke()]})   # saved as it was (R90)
    flags(client, admin, True)
    c = client.put(f"/posts/{post}/canvas", headers=riya, json={"photos": [{"srcAr": 1.0}]}).json()["canvas"]     # a re-save
    assert "drawing" not in c
    layers = [s for s in c["stickers"] if s["kind"] == "draw"]
    assert len(layers) == 1 and layers[0]["strokes"][0]["width"] == round(36 / 360, 4)
