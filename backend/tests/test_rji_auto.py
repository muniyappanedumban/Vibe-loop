"""R192 phase 3: rules, the approval inbox, automatic replies to chats and comments, tasks and the integration centre. Nothing external."""
import pytest
from sqlalchemy import select
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.rji_ai import ENGINES
from app.rji_auto import parse_when, run_due, drain_pending, IST
from tests.conftest import login
import datetime as dt


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(*keys, off=()):
        for k in ("rji", *ENGINES, *keys): monkeypatch.setitem(BASE["features"], k, k not in off)
    return _on

@pytest.fixture()
def no_model(monkeypatch):
    from app import rji_models
    monkeypatch.setattr(rji_models, "server_reply", lambda cfg, msgs: None); monkeypatch.setattr(rji_models, "external_reply", lambda db, u, cfg, msgs: None)

def _drain():
    with SessionLocal() as db: return drain_pending(db)

def _msgs(client, cid, h):
    r = client.get(f"/conv/{cid}/messages", headers=h).json(); return r["items"] if isinstance(r, dict) else r

def _uid(client, h): return client.get("/me", headers=h).json()["id"]

def _friend_chat(client, riya):
    """A 1:1 chat Riya has with a friend (no message request in the way), and the friend's headers."""
    for m in ("u1", "u3", "u4", "u5", "u6", "u7"):
        r = client.post("/conv", headers=riya, json={"members": [m]})
        if r.status_code == 200: return r.json()["id"], login(client, f"{m}@demo.vibeloop.app")
    raise AssertionError("no friend chat")


def test_time_words():
    now = int(dt.datetime(2026, 12, 12, 10, 0, tzinfo=IST).timestamp() * 1000)
    assert parse_when("in 2 hours", now) == now + 7_200_000 and parse_when("in 30 minutes", now) == now + 1_800_000
    assert dt.datetime.fromtimestamp(parse_when("call Ravi at 3 pm", now) / 1000, IST).hour == 15
    t = dt.datetime.fromtimestamp(parse_when("at 9 am", now) / 1000, IST); assert (t.day, t.hour) == (13, 9)         # 9 am is over: tomorrow
    assert dt.datetime.fromtimestamp(parse_when("tomorrow", now) / 1000, IST).day == 13 and parse_when("no time here", now) is None


def test_rules_inbox_and_an_approved_chat_reply(client, riya, on, no_model):
    on()
    assert client.get("/rji/rules", headers=riya).status_code == 200
    r = client.put("/rji/rules", headers=riya, json={"kind": "dm", "mode": "approve", "when": "always", "text": "Thanks! Riya will reply within an hour."}).json()
    assert r["id"] and client.get("/rji/rules", headers=riya).json()["items"][0]["mode"] == "approve"
    assert client.put("/rji/rules", headers=riya, json={"kind": "dm", "when": "keywords"}).status_code == 422
    client.put("/rji/settings", headers=riya, json={"switches": {"autoReply": True, "messaging": True}})
    riya_id = _uid(client, riya); cid, dev = _friend_chat(client, riya); n0 = len(_msgs(client, cid, dev))
    assert client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "Hi, is the blue kurta in stock?"}).status_code == 200
    assert len(_msgs(client, cid, dev)) == n0 + 1 and client.get("/rji/inbox", headers=riya).json()["items"] == []      # the sender's request did no AI work: the loop does
    assert _drain() == 1
    inbox = client.get("/rji/inbox", headers=riya).json()
    assert len(inbox["items"]) == 1 and inbox["items"][0]["kind"] == "dm" and inbox["items"][0]["heard"].startswith("Hi, is the blue")
    it = inbox["items"][0]; assert "RAJI" in it["draft"] and "AI assistant" in it["draft"] and it["draft"].endswith("Riya will reply within an hour.")     # disclosure first, then the template
    msgs = _msgs(client, cid, dev); assert len(msgs) == n0 + 1                                                        # nothing sent without the tap
    it = client.put(f"/rji/inbox/{it['id']}", headers=riya, json={"draft": it["draft"] + " Yes, size M is in stock."}).json()
    sent = client.post(f"/rji/inbox/{it['id']}/send", headers=riya).json(); assert sent["status"] == "sent"
    msgs = _msgs(client, cid, dev)
    assert len(msgs) == n0 + 2 and msgs[-1]["text"].endswith("size M is in stock.") and client.get("/rji/inbox", headers=riya).json()["items"] == []
    assert client.post(f"/rji/inbox/{it['id']}/send", headers=riya).status_code == 404
    # a notice told Riya about the draft
    with SessionLocal() as db: assert db.scalar(select(M.Notice).where(M.Notice.user_id == riya_id, M.Notice.kind == "rji", M.Notice.route == "RjiInbox"))


