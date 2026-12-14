"""Roadmap M52 recent files (features.recentFiles, OFF): my documents across chats, newest first; photos and videos not listed."""
from tests.test_v4 import upload
from tests.test_v5 import set_features


def test_recent_files(client, riya, admin):
    assert client.get("/me/files/recent", headers=riya).status_code == 403          # OFF
    doc = upload(client, riya, "notes.pdf", b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF")["url"]
    set_features(client, admin, recentFiles=True)
    try:
        m = client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "file", "attachment": {"url": doc}})
        assert m.status_code == 200, m.text
        got = client.get("/me/files/recent", headers=riya).json()
        assert got and got[0]["convId"] == "cv_u1" and got[0]["message"]["id"] == m.json()["id"]
    finally:
        set_features(client, admin, recentFiles=False)
