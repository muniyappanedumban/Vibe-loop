"""#366 Upload Studio: text-post crop presets (canvas.aspect); cover frame is tested in test_render."""
def test_thought_aspect(client, riya):
    r = client.post("/posts", headers=riya, json={"kind": "thought", "text": "wide words", "bg": "#5B4CF5", "aspect": "16:9"})
    assert r.status_code == 200, r.text
    assert (r.json().get("canvas") or {}).get("aspect") == "16:9"
    assert client.post("/posts", headers=riya, json={"kind": "thought", "text": "x", "aspect": "3:2"}).status_code == 422
    plain = client.post("/posts", headers=riya, json={"kind": "thought", "text": "plain"}).json()
    assert not (plain.get("canvas") or {}).get("aspect")
