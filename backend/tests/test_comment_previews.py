"""STUDIO-014: VibeMoji / photo comments (Rich Replies) have empty text, so feed previews must carry moji / mediaUrl."""

def test_feed_preview_carries_rich_reply_fields(client, riya):
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "preview test", "mood": "Happy", "interest": "Food"}).json()["id"]
    assert client.post(f"/posts/{pid}/comments", headers=riya, json={"moji": 24}).status_code == 200
    assert client.post(f"/posts/{pid}/comments", headers=riya, json={"text": "plain words"}).status_code == 200
    post = client.get(f"/posts/{pid}", headers=riya).json()
    cms = post.get("comments") or post.get("post", {}).get("comments")
    assert {"by": "me", "text": "", "moji": 24} in cms
    plain = [c for c in cms if c["text"] == "plain words"][0]
    assert "moji" not in plain and "mediaUrl" not in plain   # additive: text comments are unchanged
