"""Second reader (vibeloop6, 14 Dec): ways round "only admins post", "who can add me", an admin's OK and a taken-back code."""
from app import models as M
from app.db import SessionLocal
from tests.test_addons_b7 import group_conv, hdr
from tests.test_group_perms import say, sw  # noqa: F401


def msgs(cid):
    with SessionLocal() as db: return [m.text for m in db.query(M.ChatMsg).filter(M.ChatMsg.conv_id == cid, M.ChatMsg.kind != "system")]


def group(client, riya, sw):
    cid, (a, b) = group_conv(client, riya); sw("groupPermissions", "viewOnce", "groupAddChoice")
    return cid, a, b, hdr(client, a), hdr(client, b), lambda **k: client.patch(f"/conv/{cid}/group", headers=riya, json=k)


def hood(client, riya, **k):
    tid = client.post("/towns", headers=riya, json={"name": "Attack Hood", "open": True, **k}).json()["id"]
    for x in ("u1",): # member
        with SessionLocal() as db: db.add(M.TownMember(town_id=tid, user_id=x, role="member")); db.commit()
    return tid


def code(tid):
    with SessionLocal() as db: return db.get(M.Town, tid).invite_code


def test_edit_is_no_way_to_post(client, riya, sw):
    cid, a, b, ua, ub, p = group(client, riya, sw)
    mid = client.post(f"/conv/{cid}/messages", headers=ua, json={"text": "hi"}).json()["id"]
    assert p(onlyAdminsPost=True).status_code == 200 and say(client, ua, cid) == 403
    r = client.patch(f"/messages/{mid}", headers=ua, json={"text": "BUY MY THINGS"}); assert r.status_code != 405
    assert "BUY MY THINGS" not in msgs(cid)


def test_deadline_poll_is_no_way_to_post(client, riya, sw):
    cid, a, b, ua, ub, p = group(client, riya, sw); sw("addons.hush.deadlinePolls")
    assert p(onlyAdminsPost=True).status_code == 200 and say(client, ua, cid) == 403
    r = client.post(f"/addons/b14/convs/{cid}/polls", headers=ua, json={"question": "BUY MY THINGS", "options": ["a", "b"], "closesAt": M.now_ms() + 3600_000})
    if r.status_code == 200: assert client.post(f"/addons/b14/polls/{r.json()['id']}/close", headers=ua).status_code == 200
    assert not [t for t in msgs(cid) if "BUY MY" in t], r.text[:200]
    assert r.status_code == 403


def test_planned_view_once_is_held_to_the_rule(client, riya, sw):
    from app import chat_due
    cid, a, b, ua, ub, p = group(client, riya, sw); sw("sendLater")
    r = client.post(f"/conv/{cid}/messages", headers=ua, json={"text": "secret", "viewOnce": True, "sendAt": M.now_ms() + 3600_000})
    if r.status_code != 200: return      # can't be planned at all: nothing to get round
    assert p(viewOnce=False).status_code == 200
    with SessionLocal() as db: m = db.get(M.ChatMsg, r.json()["id"]); m.send_at = m.at = chat_due.hold(M.now_ms() - 1000); db.commit()
    with SessionLocal() as db: assert chat_due.deliver(db, r.json()["id"]) == "not_sent"


def test_a_room_admin_cannot_add_somebody_who_said_nobody(client, riya, sw):
    cid, a, b, ua, ub, p = group(client, riya, sw)
    assert client.patch("/me/hush-settings", headers=ub, json={"whoCanAdd": "nobody"}).status_code == 200
    rid = client.post(f"/conv/{cid}/rooms", headers=riya, json={"title": "R", "members": [a]}).json()["id"]
    assert client.post(f"/conv/{rid}/members", headers=riya, json={"ids": [b]}).status_code == 403
    assert client.post(f"/conv/{cid}/leave", headers=ub).status_code == 200
    assert client.post(f"/conv/{cid}/members", headers=riya, json={"ids": [b]}).status_code == 403


