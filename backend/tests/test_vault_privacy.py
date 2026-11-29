"""Nothing names a vault chat outside the vault: notices, live events, pushes, Quiet Stack, older notices, the chat list."""
import json
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
import app.main  # noqa: F401  (every listener is registered before the first flush, as on the server)
from app import models as M, push
from app import vault_privacy as V
from app.db import SessionLocal
from tests.conftest import login

ME, HER, DM, GROUP, SECRET = "usr_riya", "u1", "cv_u1", "cv_weekend", "zebra plan"


@pytest.fixture(autouse=True)
def open_slot(monkeypatch, request):
    """Unit tests have no users table: grouping is off unless a test turns it on. HTTP tests keep the real setting."""
    from app import notice_grouping as G
    if request.node.name.startswith("test_unit"): monkeypatch.setattr(G, "_settings", lambda *a: (False, 0))


def eng():
    e = create_engine("sqlite://")
    for t in (M.Conv, M.Notice): t.__table__.create(e)
    return e


def seed(db, vault=True):
    db.add(M.Conv(id="c1", group=True, title="Secret group", members=["a", "b"], state={"a": {"vault": vault}, "b": {}})); db.commit()


@pytest.mark.parametrize("params", [{"id": "c1"}, {"convId": "c1"}, {"convId": "c1", "id": "x"}])
def test_unit_a_notice_is_blanked_for_that_person_only(params):
    with Session(eng()) as db:
        seed(db)
        for u in ("a", "b"): db.add(M.Notice(id=f"n{u}", user_id=u, kind="message", title="New message from Riya", body=SECRET, route="ChatThread", params=params, module="chat"))
        db.commit(); a, b = db.get(M.Notice, "na"), db.get(M.Notice, "nb")
        assert (a.title, a.body, a.route, a.params) == (V.TITLE, V.BODY, None, None) and (b.title, b.body) == ("New message from Riya", SECRET)


@pytest.mark.parametrize("params", [None, {}, {"id": "post1"}, {"id": 5}, {"id": ["c1"]}, "x", {"id": "c" * 400}])
def test_unit_other_notices_are_untouched(params):
    with Session(eng()) as db:
        seed(db); db.add(M.Notice(id="n", user_id="a", kind="comment", title="t", body="b", route="r", params=params)); db.commit()
        assert db.get(M.Notice, "n").title == "t"


def test_unit_out_of_the_vault_names_it_again():
    with Session(eng()) as db: seed(db, vault=False); db.add(M.Notice(id="n", user_id="a", kind="message", title="t", body="b", params={"id": "c1"})); db.commit(); assert db.get(M.Notice, "n").title == "t"


def test_unit_quiet_stack_never_sees_the_name(monkeypatch):
    """With grouping on, a second mention is folded into the first: neither row may carry the name, the text or the chat."""
    from app import notice_grouping as G
    monkeypatch.setattr(G, "_settings", lambda *a: (True, 360))
    with Session(eng()) as db:
        seed(db)
        for i, who in enumerate(("Riya", "Asha", "Mani")):
            db.add(M.Notice(id=f"m{i}", user_id="a", kind="mention", title=f"{who} mentioned you in Secret group", body=SECRET, route="ChatThread", params={"id": "c1"}, module="chat", at=M.now_ms())); db.commit()
        rows = db.scalars(select(M.Notice)).all(); raw = json.dumps([[r.title, r.body, r.route, r.params] for r in rows])
        assert rows and not any(x in raw for x in ("Riya", "Asha", "Mani", "Secret", "zebra", "c1", "ChatThread"))


def test_unit_a_new_name_is_never_folded_into_an_older_row(monkeypatch):
    """An older unread mention of that chat still exists (marked hidden meanwhile): the newer one is blanked BEFORE grouping looks at it."""
    from app import notice_grouping as G
    monkeypatch.setattr(G, "_settings", lambda *a: (True, 360))
    with Session(eng()) as db:
        seed(db, vault=False); db.add(M.Notice(id="old", user_id="a", kind="mention", title="Riya mentioned you", body="x", route="ChatThread", params={"id": "c1"}, module="chat", at=M.now_ms())); db.commit()
        c = db.get(M.Conv, "c1"); c.state = {"a": {"vault": True}, "b": {}}; db.commit()
        db.add(M.Notice(id="new", user_id="a", kind="mention", title="Asha mentioned you", body=SECRET, route="ChatThread", params={"id": "c1"}, module="chat", at=M.now_ms())); db.commit()
        raw = json.dumps([[r.title, r.body, r.params] for r in db.scalars(select(M.Notice)).all()]); assert "Asha" not in raw and "zebra" not in raw


