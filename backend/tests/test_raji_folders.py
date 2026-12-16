"""RAJI samples 4 and 5: one paper becomes three drafts and nothing more; a folder only points to a person's own things, and goes with the account."""
import io
import pytest
from PIL import Image
from app import models as M, raji_folders as F
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    return lambda *ks: [monkeypatch.setitem(BASE["features"], k, True) for k in ks]

@pytest.fixture
def tara(client):
    from tests.conftest import login
    return login(client, "admin@vibeloop.app")


def test_a_paper_becomes_three_drafts_and_nothing_is_kept(client, riya, on):
    ask = lambda **b: client.post("/raji/paper/drafts", headers=riya, json={"text": "School annual day on 22 December. Account 123456789012345. All parents are welcome", **b})
    assert ask().status_code == 404; on("rji", "rjiChat", "rjiScheduling", "rajiPaperDrafts"); assert ask().status_code == 404      # needs the paper reader too
    on("rajiPaper")
    with SessionLocal() as db: was = db.query(M.Post).count()
    r = ask(); assert r.status_code == 200, r.text; d = r.json()["drafts"]; assert set(d) == {"hush", "post", "ad"} and all("22 December" in x["text"] and "123456789012345" not in x["text"] for x in d.values()) and r.json()["hidden"], d
    assert len(d["ad"]["text"]) <= 300 and set(ask(**{"for": ["ad"]}).json()["drafts"]) == {"ad"} and ask(text="short").status_code == 422
    with SessionLocal() as db: assert db.query(M.Post).count() == was and client.get("/me/drafts", headers=riya).status_code in (200, 404)


def test_a_folder_points_to_ones_own_things(client, riya, tara, on, monkeypatch):
    assert client.get("/raji/folders", headers=riya).status_code == 404; on("rji", "rjiChat", "rajiFolders", "drafts")
    f = client.post("/raji/folders", headers=riya, json={"name": " Shop  opening "}).json(); fid = f["id"]; assert f["name"] == "Shop opening" and f["items"] == []
    put = lambda b, h=riya: client.post(f"/raji/folders/{fid}/items", headers=h, json=b)
    with SessionLocal() as db:
        for c, who in (("rjc_f1", "usr_riya"), ("rjc_f2", "usr_other")): db.merge(M.KV(ns="rji", key=f"conv:{c}", value={"user": who, "title": "Opening day", "messages": [{"from": "user", "text": "hi"}], "at": 5}))
        db.merge(M.KV(ns="rji", key="convs:usr_riya", value={"items": ["rjc_f1"]})); db.commit()
    assert put({"kind": "chat", "id": "rjc_f1"}).json()["items"][0]["title"] == "Opening day"; assert put({"kind": "chat", "id": "rjc_f2"}).status_code == 404 and put({"kind": "chat", "id": "rjc_f1"}, tara).status_code == 404
    assert client.put("/me/drafts/dr_fold1", headers=riya, json={"kind": "post", "body": {"text": "We open on Friday"}}).status_code == 200
    b = io.BytesIO(); Image.new("RGB", (40, 40), "red").save(b, "PNG"); url = client.post("/media", headers=riya, files={"file": ("logo.png", b.getvalue(), "image/png")}).json()["url"].split("?")[0]
    assert put({"kind": "draft", "id": "dr_fold1"}).status_code == 200; got = put({"kind": "file", "id": "x", "url": url, "name": "Logo", "brand": True}).json()["items"]
    assert [(x["kind"], x["title"]) for x in got] == [("chat", "Opening day"), ("draft", "We open on Friday"), ("file", "Logo")] and got[2]["brand"] and put({"kind": "file", "id": "x"}).status_code == 422
    assert {x["kind"] for x in client.get("/raji/folders/pick", headers=riya).json()["items"]} >= {"chat", "draft"}
    client.delete("/me/drafts/dr_fold1", headers=riya); assert [x["kind"] for x in client.get(f"/raji/folders/{fid}", headers=riya).json()["items"]] == ["chat", "file"]      # gone in its own place: gone here
    client.delete(f"/raji/folders/{fid}/items/chat/rjc_f1", headers=riya); assert client.get("/rji/conversations/rjc_f1", headers=riya).status_code == 200      # out of the folder only
    assert client.get(f"/raji/folders/{fid}", headers=tara).status_code == 404 and client.patch(f"/raji/folders/{fid}", headers=riya, json={"name": "Shop"}).json()["name"] == "Shop"
    r = client.put("/admin/raji/extra", headers=tara, json={"folders": 2, "foldersBy": {}}); assert r.status_code == 200 and r.json()["folders"] == 2
    assert client.post("/raji/folders", headers=riya, json={"name": "two"}).status_code == 200 and client.post("/raji/folders", headers=riya, json={"name": "three"}).status_code == 429


def test_pages_keep_their_older_versions_and_go_with_the_account(client, riya, tara, on):
    on("rji", "rajiFolders"); client.put("/admin/raji/extra", headers=tara, json={"folders": 20}); fid = client.post("/raji/folders", headers=riya, json={"name": "Pages"}).json()["id"]
    p = client.post(f"/raji/folders/{fid}/pages", headers=riya, json={"title": "Plan", "body": "first"}).json(); pid = p["id"]; put = lambda t, v, h=riya: client.put(f"/raji/pages/{pid}", headers=h, json={"title": "Plan", "body": t, "baseVersion": v})
    with SessionLocal() as db: assert "first" not in str(db.get(M.KV, (F.PAGE, pid)).value)      # not readable in the database
    assert put("second", 1).json()["version"] == 2 and put("second", 2).json()["version"] == 2 and put("third", 1).status_code == 409 and put("x", 2, tara).status_code == 404
    assert client.get(f"/raji/pages/{pid}/older/1", headers=riya).json()["body"] == "first"; r = client.post(f"/raji/pages/{pid}/older/1", headers=riya).json(); assert r["body"] == "first" and r["version"] == 3 and [x["version"] for x in r["older"]] == [2, 1]
    for i in range(25): put(f"n{i}", 3 + i)
    assert len(client.get(f"/raji/pages/{pid}", headers=riya).json()["older"]) == F.OLD and client.get(f"/raji/pages/{pid}/older/1", headers=riya).status_code == 404
    with SessionLocal() as db: F.erase(db, "usr_riya"); db.commit(); assert db.get(M.KV, (F.PAGE, pid)) is None and db.get(M.KV, (F.NS, "usr_riya")) is None
    from app import erase_extra; import inspect; assert "raji folders" in inspect.getsource(erase_extra.run)
