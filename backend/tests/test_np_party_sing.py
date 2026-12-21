"""NP 60 Party sing-along (party_plus.py, partyKaraoke OFF): the host's own words, timed lines, gone with the party."""
from app import party_plus as P
from app.config_resolver import BASE
from tests.conftest import login
from tests.test_party_plus import on, start

def test_off_by_default(client, riya):
    assert BASE["features"]["partyKaraoke"] is False
    assert client.get("/conv/cv_u1/party/lyrics", headers=riya).status_code == 404

def test_lines_and_now():
    ls = P.lyric_lines("[00:01] one\n\n[00:05.5] two\nthree\n" + "x" * 200)
    assert [x["t"] for x in ls] == [1, 5.5, None, None] and len(ls[3]["words"]) == 120
    assert P.now_line(ls, 0) is None and P.now_line(ls, 6) == 1

def test_host_sets_members_read_outsiders_not(client, riya, monkeypatch):
    on(monkeypatch, "watchParty", "partyKaraoke"); start(client, riya)
    assert client.put("/conv/cv_u1/party/lyrics", headers=riya, json={"title": "Song", "text": "[00:00] la la\n[09:00] end"}).json()["lines"] == 2
    r = client.get("/conv/cv_u1/party/lyrics", headers=riya).json(); assert r["title"] == "Song" and r["now"] == 0
    u4 = login(client, "u4@demo.vibeloop.app")
    assert client.get("/conv/cv_u1/party/lyrics", headers=u4).status_code == 404
    assert client.put("/conv/cv_u1/party/lyrics", headers=u4, json={"text": "x"}).status_code in (403, 404)
    assert client.put("/conv/cv_u1/party/lyrics", headers=riya, json={"text": "  \n"}).status_code == 400
    client.delete("/conv/cv_u1/party/lyrics", headers=riya)
    assert client.get("/conv/cv_u1/party/lyrics", headers=riya).json()["lines"] == []