def test_unit_moving_in_blanks_older_notices(monkeypatch):
    from app import notice_grouping as G
    monkeypatch.setattr(G, "_settings", lambda *a: (False, 0))
    with Session(eng()) as db:
        db.add(M.Conv(id="c1", group=True, members=["a"], state={})); db.add(M.Notice(id="n1", user_id="a", kind="mention", title="Riya mentioned you", body=SECRET, params={"id": "c1", "_actors": ["Riya"]}, module="chat"))
        db.add(M.Notice(id="n2", user_id="a", kind="message", title="keep", body="", params={"id": "c2"}, module="chat")); db.commit()
        V.moved_in(db, "a", "c1"); db.commit()
        assert db.get(M.Notice, "n1").params is None and SECRET not in db.get(M.Notice, "n1").body and db.get(M.Notice, "n2").title == "keep"


def test_unit_push_text():
    with Session(eng()) as db:
        seed(db); d = {"route": "ChatThread", "params": {"convId": "c1"}, "kind": "addon", "noticeId": "n", "extra": SECRET}
        t, b, out = V.push_text(db, "a", "Riya shelved a link", SECRET, d); assert (t, b, out) == (V.TITLE, V.BODY, {"kind": "addon"})
        assert V.push_text(db, "b", "t", "b", d) == ("t", "b", d) and V.push_text(db, "a", "t", "b", {"params": {"id": "post"}}) == ("t", "b", {"params": {"id": "post"}})


def test_unit_a_group_call_still_rings_without_names():
    d = {"kind": "group_call", "route": "GroupCall", "params": {"callId": "k1", "convId": "c1", "media": "video", "title": "Secret group", "ring": True, "from": {"name": "Riya", "handle": "@riya"}}}
    with Session(eng()) as db:
        seed(db); t, b, out = V.push_text(db, "a", "Riya started a group call", "Secret group", d)
        assert out == {"kind": "group_call", "route": "GroupCall", "params": {"callId": "k1", "convId": "c1", "media": "video", "ring": True, "title": "Group call"}}
        assert not any(x in json.dumps([t, b, out]) for x in ("Riya", "riya", "Secret")) and V.push_text(db, "b", "t", "b", d) == ("t", "b", d)


# ---------- over HTTP ----------
@pytest.fixture
def expo(monkeypatch):
    out = []; monkeypatch.setattr(push, "SYNC", True)
    class R:
        status_code = 200
        def __init__(self, n): self.n = n
        def json(self): return {"data": [{"status": "ok"} for _ in range(self.n)]}
    monkeypatch.setattr(push.httpx, "post", lambda url, json=None, **k: out.extend(json) or R(len(json))); return out


@pytest.fixture
def me(client, riya):
    with SessionLocal() as db: db.add(M.PushToken(token="ExponentPushToken[r]", user_id=ME, platform="ios", provider="expo")); u = db.get(M.User, ME); u.settings = {**(u.settings or {}), "quietHours": {"on": False}}; db.commit()
    return riya


def hide(client, h, conv, on=True): r = client.patch(f"/conv/{conv}", headers=h, json={"vault": on}); assert r.status_code == 200, r.text; return r
def her(client): return login(client, "u1@demo.vibeloop.app")


@pytest.mark.parametrize("conv,text", [(DM, SECRET), (GROUP, SECRET + " @{me}")])
def test_message_and_mention(client, me, expo, conv, text):
    name = client.get("/me", headers=her(client)).json()["name"]; handle = client.get("/me", headers=me).json()["handle"].lstrip("@")
    hide(client, me, conv); expo.clear(); assert client.post(f"/conv/{conv}/messages", headers=her(client), json={"text": text.replace("{me}", handle)}).status_code == 200
    seen = json.dumps(expo) + json.dumps([n for n in client.get("/bootstrap", headers=me).json()["notices"] if n["title"] == V.TITLE])
    assert expo and "zebra" not in seen and name not in seen and conv not in seen and "ChatThread" not in seen
    assert not any("zebra" in (n["body"] or "") for n in client.get("/bootstrap", headers=me).json()["notices"])


def test_control_not_hidden(client, me, expo): client.post(f"/conv/{DM}/messages", headers=her(client), json={"text": SECRET}); assert "zebra" in json.dumps(expo)


def test_the_mark_is_never_returned(client, me):
    assert "vault" not in hide(client, me, DM).json()
    for h in (me, her(client)): assert all("vault" not in c for c in client.get("/conv", headers=h).json())
    with SessionLocal() as db: assert db.get(M.Conv, DM).state[ME]["vault"] is True and "vault" not in (db.get(M.Conv, DM).state.get(HER) or {})


def test_live_event_names_nothing(client, me, monkeypatch):
    from app import realtime as R
    out = []; monkeypatch.setattr(R.hub, "publish", lambda uids, e: out.append((list(uids), e))); hide(client, me, DM); out.clear()
    client.post(f"/conv/{DM}/messages", headers=her(client), json={"text": SECRET})
    assert not any("zebra" in json.dumps(e) for u, e in out if e["type"].startswith("notice") and ME in u)


def test_only_members_can_mark(client, me): assert client.patch("/conv/cv_none", headers=me, json={"vault": True}).status_code == 404
