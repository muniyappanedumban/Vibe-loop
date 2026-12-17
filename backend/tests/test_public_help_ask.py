"""Owner, 4 Dec: the landing website's help box answers only from our help articles; OFF until staff turn it on."""
from app.public_help_ask import answer, rank, pieces

ARTS = [
    {"slug": "reset-password", "title": "Reset your password", "summary": "Use Forgot password on the sign-in screen.", "body": "",
     "items": [{"q": "I forgot my password", "a": "Tap Forgot password and follow the code we send."}]},
    {"slug": "refunds", "title": "Refunds", "summary": "Money comes back to the way you paid within 7 days.", "body": "", "items": []},
]


def test_best_answer_comes_from_our_help_only():
    r = answer("forgot password", ARTS)
    assert r["source"]["slug"] == "reset-password" and r["answer"] == "Tap Forgot password and follow the code we send." and r["automated"] is True
    assert answer("paisa wapas kab milega", ARTS)["source"]["slug"] == "refunds"          # Hinglish, through Saathi's word map
    assert answer("who won the cricket match", ARTS) == {"answer": None, "sources": [], "contact": True, "automated": True}   # nothing invented
    assert answer("", ARTS)["answer"] is None and answer("password", [])["answer"] is None


def test_rank_is_a_share_of_the_question():
    r = rank("forgot password", pieces(ARTS)); assert 0 < r[-1][0] <= r[0][0] <= 1


def test_off_by_default_then_answers(client, admin):
    assert client.get("/public/help/ask/status").json() == {"on": False}
    assert client.get("/public/help/ask?q=password").status_code == 404
    assert client.put("/admin/config/base", headers=admin, json={"features": {"landingHelpAsk": True}}).status_code == 200
    assert client.get("/public/help/ask/status").json()["on"] is True
    r = client.get("/public/help/ask?q=reset my password").json()
    assert r["automated"] is True and (r["answer"] is None or r["source"]["slug"])
    assert client.get("/public/help/ask?q=x").status_code == 422
    for l in ("hi", "ta", "hinglish"): assert client.get(f"/public/help/ask?q=password&lang={l}").status_code == 200
    assert client.get("/public/help/ask?q=password&lang=fr").status_code == 422
    miss = client.get("/public/help/ask?q=zebra crossing quantum").json(); assert miss["contact"] is True


def test_a_miss_keeps_only_our_help_words(client, admin):
    """vibeloop2 MED: visitors type numbers, emails and names; staff see only words our help uses, and the month's list is capped."""
    import datetime as dt
    from app.db import SessionLocal
    from app import models as M, help_center as HC
    assert client.put("/admin/config/base", headers=admin, json={"features": {"landingHelpAsk": True}}).status_code == 200
    client.get("/public/help/ask?q=98765 43210 ravi@example.in @ravi.s quantum zebra")
    with SessionLocal() as db:
        row = (db.get(M.KV, ("helpMisses", dt.datetime.now(dt.timezone.utc).strftime("%Y-%m"))).value or {})
        text = " ".join(row)
        for bad in ("98765", "43210", "example", "ravi.s", "@"): assert bad not in text.lower(), row
        assert HC.miss_words(db, "my password 123456 forgot") == "my password forgot"
        assert HC.miss_words(db, "call 98765-43210 or mail a.b@c.in https://x.in/y") == "call or mail"
        assert HC.miss_words(db, "9876543210 a@b.in") == "-"


def test_sources_contract_for_rji():
    """Ask LoopVib (decision 9): question in, answer and sources out; sources = the answer's article, then related ones."""
    r = answer("forgot password", ARTS)
    assert r["sources"][0] == r["source"] and r["sources"][1:] == r["more"]


def test_vote_and_admin_langs(client, admin):
    """Ask LoopVib (decision 9): helpful votes counted per article with no user id; the admin picks the language chips."""
    from app.db import SessionLocal
    from app import help_center as HC
    assert client.post("/public/help/ask/vote", json={"slug": "x", "helpful": True}).status_code == 404       # switch OFF
    assert client.put("/admin/config/base", headers=admin, json={"features": {"landingHelpAsk": True}}).status_code == 200
    assert client.get("/public/help/ask/status").json() == {"on": True, "langs": ["en", "hi", "ta", "hinglish"]}
    assert client.put("/admin/config/base", headers=admin, json={"features": {"landingHelpAsk": True}, "landingHelpAskSettings": {"langs": ["ta", "fr", "ta", "hi"]}}).status_code == 200
    assert client.get("/public/help/ask/status").json()["langs"] == ["ta", "hi"]                           # unknown and repeats dropped
    assert client.post("/public/help/ask/vote", json={"slug": "no-such-article", "helpful": True}).status_code == 404
    assert client.post("/public/help/ask/vote", json={"slug": "Bad Slug!", "helpful": True}).status_code == 422
    with SessionLocal() as db:
        slugs = [a["slug"] for a in HC._articles(db, HC._ctx(None, "web", None, None, None, None, None))]
    if slugs:
        s = slugs[0]
        for h in (True, True, False): assert client.post("/public/help/ask/vote", json={"slug": s, "helpful": h}).json() == {"ok": True}
        row = next(r for r in client.get("/admin/help/stats", headers=admin).json()["articles"] if r["slug"] == s)
        assert row["askHelpful"] == 2 and row["askUnhelpful"] == 1


def test_one_word_in_passing_is_no_answer():
    """17 Dec, Ads website: "How do I add money?" was answered from a page about stored data, because "add" stood in it."""
    pages = [{"slug": "data", "title": "Data Receipt", "summary": "What we store about you.", "body": "You can add a copy to your files. We keep money records."}, {"slug": "rules", "title": "House Rules", "summary": "Be kind.", "body": "No scams about money."}]
    assert answer("How do I add money?", pages)["answer"] is None
    assert answer("Show the data receipt please", pages)["answer"] == "What we store about you."