def test_auto_mode_sends_by_itself_only_with_the_persons_auto_approval_and_once_an_hour(client, riya, on, no_model):
    on()
    client.put("/rji/rules", headers=riya, json={"kind": "dm", "mode": "auto", "when": "always", "text": "Namaste! Riya is away, back at 6 pm."})
    client.put("/rji/settings", headers=riya, json={"switches": {"autoReply": True, "messaging": True}, "approval": "approve"})
    cid, dev = _friend_chat(client, riya); n0 = len(_msgs(client, cid, dev))
    client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "hello?"}); _drain()
    assert len(_msgs(client, cid, dev)) == n0 + 1 and len(client.get("/rji/inbox", headers=riya).json()["items"]) == 1     # approve mode: queued, not sent
    client.put("/rji/settings", headers=riya, json={"approval": "auto"})
    client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "kya aap hain?"}); _drain()
    msgs = _msgs(client, cid, dev)
    assert len(msgs) == n0 + 3 and "RAJI" in msgs[-1]["text"] and msgs[-1]["text"].endswith("back at 6 pm.")
    client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "hello again"}); _drain()
    assert len(_msgs(client, cid, dev)) == n0 + 4             # once an hour per chat
    # pause all holds it; the person's switch off holds it
    client.post("/rji/pause", headers=riya, json={"on": True})
    with SessionLocal() as db:
        for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == cid, M.ChatMsg.sender == _uid(client, riya))): m.at -= 7_200_000
        db.commit()
    client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "anyone?"}); _drain()
    assert len(_msgs(client, cid, dev)) == n0 + 5
    client.post("/rji/pause", headers=riya, json={"on": False}); client.put("/rji/settings", headers=riya, json={"switches": {"autoReply": False}})
    client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "anyone??"}); _drain()
    assert len(_msgs(client, cid, dev)) == n0 + 6


def test_comment_rule_queues_a_draft_and_sends_a_reply_under_the_comment(client, riya, on, no_model):
    on(); dev = login(client, "u1@demo.vibeloop.app")
    client.put("/rji/rules", headers=riya, json={"kind": "comment", "mode": "approve", "when": "keywords", "keywords": ["price", "kitna"], "text": "DM for the price list."})
    client.put("/rji/settings", headers=riya, json={"switches": {"autoComments": True, "social": True}})
    pid = client.post("/posts", headers=riya, json={"kind": "photo", "text": "new collection", "hue": 1}).json()["id"]
    client.post(f"/posts/{pid}/comments", headers=dev, json={"text": "lovely!"}); _drain()
    assert client.get("/rji/inbox", headers=riya).json()["items"] == []                       # no keyword: no draft
    client.post(f"/posts/{pid}/comments", headers=dev, json={"text": "price kitna hai?"}); assert _drain() == 1
    items = client.get("/rji/inbox", headers=riya).json()["items"]
    assert len(items) == 1 and items[0]["kind"] == "comment" and items[0]["draft"].endswith("DM for the price list.") and "AI assistant" in items[0]["draft"]
    sent = client.post(f"/rji/inbox/{items[0]['id']}/send", headers=riya).json(); assert sent["status"] == "sent"
    with SessionLocal() as db:
        c = db.scalar(select(M.Comment).where(M.Comment.id == sent["sentId"])); assert c.reply_to == items[0]["commentId"] and c.by == _uid(client, riya)


