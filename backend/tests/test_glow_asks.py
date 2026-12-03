"""vlq #349 V2 F008 Community Questions + F012 Creator Requests."""
from tests.conftest import login
from tests.test_glow_discovery import _cfg

def test_off_by_default(client, riya):
    assert client.post("/asks", json={"kind": "question", "text": "How do you light night shots?"}, headers=riya).status_code == 403

def test_request_vote_answer_and_moderation(client, admin, riya):
    _cfg(client, admin, creatorRequests=True, communityQuestions=True)
    u5 = login(client, "u5@demo.vibeloop.app")
    assert client.post("/asks", json={"kind": "request", "text": "Please do a filter coffee video"}, headers=u5).status_code == 400  # needs a creator
    assert client.post("/asks", json={"kind": "request", "creatorId": "usr_riya", "text": "short"}, headers=u5).status_code == 400
    r = client.post("/asks", json={"kind": "request", "creatorId": "usr_riya", "text": "Please do a filter coffee video"}, headers=u5); assert r.status_code == 200, r.text
    aid = r.json()["id"]
    u6 = login(client, "u6@demo.vibeloop.app")
    assert client.post(f"/asks/{aid}/vote", headers=u6).json()["votes"] == 1
    assert client.post(f"/asks/{aid}/vote", headers=u6).json()["votes"] == 1        # one vote per person
    lst = client.get("/asks?kind=request&creatorId=usr_riya", headers=riya).json(); assert lst[0]["id"] == aid and lst[0]["votes"] == 1
    assert client.post(f"/asks/{aid}/answer", json={"postId": "p9"}, headers=u6).status_code == 403    # not the creator
    a = client.post(f"/asks/{aid}/answer", json={"postId": "p9"}, headers=riya); assert a.status_code == 200, a.text
    assert a.json()["status"] == "answered" and a.json()["answerPostId"] == "p9"
    assert client.post(f"/admin/asks/{aid}/hide", headers=admin).json()["status"] == "hidden"
    assert client.get("/asks?kind=request", headers=riya).json() == []
    assert client.post(f"/admin/asks/{aid}/hide", headers=riya).status_code == 403

def test_quota(client, admin, riya):
    _cfg(client, admin, communityQuestions=True)
    client.put("/admin/asks/limits", json={"perDay": 2}, headers=admin)
    for i in range(2): assert client.post("/asks", json={"kind": "question", "text": f"Question number {i} about lenses"}, headers=riya).status_code == 200
    assert client.post("/asks", json={"kind": "question", "text": "One more question please"}, headers=riya).status_code == 429

def test_staff_never_reopen_a_withdrawn_question(client, admin, riya):
    _cfg(client, admin, communityQuestions=True)
    aid = client.post("/asks", json={"kind": "question", "text": "Where do you buy your lenses?"}, headers=riya).json()["id"]
    assert client.delete(f"/asks/{aid}", headers=riya).status_code == 200
    assert [client.post(f"/admin/asks/{aid}/{a}", headers=admin).status_code for a in ("hide", "restore")] == [409, 409]
