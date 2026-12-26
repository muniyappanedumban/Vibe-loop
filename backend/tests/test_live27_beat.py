"""Crowd choir (app/engine_chat.py, features.crowdChoir, OFF) and the two new chat cards: relay and line."""
import pytest
from app import models as M, engine_chat as EC, routes_chat as RC
from app.config_resolver import BASE
from app.db import SessionLocal
from test_addons_b7 import group_conv, outsider, u as as_u


@pytest.fixture
def choir_on(monkeypatch):
    for k in ("crowdChoir", "voiceNotes"): monkeypatch.setitem(BASE["features"], k, True)
    def said(url):      # most tests have no file behind the row; test_the_sound_itself_is_measured has one
        with SessionLocal() as db: f = db.get(M.MediaFile, url[7:].split(".")[0]); return f.duration_sec, f.size
    monkeypatch.setattr(EC, "_measured", said)


def row(cid, who):
    with SessionLocal() as db: return db.get(M.KV, ("choir", f"{cid}:{who}"))


def file(mid):
    with SessionLocal() as db: return db.get(M.MediaFile, mid).scan_status


def items(client, h, cid): return client.get(f"/conv/{cid}/choir", headers=h).json()["items"]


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
    [x] = client.get(f"/conv/{cid}/choir", headers=ha).json()["items"]; assert x["id"] == "usr_riya" and not x["mine"] and x["sec"] == 4 and "gsig=" in x["url"]
    r = put(client, riya, cid, url); assert r.status_code == 200 and [(q["id"], q["mine"]) for q in r.json()["items"]] == [("usr_riya", True)]      # the same one again: its first answer was lost on the way
    assert put(client, riya, cid, audio("cho2", "usr_riya")).status_code == 200 and len(client.get(f"/conv/{cid}/choir", headers=riya).json()["items"]) == 1
    with SessionLocal() as db: assert db.get(M.MediaFile, "cho1").scan_status == "blocked" and db.get(M.MediaGrant, ("cho1", cid)) is None and db.get(M.MediaGrant, ("cho2", cid)) is None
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
    assert ids(riya) == set() and row(cid, b) is None and file("cho9") == "blocked"      # in the same moment, not at the next sweep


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


def test_my_own_voice_is_always_mine_to_take_back(client, riya, choir_on, monkeypatch):
    cid, (a, _b) = group_conv(client, riya); ha = as_u(client, a); assert put(client, ha, cid, audio("cho20", a)).status_code == 200
    mine = lambda: [x["convId"] for x in client.get("/me/choir", headers=ha).json()["items"]]
    assert cid in mine() and next(x for x in client.get("/me/choir", headers=ha).json()["items"] if x["convId"] == cid)["title"] == "Crew"
    monkeypatch.setitem(BASE["features"], "crowdChoir", False); assert cid in mine()      # the switch is off
    from sqlalchemy import text      # out of the chat by a way the app never saw: still listed, not named, and still mine to delete
    with SessionLocal() as db: db.execute(text("UPDATE convs SET members = '[\"usr_riya\"]' WHERE id = :c"), {"c": cid}); db.commit()
    assert next(x for x in client.get("/me/choir", headers=ha).json()["items"] if x["convId"] == cid)["title"] is None
    assert client.delete(f"/conv/{cid}/choir/me", headers=ha).status_code == 200 and row(cid, a) is None and file("cho20") == "blocked" and cid not in mine()


def test_leaving_takes_the_voice_along_and_tells_open_pages(client, riya, choir_on, monkeypatch):
    from app import realtime
    cid, (a, b) = group_conv(client, riya); ha = as_u(client, a); assert put(client, ha, cid, audio("cho21", a)).status_code == 200 and put(client, as_u(client, b), cid, audio("cho22", b)).status_code == 200
    told = []; real = realtime.publish; monkeypatch.setattr(realtime, "publish", lambda to, e, *x, **k: (told.append((list(to), e)), real(to, e, *x, **k))[1])
    assert client.delete(f"/conv/{cid}/members/{a}", headers=riya).status_code == 200 and row(cid, a) is None and file("cho21") == "blocked" and row(cid, b)
    assert any(e.get("type") == "choir.changed" and a not in to and b in to for to, e in told)


def test_the_choir_ends_when_the_chat_becomes_encrypted(client, riya, choir_on, monkeypatch):
    cid, (a, b) = group_conv(client, riya); ha = as_u(client, a); assert put(client, ha, cid, audio("cho23", a)).status_code == 200; [x] = items(client, riya, cid)
    with SessionLocal() as db: c = db.get(M.Conv, cid); c.state = {**(c.state or {}), "_g": {**((c.state or {}).get("_g") or {}), "sealedAt": 5}}; db.commit()
    assert row(cid, a) is None and file("cho23") == "blocked" and client.get(x["url"]).status_code == 404
    monkeypatch.setattr(EC, "_choir_shut", lambda db, c: False); assert put(client, ha, cid, audio("cho24", a)).status_code == 200      # a pair whose phones can both encrypt since a moment ago: nothing in the chat changed
    monkeypatch.setattr(EC, "_choir_shut", lambda db, c: True); [x] = [y for y in client.get("/me/choir", headers=ha).json()["items"] if y["convId"] == cid]
    assert client.get(f"/conv/{cid}/choir", headers=riya).status_code == 409 and row(cid, a) is None and file("cho24") == "blocked"


