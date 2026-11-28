from app.config_resolver import BASE


def test_off_by_default(client, riya):
    assert client.post("/posts/question", headers=riya, json={"text": "Best filter coffee in Salem?"}).status_code == 403
    assert client.post("/posts/link", headers=riya, json={"text": "read", "url": "https://example.com"}).status_code == 403


def test_question_and_link(client, riya, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "questionPosts", True); monkeypatch.setitem(BASE["features"], "linkPosts", True)
    q = client.post("/posts/question", headers=riya, json={"text": "Best filter coffee in Salem?"}).json()
    assert q["kind"] == "question" and q["canvas"]["question"] is True
    assert client.get(f"/posts/{q['id']}", headers=riya).json()["kind"] == "question"
    bad = ["http://example.com", "https://127.0.0.1/x", "https://[::1]/", "https://localhost/a", "https://user:pw@example.com", "https://printer.local/", "javascript:alert(1)", "https://intranet"]
    for u in bad:
        assert client.post("/posts/link", headers=riya, json={"text": "x", "url": u}).status_code == 400, u
    ln = client.post("/posts/link", headers=riya, json={"text": "Good read", "url": "https://www.example.com/a?b=1"}).json()
    assert ln["kind"] == "link" and ln["canvas"]["link"] == {"url": "https://www.example.com/a?b=1", "domain": "example.com"}
    assert client.put("/admin/post-links/blocked", headers=riya, json={"domains": ["bad.example"]}).status_code == 403
    assert client.put("/admin/post-links/blocked", headers=admin, json={"domains": ["www.Bad.example"]}).json()["domains"] == ["bad.example"]
    assert client.post("/posts/link", headers=riya, json={"text": "x", "url": "https://cdn.bad.example/p"}).status_code == 400
    assert client.post("/posts/question", headers=riya, json={"text": "q", "audience": "members"}).status_code == 400
