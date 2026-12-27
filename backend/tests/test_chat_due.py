"""A planned chat message: the send rules are asked again at its time, in one place; until then, and when they say no, nobody but its writer has it."""
import pytest
from sqlalchemy import select
from app import chat_due as D, models as M, push, realtime
from app.db import SessionLocal
from tests.conftest import login
from tests.turns import blocked

HOUR = 3_600_000


@pytest.fixture()
def u1(client): return login(client, "u1@demo.vibeloop.app")
def plan(client, h, cv="cv_u1", text="later words", **k):
    r = client.post(f"/conv/{cv}/messages", headers=h, json={"text": text, "sendAt": M.now_ms() + HOUR, **k}); assert r.status_code == 200, r.text; return r.json()
def due(mid, by=1000):
    with SessionLocal() as db: m = db.get(M.ChatMsg, mid); m.send_at = m.at = D.hold(M.now_ms() - by); db.commit()
def run():
    with SessionLocal() as db: return D.run(db)
def row(mid):
    with SessionLocal() as db: m = db.get(M.ChatMsg, mid); db.expunge(m); return m
def texts(client, h, cv="cv_u1"): return [m["text"] for m in client.get(f"/conv/{cv}/messages", headers=h).json()]
def direct(fn):
    with SessionLocal() as db: fn(db); db.commit()
def seen_by(client, h, needle="later words"):
    """Every place the other person could meet it."""
    c = next(x for x in client.get("/conv", headers=h).json() if x["id"] == "cv_u1")
    out = {"list": needle in texts(client, h), "last": needle in str(c.get("last")), "unread": c["unread"], "search": needle in client.get("/search/messages?q=later", headers=h).text,
           "files": needle in client.get("/conv/cv_u1/media?kind=links", headers=h).text}
    with SessionLocal() as db: out["notice"] = db.scalar(select(M.Notice.id).where(M.Notice.user_id == "u1", M.Notice.body.like(f"%{needle}%")).limit(1)) is not None
    return out


def test_waiting_only_its_writer_has_it(client, riya, u1):
    client.get("/conv/cv_u1/messages", headers=u1); before = seen_by(client, u1); m = plan(client, riya)
    assert seen_by(client, u1) == before and "later words" in texts(client, riya)
    mine = next(x for x in client.get("/conv/cv_u1/messages", headers=riya).json() if x["id"] == m["id"])
    assert abs(mine["sendAt"] - M.now_ms() - HOUR) < 60_000 and mine["at"] == mine["sendAt"] and "notSent" not in mine
    for path, body in (("react", {"moji": 1}), ("star", {}), ("open", {})): assert client.post(f"/messages/{m['id']}/{path}", headers=u1, json=body).status_code == 404
    assert not any(run().values())

def test_at_its_time_it_is_an_ordinary_message(client, riya, u1, monkeypatch):
    sent = []; monkeypatch.setattr(realtime, "publish", lambda ids, ev: sent.append((tuple(ids), ev["type"])))
    client.get("/conv/cv_u1/messages", headers=u1); m = plan(client, riya); due(m["id"], 90_000); sent.clear()
    assert run()["sent"] == 1 and run()["sent"] == 0
    x = row(m["id"]); assert x.send_at is None and abs(x.at - M.now_ms()) < 10_000
    s = seen_by(client, u1); assert s["list"] and s["notice"] and (("u1",), "message.new") in sent

def test_without_the_run_it_never_appears_by_itself(client, riya, u1):
    m = plan(client, riya); due(m["id"]); assert "later words" not in texts(client, u1)

BLOCKS = {"the reader blocked the writer": lambda db: db.add(M.Edge(user_id="u1", kind="block", target="usr_riya")),
          "the writer blocked the reader": lambda db: db.add(M.Edge(user_id="usr_riya", kind="block", target="u1")),
          "the writer is suspended": lambda db: setattr(db.get(M.User, "usr_riya"), "suspended", True),
          "the writer is deleted": lambda db: setattr(db.get(M.User, "usr_riya"), "settings", {"deletedAt": 1}),
          "the writer's account waits for its deletion": lambda db: setattr(db.get(M.User, "usr_riya"), "settings", {"deleteAt": M.now_ms() + HOUR}),
          "the writer left": lambda db: setattr(db.get(M.Conv, "cv_u1"), "members", ["u1"])}

