"""Text, art and place on photos and Blinks: one validator; off = plain stickers exactly as before; what is written on a photo is found by hidden words,
shown to whoever handles a report, in the export, and gone with the account."""
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from app import layers as L, look_recipe as LR, models as M
from app.config_resolver import BASE
from app.content_prefs import post_blocked
from app.db import SessionLocal

@pytest.fixture(autouse=True)
def _no_config_cache(monkeypatch):
    """These cases flip BASE switches in-process (monkeypatch), which no config write invalidates: read the config fresh each time."""
    from app import config; monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)

T = {"kind": "text", "value": "hello", "x": 0.5, "y": 0.5}
S = lambda **k: L.Sticker(**{**T, **k})
PLAIN = {**T, "scale": 1, "rot": 0, "color": "#FFFFFF", "photo": 0}
EXTRA = [{"anim": "fade"}, {"align": "left"}, {"outline": True}, {"tag": "place"}, {"kind": "art", "value": "diya"}]


# ---- no database ----
@pytest.mark.parametrize("on", [True, False])

def test_plain_stickers_are_stored_as_before(on): assert L.check([S()], on) == [PLAIN] and L.check([S(value=" hi ", x=0.123456)], on)[0] | {} == {**PLAIN, "value": "hi", "x": 0.1235}

@pytest.mark.parametrize("k", EXTRA)
def test_off_refuses_everything_new(k):
    with pytest.raises(HTTPException) as e: L.check([S(**k)], False)
    assert e.value.status_code == 400

@pytest.mark.parametrize("k", EXTRA)
def test_on_stores_only_what_was_set(k): assert L.check([S(**k)], True) == [{**PLAIN, **k}]

@pytest.mark.parametrize("k", [{"anim": "spin"}, {"align": "justify"}, {"outline": False}, {"tag": "person"}, {"kind": "html"}, {"value": ""}, {"value": "x" * 41}, {"x": -0.1}, {"y": 1.1}, {"x": float("nan")}, {"scale": 5}, {"scale": float("nan")}, {"rot": 181}, {"photo": 20}])
def test_bad_values(k):
    with pytest.raises(ValidationError): S(**k)

@pytest.mark.parametrize("k", [{"color": "red"}, {"value": "   "}, {"kind": "art", "value": "logo"}, {"kind": "emoji", "value": "ab"}, {"kind": "moji", "value": "1001"}, {"kind": "emoji", "value": "😀", "tag": "place"}, {"kind": "art", "value": "diya", "tag": "place"}, {"value": "Salem 7", "tag": "place"}])
def test_refused(k):
    with pytest.raises(HTTPException): L.check([S(**k)], True)

@pytest.mark.parametrize("v", ["Salem", "Dharmapuri, Tamil Nadu", "St. Thomas Mount", "தர்மபுரி", "दिल्ली", "কলকাতা", "Al-Khobar"])
def test_place_names(v): assert L.place_ok(v)

@pytest.mark.parametrize("v", ["636701", "Salem 7", "12.12, 78.15", "१२.१२", "@salem", "https://x.in", "Salem 📍", "", " . ", "-", "a/b"])
def test_not_a_place(v): assert not L.place_ok(v)

def test_under_18_in_public():
    with pytest.raises(HTTPException): L.check([S(tag="place", value="Salem")], True, teen_public=True)
    assert L.check([S(anim="fade")], True, teen_public=True) and L.check([S(tag="place", value="Salem")], True)

def test_words():
    c = {"caption": {"text": "cap"}, "stickers": [{**T}, {"kind": "emoji", "value": "😀"}, {"kind": "art", "value": "diya"}, {**T, "value": "two"}, "x", None], "photos": [1]}
    assert L.post_words(c) == "cap hello two"
    for bad in (None, {}, [], "x", {"stickers": "x"}, {"stickers": 5}, {"caption": "x"}, {"caption": {}}): assert L.post_words(bad) == ""

