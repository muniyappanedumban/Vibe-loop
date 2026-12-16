"""WorthIt: one door, the product as it was, and reviews of it."""
import pathlib, re
import pytest
from sqlalchemy import select
from app import models as M, routes_worthit as W
from app.db import SessionLocal

BODY = {"name": "Sample body trimmer", "url": "https://shop.example/a?x=1#frag", "code": "4006381333931", "facts": [{"key": "Runtime", "value": "90 min"}]}
A = {"birthDate": "1990-01-01", "teen": False}


@pytest.fixture()
def w(client, riya, monkeypatch):
    state = {"worthit": True, "worthitReviews": True}
    monkeypatch.setattr(W, "on", lambda db, u, key="worthit": state["worthit"] and state[key])
    import app.routes_reviews as RR
    monkeypatch.setattr(RR, "review_on", lambda db, u, kind: True if kind == "posted" else False)
    from tests.conftest import login
    uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as s:
        for u in s.scalars(select(M.User)): u.profile = {**(u.profile or {}), **A}
        p = M.Post(author_id=uid, kind="thought", text="x", hue=1, mood="", interest="Food", audience="public"); s.add(p); s.commit(); pid = p.id
        others = [u for u in s.scalars(select(M.User).where(M.User.id != uid, M.User.suspended == False).order_by(M.User.id)) if u.email]  # noqa: E712
        mails = [(u.id, u.email) for u in others]
    hs = []
    for i, m in mails:
        try: hs.append((i, login(client, m)))
        except AssertionError: continue
        if len(hs) == 4: break
    assert len(hs) >= 3, "the seed has too few people who can sign in"
    return client, riya, uid, pid, hs, state


def put(w, **k): return w[0].put(f"/posts/{w[3]}/worthit", headers=w[1], json={**BODY, **k})
def see(w, i=0): return w[0].get(f"/posts/{w[3]}/worthit", headers=w[4][i][1])
def rate(w, i, n=5, **k): return w[0].post(f"/posts/{w[3]}/worthit/reviews", headers=w[4][i][1], json={"rating": n, "text": "Sample words", **k})
def edit(f):
    with SessionLocal() as s: f(s); s.commit()


def test_put_and_read(w):
    assert put(w).status_code == 200; d = see(w).json()
    assert d["name"] == "Sample body trimmer" and d["url"] == "https://shop.example/a?x=1" and d["host"] == "shop.example" and d["facts"] == BODY["facts"] and "owner" not in d and "mark" not in d


def test_off_in_the_shipped_config():
    from app.config_resolver import BASE
    assert BASE["features"]["worthit"] is False and BASE["features"]["worthitReviews"] is False


HIDE = {
    "reader under 18": lambda s, w: setattr(s.get(M.User, w[4][0][0]), "profile", {"birthDate": "2015-01-01"}), "reader's age unknown": lambda s, w: setattr(s.get(M.User, w[4][0][0]), "profile", {}),
    "poster's age unknown": lambda s, w: setattr(s.get(M.User, w[2]), "profile", {}), "poster under 18 by mark": lambda s, w: setattr(s.get(M.User, w[2]), "profile", {**A, "teen": True}),
    "poster suspended": lambda s, w: setattr(s.get(M.User, w[2]), "suspended", True), "poster deleted": lambda s, w: setattr(s.get(M.User, w[2]), "settings", {"deletedAt": 1}),
    "poster private": lambda s, w: setattr(s.get(M.User, w[2]), "profile", {**A, "social_private": True}),
    "circle": lambda s, w: setattr(s.get(M.Post, w[3]), "audience", "circle"), "scheduled": lambda s, w: setattr(s.get(M.Post, w[3]), "publish_at", M.now_ms() + 10 ** 8), "hidden": lambda s, w: setattr(s.get(M.Post, w[3]), "hidden", True),
    "reader blocked the poster": lambda s, w: s.add(M.Edge(user_id=w[4][0][0], kind="block", target=w[2])), "poster blocked the reader": lambda s, w: s.add(M.Edge(user_id=w[2], kind="block", target=w[4][0][0])),
}
@pytest.mark.parametrize("why", list(HIDE))
def test_one_and_the_same_404(w, why):
    put(w); none = w[0].get("/posts/nope/worthit", headers=w[4][0][1]); assert see(w).status_code == 200
    edit(lambda s: HIDE[why](s, w)); r = see(w); assert (r.status_code, r.content) == (404, none.content)
    assert w[0].get(f"/posts/{w[3]}/worthit/reviews", headers=w[4][0][1]).status_code == 404 and rate(w, 0).status_code == 404


