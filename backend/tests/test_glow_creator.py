"""Glow gaps batch 3 (glow_creator.py): media kit, per-Loop rules, viewer survey, contact notes, spoken-word search. All OFF."""
import pytest
from app import models as M, glow_creator as G, ranking as RK
from app.db import SessionLocal

@pytest.fixture
def on(client, monkeypatch, dated):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    for k in G.SWITCHES: monkeypatch.setitem(G.BASE["features"], k, True)

def test_all_off_by_default(client, riya):
    assert {"contactNotes", "loopRules", "spokenSearch", "viewerSurvey"} <= set(G.SWITCHES)
    for k in G.SWITCHES: assert G.BASE["features"][k] is False
    assert RK.DEFAULTS["weights"]["satisfaction"] == 0.0
    assert client.get("/me/media-kit", headers=riya).status_code == 404 and client.get("/glow/spoken?q=hello", headers=riya).status_code == 404

def test_media_kit_is_for_adults_and_only_own_numbers(on, client, riya):
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "kit"})
    d = client.get("/me/media-kit", headers=riya).json(); assert d["drops30"] >= 1 and "followers" in d
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); u.profile = {**(u.profile or {}), "birthDate": "2012-01-01", "teen": True}; db.commit()
    assert client.get("/me/media-kit", headers=riya).status_code == 403

def test_loop_rules_apply_to_reactions(on, client, riya):
    from tests.conftest import login
    with SessionLocal() as db:
        l = next(l for l in db.scalars(__import__("sqlalchemy").select(M.Loop).where(M.Loop.owner_id == "usr_riya")))
        lid = l.id
    assert client.put(f"/loops/{lid}/rules", headers=riya, json={"note": "Be specific", "anonymous": False, "textRequired": True}).status_code == 200
    with SessionLocal() as db:
        l = db.get(M.Loop, lid)
        with pytest.raises(Exception) as e: G.check_reaction(db, db.get(M.User, "u1"), l, True, "nice")
        assert "name" in str(e.value.detail)
        with pytest.raises(Exception): G.check_reaction(db, db.get(M.User, "u1"), l, False, " ")
        G.check_reaction(db, db.get(M.User, "u1"), l, False, "the hook is late")
    u4 = login(client, "u4@demo.vibeloop.app")
    assert client.put(f"/loops/{lid}/rules", headers=u4, json={"note": "x"}).status_code == 404      # only the owner

def test_worth_answers_count_per_drop_from_three(on, client, riya):
    from tests.conftest import login
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "worth it?"}).json()["id"]
    assert client.post(f"/posts/{pid}/worth", headers=riya, json={"yes": True}).status_code == 400    # not one's own
    for i, yes in (("u4", True), ("u5", True)): assert client.post(f"/posts/{pid}/worth", headers=login(client, f"{i}@demo.vibeloop.app"), json={"yes": yes}).status_code == 200
    with SessionLocal() as db: assert G.satisfaction(db, [pid]) == {}
    client.post(f"/posts/{pid}/worth", headers=login(client, "u6@demo.vibeloop.app"), json={"yes": False})
    with SessionLocal() as db: assert abs(G.satisfaction(db, [pid])[pid] - 2 / 3) < 1e-9

def test_contact_notes_private_erased_exported(on, client, riya):
    from tests.conftest import login
    assert client.put("/me/contacts/u4/note", headers=riya, json={"nick": "Chef", "note": "met at the fair", "color": "#FF6B4A"}).json()["nick"] == "Chef"
    assert client.get("/me/contacts/usr_riya/note", headers=login(client, "u4@demo.vibeloop.app")).json()["nick"] == ""    # u4 never reads riya's note about them
    assert client.put("/me/contacts/u4/note", headers=riya, json={}).status_code == 400
    from app import erase_extra, export_kv
    for ns in ("contact_note", "worth_ask"): assert ns in erase_extra.BY_PERSON and ns in export_kv.GIVEN
    assert "worth_ask" in erase_extra.BY_POST and erase_extra.BY_OWNER.get("loop_rules") == "owner" and "loop_rules" in export_kv.GIVEN

def test_spoken_search(on, client, riya):
    from tests.conftest import login
    u4 = login(client, "u4@demo.vibeloop.app"); pid = client.post("/posts", headers=u4, json={"kind": "thought", "text": "video"}).json()["id"]
    with SessionLocal() as db: db.get(M.Post, pid).edit = {"captions": [{"text": "Namaste from the hills", "at": 1}]}; db.commit()
    r = client.get("/glow/spoken?q=from the hills", headers=riya).json(); assert pid in [p["id"] for p in r["items"]] and r["searched"] == "newest 500 captioned Drops"
    with SessionLocal() as db: db.get(M.Post, pid).audience = "quiet"; db.commit()
    assert pid not in [p["id"] for p in client.get("/glow/spoken?q=from the hills", headers=riya).json()["items"]]

def test_a_note_can_be_cleared(on, client, riya):
    client.put("/me/contacts/u4/note", headers=riya, json={"nick": "Chef"})
    assert client.delete("/me/contacts/u4/note", headers=riya).json() == {"ok": True}
    assert client.get("/me/contacts/u4/note", headers=riya).json()["nick"] == ""
