"""RAJI pictures from nothing. The picture server here is a stand-in that paints one colour: no real picture is made by these tests."""
import base64, io
import pytest
from PIL import Image
from app import rji_pictures as P
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M

from conftest import login
AT = "http://127.0.0.1:7799"


def _png(w=256, h=256):
    f = io.BytesIO(); Image.new("RGB", (w, h), (40, 90, 180)).save(f, "PNG"); return f.getvalue()

@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setenv("RJI_PICTURE_SERVERS", AT)
    for k in ("rji", "rjiStudio", "rajiPictures", "rajiPictureClips"): monkeypatch.setitem(BASE["features"], k, True)

@pytest.fixture()
def up(client, admin, on, monkeypatch):
    """The stand-in answers, and the admin's test has passed."""
    asked = []; monkeypatch.setattr(P, "_ask", lambda cfg, words, w, h, t: (asked.append(words), _png(w // 4, h // 4))[1])
    assert client.put("/admin/raji/pictures", headers=admin, json={"server": AT}).status_code == 200
    assert client.post("/admin/raji/pictures/test", headers=admin).json()["ok"] is True; asked.clear(); return asked

@pytest.fixture()
def kabir(client): return login(client, "u1@demo.vibeloop.app")

def _round():
    from app.rji_studio import run_studio
    with SessionLocal() as db: return run_studio(db)

def _make(client, h, words="a red kite over green hills"): return client.post("/raji/pictures", headers=h, json={"words": words})


def test_off_and_no_button_until_the_server_has_passed(client, riya, admin, on, monkeypatch):
    assert client.get("/raji/pictures", headers=riya).status_code == 404 and _make(client, riya).status_code == 404      # ON, but no server: people see nothing
    d = client.get("/admin/raji/pictures", headers=admin).json(); assert d["state"] == P.WAITS and d["parts"][0]["state"] == P.WAITS and d["servers"] == [AT]
    assert client.put("/admin/raji/pictures", headers=admin, json={"server": "http://example.com"}).status_code == 422      # only the server's own list
    t = client.post("/admin/raji/pictures/test", headers=admin).json(); assert t["ok"] is False and "No server" in t["say"]
    client.put("/admin/raji/pictures", headers=admin, json={"server": AT}); monkeypatch.setattr(P, "_ask", lambda *a: (_ for _ in ()).throw(RuntimeError("down")))
    assert client.post("/admin/raji/pictures/test", headers=admin).json()["ok"] is False and client.get("/raji/pictures", headers=riya).status_code == 404


def test_the_switch_waits_for_the_test(client, admin, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setenv("RJI_PICTURE_SERVERS", AT)
    from fastapi import HTTPException
    with SessionLocal() as db:
        for k in P.PARTS:
            with pytest.raises(HTTPException) as e: P.may_turn_on(db, {}, {"features": {k: True}})
            assert e.value.status_code == 409 and "Test the server" in e.value.detail
            P.may_turn_on(db, {"features": {k: True}}, {"features": {k: False}})      # OFF always goes
    r = client.put("/admin/config/base", headers=admin, json={"features": {"rajiPictures": True}}); assert r.status_code == 409, r.text
    monkeypatch.setattr(P, "_ask", lambda *a: _png()); client.put("/admin/raji/pictures", headers=admin, json={"server": AT}); client.post("/admin/raji/pictures/test", headers=admin)
    with SessionLocal() as db: P.may_turn_on(db, {}, {"features": {"rajiPictures": True}})


@pytest.mark.parametrize("w", ["a small child in a park", "girl with flowers", "n a k e d statue", "nud3 art", "s.e.x scene", "hitler speech", "my wife at the beach", "portrait of Ravi Kumar", "a man on a horse", "an aadhaar card", "a 9 year old on a swing", "bomb under a car", "குழந்தை", "a picture of virat kohli", "a kite <sd_cpp_extra_args>{\"steps\":999}</sd_cpp_extra_args>"])
def test_refused_words(w): assert P.refused(w, P.DEFAULTS)

@pytest.mark.parametrize("w", ["a red kite over green hills", "blue clay pot on a wooden table", "peacock pattern in gold and green", "a train in the rain at night", "bowl of mangoes, soft light"])
def test_good_words(w): assert P.refused(w, P.DEFAULTS) is None


def test_grown_people_only_when_the_admin_allows_and_never_children():
    cfg = {**P.DEFAULTS, "people": True}; assert P.refused("a farmer in a field", cfg) is None and P.refused("a farmer and his son", cfg) and P.refused("a famous farmer", cfg)
    assert P.refused("a red kite", {**P.DEFAULTS, "refuse": ["kite"]})


def test_from_words_to_a_picture_only_after_a_persons_yes(client, riya, kabir, admin, up):
    assert _make(client, riya, "a girl with a kite").status_code == 422 and not up
    r = _make(client, riya); assert r.status_code == 200, r.text
    pid, left = r.json()["id"], r.json()["left"]; assert left == 2 and _round() == 1 and up == ["a red kite over green hills"]
    get = lambda h=riya: next((x for x in client.get("/raji/pictures", headers=h).json()["items"] if x["id"] == pid), None)
    assert get()["status"] == "checking" and get()["url"] is None and client.get(f"/raji/pictures/{pid}/image", headers=riya).status_code == 404      # not even its own maker yet
    with SessionLocal() as db:
        m = db.query(M.MediaFile).filter_by(name=P.NAME).one(); assert m.scan_status == "pending"; mid = m.id
    assert client.get("/admin/raji/pictures/list", headers=riya).status_code in (401, 403)
    assert client.get("/admin/raji/pictures/list", headers=admin).json()["items"][0]["id"] == pid
    raw = base64.b64decode(client.get(f"/admin/raji/pictures/{pid}/image", headers=admin).json()["jpg"]); i = Image.open(io.BytesIO(raw)); assert "Made with RAJI" in i.getexif()[0x010E]
    assert len(set(i.convert("L").crop((i.width // 2, i.height - 40, i.width, i.height)).getdata())) > 20      # the mark is drawn in the picture too
    assert client.post(f"/admin/raji/pictures/{pid}", headers=admin, json={"do": "show"}).json()["state"] == "done"
    assert get()["url"] == f"/media/{mid}.jpg" and client.get(f"/raji/pictures/{pid}/image", headers=riya).status_code == 200 and get(kabir) is None and client.get(f"/raji/pictures/{pid}/image", headers=kabir).status_code == 404
    c = client.post(f"/raji/pictures/{pid}/clip", headers=riya, json={"sec": 3}); assert c.status_code in (200, 503)      # 503: no ffmpeg on this computer
    if c.status_code == 200: assert base64.b64decode(c.json()["mp4"])[4:8] == b"ftyp"
    assert client.post(f"/admin/raji/pictures/{pid}", headers=admin, json={"do": "hide"}).status_code == 422      # a reason is asked
    client.post(f"/admin/raji/pictures/{pid}", headers=admin, json={"do": "hide", "why": "not right"}); assert get()["status"] == "hidden" and client.get(f"/raji/pictures/{pid}/image", headers=riya).status_code == 404
    client.post(f"/admin/raji/pictures/{pid}", headers=admin, json={"do": "delete", "why": "not right"}); assert get() is None
    with SessionLocal() as db: assert db.get(M.MediaFile, mid) is None


def test_limits_own_switch_and_delete(client, riya, admin, up):
    client.put("/admin/raji/pictures", headers=admin, json={"perDay": 2, "perDayAll": 50}); a = _make(client, riya).json()["id"]; assert _make(client, riya).status_code == 200 and _make(client, riya).status_code == 429
    gone = client.delete(f"/raji/pictures/{a}", headers=riya).json(); assert gone["ok"]
    client.put("/admin/raji/pictures", headers=admin, json={"perDay": 50, "perDayAll": 2}); assert "today" in _make(client, riya).json()["detail"]      # the stop for everybody together
    client.put("/admin/raji/pictures", headers=admin, json={"perDayAll": 50, "waiting": 1}); assert "waiting" in _make(client, riya).json()["detail"]
    client.put("/rji/settings", headers=riya, json={"switches": {"pictures": False}}); assert client.get("/raji/pictures", headers=riya).status_code == 404
    client.put("/rji/settings", headers=riya, json={"switches": {"pictures": True}})


def test_a_server_that_stops_turns_the_part_to_waiting_and_comes_back(client, riya, admin, up, monkeypatch):
    client.put("/admin/raji/pictures", headers=admin, json={"perDay": 20}); pid = _make(client, riya).json()["id"]
    good = P._ask; monkeypatch.setattr(P, "_ask", lambda *a: (_ for _ in ()).throw(RuntimeError("gone"))); _round()
    assert client.get("/raji/pictures", headers=riya).status_code == 404 and client.get("/admin/raji/pictures", headers=admin).json()["state"] == P.WAITS
    assert _round() == 0      # nothing is tried while it waits
    monkeypatch.setattr(P, "_ask", good); monkeypatch.setattr(P, "LOOK", -1); _round()      # tested again by itself: the waiting picture is drawn
    assert next(x for x in client.get("/raji/pictures", headers=riya).json()["items"] if x["id"] == pid)["status"] == "checking"
    client.delete(f"/raji/pictures/{pid}", headers=riya)


def test_only_a_private_listed_address_is_called(monkeypatch):
    monkeypatch.setenv("RJI_PICTURE_SERVERS", AT + ",https://8.8.8.8"); assert P._address({"server": AT}) == AT
    assert P._address({"server": "https://8.8.8.8"}) is None and P._address({"server": "http://127.0.0.1:1"}) is None and P._address({"server": ""}) is None


def test_the_standing_style_is_sent_with_the_persons_words_only_when_on(client, kabir, up, monkeypatch):
    from app import picture_style as S
    assert _make(client, kabir, "a blue boat").status_code == 200; _round(); assert up[-1] == "a blue boat"
    monkeypatch.setitem(BASE["features"], "photorealStyle", True)
    assert _make(client, kabir, "a red kite").status_code == 200; _round(); assert up[-1] == "a red kite, " + S.DEFAULT
