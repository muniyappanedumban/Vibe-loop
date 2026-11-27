"""FSI-5: search v3 — ranking ladder with match labels, NFC, synonyms (Kovai / கோவை / Coimbatore), restricted words."""
from app.db import SessionLocal
from app import models as M
from app.search_v3 import n3, level


def town(name, about=""):
    db = SessionLocal(); t = M.Town(id=M.nid("t"), name=name, about=about, hue=1, open=True, owner_id="u4"); db.add(t); db.commit(); i = t.id; db.close(); return i

def test_levels_and_normalisation():
    assert n3("Ko​VAI  ") == "kovai" and n3("கோவை") == n3("கோவை")
    assert level("kovai", ["Kovai"]) == "exact" and level("kovai food", ["best kovai food here"]) == "phrase"
    assert level("kov", ["Kovai"]) == "prefix" and level("food", ["Kovai food"]) == "title" and level("ova", ["Kovai"]) == "partial"
    assert level("kovai", ["Coimbatore"], via_synonym=False) == "typo" and level("coimbatore", ["Coimbatore"], via_synonym=True) == "synonym"

def test_people_exact_first_and_related_apart(client, riya):
    r = client.get("/search/v3?q=@zoya.draws&type=people", headers=riya).json()
    assert r["results"][0]["id"] == "u4" and r["results"][0]["match"] == "exact"
    assert all(x["match"] != "typo" for x in r["results"])

def test_synonyms_across_scripts_hush(client, admin, riya):
    a = town("Coimbatore Creators"); b = town("கோவை நண்பர்கள்")
    for q in ("kovai", "கோவை", "coimbatore"):
        r = client.get(f"/search/v3?q={q}&module=hush&type=hoods", headers=riya).json()
        ids = {x["id"] for x in r["results"] + r["related"]}
        assert {a, b} <= ids, (q, r)
    r = client.get("/search/v3?q=coimbatore&module=hush&type=hoods", headers=riya).json()
    order = [x["match"] for x in r["results"]]
    assert order == sorted(order, key=["exact", "phrase", "prefix", "synonym", "title", "hashtag", "partial", "typo"].index)  # ladder order
    assert next(x for x in r["results"] if x["id"] == a)["match"] in ("prefix", "title") and next(x for x in r["results"] + r["related"] if x["id"] == b)["match"] == "synonym"
    assert "kovai" in r["expandedWith"]

def test_admin_synonyms_restricted_and_test_tool(client, admin, riya):
    assert client.put("/admin/search/synonyms?module=hush", json={"groups": [["x"]]}, headers=admin).status_code == 400
    assert client.put("/admin/search/synonyms?module=hush", json={"groups": [["ooty", "udhagamandalam", "ஊட்டி"]]}, headers=admin).status_code == 200
    t = town("Udhagamandalam walks")
    assert t in {x["id"] for x in client.get("/search/v3?q=ooty&module=hush&type=hoods", headers=riya).json()["results"]}
    client.put("/admin/search/restricted?module=hush", json={"words": ["banned thing"]}, headers=admin)
    r = client.get("/search/v3?q=banned%20thing%20now&module=hush", headers=riya).json()
    assert r["restricted"] and r["results"] == []
    assert client.get("/admin/search/test?q=ooty&module=hush", headers=admin).json()["expandedWith"]
    assert client.get("/admin/search/synonyms", headers=riya).status_code == 403
    db = SessionLocal(); assert {x.action for x in db.query(M.Audit).filter(M.Audit.action.like("search.%"))} >= {"search.synonyms", "search.restricted"}; db.close()

def test_save_history_per_module(client, riya):
    client.get("/search/v3?q=Kovai&module=hush&save=1", headers=riya)
    assert [h["q"] for h in client.get("/me/search-history?module=hush", headers=riya).json()] == ["kovai"]
    assert client.get("/search/v3?q=%20%20").status_code == 401