@pytest.mark.parametrize("why", BLOCKS)
def test_refused_at_its_time(client, riya, u1, monkeypatch, why):
    sent = []; monkeypatch.setattr(realtime, "publish", lambda ids, ev: sent.append((tuple(ids), ev)))
    client.get("/conv/cv_u1/messages", headers=u1); m = plan(client, riya); direct(BLOCKS[why]); due(m["id"]); sent.clear()
    pushed = []; monkeypatch.setattr(push, "queue", lambda uid, *a, **k: pushed.append(uid))
    assert run()["not_sent"] == 1 and not any(run().values())
    with SessionLocal() as db:
        x = db.get(M.ChatMsg, m["id"]); assert D.not_sent(x) and x.text == "later words"
        from app.routes_chat import msg_json, visible
        j = msg_json(db, x, db.get(M.User, "usr_riya")); assert j["notSent"] is True and j["sendAt"] > M.now_ms() and "block" not in str(j).lower()
        assert not visible(x, db.get(M.User, "u1"), M.now_ms()) and not visible(x, db.get(M.User, "u1"), M.now_ms() + 400 * 86_400_000)
        assert not db.scalar(select(M.Notice.id).where(M.Notice.user_id == "u1", M.Notice.body.like("%later words%")).limit(1))
    assert "u1" not in pushed and not any("u1" in ids for ids, _ in sent)
    if why.startswith("the reader"): assert "later words" in texts(client, riya) and "later words" not in texts(client, u1)

def test_who_can_message_nobody(client, riya, u1):
    m = plan(client, riya)
    direct(lambda db: (setattr(db.get(M.User, "u1"), "profile", {**(db.get(M.User, "u1").profile or {}), "who_can_message": "nobody"}), [db.delete(e) for e in db.scalars(select(M.Friend))] if hasattr(M, "Friend") else None))
    from app.v2common import are_friends
    with SessionLocal() as db: friends = are_friends(db, "usr_riya", "u1")
    due(m["id"]); assert run()["sent" if friends else "not_sent"] == 1

def test_unblocked_in_time_is_sent(client, riya, u1):
    m = plan(client, riya); direct(BLOCKS["the reader blocked the writer"]); direct(lambda db: [db.delete(e) for e in db.scalars(select(M.Edge).where(M.Edge.kind == "block"))]); due(m["id"])
    assert run()["sent"] == 1

def test_group_rules_of_that_moment(client, riya, u1):
    a = plan(client, riya, "cv_weekend"); due(a["id"]); assert run()["sent"] == 1
    b = plan(client, riya, "cv_weekend"); direct(lambda db: setattr(db.get(M.Conv, "cv_weekend"), "members", [i for i in db.get(M.Conv, "cv_weekend").members if i != "usr_riya"])); due(b["id"]); assert run()["not_sent"] == 1

def test_rows_planned_before_this_are_taken_over_and_delivered_ones_stay(client, riya, u1):
    a, b = plan(client, riya, text="old waiting"), plan(client, riya, text="old delivered"); t = M.now_ms()
    direct(lambda db: ([setattr(db.get(M.ChatMsg, a["id"]), k, t + HOUR) for k in ("send_at", "at")], [setattr(db.get(M.ChatMsg, b["id"]), k, t - HOUR) for k in ("send_at", "at")]))
    direct(BLOCKS["the reader blocked the writer"]); run()
    assert row(a["id"]).send_at == D.hold(t + HOUR) and row(b["id"]).send_at == t - HOUR and "old delivered" in texts(client, u1) and "old waiting" not in texts(client, u1)

def test_unsent_and_edited_before_its_time(client, riya, u1):
    a, b = plan(client, riya, text="gone words"), plan(client, riya, text="old words"); assert client.delete(f"/messages/{a['id']}", headers=riya).status_code == 200
    assert client.patch(f"/messages/{b['id']}", headers=riya, json={"text": "new words"}).status_code == 200
    due(a["id"]); due(b["id"]); assert run()["sent"] == 1 and "new words" in texts(client, u1) and "gone words" not in texts(client, u1)

def test_fading_starts_when_it_is_delivered(client, riya, u1):
    direct(lambda db: setattr(db.get(M.Conv, "cv_u1"), "fade_sec", 600)); m = plan(client, riya); assert row(m["id"]).expires_at is None
    due(m["id"], 3 * HOUR); run(); assert abs(row(m["id"]).expires_at - M.now_ms() - 600_000) < 10_000

def _pending(db):
    c = db.get(M.Conv, "cv_u1"); c.state = {**(c.state or {}), "u1": {"request": True}}; [db.delete(x) for x in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == "cv_u1"))]

