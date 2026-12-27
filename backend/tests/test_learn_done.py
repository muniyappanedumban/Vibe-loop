"""Finished marks on the creator guides and a certificate per section (learn_done.py, guideDone OFF): closed while off, only a readable guide can be marked, the
certificate comes with the last guide and is checkable without the name, the marks are in the export and go with the person."""
from app import erase_extra, export_kv, learn_done as X, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_r62_learn_and_windows import base

def on(client, admin, monkeypatch):
    for k in ("creatorGrowth", "learningCentre", X.PART): monkeypatch.setitem(BASE["features"], k, True)
    base(client, admin, {"creatorGrowth": True, "learningCentre": True, X.PART: True}, {"glow": {"learningCentre": True, "creatorGrowth": True}})
    with SessionLocal() as db:
        for i, slug in enumerate(("g-one", "g-two")):
            if not db.get(M.Page, slug): db.add(M.Page(slug=slug, title=f"Guide {i + 1}", summary="s", body="word " * 50, kind="guide", module="glow", published=True, order=i))
            db.merge(M.KV(ns="help", key=f"meta:{slug}", value={"category": "learningCentre"}))
        db.commit()

def test_off_and_a_guide_that_cannot_be_read(client, admin, riya, monkeypatch):
    assert BASE["features"][X.PART] is False
    assert client.get("/learn/done?module=glow", headers=riya).status_code == 404 and client.post("/learn/guides/g-one/done?module=glow", headers=riya).status_code == 404
    on(client, admin, monkeypatch); monkeypatch.setitem(BASE["features"], X.PART, False); base(client, admin, {X.PART: False})
    assert client.get("/learn/done?module=glow", headers=riya).status_code == 404      # the guides are on, the marks are not
    monkeypatch.setitem(BASE["features"], X.PART, True); base(client, admin, {X.PART: True})
    assert client.post("/learn/guides/nope/done?module=glow", headers=riya).status_code == 404 and client.post("/learn/guides/g-one/done?module=hush", headers=riya).status_code == 404      # not a guide of that side

def test_marks_certificate_check_export_and_leaving(client, admin, riya, monkeypatch):
    on(client, admin, monkeypatch); me = client.get("/me", headers=riya).json()["id"]
    r = client.get("/learn/done?module=glow", headers=riya).json(); assert r["done"] == {} and [(s["key"], s["total"], s["done"]) for s in r["sections"]] == [("learningCentre", 2, 0)] and "certificate" not in r["sections"][0]
    r = client.post("/learn/guides/g-one/done?module=glow", headers=riya).json(); assert set(r["done"]) == {"g-one"} and r["sections"][0]["done"] == 1 and "certificate" not in r["sections"][0]
    at = r["done"]["g-one"]; assert client.post("/learn/guides/g-one/done?module=glow", headers=riya).json()["done"]["g-one"] == at      # twice: the first time stays
    assert client.get("/learn/sections/learningCentre/certificate?module=glow", headers=riya).status_code == 404      # not earned yet
    r = client.post("/learn/guides/g-two/done?module=glow", headers=riya).json(); s = r["sections"][0]; assert s["done"] == 2 and s["certificate"].startswith("VL-GDE-")
    c = client.get("/learn/sections/learningCentre/certificate?module=glow", headers=riya).json()
    assert c["certificate"] == s["certificate"] and c["guides"] == ["Guide 1", "Guide 2"] and c["who"] and c["pdf"][:5] == "JVBER" and "not a qualification" in c["says"]
    v = client.get(f"/certificates/{s['certificate']}").json(); assert v["valid"] is True and v["programme"] == "Learning Centre" and "name" not in str(v).lower().replace("programme", "") and c["who"] not in str(v)
    assert client.get("/certificates/VL-GDE-0000000000000000").status_code == 404
    r = client.delete("/learn/guides/g-two/done?module=glow", headers=riya).json(); assert set(r["done"]) == {"g-one"} and r["sections"][0]["certificate"] == s["certificate"]      # earned stays
    assert client.post("/learn/guides/g-two/done?module=glow", headers=riya).json()["sections"][0]["certificate"] == s["certificate"]      # and no second number
    with SessionLocal() as db:
        assert "g-one" in str(export_kv.export(db, me)[0]) and s["certificate"] in str(export_kv.export(db, me)[0])
        assert erase_extra.run(db, me) == []; db.flush()
        assert db.get(M.KV, (X.NS, me)) is None and db.get(M.KV, ("intcert", s["certificate"])) is None; db.rollback()
