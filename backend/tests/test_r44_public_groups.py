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
    lifted = client.delete(f"/conv/{cid}/bans/u3", headers=riya)
    assert lifted.status_code == 200
    assert client.post(f"/groups/{cid}/join", headers=u3).status_code == 200


def test_approval_groups_take_a_request(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "publicGroups", True)
    cid = a_group(client, riya); client.put(f"/conv/{cid}/visibility", headers=riya, json={"visibility": "public", "category": "study"})
    assert client.patch(f"/conv/{cid}/group", headers=riya, json={"approval": True}).status_code == 200
    u5 = login(client, "u5@demo.vibeloop.app")
    assert client.post(f"/groups/{cid}/join", headers=u5).json() == {"requested": True}
    assert "u5" in [r["user"]["id"] for r in client.get(f"/conv/{cid}/requests", headers=riya).json()]


ALLOW = {
    "transactions.py:auto": "the person's own chat with LoopVib: only they themselves come back into it",
    "transactions.py:_post": "the person's own chat with LoopVib: made with the buyer alone, nobody else is ever in it",
    "routes_chat.py:create_conv": "a new group: everyone in it is picked by its creator, there is no ban list yet",
    "routes_groups.py:create_room": "a room's members are chosen by a group admin among the group's members (need_parent per member is asked in may_join)",
    "routes_groups.py:rooms_from_template": "new rooms with only the group admin who makes them in it",
    "routes_groups.py:join_room": "admin-only room join; the room's parent membership is the gate",
    "routes_groups.py:_drop": "takes people OUT",
    "routes_chat.py:open_dm": "a 1:1 chat, not a group",
    "routes_chat.py:vault_media": "the person's own vault chat, only themselves in it",
    "hush_business.py:put_mine": "a Conv(members=[me]) only to run check_message on the card's words; never stored",
    "vibe_stage.py:save": "a Conv(members=[me]) only to run check_message on the running order's words; never stored",
    "town_library.py:add": "a Conv(members=[me]) only to run check_message on the link's words; never stored",
    "one_tap_room.py:one_tap": "a new group with only its creator in it; people come in later through routes_qr, which asks banned()",
    "routes_chat2.py:self_chat": "the person's own notes-to-self chat, only themselves in it",
    "vibe_link.py:use": "a 1:1 chat between the link's owner and the person using it, not a group",
    "review_account.py:create": "the store-review demo account's own chats, made by staff",
    "routes_loop_extras.py:lock_loop": "Loop members (a Loop is content, not a group chat)",
    "routes_loop_extras.py:add_member": "Loop members (a Loop is content, not a group chat)",
    "routes_loop_extras.py:forget_member": "Loop members, taken OUT",
    "routes_loop_extras.py:leave": "Loop members, taken OUT",
    "home_services.py:_yes": "a NEW chat of the customer and the helper who just agreed on a visit, nobody else can come in; a blocked helper is never offered (seller_gone)",
    "lift_chat.py:on_step": "a NEW chat of the two who just agreed on a lift, nobody else can come in; a blocked driver is never offered",
    "shop_chat.py:on_move": "a NEW chat of the buyer and the store that just said yes, nobody else can come in; a blocked pair can't order from each other",
    "loop_sessions.py:start": "a NEW group made at the start: nobody can be banned from it yet; who the host turned away or who is blocked, suspended or leaving is left out (hidden_from)",
    "seed.py:seed_v2": "demo data",
    "competitions.py:join": "a competition team roster (R78), not a chat group: no chat, no ban list. Blocked pairs are kept apart by join's blocked_between over the team and by _seed's _blocked_pair",
    "competitions.py:leave": "R78 team roster, taken OUT",
    "competitions.py:erase": "R78 team roster, the erased person taken OUT",
}


def test_every_way_into_a_group_asks_the_ban():
    """vibeloop5 HIGH + MED: found from the code (AST): any function that assigns or mutates `.members` (= / += / .append / .extend /
    .insert) or builds a Conv(members=…) must call may_join, need_parent or banned, unless it is on ALLOW with a reason."""
    import ast, pathlib
    asks = {"may_join", "need_parent", "banned"}
    bad, seen = [], set()
    for p in sorted(pathlib.Path("app").rglob("*.py")):
        tree = ast.parse(p.read_text())
        for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            adds = False
            for n in ast.walk(fn):
                if isinstance(n, (ast.Assign, ast.AugAssign)):
                    for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                        if isinstance(t, ast.Attribute) and t.attr == "members": adds = True
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("append", "extend", "insert") \
                        and isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "members": adds = True
                if isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", "")) == "Conv" and any(k.arg == "members" for k in n.keywords): adds = True
            if not adds: continue
            key = f"{p.name}:{fn.name}"; seen.add(key)
            called = {getattr(c.func, "id", getattr(c.func, "attr", "")) for c in ast.walk(fn) if isinstance(c, ast.Call)}
            if not (called & asks) and key not in ALLOW: bad.append(key)
    assert bad == [], bad
    assert not set(ALLOW) - seen, f"no longer adds members, take it off ALLOW: {sorted(set(ALLOW) - seen)}"


def test_a_banned_person_is_refused_by_may_join(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app import models as M
    from app.routes_groups import may_join
    monkeypatch.setitem(BASE["features"], "publicGroups", True)
    cid = a_group(client, riya)
    assert client.put(f"/conv/{cid}/bans/u3", headers=riya, json={"reason": "spam"}).status_code == 200
    with SessionLocal() as db: c = db.get(M.Conv, cid); assert may_join(db, c, "u3") is False and may_join(db, c, "u5") is True


def test_a_group_note_is_marked_in_the_chat_list(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "publicGroups", True)
    cid = a_group(client, riya)
    assert client.put(f"/conv/{cid}/visibility", headers=riya, json={"visibility": "public", "category": "sports"}).status_code == 200
    row = lambda: next(c for c in client.get("/conv", headers=riya).json() if c["id"] == cid)["last"]
    assert row()["kind"] == "system"
    assert client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "hello all"}).status_code == 200 and "kind" not in row()


def test_groups_near_me(client, riya, monkeypatch):
    """21 Dec (vibeloop8): groupsNearMe OFF refuses a place; on, discover filters by state and city."""
    monkeypatch.setitem(BASE["features"], "publicGroups", True)
    salem, other = a_group(client, riya, "Salem walkers"), a_group(client, riya, "Madurai walkers")
    put = lambda cid, **p: client.put(f"/conv/{cid}/visibility", headers=riya, json={"visibility": "public", "category": "sports", **p})
    assert put(salem, state="TN", city="Salem").status_code == 403
    u5 = login(client, "u5@demo.vibeloop.app")
    assert client.get("/groups/discover?state=TN", headers=u5).status_code == 403
    monkeypatch.setitem(BASE["features"], "groupsNearMe", True)
    assert put(salem, state="tn", city="  Salem ").status_code == 200 and put(other, state="TN", city="Madurai").status_code == 200
    got = client.get("/groups/discover?q=walkers&state=TN&city=salem", headers=u5).json()["items"]
    assert [g["id"] for g in got] == [salem] and got[0]["place"] == {"state": "TN", "city": "salem"}
    assert {g["id"] for g in client.get("/groups/discover?q=walkers&state=TN", headers=u5).json()["items"]} == {salem, other}