def test_circle_member_sees_the_post_but_not_the_product(w):
    put(w); edit(lambda s: (setattr(s.get(M.Post, w[3]), "audience", "circle"), s.merge(M.Friend(user_id=w[2], friend_id=w[4][0][0], close=True)))); assert see(w).status_code == 404


def test_switch_off(w): put(w); w[5]["worthit"] = False; assert see(w).status_code == 404 and put(w).status_code == 404; gone = w[0].delete(f"/posts/{w[3]}/worthit", headers=w[1]); assert gone.status_code == 200
def test_only_the_poster_writes(w): assert w[0].put(f"/posts/{w[3]}/worthit", headers=w[4][0][1], json=BODY).status_code == 404; put(w); no = w[0].delete(f"/posts/{w[3]}/worthit", headers=w[4][0][1]); assert no.status_code == 404


@pytest.mark.parametrize("u", ["http://a.example/", "https://u:p@a.example/", "https://a.example:8443/", "https://10.0.0.1/", "https://2130706433/", "https://[::1]/", "https://localhost/", "https://a.local/", "https://a.internal/x", "https://a b.example/", "https://a.example\\@b.example/", "javascript:alert(1)", "https:///a.example", "https://bit.ly/x", "https://www.bit.ly/x", "https://amzn.in/x", "https://a.example/" + "x" * 500, "https://-a.example/"])
def test_links_refused(w, u): assert put(w, url=u).status_code in (400, 422) and see(w).status_code == 404


@pytest.mark.parametrize("u,h", [("HTTPS://SHOP.Example", "shop.example"), ("https://bücher.example/x", "xn--bcher-kva.example")])
def test_links_kept(w, u, h): assert put(w, url=u).json()["host"] == h


@pytest.mark.parametrize("c", ["4006381333932", "123", "00000000", "40063813339x1"])
def test_codes_refused(w, c): assert put(w, code=c).status_code == 400
@pytest.mark.parametrize("k", [{"name": "​​"}, {"name": "a"}, {"name": "x" * 121}, {"facts": [{"key": "a", "value": "1"}, {"key": "A", "value": "2"}]}, {"facts": [{"key": "​", "value": "1"}]}])
def test_words_refused(w, k): assert put(w, **k).status_code in (400, 422)
def test_no_invisible_letters(w): assert put(w, name="Sam​ple  ⁠tag").json()["name"] == "Sample tag"


def test_a_client_cannot_write_it_through_the_post(w):
    edit(lambda s: setattr(s.get(M.Post, w[3]), "canvas", {"worth_post": BODY, "worth": BODY})); assert see(w).status_code == 404


def test_no_other_reader():
    root = pathlib.Path(W.__file__).parent; hits = {f.name for f in root.rglob("*.py") if re.search(r"worth_post|routes_worthit import|\.NS\b.*worth", f.read_text()) and f.name != "routes_worthit.py"}
    assert hits <= {"erase_extra.py", "main.py", "worthit_shops.py", "price_compare.py", "export_kv.py", "shop_links.py"}, hits   # shop_links and worthit_shops import only the text cleaners (clean, clean_url, clean_code), never a row (R114 port, CE)
    src = pathlib.Path(W.__file__).read_text(); assert len(re.findall(r"row_of\(db, pid\)", src)) == 1, "row_of is asked by visible() only"


def test_review_average_from_three(w):
    put(w)
    for i, n in enumerate((5, 4, 3)):
        assert rate(w, i, n).status_code == 200; d = w[0].get(f"/posts/{w[3]}/worthit/reviews", headers=w[4][0][1]).json(); assert (d["count"], d["avg"]) == (i + 1, 4.0 if i == 2 else None)


def test_list_count_and_average_leave_out_the_same_people(w):
    put(w); [rate(w, i, n) for i, n in enumerate((5, 5, 1))]; edit(lambda s: s.add(M.Edge(user_id=w[4][0][0], kind="block", target=w[4][2][0])))
    d = w[0].get(f"/posts/{w[3]}/worthit/reviews", headers=w[4][0][1]).json(); assert (d["count"], d["avg"], len(d["items"])) == (2, None, 2)
    edit(lambda s: setattr(s.get(M.User, w[4][1][0]), "profile", {})); assert w[0].get(f"/posts/{w[3]}/worthit/reviews", headers=w[4][0][1]).json()["count"] == 1


