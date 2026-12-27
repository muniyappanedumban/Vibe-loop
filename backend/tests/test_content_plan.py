"""The 12-week content plan (content_plan.py, contentPlan OFF): 12 x 3 ideas in the owner's language, their own words, RAJI kept to the facts, nothing posted, export and erasure."""
from sqlalchemy import func, select
from app import content_plan as X, content_plan_words as W, export_kv, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import ok, shop      # noqa: F401
U = "/me/content-plan"

def get(x): return ok(x.c.get(U, headers=x.seller))
def lang(l):
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.settings = {**(u.settings or {}), "lang": l}; db.commit()
def no_raji(mp): mp.setattr("app.rji_models.generate", lambda *a, **q: (_ for _ in ()).throw(RuntimeError("no model")))

def test_off(shop):      # noqa: F811
    x = shop; assert BASE["features"][X.PART] is False
    assert {x.c.get(U, headers=x.seller).status_code, x.c.put(f"{U}/1/1", headers=x.seller, json={"text": "a"}).status_code, x.c.post(f"{U}/1/1/draft", headers=x.seller).status_code, x.c.delete(U, headers=x.seller).status_code} == {404}

def test_the_same_ideas_in_every_language():
    assert all(len(W.IDEAS[l][p]) == 12 and p in W.READY[l] and p in W.PHASE[l] for l in ("en", "ta", "ml") for p in ("teach", "prove", "invite"))
    for l in W.IDEAS: assert [[("{name}" in t) for t in W.IDEAS[l][p]] for p in W.IDEAS[l]] == [[("{name}" in t) for t in W.IDEAS["en"][p]] for p in W.IDEAS["en"]]

def test_twelve_weeks_their_words_and_the_language(shop, monkeypatch):      # noqa: F811
    x = shop; monkeypatch.setitem(BASE["features"], X.PART, True); no_raji(monkeypatch)
    with SessionLocal() as db: posts = db.scalar(select(func.count()).select_from(M.Post))
    p = get(x); assert [w["phase"] for w in p["weeks"]][::4] == ["teach", "prove", "invite"] and all(len(w["slots"]) == 3 for w in p["weeks"]) and p["week"] == 1 and p["counts"]["planned"] == 36 and p["over"] is False and p["weeks"][1]["slots"][2]["title"] == "Behind the counter at Selvi Foods"
    p = ok(x.c.put(f"{U}/2/3", headers=x.seller, json={"state": "posted", "title": "Our counter"})); assert p["counts"]["posted"] == 1 and get(x)["weeks"][1]["slots"][2]["title"] == "Our counter"
    assert ok(x.c.put(f"{U}/2/3", headers=x.seller, json={"title": ""}))["weeks"][1]["slots"][2]["title"] == "Behind the counter at Selvi Foods"
    lang("ta"); p = get(x); assert p["lang"] == "ta" and p["weeks"][0]["slots"][0]["title"] == W.IDEAS["ta"]["teach"][0]
    d = ok(x.c.post(f"{U}/1/1/draft", headers=x.seller, json={})); assert d["by"] == "template" and W.IDEAS["ta"]["teach"][0] in d["text"] and "Selvi Foods" in d["text"] and d["plan"]["weeks"][0]["slots"][0]["state"] == "drafted"
    assert "Ask us anything" in ok(x.c.post(f"{U}/1/1/draft", headers=x.seller, json={"lang": "en"}))["text"]; s = ok(x.c.put(f"{U}/1/1", headers=x.seller, json={"text": "My own words"}))["weeks"][0]["slots"][0]; assert s["by"] is None and s["text"] == "My own words"
    assert x.c.put(f"{U}/13/1", headers=x.seller, json={"state": "posted"}).status_code == 404 and x.c.post(f"{U}/0/1/draft", headers=x.seller).status_code == 404 and x.c.post(f"{U}/1/1/remind", headers=x.seller, json={"at": 0}).status_code == 404
    assert ok(x.c.delete(U, headers=x.seller))["counts"]["planned"] == 36; lang("en")
    with SessionLocal() as db: assert db.scalar(select(func.count()).select_from(M.Post)) == posts      # nothing is posted

def test_raji_keeps_to_the_facts(shop, monkeypatch):      # noqa: F811
    x = shop; monkeypatch.setitem(BASE["features"], X.PART, True); seen = []; monkeypatch.setattr("app.rji_ai.gate", lambda *a, **q: {"tier": "free"})
    def model(t): monkeypatch.setattr("app.rji_models.generate", lambda *a, **q: seen.append(q) or {"text": t, "source": "server", "model": "m"})
    model("Come today, only ₹10 this week!"); assert ok(x.c.post(f"{U}/9/1/draft", headers=x.seller, json={}))["by"] == "template"      # a price nobody gave
    model("See what is fresh with us. Come and look."); d = ok(x.c.post(f"{U}/9/1/draft", headers=x.seller, json={})); assert d["by"] == "model" and all(q["prefer"] == "server" for q in seen)
    assert ok(x.c.put(f"{U}/9/1", headers=x.seller, json={"text": "See what is fresh. Come."}))["weeks"][8]["slots"][0]["by"] == "model"      # changed by a person: the post still says RAJI helped

def test_their_copy_and_leaving(shop, monkeypatch):      # noqa: F811
    x = shop; monkeypatch.setitem(BASE["features"], X.PART, True); get(x); from app import erase_extra      # noqa: E702
    with SessionLocal() as db:
        assert X.NS in str(export_kv.export(db, "usr_riya")[0]) and db.get(M.KV, (X.NS, "usr_riya"))
        erase_extra.run(db, "usr_riya"); db.flush(); db.expire_all(); assert db.get(M.KV, (X.NS, "usr_riya")) is None; db.rollback()
