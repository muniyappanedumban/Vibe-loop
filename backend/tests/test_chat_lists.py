"""Curated #023: your own chat lists."""


def test_custom_lists(client, riya):
    ls = client.post("/me/chat-lists", headers=riya, json={"name": " College  gang "}).json()["lists"]
    lid = ls[0]["id"]; assert ls[0]["name"] == "College gang"
    assert client.post("/me/chat-lists", headers=riya, json={"name": "college gang"}).status_code == 409
    assert client.post("/me/chat-lists", headers=riya, json={"name": "Work"}).status_code == 409
    assert client.patch("/conv/cv_u1", headers=riya, json={"folder": "l_nope"}).status_code == 400
    assert client.patch("/conv/cv_u1", headers=riya, json={"folder": lid}).json()["folder"] == lid
    assert client.patch("/conv/cv_u1", headers=riya, json={"folder": "family"}).json()["folder"] == "family"
    client.patch("/conv/cv_u1", headers=riya, json={"folder": lid})
    client.delete(f"/me/chat-lists/{lid}", headers=riya)
    assert next(c for c in client.get("/conv", headers=riya).json() if c["id"] == "cv_u1")["folder"] is None
    for i in range(10): client.post("/me/chat-lists", headers=riya, json={"name": f"L{i}"})
    assert client.post("/me/chat-lists", headers=riya, json={"name": "eleven"}).status_code == 400