def test_not_ones_own_nor_the_collabs(w):
    put(w); assert w[0].post(f"/posts/{w[3]}/worthit/reviews", headers=w[1], json={"rating": 5}).status_code == 400
    with SessionLocal() as s: h = s.get(M.User, w[4][0][0]).handle; s.get(M.Post, w[3]).collab = h; s.commit()
    assert rate(w, 0).status_code == 400 and rate(w, 1).status_code == 200


def test_one_per_person(w):
    put(w); a, b = rate(w, 0, 5).json(), rate(w, 0, 2).json(); assert a["id"] == b["id"] and b["rating"] == 2


@pytest.mark.parametrize("k,kept", [({"name": "Another thing"}, False), ({"url": "https://other.example/"}, False), ({"code": "96385074"}, False), ({"facts": []}, True), ({"name": "SAMPLE  body trimmer"}, True)])
def test_reviews_belong_to_the_product_as_it_was(w, k, kept):
    put(w); rate(w, 0); put(w, **k); d = w[0].get(f"/posts/{w[3]}/worthit/reviews", headers=w[4][1][1]).json(); assert d["count"] == (1 if kept else 0)
    put(w); assert w[0].get(f"/posts/{w[3]}/worthit/reviews", headers=w[4][1][1]).json()["count"] == 1      # back to what it was


def test_hidden_by_staff_stays_hidden_whatever_the_author_does(w):
    put(w); i = rate(w, 0).json()["id"]; edit(lambda s: setattr(s.get(M.Review, i), "status", "hidden")); rate(w, 0, 1)
    assert w[0].get(f"/posts/{w[3]}/worthit/reviews", headers=w[4][1][1]).json()["count"] == 0
    with SessionLocal() as s: assert s.get(M.Review, i).status == "hidden"


def test_gifted_is_said(w): put(w); rate(w, 0, gifted=True); assert w[0].get(f"/posts/{w[3]}/worthit/reviews", headers=w[4][1][1]).json()["items"][0]["gifted"] is True
def test_reviews_have_their_own_switch(w): put(w); w[5]["worthitReviews"] = False; assert rate(w, 0).status_code == 404 and see(w).status_code == 200


def test_staff_take_it_away_without_the_post(w, admin):
    put(w); no = w[0].delete(f"/admin/worthit/{w[3]}?reason=because", headers=w[4][0][1]); assert no.status_code in (401, 403)
    gone = w[0].delete(f"/admin/worthit/{w[3]}?reason=because", headers=admin); assert gone.status_code == 200 and see(w).status_code == 404 and put(w).status_code == 403
    w[0].delete(f"/posts/{w[3]}/worthit", headers=w[1]); assert put(w).status_code == 403      # the poster can't undo it by deleting first
    with SessionLocal() as s: assert not s.get(M.Post, w[3]).hidden and "name" not in s.get(M.KV, (W.NS, w[3])).value


def test_erasure_takes_the_product_the_review_and_its_mark(w):
    from app import erase_extra as E
    put(w); i = rate(w, 0).json()["id"]
    with SessionLocal() as s: E.run(s, w[2]); s.commit(); assert s.get(M.KV, (W.NS, w[3])) is None and s.get(M.KV, (W.NS_REVIEW, i)) is not None
    with SessionLocal() as s: E.run(s, w[4][0][0]); s.commit(); assert s.get(M.KV, (W.NS_REVIEW, i)) is None

def test_the_word_check_reads_only_public_reviews(w, monkeypatch):
    from app import safety_words
    seen = []; monkeypatch.setattr(safety_words, "look", lambda db, u, app, text, ref: seen.append(ref)); put(w)
    edit(lambda s: (setattr(s.get(M.User, w[2]), "profile", {**A, "social_private": True}), s.add(M.Edge(user_id=w[4][0][0], kind="follow", target=w[2]))))
    assert rate(w, 0).status_code == 200 and seen == []      # a private poster: only followers read it
    edit(lambda s: setattr(s.get(M.User, w[2]), "profile", dict(A))); assert rate(w, 0).status_code == 200 and len(seen) == 1