def test_hidden_words_see_the_photo_text():
    p = M.Post(id="x", author_id="a", kind="photo", text="fine", tags=[], canvas={"stickers": [{**T, "value": "Big  SPOILER"}]})
    prefs = lambda w: {"interested": {}, "ni": {}, "hide": {}, "mute": {"keyword": {w}}, "muteScopes": {}}
    assert post_blocked(prefs("big spoiler"), p) and post_blocked(prefs("fine"), p) and not post_blocked(prefs("other"), p)
    p.canvas = None; assert not post_blocked(prefs("spoiler"), p)

def test_without_places():
    c = {"aspect": "1:1", "stickers": [{**T}, {**T, "tag": "place"}]}
    assert L.without_places(c) == {"aspect": "1:1", "stickers": [{**T}]} and len(c["stickers"]) == 2
    for same in (None, {}, {"stickers": "x"}, {"stickers": [{**T}]}): assert L.without_places(same) is same

@pytest.mark.parametrize("v", L.THEME)
def test_theme(v):
    s = S(kind="theme", value=v); assert L.check([s], True) == [{**PLAIN, "kind": "theme", "value": v}]
    for items, on in (([s], False), ([s, s], True), ([S(kind="theme", value=v, anim="pop")], True), ([S(kind="theme", value="logo")], True)):
        with pytest.raises(HTTPException): L.check(items, on)

def test_art_is_the_apps_list():
    import pathlib, re
    ts = (pathlib.Path(L.__file__).parents[2] / "mobile/src/lib/layers.ts").read_text(); assert tuple(re.findall(r"'(\w+)'", re.search(r"ARTS = \[(.*?)\]", ts)[1])) == L.ART
    reg = (pathlib.Path(L.__file__).parents[2] / "docs/registers/ART_LICENCES.md").read_text(); assert all(re.search(rf"\b{a}\b", reg) for a in L.ART)

def test_blink_check(monkeypatch):
    import app.routes_trust as RT
    monkeypatch.setattr(LR, "on", lambda db, u: True); monkeypatch.setattr(RT, "is_teen", lambda u: True)
    assert LR.check_layers(None, None, None, True) == [] and LR.check_layers(None, None, [S(photo=3)], True) == [PLAIN]
    for items, pub in (([S(kind="moji", value="5")], False), ([S(tag="place", value="Salem")], True)):
        with pytest.raises(HTTPException): LR.check_layers(None, None, items, pub)
    assert LR.check_layers(None, None, [S(tag="place", value="Salem")], False)
    monkeypatch.setattr(LR, "on", lambda db, u: False)
    with pytest.raises(HTTPException): LR.check_layers(None, None, [S()], False)


# ---- with the app ----
@pytest.fixture()
def on(monkeypatch): monkeypatch.setitem(BASE["features"], "lookRecipes", True)

def _drop(**kw):
    with SessionLocal() as db: db.add(M.Post(**{"id": "ly_drop", "author_id": "usr_riya", "kind": "photo", "text": "x", "audience": "public", "at": M.now_ms(), **kw})); db.commit()
def _teen(v=True):
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "teen": v}; db.commit()
PLACE = {**T, "value": "Salem", "tag": "place"}

def test_drop(client, riya, on):
    _drop(); r = client.put("/posts/ly_drop/canvas", headers=riya, json={"stickers": [{**T, "anim": "pop"}, PLACE]}); assert r.status_code == 200, r.text
    assert [s.get("tag") for s in client.get("/posts/ly_drop", headers=riya).json()["canvas"]["stickers"]] == [None, "place"]

def test_drop_off(client, riya):
    _drop(); assert client.put("/posts/ly_drop/canvas", headers=riya, json={"stickers": [{**T, "anim": "pop"}]}).status_code == 400
    assert client.put("/posts/ly_drop/canvas", headers=riya, json={"stickers": [T]}).json()["canvas"]["stickers"] == [PLAIN]

@pytest.mark.parametrize("aud,code", [("public", 400), ("circle", 200)])
def test_under_18_drop(client, riya, on, aud, code):
    _drop(audience=aud); _teen(); assert client.put("/posts/ly_drop/canvas", headers=riya, json={"stickers": [PLACE]}).status_code in (code, 403)

