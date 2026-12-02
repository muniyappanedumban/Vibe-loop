"""A group's file list gives links that open: so nothing that is opened once, has faded, isn't sent yet or was hidden. And an attachment's link never opens view-once media."""
import pytest
from app import group_tools as GT, models as M, routes_media as RM
from app.db import SessionLocal
from tests.conftest import login

GID, A, B = "cv_zap_group", "usr_riya", "u1"
@pytest.fixture()
def group(client, monkeypatch):
    monkeypatch.setattr(GT, "on", lambda *a: True)
    with SessionLocal() as db:
        db.add(M.Conv(id=GID, title="Zap group", group=True, members=[A, B], created_by=A, state={})); db.commit()
    return login(client, "u1@demo.vibeloop.app")
def message(i, **kw):
    """A message with its own file. Returns the file's plain link."""
    now = M.now_ms(); mid = f"zapfile{i}"; url = f"/media/{mid}.png"; att = kw.pop("att", {})
    with SessionLocal() as db:
        db.add(M.MediaFile(id=mid, owner_id=A, mime="image/png", size=8, kind="image", view_once=kw.get("kind") == "snap"))
        db.add(M.ChatMsg(**{**dict(id=f"cm_{i}", conv_id=GID, sender=A, kind="file", text="", at=now - 1000, attachment={"url": url, "kind": "image", "mime": "image/png", **att}), **kw})); db.commit()
    return url
def listed(client, h): r = client.get(f"/conv/{GID}/group/files", headers=h); assert r.status_code == 200, r.text; return [x["messageId"] for x in r.json()["items"]], r.text

FAR = 10**15
OUT = {"a Zap": dict(kind="snap"), "view-once": dict(kind="viewonce"), "marked view-once": dict(att={"viewOnce": True}), "faded": dict(expires_at=1), "not sent yet": dict(send_at=FAR, at=FAR),
       "encrypted": dict(enc={"v": 1}), "unsent": dict(deleted=True)}
@pytest.mark.parametrize("what", OUT)
@pytest.mark.parametrize("who", ["member", "sender"])
def test_what_is_not_in_the_list(client, riya, group, what, who):
    bad = message("bad", **OUT[what]); message("good")
    ids, text = listed(client, group if who == "member" else riya); assert ids == ["cm_good"] and bad not in text
def test_one_that_fades_later_is_there(client, group): message("later", expires_at=FAR); assert listed(client, group)[0] == ["cm_later"]
def test_hidden_only_for_the_one_who_hid_it(client, riya, group):
    message("h")
    with SessionLocal() as db: db.get(M.Conv, GID).state = {B: {"hidden": ["cm_h"]}}; db.commit()
    assert listed(client, group)[0] == [] and listed(client, riya)[0] == ["cm_h"]

@pytest.mark.parametrize("once", [True, False])
def test_each_kind_of_link_opens_only_its_kind_of_file(client, once):
    import time
    m = M.MediaFile(id="x", view_once=once); exp = int(time.time()) + 60; n = "x.png"
    assert RM.signed_ok(m, n, exp, RM._media_sig(n, exp)) is (not once) and RM.signed_ok(m, n, exp, RM._snap_sig(n, exp)) is once
    assert not RM.signed_ok(m, n, exp, RM._scan_sig(n, exp)) and not RM.signed_ok(m, n, 1, RM._snap_sig(n, 1)) and not RM.signed_ok(m, n, exp, None)
def test_an_attachment_link_of_a_zap_opens_nothing(client, group, tmp_path, monkeypatch):
    monkeypatch.setattr(RM, "MEDIA_DIR", str(tmp_path)); url = message("z", kind="snap"); (tmp_path / url.split("/")[-1]).write_bytes(b"\x89PNG\r\n\x1a\n")
    for h in (None, group): assert client.get(RM.signed_attachment({"url": url})["url"], headers=h or {}).status_code == 404
    assert client.get(RM.snap_link(url)).status_code == 200      # the open link still works
def test_the_sender_still_sees_the_own_zap_without_a_header(client, riya, group, tmp_path, monkeypatch):
    monkeypatch.setattr(RM, "MEDIA_DIR", str(tmp_path)); url = message("own", kind="snap"); (tmp_path / url.split("/")[-1]).write_bytes(b"\x89PNG\r\n\x1a\n")
    mine = [x for x in client.get(f"/conv/{GID}/messages", headers=riya).json() if x["id"] == "cm_own"][0]
    assert "sig=" in mine["attachment"]["url"] and client.get(mine["attachment"]["url"]).status_code == 200
    theirs = [x for x in client.get(f"/conv/{GID}/messages", headers=group).json() if x["id"] == "cm_own"][0]; assert theirs["attachment"]["url"] is None

def test_a_chat_link_lives_one_window_and_is_the_same_within_it(monkeypatch):
    import time
    from app import config
    t = [10_000_000.0]; monkeypatch.setattr(time, "time", lambda: t[0])
    a = RM.signed_attachment({"url": "/media/abc.png"})["url"]; t[0] += 30; b = RM.signed_attachment({"url": "/media/abc.png"})["url"]
    exp = int(a.split("exp=")[1].split("&")[0]); assert a == b and 0 < exp - 10_000_000 <= config.MEDIA_LINK_TTL_SEC * 1.25 and config.MEDIA_LINK_TTL_SEC == 900
    s = RM.signed_attachment({"url": "/media/abc.png"}, config.STORE_LINK_TTL_SEC)["url"]; assert int(s.split("exp=")[1].split("&")[0]) - t[0] <= 375

def test_a_link_made_at_the_end_of_a_window_still_lives_a_while(monkeypatch):
    import time
    from app import config
    w = config.MEDIA_LINK_TTL_SEC; t = [float(w * 1000 - 5)]; monkeypatch.setattr(time, "time", lambda: t[0])
    exp = int(RM.signed_attachment({"url": "/media/abc.png"})["url"].split("exp=")[1].split("&")[0]); assert w // 4 <= exp - t[0] <= w * 1.25