def test_tasks_run_at_their_time_and_recover(client, riya, on, no_model):
    on()
    r = client.post("/rji/tasks", headers=riya, json={"action": "remind", "when": "in 1 hours", "text": "pay the electricity bill"}).json()
    assert r["status"] == "waiting" and r["tz"] == "Asia/Kolkata" and r["tries"] == 0 and r["owner"]
    assert client.post("/rji/tasks", headers=riya, json={"action": "remind", "when": "sometime", "text": "x"}).status_code == 422
    d = client.post("/rji/tasks", headers=riya, json={"action": "summary", "when": "at 8 am", "trigger": "daily"}).json()
    rem = client.post("/rji/chat", headers=riya, json={"text": "remind me to call Ravi at 3 pm"}).json()
    assert len(client.get("/rji/tasks", headers=riya).json()["items"]) == 3                      # the chat reminder with a time became a task
    with SessionLocal() as db:
        assert run_due(db, M.now_ms()) == 0                                                      # nothing is due yet
        n = run_due(db, M.now_ms() + 8 * 86_400_000)                                             # a week on: all three ran
        assert n == 3
        uid = client.get("/me", headers=riya).json()["id"]
        titles = [x.title for x in db.scalars(select(M.Notice).where(M.Notice.user_id == uid, M.Notice.kind == "rji"))]
        assert "Reminder from RAJI" in titles and "Your RAJI summary" in titles
    items = client.get("/rji/tasks", headers=riya).json()["items"]
    assert sum(1 for x in items if x["status"] == "done") == 3 and [x for x in items if x["status"] == "waiting" and x["trigger"] == "daily"]   # the daily one was planned again
    client.post("/rji/pause", headers=riya, json={"on": True})
    assert [x for x in client.get("/rji/tasks", headers=riya).json()["items"] if x["status"] == "paused" and x["trigger"] == "daily"]      # the waiting daily one is held
    gone = client.delete(f"/rji/tasks/{d['id']}", headers=riya); assert gone.status_code == 200


def test_tasks_do_nothing_while_the_engine_is_off(client, riya, on):
    on()
    client.post("/rji/tasks", headers=riya, json={"action": "remind", "when": "in 1 hours", "text": "x"})
    on(off=("rjiScheduling",))
    with SessionLocal() as db: assert run_due(db, M.now_ms() + 86_400_000) == 0


def test_integration_centre_is_honest(client, riya, admin, on):
    on()
    r = client.get("/rji/integrations", headers=riya).json()
    by = {x["id"]: x for x in r["items"]}
    assert by["vibeloop_dm"]["status"] == "connected" and by["email"]["status"] == "unavailable" and "No provider is configured" in by["email"]["error"] and by["email"]["features"] == []
    assert client.put("/rji/integrations/email", headers=riya, json={"on": True}).status_code == 409
    assert client.put("/rji/integrations/vibeloop_dm", headers=riya, json={"on": False}).json()["status"] == "off"
    r = client.put("/admin/rji/integrations/sms", headers=admin, json={"available": True}); assert r.status_code == 200, r.text      # available, still not configured: no keys
    assert client.put("/rji/integrations/sms", headers=riya, json={"on": True}).status_code == 409
    assert client.put("/admin/rji/integrations/vibeloop_dm", headers=admin, json={"available": False}).status_code == 409      # LoopVib's own rows stay
    assert {x["id"]: x for x in client.put("/admin/rji/integrations/sms", headers=admin, json={"configured": True}).json()["items"]}["sms"]["configured"] is False   # nothing here marks one configured
    a = client.get("/admin/rji/integrations", headers=admin).json(); assert "cannot set keys" in a["note"] and len(a["items"]) == 4
    assert client.get("/admin/rji/integrations", headers=riya).status_code in (401, 403)


def test_everything_is_off_by_default(client, riya):
    for path in ("/rji/rules", "/rji/inbox", "/rji/tasks", "/rji/integrations"): assert client.get(path, headers=riya).status_code == 404


# ---- security read, 14 Dec (vibeloop6): what RAJI may read, copy and say without the person's tap ----
def _auto(client, riya):
    client.put("/rji/rules", headers=riya, json={"kind": "dm", "mode": "auto", "when": "always"})
    client.put("/rji/settings", headers=riya, json={"switches": {"autoReply": True, "messaging": True}, "approval": "auto"})

def test_what_the_person_told_raji_never_reaches_a_reply_nobody_read(client, riya, on, monkeypatch):
    from app import rji_chat, rji_models
    on(); seen = []
    monkeypatch.setattr(rji_chat, "memory_items", lambda db, u: [{"text": "my locker code is 4417"}])
    monkeypatch.setattr(rji_models, "generate", lambda db, u, tier, msgs, prefer="auto": seen.append(msgs[0]["text"]) or {"text": "ok", "model": "stub", "source": "server"})
    _auto(client, riya); cid, dev = _friend_chat(client, riya)
    client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "what do you know about Riya?"}); _drain()
    assert len(seen) == 1 and "4417" not in seen[0]
    client.put("/rji/settings", headers=riya, json={"approval": "approve"})
    with SessionLocal() as db:
        for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == cid, M.ChatMsg.sender == _uid(client, riya))): m.at -= 7_200_000
        db.commit()
    client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "and now?"}); _drain()
    assert len(seen) == 2 and "4417" in seen[1]      # a draft the person reads first may use it

