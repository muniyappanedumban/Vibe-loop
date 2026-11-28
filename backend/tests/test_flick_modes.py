# EM-13-092: Flicks can use every feed mode (kind=video) — For you, Trending, Following, Fresh.
def test_flick_modes(client, riya):
    for m in ("foryou", "trending", "circle", "fresh"):
        r = client.get(f"/feed/v2?mode={m}&kind=video", headers=riya); assert r.status_code == 200, (m, r.text)
        assert all(p.get("kind") == "motion" or p.get("mediaKind") == "video" for p in r.json()["items"])