def _limits(monkeypatch, **v):
    from app import user_app
    real = user_app.setting
    monkeypatch.setattr(user_app, "setting", lambda db, path, user=None, mode=None: v[path.split(".")[-1]] if path.split(".")[-1] in v else real(db, path, user, mode))

def test_message_anyone_has_no_count_by_default_and_a_reply_accepts(client, riya, u1):
    # owner 13 Dec: messages to a non-friend go through (limits.requestMessages 0 = no limit) and wait in their Requests folder until they reply
    direct(_pending)
    assert [client.post("/conv/cv_u1/messages", headers=riya, json={"text": f"m{i}"}).status_code for i in range(6)] == [200] * 6
    with SessionLocal() as db: assert db.get(M.Conv, "cv_u1").state["u1"]["request"] is True
    assert client.post("/conv/cv_u1/messages", headers=u1, json={"text": "hi back"}).status_code == 200      # replying accepts it
    with SessionLocal() as db: assert db.get(M.Conv, "cv_u1").state["u1"].get("request") is False

def test_an_admin_number_still_works_and_a_vibe_reply_is_free(client, riya, u1, monkeypatch):
    direct(_pending); _limits(monkeypatch, requestMessages=2)
    from app.routes_chat import VIBE_REPLY
    direct(lambda db: db.add(M.ChatMsg(id=M.nid("m"), conv_id="cv_u1", sender="usr_riya", kind="text", text=VIBE_REPLY + "“chai”: hi", at=M.now_ms())))
    assert [client.post("/conv/cv_u1/messages", headers=riya, json={"text": t}).status_code for t in ("one", "two")] == [200, 200]
    r = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "three"}); assert r.status_code == 409 and "up to 2 messages" in r.json()["detail"]

def test_the_flood_limit_protects_someone_who_has_not_replied(client, riya, u1, monkeypatch):
    direct(_pending); _limits(monkeypatch, requestMessagesPerHour=3)
    assert [client.post("/conv/cv_u1/messages", headers=riya, json={"text": f"f{i}"}).status_code for i in range(3)] == [200] * 3
    r = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "f4"}); assert r.status_code == 429 and "up to 3 messages an hour" in r.json()["detail"]

def test_two_workers_deliver_once(client, riya, u1, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    ids = [plan(client, riya, text=f"w{i}")["id"] for i in range(10)]; [due(i) for i in ids]
    with ThreadPoolExecutor(4) as ex: rs = list(ex.map(lambda _: run(), range(4)))
    run(); assert sum(r["sent"] for r in rs) <= 10 and all(row(i).send_at is None for i in ids)
    with SessionLocal() as db: assert sum(1 for n in db.scalars(select(M.Notice).where(M.Notice.user_id == "u1")) if (n.body or "") in {f"w{i}" for i in range(10)}) <= 10

def test_one_that_breaks_doesnt_stop_the_others_and_stays(client, riya, u1, monkeypatch):
    a, b = plan(client, riya, text="breaks"), plan(client, riya, text="fine"); due(a["id"], 5000); due(b["id"]); real = D.allowed
    def boom(db, c, u, m):
        if m.id == a["id"]: raise RuntimeError("x")
        return real(db, c, u, m)
    monkeypatch.setattr(D, "allowed", boom); r = run(); assert (r["sent"], r["failed"]) == (1, 1)
    monkeypatch.setattr(D, "allowed", real); assert run()["sent"] == 0; due(a["id"]); assert run()["sent"] == 1

def test_a_limit_per_chat(client, riya, monkeypatch):
    from app import routes_chat
    monkeypatch.setattr(routes_chat, "MAX_WAITING", 2); plan(client, riya); plan(client, riya)
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "x", "sendAt": M.now_ms() + HOUR}).status_code == 409


# ---- refusals that may pass, errors, order ----
@pytest.mark.parametrize("code", [429, 503, 500, 408])
def test_a_refusal_that_may_pass_is_tried_again_for_a_while(client, riya, u1, monkeypatch, code):
    from fastapi import HTTPException
    from app import group_tools
    m = plan(client, riya); due(m["id"]); real = group_tools.check_send
    def no(*a, **k): raise HTTPException(code, "x")
    monkeypatch.setattr(group_tools, "check_send", no); assert run()["later"] == 1 and "later words" not in texts(client, u1) and not D.not_sent(row(m["id"]))
    assert row(m["id"]).send_at > D.hold(M.now_ms()) and not any(run().values())
    monkeypatch.setattr(group_tools, "check_send", real); due(m["id"]); assert run()["sent"] == 1
    with SessionLocal() as db: assert db.get(M.KV, ("chat_due", m["id"])) is None

