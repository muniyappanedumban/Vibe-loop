"""L1151 Language Pulse (features.languagePulse, OFF): posts.lang set at create; GET /discover/by-language with the feed's filters."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.language_pulse import detect, LANGS


@pytest.fixture()
def on(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "languagePulse", True); cache.clear(); yield; cache.clear()


def test_detect():
    assert detect("வணக்கம் நண்பர்களே") == "ta" and detect("नमस्ते दोस्तों") == "hi" and detect("hello friends") == "en"
    assert detect("") is None and detect("12345 !!") is None
    assert set(LANGS) >= {"en", "hi", "ta", "te", "bn"}


def test_off_by_default_refused(client, riya):
    assert BASE["features"]["languagePulse"] is False
    assert client.get("/discover/by-language?lang=ta", headers=riya).status_code == 403


def test_create_stores_lang_and_lists_public_only(client, riya, admin, on):
    a = client.post("/posts", headers=riya, json={"kind": "thought", "text": "இன்று மழை பெய்கிறது"}).json()
    q = client.post("/posts", headers=riya, json={"kind": "thought", "text": "தனிப்பட்ட குறிப்பு", "audience": "quiet"}).json()
    with SessionLocal() as db: assert db.get(M.Post, a["id"]).lang == "ta"
    ids = [p["id"] for p in client.get("/discover/by-language?lang=ta", headers=admin).json()["items"]]
    assert a["id"] in ids and q["id"] not in ids
    en = [p["id"] for p in client.get("/discover/by-language?lang=en&limit=50", headers=admin).json()["items"]]
    assert a["id"] not in en


def test_bad_lang_limit_and_paging(client, riya, admin, on):
    assert client.get("/discover/by-language?lang=xx", headers=riya).status_code == 400
    assert client.get("/discover/by-language?lang=ta&limit=51", headers=riya).status_code == 422
    for i in range(3): client.post("/posts", headers=riya, json={"kind": "thought", "text": f"తెలుగు పోస్ట్ {i}"})
    r = client.get("/discover/by-language?lang=te&limit=2", headers=admin).json()
    assert len(r["items"]) == 2 and r["next"]
    r2 = client.get(f"/discover/by-language?lang=te&limit=2&before={r['next']}", headers=admin).json()
    assert not {p["id"] for p in r["items"]} & {p["id"] for p in r2["items"]}


def test_blocked_author_hidden(client, riya, admin, on):
    a = client.post("/posts", headers=riya, json={"kind": "thought", "text": "ಕನ್ನಡ ಪೋಸ್ಟ್"}).json()
    with SessionLocal() as db:
        adm = db.query(M.User).filter(M.User.email == "admin@vibeloop.app").order_by(M.User.id).first()
        db.add(M.Edge(user_id=adm.id, kind="block", target="usr_riya")); db.commit()
    try:
        assert a["id"] not in [p["id"] for p in client.get("/discover/by-language?lang=kn", headers=admin).json()["items"]]
    finally:
        with SessionLocal() as db: db.query(M.Edge).filter_by(user_id=adm.id, kind="block", target="usr_riya").delete(); db.commit()


def test_edit_updates_lang(client, riya):
    a = client.post("/posts", headers=riya, json={"kind": "thought", "text": "இன்று மழை பெய்கிறது"}).json()
    assert client.patch(f"/posts/{a['id']}", headers=riya, json={"text": "नमस्ते दोस्तों"}).status_code == 200
    with SessionLocal() as db: assert db.get(M.Post, a["id"]).lang == "hi"
