"""Crowd choir (app/engine_chat.py, features.crowdChoir, OFF) and the two new chat cards: relay and line."""
import pytest
from app import models as M, engine_chat as EC, routes_chat as RC
from app.config_resolver import BASE
from app.db import SessionLocal
from test_addons_b7 import group_conv, outsider, u as as_u


@pytest.fixture
def choir_on(monkeypatch):
    for k in ("crowdChoir", "voiceNotes"): monkeypatch.setitem(BASE["features"], k, True)


def audio(mid, owner, sec=4, kind="audio", **kw):
    with SessionLocal() as db: db.add(M.MediaFile(id=mid, owner_id=owner, mime="audio/mp4" if kind == "audio" else "image/png", size=100, kind=kind, duration_sec=sec, **kw)); db.commit()
    return f"/media/{mid}.m4a"


def put(client, h, cid, url, yes=True): return client.put(f"/conv/{cid}/choir", headers=h, json={"mediaUrl": url, "yes": yes})


def test_off_by_default(client, riya):
    cid, _ = group_conv(client, riya); assert BASE["features"]["crowdChoir"] is False
    assert client.get(f"/conv/{cid}/choir", headers=riya).status_code == 404 and put(client, riya, cid, audio("cho0", "usr_riya")).status_code == 404


def test_a_voice_is_given_heard_changed_and_taken_back(client, riya, choir_on):
    cid, (a, b) = group_conv(client, riya); ha = as_u(client, a); assert client.get(f"/conv/{cid}/choir", headers=riya).json()["items"] == []
    url = audio("cho1", "usr_riya"); assert put(client, riya, cid, url, False).status_code == 422
    r = put(client, riya, cid, url); assert r.status_code == 200, r.text
    [x] = client.get(f"/conv/{cid}/choir", headers=ha).json()["items"]; assert x["id"] == "usr_riya" and not x["mine"] and x["sec"] == 4 and "sig=" in x["url"]
    assert put(client, riya, cid, url).status_code == 409      # a file that is in a chat already was not made for this
    assert put(client, riya, cid, audio("cho2", "usr_riya")).status_code == 200 and len(client.get(f"/conv/{cid}/choir", headers=riya).json()["items"]) == 1
    with SessionLocal() as db: assert db.get(M.MediaFile, "cho1").scan_status == "blocked" and db.get(M.MediaGrant, ("cho1", cid)) is None and db.get(M.MediaGrant, ("cho2", cid))
    assert client.delete(f"/conv/{cid}/choir/usr_riya", headers=ha).status_code == 403      # not a friend, not an admin
    BASE["features"]["crowdChoir"] = False      # also when the part was switched off meanwhile (monkeypatch puts it back)
    assert client.delete(f"/conv/{cid}/choir/me", headers=riya).status_code == 200
    with SessionLocal() as db: assert db.get(M.MediaFile, "cho2").scan_status == "blocked" and db.get(M.KV, ("choir", f"{cid}:usr_riya")) is None


def test_only_my_own_short_new_voice(client, riya, choir_on):
    cid, (a, b) = group_conv(client, riya)
    assert put(client, riya, cid, audio("cho3", a)).status_code == 404 and put(client, riya, cid, audio("cho4", "usr_riya", 30)).status_code == 400 and put(client, riya, cid, audio("cho5", "usr_riya", kind="image")).status_code == 400
    assert put(client, riya, cid, audio("cho6", "usr_riya", public=True)).status_code == 409 and put(client, riya, cid, audio("cho7", "usr_riya", scan_status="pending")).status_code == 409 and put(client, riya, cid, "https://x.y/a.m4a").status_code == 422
    out = as_u(client, outsider(client, cid)); assert client.get(f"/conv/{cid}/choir", headers=out).status_code == 404 and put(client, out, cid, "/media/cho3.m4a").status_code == 404


def test_blocked_left_and_admin(client, riya, choir_on):
    cid, (a, b) = group_conv(client, riya); ha, hb = as_u(client, a), as_u(client, b); assert put(client, ha, cid, audio("cho8", a)).status_code == 200 and put(client, hb, cid, audio("cho9", b)).status_code == 200
    ids = lambda h: {x["id"] for x in client.get(f"/conv/{cid}/choir", headers=h).json()["items"]}
    assert ids(hb) == {a, b}
    with SessionLocal() as db: db.add(M.Edge(user_id=b, target=a, kind="block")); db.commit()
    try: assert ids(hb) == {b} and ids(ha) == {a} and ids(riya) == {a, b}
    finally:
        with SessionLocal() as db: db.query(M.Edge).filter_by(user_id=b, target=a, kind="block").delete(); db.commit()
    assert client.get(f"/conv/{cid}/choir", headers=riya).json()["mayRemove"] is True and client.delete(f"/conv/{cid}/choir/{a}", headers=riya).status_code == 200 and ids(riya) == {b}
    with SessionLocal() as db: c = db.get(M.Conv, cid); c.members = [i for i in c.members if i != b]; db.commit()
    assert ids(riya) == set()
    with SessionLocal() as db: EC.choir_sweep(db); assert db.get(M.KV, ("choir", f"{cid}:{b}")) is None and db.get(M.MediaFile, "cho9").scan_status == "blocked"


def test_an_encrypted_or_waiting_chat_has_no_choir(client, riya, choir_on):
    cid, (a, _b) = group_conv(client, riya)
    with SessionLocal() as db: c = db.get(M.Conv, cid); was = dict(c.state or {}); c.state = {**was, "_g": {**(was.get("_g") or {}), "sealedAt": 1}}; db.commit()
    assert client.get(f"/conv/{cid}/choir", headers=riya).status_code == 409
    with SessionLocal() as db: c = db.get(M.Conv, cid); c.state = {**was, a: {**(was.get(a) or {}), "request": True}}; db.commit()
    assert put(client, riya, cid, audio("cho10", "usr_riya")).status_code == 409


def test_the_choir_can_be_full(client, riya, choir_on, monkeypatch):
    cid, (a, b) = group_conv(client, riya); monkeypatch.setattr(EC, "_choir_most", lambda db, u: 1)
    assert put(client, as_u(client, a), cid, audio("cho11", a)).status_code == 200 and put(client, riya, cid, audio("cho12", "usr_riya")).status_code == 409 and put(client, as_u(client, a), cid, audio("cho13", a)).status_code == 200


def test_the_two_cards_have_a_switch_and_plain_words(client, riya):
    for t, key, words in (("[[relay:100|80000000|1]]", "beatRelay", "Passed you a beat"), ("[[line:" + "c" * 48 + "]]", "duetLine", "Sent you a line to sing along")):
        assert RC.CARD_SWITCH[RC.CARD_KIND.match(t)[1]] == key and RC.notice_words(t) == words and BASE["features"][key] is False
    cid, _ = group_conv(client, riya); assert client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "[[relay:100|80000000|1]]"}).status_code == 403
