def test_glow_more(client, riya, monkeypatch):
    from app.config_resolver import BASE
    assert client.get("/glow/photo-walk?lat=1&lng=1", headers=riya).status_code == 404
    for k in ("streetOfDay", "thenNow", "photoWalk", "localHero"): monkeypatch.setitem(BASE["features"], k, True)
    for t in ("old spot", "new spot"):
        client.post("/posts", headers=riya, json={"kind": "thought", "text": t, "lat": 12.97, "lng": 77.59})
    r = client.get("/me/then-now?lat=12.97&lng=77.59", headers=riya).json()
    assert r["then"] is None or r["then"]["id"] != r["now"]["id"]
    assert "post" in client.get("/glow/street-of-day?lat=12.97&lng=77.59", headers=riya).json()
    assert "stops" in client.get("/glow/photo-walk?lat=12.97&lng=77.59", headers=riya).json()
    me = client.get("/me", headers=riya).json()["id"]
    assert client.post(f"/users/{me}/local-hero", headers=riya, json={}).status_code == 400