def test_tried_long_enough_the_writer_is_told(client, riya, monkeypatch):
    m = plan(client, riya); due(m["id"]); monkeypatch.setattr(D, "allowed", lambda *a: "later"); run(); due(m["id"])
    direct(lambda db: setattr(db.get(M.KV, ("chat_due", m["id"])), "value", {"first": M.now_ms() - D.TRY_FOR - 1, "n": 9})); assert run()["not_sent"] == 1

@pytest.mark.parametrize("code", [400, 403, 404, 409])
def test_a_rule_that_refuses_is_final(client, riya, monkeypatch, code):
    from fastapi import HTTPException
    from app import group_tools
    m = plan(client, riya); due(m["id"])
    def no(*a, **k): raise HTTPException(code, "x")
    monkeypatch.setattr(group_tools, "check_send", no); assert run()["not_sent"] == 1

def test_rows_that_keep_failing_dont_starve_the_others(client, riya, u1, monkeypatch):
    bad = [plan(client, riya, text=f"bad{i}")["id"] for i in range(3)]; good = plan(client, riya, text="good one"); [due(i, 90_000) for i in bad]; due(good["id"]); real = D.allowed
    def boom(db, c, u, m):
        if m.id in bad: raise RuntimeError("x")
        return real(db, c, u, m)
    monkeypatch.setattr(D, "allowed", boom)
    with SessionLocal() as db: assert D.run(db, limit=3)["failed"] == 3
    with SessionLocal() as db: assert D.run(db, limit=3)["sent"] == 1

@pytest.mark.parametrize("first", ["block", "deliver"])
def test_a_block_and_a_delivery_have_one_order(client, riya, u1, monkeypatch, first):
    import threading
    m = plan(client, riya); due(m["id"])
    if first == "block":   # the block is written but not yet committed when the delivery comes to its lock
        with SessionLocal() as db:
            db.add(M.Edge(user_id="u1", kind="block", target="usr_riya")); db.flush(); out = []; t = threading.Thread(target=lambda: out.append(run())); t.start(); assert blocked(t), "the delivery didn't wait"; db.commit()
        t.join(10); assert out[0]["not_sent"] == 1 and "later words" not in texts(client, u1)
    else:                  # the delivery holds the lock: the block waits, and the message was sent before it
        from app import routes_chat; real = routes_chat.announce; held, go = threading.Event(), threading.Event()
        def slow(*a): held.set(); go.wait(5); return real(*a)
        monkeypatch.setattr(routes_chat, "announce", slow); out = []; t = threading.Thread(target=lambda: out.append(run())); t.start(); assert held.wait(5); done = threading.Event()
        def block():
            with SessionLocal() as db: db.add(M.Edge(user_id="u1", kind="block", target="usr_riya")); db.commit()
            done.set()
        b = threading.Thread(target=block); b.start(); assert blocked(b) and not done.is_set(); go.set(); t.join(10); b.join(10); assert out[0]["sent"] == 1 and done.is_set()

@pytest.mark.parametrize("what", ["delete", "edit"])
def test_the_writer_changes_it_while_it_is_delivered(client, riya, u1, monkeypatch, what):
    import threading
    m = plan(client, riya); due(m["id"]); real = D.allowed
    def meanwhile(db, c, u, x):
        r = []; t = threading.Thread(target=lambda: r.append(client.delete(f"/messages/{m['id']}", headers=riya) if what == "delete" else client.patch(f"/messages/{m['id']}", headers=riya, json={"text": "new words"}))); t.start(); blocked(t); meanwhile.t = t
        return real(db, c, u, x)
    monkeypatch.setattr(D, "allowed", meanwhile); run(); meanwhile.t.join(10); x = row(m["id"])
    assert (x.deleted and x.text == "") if what == "delete" else x.text == "new words"
    assert "later words" not in texts(client, u1)

def test_an_old_worker_beside_this_one(client, riya, u1):
    """It writes a plain time; the next run takes the row over, as often as it happens."""
    for i in range(2):
        m = plan(client, riya, text=f"o{i}"); t = M.now_ms() + HOUR; direct(lambda db: [setattr(db.get(M.ChatMsg, m["id"]), k, t) for k in ("send_at", "at")])
        with SessionLocal() as db: assert D.take_over(db) == 1 and D.take_over(db) == 0

