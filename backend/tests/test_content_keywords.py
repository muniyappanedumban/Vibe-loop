from app import content_keywords as K

TEXT = ("Best South Indian food in Coimbatore. We tried dosa and filter coffee at three Coimbatore food spots. "
        "Coimbatore food is simple and tasty. #coimbatorefood #dosa #viral")

def test_extract_from_own_words_only():
    kw = K.extract(TEXT)
    assert kw["primary"] == "coimbatore food"
    assert "dosa" in kw["secondary"] and all(w in TEXT.lower() for w in kw["secondary"])
    assert "#viral" not in kw["hashtags"] and 3 <= len(kw["hashtags"]) <= 5
    assert "#coimbatorefood" in kw["hashtags"]

def test_sources_and_blocked():
    kw = K.extract("", {"caption": "Morning yoga at home", "transcript": "yoga for beginners, slow yoga breathing"}, blocked=["yoga"])
    assert "yoga" in (kw["primary"] or "") and "transcript" in kw["from"]["yoga"] and "#yoga" not in kw["hashtags"]

def test_checks_stuffing_and_tags():
    t = "food " * 10 + "is good and nice to eat with friends #a1x #b2y #c3z #viral #viral"
    ids = {w["id"] for w in K.checks(t, K.extract(t))}
    assert {"stuffing", "repeat_tags", "generic_tags", "unrelated_tags"} <= ids

def test_seo_titles_captions():
    kw = K.extract(TEXT); w = K.checks(TEXT, kw); s = K.seo_score(TEXT, kw, w)
    assert 0 <= s["score"] <= 100 and len(s["parts"]) == 6
    ts = K.titles(kw, "Coimbatore"); assert ts and ts[0] == "Coimbatore Food" and len(ts) <= 5
    assert len(K.captions(TEXT, kw)) == 3

def test_empty():
    assert K.extract("")["primary"] is None and K.titles({"primary": None}) == []

def test_off_by_default(client, riya):
    from app.config_resolver import BASE
    assert all(BASE["features"][k] is False for k in ("contentKeywords", "keywordSuggest", "keywordSignal"))
    assert client.post("/keywords/suggest", json={"text": "hello"}, headers=riya).status_code == 404

def test_suggest_on(client, riya, monkeypatch):
    from app.config_resolver import BASE
    from app.cache import cache
    for k in ("contentKeywords", "keywordSuggest"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    r = client.post("/keywords/suggest", json={"text": TEXT, "place": "Coimbatore"}, headers=riya)
    assert r.status_code == 200, r.text; j = r.json(); assert j["keywords"]["primary"] == "coimbatore food" and j["replacesNothing"] is True

def test_signals_written(client, riya, monkeypatch):
    from app.config_resolver import BASE
    from app.cache import cache
    from app.db import SessionLocal
    from app import models as M
    monkeypatch.setitem(BASE["features"], "contentKeywords", True); cache.clear()
    pid = client.post("/posts", headers=riya, json={"text": TEXT, "kind": "thought"}).json()["id"]
    assert client.get(f"/posts/{pid}/keywords", headers=riya).status_code == 200
    with SessionLocal() as db:
        s = (db.get(M.Post, pid).canvas or {}).get("signals"); assert 0 < s["keyword"] <= 1 and s["originality"] == 1.0

def test_sweep_off_and_on(client, riya, monkeypatch):
    from app.config_resolver import BASE
    from app.cache import cache
    from app.db import SessionLocal
    from app import content_keywords as CK
    with SessionLocal() as db: assert CK.sweep(db) == 0
    client.post("/posts", headers=riya, json={"text": TEXT, "kind": "thought"})
    monkeypatch.setitem(BASE["features"], "contentKeywords", True); cache.clear()
    with SessionLocal() as db: assert CK.sweep(db) >= 1 and CK.sweep(db) == 0
