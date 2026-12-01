"""R44 item 2: public groups. OFF by default; owner/admin makes a group public with a category; others find it and join (or request
when the group asks approval); a ban removes and keeps out (no re-add, request, join or admission code)."""
import pytest
from app import config
from app.config_resolver import BASE
from tests.conftest import login


@pytest.fixture(autouse=True)
def fresh(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)


def a_group(client, h, title="Dharmapuri runners"):
    r = client.post("/conv", headers=h, json={"members": ["u2", "u3"], "title": title}); assert r.status_code == 200, r.text; return r.json()["id"]


def test_off_by_default(client, riya):
    cid = a_group(client, riya)
    assert BASE["features"]["publicGroups"] is False
    assert client.put(f"/conv/{cid}/visibility", headers=riya, json={"visibility": "public", "category": "sports"}).status_code == 403
    assert client.get("/groups/discover", headers=riya).status_code == 403
    assert client.put(f"/conv/{cid}/visibility", headers=riya, json={"visibility": "private"}).status_code == 200   # back to private is always allowed


def test_public_found_and_joined_private_never(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "publicGroups", True)
    pub, priv = a_group(client, riya, "Dharmapuri runners"), a_group(client, riya, "Family")
    u2 = login(client, "u2@demo.vibeloop.app")
    assert client.put(f"/conv/{pub}/visibility", headers=u2, json={"visibility": "public"}).status_code == 403          # members can't
    r = client.put(f"/conv/{pub}/visibility", headers=riya, json={"visibility": "public", "category": "sports"}); assert r.status_code == 200 and r.json()["visibility"] == "public"
    u5 = login(client, "u5@demo.vibeloop.app")
    found = client.get("/groups/discover?q=runners&category=sports", headers=u5).json()["items"]
    assert [g["id"] for g in found] == [pub] and "members" not in found[0] and found[0]["size"] == 3
    assert priv not in [g["id"] for g in client.get("/groups/discover", headers=u5).json()["items"]]
    assert client.post(f"/groups/{priv}/join", headers=u5).status_code == 404
    assert client.post(f"/groups/{pub}/join", headers=u5).status_code == 200
    assert client.post(f"/groups/{pub}/join", headers=u5).status_code == 409


def test_a_ban_removes_and_keeps_out(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "publicGroups", True)
    cid = a_group(client, riya); client.put(f"/conv/{cid}/visibility", headers=riya, json={"visibility": "public", "category": "hobbies"})
    u3 = login(client, "u3@demo.vibeloop.app")
    assert client.put(f"/conv/{cid}/bans/u3", headers=u3, json={}).status_code == 403                                 # not an admin
    assert client.put(f"/conv/{cid}/bans/u3", headers=riya, json={"reason": "spam"}).status_code == 200
    assert "u3" not in [m["id"] for m in client.get(f"/conv/{cid}/group", headers=riya).json()["members"]]
    assert client.post(f"/groups/{cid}/join", headers=u3).status_code == 404
    assert cid not in [g["id"] for g in client.get("/groups/discover", headers=u3).json()["items"]]
    assert client.post(f"/conv/{cid}/members", headers=riya, json={"ids": ["u3"]}).status_code == 403
    assert [b["userId"] for b in client.get(f"/conv/{cid}/bans", headers=riya).json()] == ["u3"]
    assert client.delete(f"/conv/{cid}/bans/u3", headers=riya).status_code == 200
    assert client.post(f"/groups/{cid}/join", headers=u3).status_code == 200


def test_approval_groups_take_a_request(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "publicGroups", True)
    cid = a_group(client, riya); client.put(f"/conv/{cid}/visibility", headers=riya, json={"visibility": "public", "category": "study"})
    assert client.patch(f"/conv/{cid}/group", headers=riya, json={"approval": True}).status_code == 200
    u5 = login(client, "u5@demo.vibeloop.app")
    assert client.post(f"/groups/{cid}/join", headers=u5).json() == {"requested": True}
    assert "u5" in [r["user"]["id"] for r in client.get(f"/conv/{cid}/requests", headers=riya).json()]


def test_every_way_into_a_group_asks_the_ban():
    """vibeloop5 HIGH: QR codes, invite codes, lead forms, requests, admission codes, rooms and public join all ask may_join (which asks the
    ban) or need_parent/banned. Found from the code itself: any function that adds to a group's members."""
    import ast, pathlib
    bad = []
    for p in sorted(pathlib.Path("app").rglob("*.py")):
        tree = ast.parse(p.read_text())
        for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
            src = ast.get_source_segment(p.read_text(), fn) or ""
            if "c.members = [*c.members" in src and not any(k in src for k in ("may_join(", "need_parent(", "banned(")): bad.append(f"{p.name}:{fn.name}")
    assert bad == [], bad


def test_a_banned_person_is_refused_by_may_join(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app import models as M
    from app.routes_groups import may_join
    monkeypatch.setitem(BASE["features"], "publicGroups", True)
    cid = a_group(client, riya)
    assert client.put(f"/conv/{cid}/bans/u3", headers=riya, json={"reason": "spam"}).status_code == 200
    with SessionLocal() as db: c = db.get(M.Conv, cid); assert may_join(db, c, "u3") is False and may_join(db, c, "u5") is True
