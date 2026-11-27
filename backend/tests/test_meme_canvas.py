"""Memeforge posts a photo Drop and stores top/bottom text as canvas text stickers; the feed returns them."""

def test_meme_text_stickers_round_trip(client, riya):
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "meme", "mood": "Funny", "interest": "Comedy"}).json()["id"]
    st = [{"kind": "text", "value": "WHEN THE CHAI IS JUST RIGHT", "x": 0.5, "y": 0.09, "scale": 1.3, "color": "#FFFFFF"},
          {"kind": "text", "value": "AND THE BISCUIT HOLDS", "x": 0.5, "y": 0.9, "scale": 1.3, "color": "#FFE14D"}]
    r = client.put(f"/posts/{pid}/canvas", headers=riya, json={"stickers": st})
    assert r.status_code == 200, r.text
    post = client.get(f"/posts/{pid}", headers=riya).json()
    got = (post.get("canvas") or post.get("post", {}).get("canvas"))["stickers"]
    assert [s["value"] for s in got] == ["WHEN THE CHAI IS JUST RIGHT", "AND THE BISCUIT HOLDS"]
    assert client.put(f"/posts/{pid}/canvas", headers=riya, json={"stickers": [{**st[0], "value": "x" * 41}]}).status_code == 422