def test_a_clip_opens_only_in_the_choir(client, riya, choir_on, monkeypatch):
    import os
    from app import routes_media as RM
    monkeypatch.setitem(BASE["features"], "mediaLibrary", True)
    cid, (a, b) = group_conv(client, riya); ha, hb = as_u(client, a), as_u(client, b); url = audio("cho25", a); path = os.path.join(RM.MEDIA_DIR, "cho25.m4a"); open(path, "wb").write(b"x" * 50)
    assert put(client, ha, cid, url).status_code == 200; [x] = items(client, hb, cid)
    r = client.get(x["url"]); assert r.status_code == 200 and r.headers["cache-control"] == "no-store" and "etag" in r.headers and client.get(x["url"], headers={"If-None-Match": r.headers["etag"]}).status_code == 200      # nothing kept with the listener
    assert client.get(url, headers=hb).status_code == 404 and client.get(url).status_code == 404 and client.get(x["url"].replace(f"gv={b}", "gv=usr_riya")).status_code == 404
    assert "cho25" not in client.get("/me/media-library?section=received", headers=hb).text and "cho25" not in client.get("/me/export", headers=hb).text and "cho25" not in client.get(f"/conv/{cid}/media", headers=hb).text
    with SessionLocal() as db: db.add(M.Edge(user_id=a, target=b, kind="block")); db.commit()
    try: assert client.get(x["url"]).status_code == 404      # the link of a moment ago, after a block
    finally:
        with SessionLocal() as db: db.query(M.Edge).filter_by(user_id=a, target=b, kind="block").delete(); db.commit()
    assert client.delete(f"/conv/{cid}/members/{b}", headers=riya).status_code == 200 and client.get(x["url"]).status_code == 404
    assert client.delete(f"/conv/{cid}/choir/me", headers=ha).status_code == 200 and not os.path.exists(path)


def test_the_same_recording_again_after_a_lost_answer(client, riya, choir_on, monkeypatch):
    cid, (a, b) = group_conv(client, riya); ha = as_u(client, a); url = audio("cho40", a); assert put(client, ha, cid, url).status_code == 200; at = row(cid, a).value["at"]
    with monkeypatch.context() as m:
        m.setattr(EC, "_measured", lambda u: pytest.fail("measured twice")); r = put(client, ha, cid, url); assert r.status_code == 200 and len(r.json()["items"]) == 1
    assert row(cid, a).value["at"] == at and file("cho40") == "clean"
    two, tries = audio("cho41", a), []      # the first try finishes while the second one is still measuring
    def slow(u):
        if not tries: tries.append(1); assert put(client, ha, cid, two).status_code == 200
        return 4.0, 9000
    with monkeypatch.context() as m: m.setattr(EC, "_measured", slow); r = put(client, ha, cid, two)
    assert r.status_code == 200 and [q["clip"] for q in r.json()["items"]] == ["cho41"] and file("cho41") == "clean" and file("cho40") == "blocked"
    assert put(client, riya, cid, two).status_code == 404 and client.delete(f"/conv/{cid}/choir/me", headers=ha).status_code == 200 and put(client, ha, cid, two).status_code == 409      # not somebody else's, and not after it was taken back


def test_the_sound_itself_is_measured(tmp_path):
    import os, subprocess
    from app import routes_media as RM
    from app.render import FFMPEG
    if not FFMPEG: pytest.skip("no ffmpeg here")
    def made(name, sec): p = os.path.join(RM.MEDIA_DIR, f"{name}.m4a"); subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=220:duration={sec}", "-c:a", "aac", "-b:a", "32k", p], check=True); return f"/media/{name}.m4a"
    sec, size = EC._measured(made("cho26", 4)); assert 3.8 < sec < 4.3 and 2000 < size < EC.CLIP_BYTES
    assert EC._measured(made("cho27", 9))[0] > EC.CLIP_SEC + 1 and EC._measured("/media/nothere.m4a") is None
    p = os.path.join(RM.MEDIA_DIR, "cho28.m4a"); open(p, "wb").write(b"0" * 5000); assert EC._measured("/media/cho28.m4a") is None
    open(p, "wb").write(b"0" * (EC.CLIP_BYTES + 1)); assert EC._measured("/media/cho28.m4a")[1] > EC.CLIP_BYTES


def test_what_the_phone_says_about_the_length_counts_for_nothing(client, riya, choir_on, monkeypatch):
    cid, _ = group_conv(client, riya); url = audio("cho29", "usr_riya", None)      # no length given with the upload
    for got, code in (((30.0, 100), 400), ((3.0, EC.CLIP_BYTES + 1), 400), (None, 400), ((3.04, 100), 200)): monkeypatch.setattr(EC, "_measured", lambda _u, g=got: g); assert put(client, riya, cid, url).status_code == code
    assert items(client, riya, cid)[0]["sec"] == 3.0


