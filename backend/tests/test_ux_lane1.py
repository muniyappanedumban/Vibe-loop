"""UX lane 1 (vibeloop8, 26 Dec): What's new from picked Megaphone announcements, and organising saved collections. Every switch OFF;
off = 404 on the server and today's screens in the app; only staff pick, only an owner renames or makes private."""
import json, pathlib
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.feature_registry import META
from tests.test_party_plus import on
from tests.conftest import login

KEYS = ("keptPlace", "lookDensity", "lessMotion", "noticeSides", "noticeGone", "newMark", "searchNoneHelp", "whatsNew", "stackTools", "linkGone")

def test_switches_off_registered_and_explained():
    lines = json.loads((pathlib.Path(__file__).parents[1] / "app/data/switch_lines.json").read_text())
    for k in KEYS:
        assert BASE["features"][k] is False and META[k][1] == "vibeloop8", k
        assert lines[k]["name"] and 0 < len(lines[k]["line"]) <= 140, k

def test_off_is_404(client, riya):
    assert client.get("/whats-new", headers=riya).status_code == 404
    cid = client.post("/collections", headers=riya, json={"name": "Off one"}).json()["id"]
    assert client.patch(f"/collections/{cid}", headers=riya, json={"name": "x"}).status_code == 404
    assert client.patch("/collections", headers=riya, json={"order": [cid]}).status_code == 404
    assert client.get(f"/collections/{cid}/posts", headers=riya).status_code == 404
    assert client.post(f"/collections/{cid}/items/p1/move", headers=riya, json={"to": cid}).status_code == 404
    assert "private" not in client.get("/collections", headers=riya).json()[0]      # the list is today's list

def test_whats_new(client, riya, admin, monkeypatch):
    on(monkeypatch, "whatsNew")
    assert client.get("/whats-new", headers=riya).json() == {"items": []}
    everyone = client.post("/admin/announcements", headers=admin, json={"title": "Dark look", "body": "Pick dark in Appearance.", "audience": "all"}).json()["id"]
    staff = client.post("/admin/announcements", headers=admin, json={"title": "Staff only", "body": "Desk moved.", "audience": "staff"}).json()["id"]
    assert client.put(f"/admin/announcements/{everyone}/whats-new", headers=riya, json={"on": True}).status_code in (401, 403)      # only staff pick
    assert client.put("/admin/announcements/an_nothing/whats-new", headers=admin, json={"on": True}).status_code == 404
    for a in (everyone, staff): assert client.put(f"/admin/announcements/{a}/whats-new", headers=admin, json={"on": True}).json()["on"] is True
    assert client.get("/admin/announcements/whats-new", headers=admin).json()["ids"][:2] == [staff, everyone]
    mine = client.get("/whats-new", headers=riya).json()["items"]
    assert [x["id"] for x in mine] == [everyone] and mine[0]["title"] == "Dark look" and set(mine[0]) == {"id", "title", "body", "at"}
    assert {x["id"] for x in client.get("/whats-new", headers=admin).json()["items"]} >= {everyone, staff}      # staff see the staff one too
    client.put(f"/admin/announcements/{everyone}/whats-new", headers=admin, json={"on": False})
    assert client.get("/whats-new", headers=riya).json()["items"] == [] and everyone not in client.get("/admin/announcements/whats-new", headers=admin).json()["ids"]

def _post(pid, author="u1"):
    with SessionLocal() as db:
        if not db.get(M.Post, pid): db.add(M.Post(id=pid, author_id=author, kind="thought", text=f"post {pid}", audience="public")); db.commit()
    return pid

def test_collections_tools(client, riya, monkeypatch):
    on(monkeypatch, "stackTools")
    a = client.post("/collections", headers=riya, json={"name": "Food"}).json()["id"]; b = client.post("/collections", headers=riya, json={"name": "Trips"}).json()["id"]
    p = _post("p_uxl1a"); client.post(f"/collections/{a}/items", headers=riya, json={"postId": p})
    # rename: only the owner, never empty
    assert client.patch(f"/collections/{a}", headers=riya, json={"name": "  Food   spots "}).json()["name"] == "Food spots"
    assert client.patch(f"/collections/{a}", headers=riya, json={"name": ""}).status_code == 422
    u1 = login(client, "u1@demo.vibeloop.app"); assert client.patch(f"/collections/{a}", headers=u1, json={"name": "Mine now"}).status_code == 404
    # order: the person's own, unknown ids left out
    r = client.patch("/collections", headers=riya, json={"order": [b, "col_nobody", a]}).json(); assert r["order"] == [b, a]
    ids = [c["id"] for c in client.get("/collections", headers=riya).json()]; assert ids.index(b) < ids.index(a)
    # what is in it, then move it to the other one
    assert [x["id"] for x in client.get(f"/collections/{a}/posts", headers=riya).json()["posts"]] == [p]
    assert client.post(f"/collections/{a}/items/{p}/move", headers=riya, json={"to": a}).status_code == 422
    assert client.post(f"/collections/{a}/items/{p}/move", headers=u1, json={"to": b}).status_code == 404
    m = client.post(f"/collections/{a}/items/{p}/move", headers=riya, json={"to": b}).json(); assert p not in m["from"]["items"] and p in m["to"]["items"]
    assert client.post(f"/collections/{a}/items/{p}/move", headers=riya, json={"to": b}).status_code == 404      # no longer there

def test_private_takes_friends_off(client, riya, monkeypatch):
    on(monkeypatch, "stackTools"); me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        for x, y in ((me, "u2"), ("u2", me)):
            if not db.get(M.Friend, (x, y)): db.add(M.Friend(user_id=x, friend_id=y))
        db.commit()
    c = client.post("/collections", headers=riya, json={"name": "Together"}).json()["id"]
    assert client.post(f"/collections/{c}/members", headers=riya, json={"userId": "u2"}).json()["shared"] is True
    r = client.patch(f"/collections/{c}", headers=riya, json={"private": True}).json(); assert r["private"] is True and r["shared"] is False
    assert client.post(f"/collections/{c}/members", headers=riya, json={"userId": "u2"}).status_code == 409
    assert next(x for x in client.get("/collections", headers=riya).json() if x["id"] == c)["private"] is True
    u2 = login(client, "u2@demo.vibeloop.app"); assert c not in [x["id"] for x in client.get("/collections", headers=u2).json()]
    assert client.patch(f"/collections/{c}", headers=riya, json={"private": False}).json()["private"] is False
    assert client.post(f"/collections/{c}/members", headers=riya, json={"userId": "u2"}).json()["shared"] is True
