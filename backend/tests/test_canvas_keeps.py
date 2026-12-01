"""Saving photo edits, audio or a caption must not lose what else a post keeps in canvas (videoFormat, aspect, products, link, question)."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.routes_signature import LAYERS, CanvasIn, canvas_base

REST = {"videoFormat": "short", "aspect": "4:5", "products": ["p1"], "link": {"url": "https://x.in"}, "question": {"q": "?"}, "later": 1}
FULL = {**REST, "audio": {"url": "/media/a.m4a"}, "caption": {"text": "x"}, "photos": [1], "stickers": [1], "drawing": [1]}

def test_photo_edits_keep_everything_but_the_darkroom_layers(): assert canvas_base(FULL, False) == {**REST, "audio": FULL["audio"], "caption": FULL["caption"]}
def test_audio_and_caption_replace_both_and_keep_the_rest(): assert canvas_base(FULL, True) == REST
def test_empty(): assert canvas_base(None, True) == {} == canvas_base({}, False)
def test_the_stored_canvas_is_not_changed():
    old = dict(FULL); canvas_base(old, False)["x"] = 1; assert old == FULL
def test_every_layer_a_person_can_send_is_one(): assert set(CanvasIn.model_fields) == set(LAYERS)

@pytest.mark.parametrize("body", [{"photos": [{"rotate": 90}]}, {"photos": None}, {"caption": {"text": "hi", "color": "#FFFFFF", "y": 0.5}}])
def test_the_route(client, riya, body):
    with SessionLocal() as db: db.add(M.Post(id="cv_keep", author_id="usr_riya", kind="photo", text="x", audience="public", at=M.now_ms(), canvas=dict(REST))); db.commit()
    r = client.put("/posts/cv_keep/canvas", headers=riya, json=body); assert r.status_code == 200, r.text
    with SessionLocal() as db: got = db.get(M.Post, "cv_keep").canvas
    assert {k: got.get(k) for k in REST} == REST
