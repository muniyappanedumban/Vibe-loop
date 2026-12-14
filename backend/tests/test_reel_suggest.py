"""Owner 12 Dec (c): reel suggestions. OFF = refused; ON = hashtags from public posts sharing a word, never hidden/private posts'
tags, never a tag already in the caption; caption starters filled from the caption."""
from tests.test_v5 import set_features


def _post(pid, text, **kw):
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        db.merge(M.Post(id=pid, author_id="usr_riya", kind="drop", text=text, audience=kw.get("audience", "public"), hidden=kw.get("hidden", False))); db.commit()


def test_off_by_default(client, riya):
    assert client.post("/studio/suggest", headers=riya, json={"text": "chai"}).status_code == 403


def test_hashtags_and_captions(client, riya, admin):
    _post("p_rs1", "morning chai on the terrace #chailover #monsoon")
    _post("p_rs2", "chai again #chailover")
    _post("p_rs3", "chai secret #hiddentag", hidden=True)
    _post("p_rs4", "chai friends only #friendstag", audience="friends")
    set_features(client, admin, reelSuggest=True)
    try:
        r = client.post("/studio/suggest", headers=riya, json={"text": "chai time #monsoon"}); assert r.status_code == 200, r.text
        tags = r.json()["hashtags"]
        assert tags[0] == "#chailover" and "#monsoon" not in tags and "#hiddentag" not in tags and "#friendstag" not in tags
        assert "POV: chai time" in r.json()["captions"]
    finally: set_features(client, admin, reelSuggest=False)

def test_the_subject_ends_before_a_joining_word(client, riya, admin):
    set_features(client, admin, reelSuggest=True)
    try:
        r = client.post("/studio/suggest", headers=riya, json={"text": "Monsoon chai with friends in Kochi"}).json()
        assert "Who else loves Monsoon chai?" in r["captions"] and len(r["hashtags"]) >= 3
        assert "POV: morning swim" in client.post("/studio/suggest", headers=riya, json={"text": "The morning swim"}).json()["captions"]
        assert "Made this today" in client.post("/studio/suggest", headers=riya, json={"text": "with and for"}).json()["captions"]
    finally: set_features(client, admin, reelSuggest=False)
