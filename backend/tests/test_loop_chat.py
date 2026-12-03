"""R155 inside a chat: LifeSync tasks, ApproveFlow requests, SplitNow reminders. All OFF by default, and only for the people of the chat."""
import pytest
from app import loop_chat as LC, models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_loop_sessions import base
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture()
def u1(client): return login(client, "u1@demo.vibeloop.app")
@pytest.fixture()
def u3(client): return login(client, "u3@demo.vibeloop.app")
@pytest.fixture()
def chat(client, riya):
    me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db: c = M.Conv(group=True, title="Flat", members=[me, "u1", "u3"], created_by=me); db.add(c); db.commit(); return c.id

def test_tasks(client, riya, admin, u1, u3, chat):
    url = f"/loop-chat/{chat}/tasks"; b = {"title": "Pay the electricity bill", "who": "u1", "dueAt": M.now_ms() + 3_600_000}
    assert client.get(url, headers=riya).status_code == 404 and client.post(url, headers=riya, json=b).status_code == 404
    base(client, admin, {"features": {"lifeSync": True}})
    t = client.post(url, headers=riya, json=b).json(); assert t["people"][0]["user"]["id"] == "u1"
    assert client.post(url, headers=riya, json=b | {"who": "u2"}).status_code == 400      # not in the chat
    go = lambda h, s: client.post(f"/loop-chat/tasks/{t['id']}", headers=h, json={"status": s})      # noqa: E731
    assert go(u3, "done").status_code == 403 and go(u1, "doing").json()["status"] == "doing"
    with SessionLocal() as db: assert LC.tidy(db) == 1 and LC.tidy(db) == 0
    assert go(u1, "done").json()["status"] == "done" and client.delete(f"/loop-chat/tasks/{t['id']}", headers=u1).status_code == 403
    base(client, admin, {"features": {"lifeSync": False}})
    assert go(u1, "open").status_code == 404 and client.delete(f"/loop-chat/tasks/{t['id']}", headers=riya).status_code == 200

def test_reviewers_decide_one_after_the_other(client, riya, admin, u1, u3, chat):
    base(client, admin, {"features": {"approveFlow": True}}); url = f"/loop-chat/{chat}/requests"
    x = client.post(url, headers=riya, json={"title": "New fridge", "reviewers": ["u1", "u3"]}).json()
    go = lambda h, **b: client.post(f"/loop-chat/requests/{x['id']}", headers=h, json=b)      # noqa: E731
    assert go(u3, approve=True).status_code == 403 and go(u1, approve=True).json()["status"] == "waiting"
    assert go(u3, approve=False).status_code == 400 and go(u3, approve=False, text="Too expensive").json()["status"] == "rejected"
    assert go(u3, approve=True).status_code == 409 and client.delete(f"/loop-chat/requests/{x['id']}", headers=riya).status_code == 409
    y = client.post(url, headers=riya, json={"title": "A lamp", "reviewers": ["u1"]}).json()
    assert [i["id"] for i in client.get(url, headers=u3).json()["items"]] == [x["id"]]      # not their request
    assert client.post(f"/loop-chat/requests/{y['id']}", headers=u3, json={"approve": True}).status_code == 404

def test_expense_reminder_once_a_day(client, riya, admin, u1, chat):
    t = client.post(f"/addons/convs/{chat}/tabs", headers=riya, json={"title": "Dinner", "amount": 90000}).json()["id"]; go = lambda h: client.post(f"/loop-chat/tabs/{t}/remind", headers=h)      # noqa: E731
    assert go(riya).status_code == 404
    base(client, admin, {"features": {"splitNow": True}})
    assert go(u1).status_code == 403 and go(riya).json() == {"reminded": 2} and go(riya).status_code == 429

def test_a_request_shows_a_file_of_the_chat_only_to_who_can_open_it_there(client, riya, admin, u1, chat):
    base(client, admin, {"features": {"approveFlow": True}}); url = f"/loop-chat/{chat}/requests"; b = {"title": "The quote", "reviewers": ["u1"]}
    with SessionLocal() as db:
        me = db.get(M.Conv, chat).created_by; f = {"url": "/media/abc.pdf", "name": "quote.pdf", "mime": "application/pdf"}
        ms = [M.ChatMsg(conv_id=chat, sender=me, kind="file", text="", attachment=f), M.ChatMsg(conv_id=chat, sender=me, kind="viewonce", text="", attachment=f)]; db.add_all(ms); db.commit(); ok, once = (m.id for m in ms)
    assert client.post(url, headers=riya, json=b | {"fileId": once}).status_code == 400 and client.post(url, headers=riya, json=b | {"fileId": "nope"}).status_code == 400
    assert client.post(url, headers=riya, json=b | {"fileId": ok}).json()["file"]["name"] == "quote.pdf"
    got = lambda: client.get(url, headers=u1).json()["items"][0]      # noqa: E731
    assert got()["file"]["url"].startswith("/media/abc.pdf?")
    with SessionLocal() as db: db.get(M.ChatMsg, ok).deleted = True; db.commit()
    assert got()["hasFile"] and got()["file"] is None