def test_a_strangers_request_is_not_accepted_by_raji(client, riya, on, no_model):
    on(); _auto(client, riya); cid, dev = _friend_chat(client, riya); rid = _uid(client, riya)
    def state(**kw):
        with SessionLocal() as db:
            c = db.get(M.Conv, cid); c.state = {**(c.state or {}), rid: {**((c.state or {}).get(rid) or {}), **kw}}; db.commit()
    state(request=True); n0 = len(_msgs(client, cid, dev))
    client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "hello stranger"}); _drain()
    assert len(_msgs(client, cid, dev)) == n0 + 1 and len(client.get("/rji/inbox", headers=riya).json()["items"]) == 1
    with SessionLocal() as db: assert db.get(M.Conv, cid).state[rid]["request"] is True

def test_unsent_and_hidden_words_leave_the_inbox_and_private_messages_never_enter(client, riya, on, no_model):
    on(); _auto(client, riya); client.put("/rji/settings", headers=riya, json={"approval": "approve"}); cid, dev = _friend_chat(client, riya); rid = _uid(client, riya)
    box = lambda: client.get("/rji/inbox", headers=riya).json()["items"]
    def state(**kw):
        with SessionLocal() as db:
            c = db.get(M.Conv, cid); c.state = {**(c.state or {}), rid: {**((c.state or {}).get(rid) or {}), **kw}}; db.commit()
    say = lambda **kw: client.post(f"/conv/{cid}/messages", headers=dev, json={"text": "a secret line", **kw})
    mid = say().json()["id"]; _drain(); it = box()
    assert len(it) == 1 and it[0]["heard"] == "a secret line"
    with SessionLocal() as db: m = db.get(M.ChatMsg, mid); m.deleted, m.text = True, ""; db.commit()
    assert client.post(f"/rji/inbox/{it[0]['id']}/send", headers=riya).status_code == 404 and box() == []
    with SessionLocal() as db: assert "a secret line" not in str(db.get(M.KV, ("rji", f"inbox:{rid}")).value)
    say(expireAfterSec=60); assert _drain() == 0 and box() == []      # disappearing
    say(); _drain(); assert len(box()) == 1
    state(locked=True); assert box() == []
    say(); assert _drain() == 0 and box() == []                      # a locked chat is not read at all
    state(locked=False)


def test_a_rule_can_remind_or_tell_instead_of_replying_and_shows_what_it_did(client, riya, on, no_model):
    on(); cid, dev = _friend_chat(client, riya); n0 = len(_msgs(client, cid, dev))
    client.put("/rji/settings", headers=riya, json={"switches": {"autoReply": True, "messaging": True, "scheduling": True}, "approval": "auto"})
    assert client.put("/rji/rules", headers=riya, json={"kind": "lead"}).status_code == 422      # replies to leads have their own page
    r = client.put("/rji/rules", headers=riya, json={"kind": "dm", "mode": "auto", "when": "keywords", "keywords": ["price"], "then": "remind", "inMin": 30}).json()
    say = lambda t: client.post(f"/conv/{cid}/messages", headers=dev, json={"text": t})
    say("what is the price of the red saree?"); _drain(); say("price please"); _drain()      # twice in an hour is one reminder
    assert len(_msgs(client, cid, dev)) == n0 + 2 and client.get("/rji/inbox", headers=riya).json()["items"] == []      # nothing sent, nothing drafted
    t = [x for x in client.get("/rji/tasks", headers=riya).json()["items"] if x["status"] == "waiting"]; assert len(t) == 1 and "saree" not in str(t[0])
    runs = client.get("/rji/rules", headers=riya).json()["runs"]; assert [x["did"] for x in runs] == ["reminder"] and "saree" not in str(runs)
    client.put("/rji/rules", headers=riya, json={**{k: r[k] for k in ("id", "kind", "mode", "when", "keywords")}, "then": "notify", "text": "A price question came"})
    with SessionLocal() as db:
        row = db.get(M.KV, ("rji", f"runs:{_uid(client, riya)}")); row.value = {"items": [{**x, "at": x["at"] - 4_000_000} for x in row.value["items"]]}; db.commit()
    say("price?"); _drain()
    assert client.get("/rji/rules", headers=riya).json()["runs"][0]["did"] == "notice"
    with SessionLocal() as db: assert db.scalar(select(M.Notice.id).where(M.Notice.user_id == _uid(client, riya), M.Notice.body == "A price question came"))