def test_a_writer_who_pages(client, riya):
    ids = [client.post("/conv/cv_u1/messages", headers=riya, json={"text": f"n{i}"}).json()["id"] for i in range(5)]; w = plan(client, riya)
    page = client.get("/conv/cv_u1/messages?limit=3", headers=riya).json(); assert page[-1]["id"] == w["id"]
    got, cur = {x["id"] for x in page}, page[0]
    for _ in range(40):
        more = client.get(f"/conv/cv_u1/messages?limit=3&before={cur['at']}&beforeId={cur['id']}", headers=riya).json()
        if not more: break
        assert not got & {x["id"] for x in more}; got |= {x["id"] for x in more}; cur = more[0]
    assert set(ids) <= got


@pytest.mark.parametrize("code,end", [(429, "later"), (503, "later"), (403, "not_sent")])
def test_the_second_look_has_the_same_rule(client, riya, monkeypatch, code, end):
    from fastapi import HTTPException
    from app import routes_chat
    m = plan(client, riya); due(m["id"]); real, n = routes_chat.check_can_send, []
    def second(*a, **k):
        n.append(1)
        if len(n) > 1: raise HTTPException(code, "x")
        return real(*a, **k)
    monkeypatch.setattr(routes_chat, "check_can_send", second); assert run()[end] == 1

def test_people_before_the_message(client, riya, monkeypatch):
    """Someone who holds a person of this chat and then wants the message gets it: no circle."""
    import threading
    m = plan(client, riya); due(m["id"])
    with SessionLocal() as db:
        db.scalar(select(M.User).where(M.User.id == "u1").with_for_update()); out = []; t = threading.Thread(target=lambda: out.append(run())); t.start(); assert blocked(t)
        from sqlalchemy import text
        db.execute(text("set local lock_timeout = '2s'")); assert db.scalar(select(M.ChatMsg).where(M.ChatMsg.id == m["id"]).with_for_update()) is not None; db.commit()
    t.join(10); assert out[0]["sent"] == 1

def test_an_app_that_doesnt_know_never_shows_it_as_sent(client, riya):
    m = plan(client, riya); direct(BLOCKS["the reader blocked the writer"]); due(m["id"], 2 * HOUR); run()
    j = next(x for x in client.get("/conv/cv_u1/messages", headers=riya).json() if x["id"] == m["id"]); assert j["sendAt"] > M.now_ms() and j["notSent"] and j["status"] in (None, "sent")


def test_search_never_finds_a_planned_message(client, riya):
    """vibeloop5: a message planned for later (or never sent) isn't found by search, by anyone."""
    import json
    from tests.conftest import login
    from app import models as M
    cid = client.post("/conv", headers=riya, json={"members": ["u2"]}).json()["id"]
    assert client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "zebrasecretword", "sendAt": M.now_ms() + 3_600_000}).status_code == 200
    for h in (riya, login(client, "u2@demo.vibeloop.app")):
        r = client.get("/search/messages?q=zebrasecretword", headers=h); assert r.status_code == 200
        assert "zebrasecretword" not in json.dumps(r.json())


def test_a_planned_message_is_edited_and_cancelled_by_rule(client, riya):
    """vibeloop5 LOWs: before its time the writer may change or cancel it any time (not by the edit window's arithmetic); a change isn't
    'edited' and nobody else hears of it; the writer's planned messages come apart from the chat, by their time."""
    from tests.conftest import login
    from app import models as M
    cid = client.post("/conv", headers=riya, json={"members": ["u2"]}).json()["id"]
    from app.db import SessionLocal
    with SessionLocal() as db: c = db.get(M.Conv, cid); c.state = {k: {} for k in c.members}; db.commit()   # accepted: the request gate is another test's
    t = M.now_ms()
    a = client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "second", "sendAt": t + 7_200_000}).json()
    rb = client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "first", "sendAt": t + 3_600_000}); assert rb.status_code == 200, rb.text; b = rb.json()
    e = client.patch(f"/messages/{a['id']}", headers=riya, json={"text": "second, better"}); assert e.status_code == 200 and e.json()["edited"] is False
    got = client.get(f"/conv/{cid}/planned", headers=riya).json(); assert [m["text"] for m in got] == ["first", "second, better"], (got, a, b)
    assert client.get(f"/conv/{cid}/planned", headers=login(client, "u2@demo.vibeloop.app")).json() == []
    assert all(m["id"] not in (a["id"], b["id"]) for m in client.get(f"/conv/{cid}/messages?planned=apart", headers=riya).json())
    assert client.delete(f"/messages/{b['id']}", headers=riya).status_code == 200
    assert [m["text"] for m in client.get(f"/conv/{cid}/planned", headers=riya).json()] == ["second, better"]