def test_member_invite_does_not_bring_back_a_code_the_admin_took_back(client, riya, sw):
    sw("hoodPermissions"); tid = hood(client, riya, open=False)
    assert client.put(f"/towns/{tid}/permissions", headers=riya, json={"invite": "everyone"}).status_code == 200
    assert client.post(f"/towns/{tid}/invite", headers=riya, json={"revoke": True}).status_code == 200 and code(tid) is None
    r = client.post(f"/towns/{tid}/invite", headers=hdr(client, "u1"), json={"to": "u4"})
    assert code(tid) is None, r.text


def test_member_invite_does_not_pass_the_admins_ok_in_an_open_hood(client, riya, sw):
    sw("hoodPermissions", "hoodWatch"); tid = hood(client, riya)
    assert client.patch(f"/towns/{tid}/settings", headers=riya, json={"approval": True}).status_code == 200
    assert client.put(f"/towns/{tid}/permissions", headers=riya, json={"invite": "everyone"}).status_code == 200
    r = client.post(f"/towns/{tid}/invite", headers=hdr(client, "u1"), json={"to": "u4"})
    with SessionLocal() as db:
        n = db.query(M.Notice).filter(M.Notice.user_id == "u4", M.Notice.kind == "town").order_by(M.Notice.at.desc()).first(); given = (n.params or {}).get("code") if n and (n.params or {}).get("id") == tid else None
    j = client.post(f"/towns/{tid}/join", headers=hdr(client, "u4"), json={"code": given} if given else {})
    with SessionLocal() as db: assert db.get(M.TownMember, (tid, "u4")) is None, (r.text, j.text[:200])


def test_a_member_never_sees_the_code(client, riya, sw):
    sw("hoodPermissions"); tid = hood(client, riya, open=False); h = hdr(client, "u1"); c = code(tid); assert c
    client.put(f"/towns/{tid}/permissions", headers=riya, json={"invite": "everyone"})
    for r in (client.post(f"/towns/{tid}/invite", headers=h, json={"to": "u4"}), client.get(f"/towns/{tid}", headers=h), client.get("/towns", headers=h), client.get(f"/towns/{tid}/permissions", headers=h)):
        assert r.status_code == 200 and c not in r.text
    assert client.post(f"/towns/{tid}/invite", headers=h, json={"to": "u1"}).status_code >= 400      # not to oneself


def test_other_cards_are_no_way_to_post_new_words(client, riya, sw):
    """One that was there before: adding new words to it is a post too. Every way that still works is listed."""
    cid, a, b, ua, ub, p = group(client, riya, sw); sw("addons.hush.meetingNotes", "addons.hush.pacts", "addons.hush.tripPlanner", "groupStickers")
    pact = client.post(f"/addons/convs/{cid}/pacts", headers=ua, json={"title": "Old", "items": ["x"]}); trip = client.post(f"/addons/b7/convs/{cid}/trips", headers=ua, json={"title": "Old trip"})
    note = client.post(f"/addons/b8/convs/{cid}/notes", headers=ua, json={"title": "Old note", "body": "b"})
    assert (pact.status_code, trip.status_code, note.status_code) == (200, 200, 200), (pact.text, trip.text, note.text)
    assert p(onlyAdminsPost=True).status_code == 200 and say(client, ua, cid) == 403
    tries = {"new note": client.post(f"/addons/b8/convs/{cid}/notes", headers=ua, json={"title": "BUY", "body": "BUY MY THINGS"}),
             "note text": client.patch(f"/addons/b8/notes/{note.json()['id']}", headers=ua, json={"body": "BUY MY THINGS"}),
             "note task": client.patch(f"/addons/b8/notes/{note.json()['id']}", headers=ua, json={"add": {"text": "BUY MY THINGS", "assignee": b}}),
             "pact title": client.patch(f"/addons/pacts/{pact.json()['id']}", headers=ua, json={"title": "BUY MY THINGS"}),
             "pact item": client.patch(f"/addons/pacts/{pact.json()['id']}", headers=ua, json={"add": "BUY MY THINGS"}),
             "trip name": client.patch(f"/addons/b7/trips/{trip.json()['id']}", headers=ua, json={"op": "rename", "title": "BUY MY THINGS"}),
             "sticker": client.post(f"/conv/{cid}/stickers", headers=ua, json={"text": "BUY MY THINGS", "moji": 1})}
    assert {k: (r.status_code, r.text[:80]) for k, r in tries.items() if r.status_code != 403} == {}
