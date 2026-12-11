"""Lens strength (features.lookRecipes): off = as before, stored exactly, shown only for its own lens, kept through rendering and edits."""
import math
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from app import look_recipe as LR, models as M, render
from app.config_resolver import BASE
from app.db import SessionLocal
from app.post_edit import edit_json
from tests.conftest import login

R = {"look": "warm", "strength": 0.4}


# ---- no database ----
@pytest.fixture(autouse=True)
def _no_config_cache(monkeypatch):
    """These cases flip BASE switches in-process (monkeypatch), which no config write invalidates: read the config fresh each time."""
    from app import config; monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)

def test_off_by_default(): assert BASE["features"]["lookRecipes"] is False

@pytest.mark.parametrize("bad", [{}, {"look": "warm"}, {"strength": 0.5}, {**R, "strength": 0.19}, {**R, "strength": 1.01}, {**R, "strength": math.nan}, {**R, "strength": math.inf}, {**R, "strength": None}, {**R, "look": ""}, {**R, "look": "x" * 21}, {**R, "text": "hi"}])
def test_only_look_and_strength(bad):
    with pytest.raises(ValidationError): LR.Recipe(**bad)

def test_strength_only_weakens(): assert LR.Recipe(look="warm", strength=1).strength == 1 and LR.Recipe(look="warm", strength=0.2)

@pytest.mark.parametrize("r,lens,want", [(R, "warm", R), ({**R, "x": 1}, "warm", R), (R, "cool", None), (R, None, None), ({**R, "strength": 3}, "warm", None), ({**R, "strength": "0.4"}, "warm", None),
                                         ({**R, "strength": True}, "warm", None), ({**R, "strength": math.nan}, "warm", None), ("x", "warm", None), (None, None, None), ({}, None, None)])
def test_only_a_proper_recipe_goes_out(r, lens, want): assert LR.clean(r, lens) == want

def test_edit_json():
    e = lambda x, lens="warm", looks=True: edit_json(x, None, True, lens, looks)
    assert e({"recipe": R}) == {"recipe": R} and e({"trimStart": 1, "recipe": R}) == {"trimStart": 1, "recipe": R}
    assert e({"recipe": R}, looks=False) is None and e({"trimStart": 1, "recipe": R}, looks=False) == {"trimStart": 1}
    assert e({"recipe": R}, lens="cool") is None and e({"recipe": {**R, "gps": [1, 2]}}) == {"recipe": R}
    assert edit_json({"recipe": R}) is None and edit_json({"recipe": R}, lens="warm") is None and edit_json({"trimStart": 1}) == {"trimStart": 1} and edit_json({}) == {}

def test_check(monkeypatch):
    monkeypatch.setattr(LR, "on", lambda db, u: True); c = lambda s, lens="warm", media=True, look="warm": LR.check(None, None, LR.Recipe(look=look, strength=s), lens, media)
    assert c(0.4) == R and c(0.404) == R and c(1) is None and c(0.999) is None and LR.check(None, None, None, "warm") is None
    for kw in ({"lens": "cool"}, {"lens": None}, {"lens": "none", "look": "none"}, {"media": False}):
        with pytest.raises(HTTPException) as x: c(0.4, **kw)
        assert x.value.status_code == 400
    monkeypatch.setattr(LR, "on", lambda db, u: False)
    with pytest.raises(HTTPException): c(0.4)
    assert LR.check(None, None, None, "warm") is None      # nothing sent: never refused


# ---- with the app ----
def _media(i="lr00media", kind="image", owner="usr_riya"):
    with SessionLocal() as db: db.merge(M.MediaFile(id=i, owner_id=owner, mime="image/jpeg" if kind == "image" else "video/mp4", size=1, kind=kind, at=M.now_ms())); db.commit()
    return f"/media/{i}.{'jpg' if kind == 'image' else 'mp4'}"

def _post(client, h, **kw): return client.post("/posts", headers=h, json={"id": "lr_post", "kind": "photo", "text": "x", "mood": "Happy", "interest": "Life", "mediaUrl": _media(), "lens": "warm", **kw})

@pytest.fixture()
def on(monkeypatch): monkeypatch.setitem(BASE["features"], "lookRecipes", True)