def test_the_sweep_goes_through_every_row(client, riya, choir_on):
    keys = [f"gone{i:03d}:u1" for i in range(23)] + ["zz_last:u1"]
    with SessionLocal() as db:
        for k in keys: db.add(M.KV(ns="choir", key=k, value={"url": "/media/none.m4a"}))
        db.add(M.KV(ns="choirhide", key="zz_last:u1", value={"ids": ["u2"]})); db.commit(); EC.choir_sweep(db, 5)
        assert not [k for k in keys if db.get(M.KV, ("choir", k), populate_existing=True)] and db.get(M.KV, ("choirhide", "zz_last:u1"), populate_existing=True) is None


def test_the_same_rules_as_a_voice_message(client, riya, choir_on, monkeypatch):
    cid, (a, _b) = group_conv(client, riya); ha = as_u(client, a); seen = []
    from app import group_tools, routes_trust, teen_quiet
    from fastapi import HTTPException
    for mod, name in ((RC, "check_can_send"), (teen_quiet, "check"), (routes_trust, "check_message"), (group_tools, "check_send")):
        def no(*x, _n=name, **k): seen.append((_n, k)); raise HTTPException(403, "no")
        with monkeypatch.context() as m: m.setattr(mod, name, no); assert put(client, ha, cid, audio(f"cho3{len(seen)}", a)).status_code == 403
    assert [n for n, _k in seen] == ["check_can_send", "check", "check_message", "check_send"] and seen[0][1]["attachment"] is True and seen[3][1]["attachment"] is True
    with SessionLocal() as db: who = db.get(M.User, a); was = dict(who.profile or {}); who.profile = {**was, "teen": True}; db.commit()
    def wait(_db, u): raise HTTPException(403, "guardian")
    monkeypatch.setattr(routes_trust, "consent_block", wait)
    try: assert put(client, ha, cid, audio("cho35", a)).status_code == 403 and put(client, riya, cid, audio("cho36", "usr_riya")).status_code == 200      # under 18 and no yes of a parent: as every message
    finally:
        with SessionLocal() as db: db.get(M.User, a).profile = was; db.commit()


def test_still_being_checked_is_said_so_that_the_app_can_wait(client, riya, choir_on):
    cid, _ = group_conv(client, riya); url = audio("cho40", "usr_riya", scan_status="pending"); r = put(client, riya, cid, url); assert r.status_code == 409 and r.json()["detail"]["code"] == "checking"
    with SessionLocal() as db: db.get(M.MediaFile, "cho40").scan_status = "clean"; db.commit()
    assert put(client, riya, cid, url).status_code == 200      # the same upload, once it is through
    r = put(client, riya, cid, audio("cho41", "usr_riya", scan_status="blocked")); assert r.status_code == 409 and isinstance(r.json()["detail"], str)


def test_a_clip_can_be_reported_and_hidden(client, riya, choir_on, monkeypatch):
    monkeypatch.setitem(BASE["features"], "speakUp", True)
    cid, (a, b) = group_conv(client, riya); ha, hb = as_u(client, a), as_u(client, b); assert put(client, ha, cid, audio("cho42", a)).status_code == 200; [x] = items(client, hb, cid); assert x["clip"] == "cho42"
    bad = lambda h, i="cho42": client.post("/speakup", headers=h, json={"category": "harassment", "targetType": "choir", "targetId": i, "details": "not ok"}).status_code
    assert bad(hb) == 200 and bad(ha) == 404 and bad(as_u(client, outsider(client, cid))) == 404 and bad(hb, "nothere") == 404
    hide = lambda h, who, on: client.put(f"/conv/{cid}/choir/{who}/hide", headers=h, json={"on": on}).status_code
    assert hide(hb, a, True) == 200; r = client.get(f"/conv/{cid}/choir", headers=hb).json(); assert r["items"] == [] and [y["id"] for y in r["hidden"]] == [a]
    assert len(items(client, riya, cid)) == 1 and hide(hb, a, False) == 200 and len(items(client, hb, cid)) == 1 and hide(ha, a, True) == 404
    with SessionLocal() as db: assert EC._clip_info(db, "cho42")["userId"] == a and EC._clip_off(db, "cho42"); db.commit()
    assert row(cid, a) is None and file("cho42") == "blocked"


def test_a_recording_that_was_not_given_is_gone_too(client, riya, choir_on):
    drop = lambda h, i: client.post("/me/choir/drop", headers=h, json={"mediaUrl": i}).status_code
    a, b, c = audio("cho50", "usr_riya", name="choir.m4a"), audio("cho51", "usr_riya", name="song.m4a"), audio("cho52", "u1", name="choir.m4a"); assert drop(riya, a) == drop(riya, b) == drop(riya, c) == 200
    assert (file("cho50"), file("cho51"), file("cho52")) == ("blocked", "clean", "clean")
    cid, _ = group_conv(client, riya); d = audio("cho53", "usr_riya", name="choir.m4a"); assert put(client, riya, cid, d).status_code == 200 and drop(riya, d) == 200 and file("cho53") == "clean"      # a given one goes only by taking it back
