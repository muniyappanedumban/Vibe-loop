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
    assert answer("who won the cricket match", ARTS) == {"answer": None, "contact": True, "automated": True}   # nothing invented
    assert answer("", ARTS)["answer"] is None and answer("password", [])["answer"] is None


def test_rank_is_a_share_of_the_question():
    r = rank("forgot password", pieces(ARTS)); assert 0 < r[-1][0] <= r[0][0] <= 1


def test_off_by_default_then_answers(client, admin):
    assert client.get("/public/help/ask/status").json() == {"on": False}
    assert client.get("/public/help/ask?q=password").status_code == 404
    assert client.put("/admin/config/base", headers=admin, json={"features": {"landingHelpAsk": True}}).status_code == 200
    assert client.get("/public/help/ask/status").json() == {"on": True}
    r = client.get("/public/help/ask?q=reset my password").json()
    assert r["automated"] is True and (r["answer"] is None or r["source"]["slug"])
    assert client.get("/public/help/ask?q=x").status_code == 422
    miss = client.get("/public/help/ask?q=zebra crossing quantum").json(); assert miss["contact"] is True