def test_off_is_refused_and_a_plain_lens_still_works(client, riya):
    assert _post(client, riya, recipe=R).status_code == 400
    r = _post(client, riya); assert r.status_code == 200 and r.json()["lens"] == "warm" and r.json()["edit"] is None

def test_a_photo_keeps_it_and_others_see_it(client, riya, on):
    r = _post(client, riya, recipe=R); assert r.status_code == 200 and r.json()["edit"] == {"recipe": R} and r.json()["lens"] == "warm"
    p = client.get("/posts/lr_post", headers=login(client, "u1@demo.vibeloop.app")).json(); assert p["edit"] == {"recipe": R}
    assert _post(client, riya, recipe=R).json()["edit"] == {"recipe": R}      # sent again by the outbox

def test_switched_off_later_it_is_kept_but_not_sent(client, riya, on, monkeypatch):
    _post(client, riya, recipe=R); monkeypatch.setitem(BASE["features"], "lookRecipes", False)
    assert client.get("/posts/lr_post", headers=riya).json()["edit"] is None
    with SessionLocal() as db: assert db.get(M.Post, "lr_post").edit == {"recipe": R}

@pytest.mark.parametrize("kw", [{"recipe": {**R, "look": "cool"}}, {"lens": None, "recipe": R}, {"kind": "thought", "mediaUrl": None, "recipe": R}])
def test_refused(client, riya, on, kw): assert _post(client, riya, **kw).status_code == 400

def test_full_strength_is_not_stored(client, riya, on): assert _post(client, riya, recipe={**R, "strength": 1}).json()["edit"] is None

def test_first_photo_replaced_keeps_the_lens_strength_and_drops_the_trim(client, riya, on):
    _post(client, riya, recipe=R)
    with SessionLocal() as db: db.get(M.Post, "lr_post").edit = {"trimStart": 1, "trimEnd": 2, "recipe": R}; db.commit()
    r = client.patch("/posts/lr_post", headers=riya, json={"media": [{"url": _media("lr01media")}]}); assert r.status_code == 200 and r.json()["edit"] == {"recipe": R}

def test_rendering_keeps_it():
    """Read from the source: the finished edit is a new dict, so what must survive is named there."""
    import inspect, re; assert re.search(r'k\.startswith\("duet"\) or k in \([^)]*"recipe"', inspect.getsource(render))   # the recipe survives a render (the kept-keys tuple also holds the video effects)

def test_blink(client, riya, on, monkeypatch):
    body = {"id": "lr_blink", "text": "x", "lens": "warm", "mediaUrl": _media(), "recipe": R}
    assert client.post("/sparks", headers=riya, json=body).json()["recipe"] == R and client.post("/sparks", headers=riya, json=body).json()["recipe"] == R
    see = lambda: next(s for s in client.get("/bootstrap", headers=riya).json()["social"]["sparks"] if s["id"] == "lr_blink")
    assert see()["recipe"] == R and next(s for s in client.get("/me/blinks/archive", headers=riya).json()["items"] if s["id"] == "lr_blink")["recipe"] == R
    monkeypatch.setitem(BASE["features"], "lookRecipes", False); assert "recipe" not in see()

@pytest.mark.parametrize("kw", [{"recipe": {**R, "look": "cool"}}, {"mediaUrl": None}, {"lens": None}])
def test_blink_refused(client, riya, on, kw): assert client.post("/sparks", headers=riya, json={"text": "x", "lens": "warm", "mediaUrl": _media(), "recipe": R, **kw}).status_code == 400

def test_a_blink_list_costs_one_query(client, riya, on):
    with SessionLocal() as db:
        s = [M.Spark(id=f"lr{i}", author_id="usr_riya", hue=1, text="x", lens="warm", at=M.now_ms()) for i in range(5)]; db.add_all(s); db.add_all([M.KV(ns=LR.NS, key=x.id, value=R) for x in s]); db.commit()
        from sqlalchemy import event; u = db.get(M.User, "usr_riya"); LR.on(db, u); [x.lens for x in s]; n = []
        f = lambda *a: n.append(a[2]); event.listen(db.get_bind(), "before_cursor_execute", f)
        try: out = LR.blinks(db, u, s)
        finally: event.remove(db.get_bind(), "before_cursor_execute", f)
        assert len(out) == 5 and len(n) == 1
