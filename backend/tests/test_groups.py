"""HGV2-08 one group model: settings, roles, add / remove / leave, owner hand-over, admin-only posting, linked community."""
from tests.conftest import login
from tests.test_addons_b7 import group_conv, hdr


def test_group_roles_settings_and_membership(client, riya):
    cid, (a, b) = group_conv(client, riya)
    ua, ub = hdr(client, a), hdr(client, b)
    g = client.get(f"/conv/{cid}/group", headers=riya).json()
    assert g["myRole"] == "owner" and g["roles"][a] == "member" and g["community"] is None
    # members can't change settings; owner can
    assert client.patch(f"/conv/{cid}/group", headers=ua, json={"purpose": "x"}).status_code == 403
    g = client.patch(f"/conv/{cid}/group", headers=riya, json={"title": "Chai crew", "purpose": "Weekend plans", "onlyAdminsPost": True}).json()
    assert g["title"] == "Chai crew" and g["purpose"] == "Weekend plans" and g["onlyAdminsPost"]
    # only admins post now
    assert client.post(f"/conv/{cid}/messages", headers=ua, json={"text": "hi"}).status_code in (403, 409)
    assert client.put(f"/conv/{cid}/admins/{a}", headers=ub, json={"admin": True}).status_code == 403
    assert client.put(f"/conv/{cid}/admins/{a}", headers=riya, json={"admin": True}).json()["roles"][a] == "admin"
    # an admin can't remove the owner, and can't remove another admin
    assert client.delete(f"/conv/{cid}/members/usr_riya", headers=ua).status_code == 403
    # owner removes a member → they lose access
    assert client.delete(f"/conv/{cid}/members/{b}", headers=riya).status_code == 200
    assert client.get(f"/conv/{cid}/group", headers=ub).status_code == 404
    # owner leaves → admin becomes owner
    assert client.post(f"/conv/{cid}/leave", headers=riya).json() == {"ok": True}
    g = client.get(f"/conv/{cid}/group", headers=ua).json()
    assert g["myRole"] == "owner" and "usr_riya" not in g["roles"]


def test_transfer_and_community_link_is_pointer_only(client, riya):
    cid, (a, _) = group_conv(client, riya)
    t = client.post("/towns", headers=riya, json={"name": "Chai Hood", "open": True})
    assert t.status_code == 200, t.text
    tid = t.json()["id"]
    ua = hdr(client, a)
    assert client.put(f"/conv/{cid}/community", headers=ua, json={"townId": tid}).status_code == 403
    g = client.put(f"/conv/{cid}/community", headers=riya, json={"townId": tid}).json()
    assert g["community"]["id"] == tid
    # joining the community doesn't put anyone in the chat
    outsider = next(x for x in ("u2", "u8", "u9", "u10") if x not in g["roles"])
    uo = hdr(client, outsider); client.post(f"/towns/{tid}/join", headers=uo)
    assert client.get(f"/conv/{cid}/group", headers=uo).status_code == 404
    g = client.post(f"/conv/{cid}/owner", headers=riya, json={"uid": a}).json()
    assert g["roles"][a] == "owner" and g["roles"]["usr_riya"] == "admin"
    assert client.get(f"/conv/{cid}/group", headers=riya).json()["myRole"] == "admin"


def test_one_to_one_is_not_a_group(client, riya):
    c = client.post("/conv", headers=riya, json={"members": ["u1"]}).json()
    assert client.get(f"/conv/{c['id']}/group", headers=riya).status_code == 400


def test_team_space_only_captains_share_photos_and_videos(client, riya, monkeypatch):
    """R132 screen 55, features.teamSpaces (OFF)."""
    from app import config, models as M
    from app.cache import cache
    from app.config_resolver import BASE
    from app.db import SessionLocal
    from app.routes_chat import add_message
    from fastapi import HTTPException
    import pytest
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    cid, (a, b) = group_conv(client, riya)
    patch = lambda h, **k: client.patch(f"/conv/{cid}/group", headers=h, json=k)
    assert patch(riya, onlyAdminsMedia=True).status_code == 403                       # OFF by default
    monkeypatch.setitem(BASE["features"], "teamSpaces", True); cache.clear()
    assert patch(hdr(client, a), onlyAdminsMedia=True).status_code == 403             # members don't set it
    g = patch(riya, onlyAdminsMedia=True, allowDownload=False).json(); assert g["onlyAdminsMedia"] and g["allowDownload"] is False
    assert patch(riya, purpose="x").json()["onlyAdminsMedia"]                         # another change keeps it
    photo, voice = {"url": "/media/x.jpg", "kind": "image", "mime": "image/jpeg"}, {"url": "/media/x.m4a", "kind": "audio", "mime": "audio/mp4"}
    def send(uid, att):
        with SessionLocal() as db: add_message(db, db.get(M.Conv, cid), db.get(M.User, uid), "file", "", attachment=att); db.commit()
    with pytest.raises(HTTPException): send(a, photo)
    send(a, voice); send("usr_riya", photo)
    assert client.put(f"/conv/{cid}/admins/{a}", headers=riya, json={"admin": True}).status_code == 200; send(a, photo)      # a captain now
    with pytest.raises(HTTPException): send(b, {**photo, "kind": "file", "mime": "video/mp4"})                              # a video sent as a file
    monkeypatch.setitem(BASE["features"], "teamSpaces", False); cache.clear(); send(b, photo)                               # off: as today