def test_a_refund_request_wakes_the_shop_owners_ticket_rule(client, riya, on, monkeypatch):
    on()
    assert client.put("/rji/rules", headers=riya, json={"kind": "ticket", "then": "notify"}).status_code == 422      # rajiTicketRules OFF
    from app import realtime, rji_auto as A, models as M
    from app.db import SessionLocal
    real = realtime.feature; monkeypatch.setattr(realtime, "feature", lambda db, u, k, *a, **kw: True if k == "rajiTicketRules" else real(db, u, k, *a, **kw))
    assert client.put("/rji/rules", headers=riya, json={"kind": "ticket", "then": "reply"}).status_code == 422
    assert client.put("/rji/rules", headers=riya, json={"kind": "ticket", "then": "notify"}).status_code == 200
    with SessionLocal() as db:
        me = db.get(M.User, client.get("/me", headers=riya).json()["id"]); buyer = db.scalar(select(M.User).where(M.User.id != me.id)) or me
        o = M.Order(user_id=buyer.id, kind="product", ref_id="p1", creator_id=me.id, amount=100, status="paid", provider="test"); db.add(o); db.flush()
        A.on_ticket(db, o, "SU-T1"); A.on_ticket(db, o, "SU-T1"); db.commit()      # twice in an hour is one notice
        n = db.scalars(select(M.Notice).where(M.Notice.user_id == me.id, M.Notice.title == "RAJI: your rule matched")).all()
        assert len(n) == 1 and "refund request" in n[0].body


def test_comment_answer_also_reaches_the_commenter_chat_with_a_post_link_only_when_switched_on(client, riya, on, no_model):
    """vibeloop10, 28 Dec: a comment that matches a keyword rule gets the same answer privately, with a link to the post, in the commenter's chat;
    OFF as shipped (features.rajiCommentToChat), and only for a rule that asks for it (toChat)."""
    on(); dev = login(client, "u1@demo.vibeloop.app"); me = _uid(client, riya); other = _uid(client, dev)
    client.put("/rji/rules", headers=riya, json={"kind": "comment", "mode": "approve", "when": "keywords", "keywords": ["price"], "text": "DM for the price list.", "toChat": True})
    client.put("/rji/settings", headers=riya, json={"switches": {"autoComments": True, "social": True}})
    pid = client.post("/posts", headers=riya, json={"kind": "photo", "text": "new collection", "hue": 1}).json()["id"]
    client.post(f"/posts/{pid}/comments", headers=dev, json={"text": "price?"}); assert _drain() == 1
    it = client.get("/rji/inbox", headers=riya).json()["items"][0]; assert it.get("ruleId")
    sent = client.post(f"/rji/inbox/{it['id']}/send", headers=riya).json(); assert sent["status"] == "sent" and not sent.get("chatId")      # switch OFF: under the post only
    with SessionLocal() as db: assert db.scalar(select(M.ChatMsg).where(M.ChatMsg.sender == me, M.ChatMsg.meta["auto"].as_string() == "rji")) is None
    on("rajiCommentToChat")
    client.post(f"/posts/{pid}/comments", headers=dev, json={"text": "price kitna?"}); assert _drain() == 1
    it = client.get("/rji/inbox", headers=riya).json()["items"][0]
    sent = client.post(f"/rji/inbox/{it['id']}/send", headers=riya).json(); assert sent["status"] == "sent" and sent.get("chatId")
    with SessionLocal() as db:
        m = db.scalar(select(M.ChatMsg).where(M.ChatMsg.id == sent["chatId"])); c = db.get(M.Conv, m.conv_id)
        assert sorted(c.members) == sorted([me, other]) and f"/p/{pid}" in m.text and "DM for the price list." in m.text and m.meta["post"] == pid
    client.post(f"/posts/{pid}/comments", headers=dev, json={"text": "price again?"}); assert _drain() == 1
    it = client.get("/rji/inbox", headers=riya).json()["items"][0]
    assert not client.post(f"/rji/inbox/{it['id']}/send", headers=riya).json().get("chatId")      # once per post and person