def test_under_18_drop_made_public_later_loses_the_place(client, riya, on, monkeypatch):
    import app.routes_trust as RT
    _drop(audience="circle", canvas={"stickers": [PLAIN, PLACE]}); monkeypatch.setattr(RT, "is_teen", lambda u: True); monkeypatch.setattr(RT, "consent_block", lambda db, u: None)
    assert client.patch("/posts/ly_drop", headers=riya, json={"audience": "public"}).json()["canvas"]["stickers"] == [PLAIN]

def test_blink(client, riya, on, monkeypatch):
    body = {"id": "ly_blink", "text": "x", "layers": [{**T, "anim": "wave"}]}
    r = client.post("/sparks", headers=riya, json=body); assert r.status_code == 200 and r.json()["layers"] == [{**PLAIN, "anim": "wave"}]
    s = next(s for s in client.get("/bootstrap", headers=riya).json()["social"]["sparks"] if s["id"] == "ly_blink"); assert s["layers"][0]["value"] == "hello" and "recipe" not in s
    assert client.post("/sparks", headers=riya, json={**body, "id": "ly_b2", "layers": [T] * 11}).status_code == 422
    monkeypatch.setitem(BASE["features"], "lookRecipes", False); assert client.post("/sparks", headers=riya, json={**body, "id": "ly_b3"}).status_code == 400
    with SessionLocal() as db: assert db.get(M.Spark, "ly_b3") is None

def test_report_and_export_show_the_words(client, riya):
    from app.routes_speakup import post_note
    from app.routes_trust import _on_photo
    _drop(canvas={"stickers": [PLAIN]})
    with SessionLocal() as db: p = db.get(M.Post, "ly_drop"); assert post_note(p) == {"onPhoto": "hello"} and _on_photo(p) == {"textOnPhoto": "hello"}

def test_account_erased(client, riya, on):
    from app.routes_trust import purge_user
    _drop(canvas={"stickers": [PLAIN]}); client.post("/sparks", headers=riya, json={"id": "ly_blink", "text": "x", "layers": [T]})
    with SessionLocal() as db: purge_user(db, db.get(M.User, "usr_riya"), "test"); db.commit()
    with SessionLocal() as db: assert db.get(M.Post, "ly_drop").canvas is None and db.get(M.KV, (LR.NS, "ly_blink")) is None


def test_draft_only_name_and_hidden_are_never_stored():
    """R187 (vibeloop1, 11 Dec): a layer's `name` and `hidden` live in the draft only. The app never sends them (a hidden layer isn't
    posted at all); if a client sends them anyway, the server keeps neither, so a viewer can't read a draft-only name."""
    stored = L.check([L.Sticker(kind="text", value="hi", x=0.5, y=0.5, name="my label", hidden=True)], True)
    assert stored and "name" not in stored[0] and "hidden" not in stored[0]


def test_a_draft_keeps_name_and_hidden_and_posting_strips_them(client, riya):
    """R187 (vibeloop1, 11 Dec): saved to the server and reopened, a draft keeps each layer's name and hidden; posting stores neither."""
    layers = [{**T, "id": "l1", "name": "my label"}, {**T, "id": "l2", "value": "secret", "hidden": True}]
    assert client.put("/me/drafts/dr_layers", headers=riya, json={"kind": "post", "body": {"text": "x", "layers": layers}, "device": "phone"}).status_code == 200
    items = client.get("/me/drafts", headers=riya).json()["items"]           # reopened: the list the app reads drafts from
    back = next(d for d in items if d["id"] == "dr_layers")["body"]["layers"]
    assert back[0]["name"] == "my label" and back[1]["hidden"] is True        # the draft round-trip keeps both
    _drop(); r = client.put("/posts/ly_drop/canvas", headers=riya, json={"stickers": [{**T, "name": "my label", "hidden": True}]})
    assert r.status_code == 200, r.text
    assert r.json()["canvas"]["stickers"] == [PLAIN]                           # a client that sends them anyway: neither is stored
