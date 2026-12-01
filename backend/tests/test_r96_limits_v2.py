"""R96: user-facing limits that were constants are admin config keys now; defaults = the old values; the admin's value wins."""
from app import config
from app.config_resolver import BASE
from app.user_app import SETTINGS


def test_registered_with_old_defaults():
    d = {s["path"]: s["default"] for s in SETTINGS}
    assert d["limits.maxDevices"] == 5 and d["limits.echoMaxSec"] == 10 and d["limits.speakupPerDay"] == 20 and d["limits.maxAccounts"] == 5


def test_admin_value_wins_for_the_accounts_count(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    r = client.get("/me/accounts-for-email", headers=riya)
    assert r.status_code == 200, r.text
    assert r.json()["max"] == 5
    monkeypatch.setitem(BASE["limits"], "maxAccounts", 3)
    assert client.get("/me/accounts-for-email", headers=riya).json()["max"] == 3


def test_admin_value_wins_for_speakup_per_day(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app import models as M
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["limits"], "speakupPerDay", 1)
    with SessionLocal() as db:
        db.add(M.Ticket(code="SU-R96A", reporter_id="usr_riya", category="other", target_type="none", details="x", evidence=[], priority="normal",
                        status="open", at=M.now_ms(), updated_at=M.now_ms(), history=[])); db.commit()
    r = client.post("/speakup", headers=riya, json={"category": "other", "details": "another report here please"})
    assert r.status_code == 429, r.text
    with SessionLocal() as db: db.query(M.Ticket).filter(M.Ticket.reporter_id == "usr_riya").delete(); db.commit()


def test_new_keys_registered_with_old_defaults():
    d = {s["path"]: s["default"] for s in SETTINGS}
    assert (d["limits.highlightsMax"], d["limits.pinnedPostsMax"], d["limits.blinkStickersMax"], d["limits.mentionsNotifyMax"], d["limits.messageTextMax"]) == (30, 3, 3, 10, 4000)


def test_admin_value_wins_for_message_length_and_pins(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    cid = client.post("/conv", headers=riya, json={"members": ["u2"]}).json()["id"]
    assert client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "x" * 300}).status_code == 200
    monkeypatch.setitem(BASE["limits"], "messageTextMax", 200)
    assert client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "x" * 300}).status_code == 422


def test_admin_value_wins_for_profile_text(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.patch("/me/profile", headers=riya, json={"social_bio": "b" * 250}).status_code == 200
    monkeypatch.setitem(BASE["limits"], "bioMax", 100)
    assert client.patch("/me/profile", headers=riya, json={"social_bio": "b" * 250}).status_code == 422
    assert client.patch("/me/profile", headers=riya, json={"social_bio": "short"}).status_code == 200


def test_admin_value_wins_for_chat_export(client, riya):   # the fixtures build the schema (it failed when run alone)
    from app.db import SessionLocal
    from app import models as M, routes_chat_export as X
    from unittest import mock
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); c = M.Conv(id="c-r96x", title="x", group=False, members=[u.id], created_by=u.id, state={})
        db.add(c); db.flush()
        for i in range(150): db.add(M.ChatMsg(conv_id=c.id, sender=u.id, kind="text", text=f"m{i}", at=1000 + i))
        db.flush()
        with mock.patch("app.user_app.setting", lambda db, k, u=None: 100 if k == "limits.chatExportMaxMsgs" else None):
            assert len(X.rows_for(db, c, u)) == 100
        assert len(X.rows_for(db, c, u)) == 150
        db.rollback()


def test_admin_value_wins_for_post_caption_and_tags(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    assert client.post("/posts", headers=riya, json={"kind": "thought", "text": "c" * 500, "tags": ["a", "b", "c"]}).status_code == 200
    monkeypatch.setitem(BASE["limits"], "postTextMax", 300)
    assert client.post("/posts", headers=riya, json={"kind": "thought", "text": "c" * 500}).status_code == 422
    monkeypatch.setitem(BASE["limits"], "postTagsMax", 2)
    assert client.post("/posts", headers=riya, json={"kind": "thought", "text": "ok", "tags": ["a", "b", "c"]}).status_code == 422


def test_live_limits_registered_with_old_defaults():
    d = {s["path"]: s["default"] for s in SETTINGS}
    assert d["limits.liveGuestsMax"] == 3 and d["limits.liveScheduledMax"] == 5 and d["limits.chatExportMaxMsgs"] == 5000
    from app import routes_live as L, routes_live_schedule as S
    assert L.MAX_GUESTS == 3 and S.MAX_PENDING == 5            # the fallbacks equal the registered defaults
