"""R167-08 place capsules: OFF = 404; adults only; no position ever accepted; opens on the app's word AND the date; sealed until then even after
the date (also in /addons/capsules); erased and exported."""
from tests.r167_common import kv, on, own_off, teen, u
from app import models as M, erase_extra as E, export_kv as X
from app.db import SessionLocal

DAY = 86_400_000
PLACE = {"placeId": "pl_1", "name": "Marina Beach"}


def _open_gate(monkeypatch):
    import app.location_gate as G
    monkeypatch.setattr(G, "allowed", lambda db, u: True)


def _make(c, h, **k): return c.post("/vibe-capsules/place", headers=h, json={"title": "There", "text": "the words", "unlockAt": M.now_ms() + DAY, "place": PLACE, **k})


def test_off_by_default(client, admin, riya, dated, monkeypatch):
    _open_gate(monkeypatch); on(client, admin, "vibeCapsule")
    assert _make(client, riya).status_code == 404


def test_place_gate_closed_is_404(client, admin, riya, dated):
    on(client, admin, "vibeCapsule", "vibeCapsulePlace"); assert _make(client, riya).status_code == 404


def test_adults_only_and_no_position(client, admin, dated, monkeypatch):
    _open_gate(monkeypatch); on(client, admin, "vibeCapsule", "vibeCapsulePlace")
    assert _make(client, u(client, "u1"), place={**PLACE, "lat": 13.05, "lng": 80.28}).status_code == 422
    assert _make(client, u(client, "u1"), postId="p1").status_code == 422      # never on a Drop
    teen("u2"); assert _make(client, u(client, "u2")).status_code == 403


def test_opens_on_word_and_date_then_erased_and_exported(client, admin, riya, dated, monkeypatch):
    _open_gate(monkeypatch); on(client, admin, "vibeCapsule", "vibeCapsulePlace")
    r = _make(client, riya); assert r.status_code == 200, r.text; cid = r.json()["id"]
    assert r.json()["audience"] == "me" and r.json()["text"] is None
    assert client.post(f"/vibe-capsules/{cid}/arrived", headers=riya).status_code == 409       # before its date
    with SessionLocal() as db: c = db.get(M.Capsule, cid); c.unlock_at = M.now_ms() - 1; db.commit()
    mine = next(x for x in client.get("/addons/capsules", headers=riya).json()["mine"] if x["id"] == cid)
    assert mine["sealed"] is True and mine["text"] is None                                      # the date alone doesn't open it
    assert client.post(f"/vibe-capsules/{cid}/arrived", headers=u(client, "u1")).status_code == 404
    assert client.post(f"/vibe-capsules/{cid}/arrived", headers=riya).json()["text"] == "the words"
    assert "lat" not in str(kv("capsule_place"))
    with SessionLocal() as db:
        got, _ = X.export(db, "usr_riya"); assert got["capsule_place"][0]["name"] == "Marina Beach"
        E.run(db, "usr_riya"); db.commit()
    assert kv("capsule_place") == []


def test_own_off(client, admin, riya, dated, monkeypatch):
    _open_gate(monkeypatch); on(client, admin, "vibeCapsule", "vibeCapsulePlace")
    own_off(client, riya, "vibeCapsule"); assert _make(client, riya).status_code == 404


def test_coordinates_as_a_place_are_refused(client, admin, riya, dated, monkeypatch):
    _open_gate(monkeypatch); on(client, admin, "vibeCapsule", "vibeCapsulePlace")
    assert _make(client, riya, place={"placeId": "pl_1", "name": "Near 13.05, 80.28"}).status_code == 400
    assert _make(client, riya, place={"placeId": "13.05,80.28", "name": "Beach"}).status_code == 400
    assert kv("capsule_place") == []


def test_switch_off_falls_back_to_the_date(client, admin, riya, dated, monkeypatch):
    _open_gate(monkeypatch); on(client, admin, "vibeCapsule", "vibeCapsulePlace")
    cid = _make(client, riya).json()["id"]
    with SessionLocal() as db: c = db.get(M.Capsule, cid); c.unlock_at = M.now_ms() - 1; db.commit()
    on(client, admin, "vibeCapsule", vibeCapsulePlace=False)
    mine = next(x for x in client.get("/addons/capsules", headers=riya).json()["mine"] if x["id"] == cid)
    assert mine["sealed"] is False and mine["text"] == "the words"
