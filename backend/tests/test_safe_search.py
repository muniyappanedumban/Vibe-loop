from conftest import login
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


def post(uid, text):
    db = SessionLocal(); p = M.Post(id=M.nid("p"), author_id=uid, kind="thought", text=text); db.add(p); db.commit(); i = p.id; db.close(); return i

def ids(r): return {x["id"] for x in r["results"] + r["related"]}


def test_off_by_default(client, riya):
    assert client.get("/me/safe-search", headers=riya).json() == {"available": False, "on": False, "locked": False}
    assert "safeSearch" not in client.get("/search/v3?q=zebra", headers=riya).json()


def test_safe_search(client, riya, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "safeSearch", True)
    a = post("u4", "zebracrossing night photos"); b = post("u4", "zebracrossing morning walk")
    me = client.get("/search/v3?q=zebracrossing&type=posts", headers=riya).json(); assert {a, b} <= ids(me) and me["safeSearch"]
    assert client.put(f"/admin/labels/post/{a}", headers=riya, json={"sensitive": True}).status_code == 403
    assert client.put(f"/admin/labels/post/{a}", headers=admin, json={"sensitive": True}).json()["sensitive"]
    r = client.get("/search/v3?q=zebracrossing&type=posts", headers=riya).json()
    assert a not in ids(r) and b in ids(r) and r["safeFiltered"]
    author = login(client, "u4@demo.vibeloop.app")
    assert a in ids(client.get("/search/v3?q=zebracrossing&type=posts", headers=author).json())   # never hidden from its author
    assert client.put("/me/safe-search", headers=riya, json={"on": False}).json()["on"] is False
    assert a in ids(client.get("/search/v3?q=zebracrossing&type=posts", headers=riya).json())
    client.put("/me/safe-search", headers=riya, json={"on": True})
    assert client.put("/admin/search/sensitive", headers=admin, json={"terms": ["Zebracrossing"]}).json()["terms"] == ["zebracrossing"]
    r = client.get("/search/v3?q=zebracrossing&type=posts", headers=riya).json(); assert r["results"] == [] and r["safeFiltered"]
    db = SessionLocal(); u = db.get(M.User, "u4"); u.profile = {**(u.profile or {}), "teen": True}; db.commit(); db.close()
    assert client.put("/me/safe-search", headers=author, json={"on": False}).status_code == 403
    assert client.get("/me/safe-search", headers=author).json()["locked"]
    db = SessionLocal(); u = db.get(M.User, "u4"); u.profile = {k: v for k, v in (u.profile or {}).items() if k != "teen"}; db.commit(); db.close()
