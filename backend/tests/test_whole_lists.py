"""What waits stands first and the numbers count everybody: the admin lists give a part at a time, so an old request must never hide behind newer ones (walk of all pages, 26 Dec 2026)."""
from app import models as M
from app.db import SessionLocal
from tests.test_books import money_on, paid_order
from tests.test_child_safety import _case
from tests.test_pay_accounts import add, ids

DAY = 86_400_000


def put(*rows):
    with SessionLocal() as db: db.add_all(rows); db.commit()


def test_the_oldest_waiting_request_is_on_the_first_page(client, admin):
    now = M.now_ms(); get = lambda p: client.get(p, headers=admin).json()
    put(M.Payout(id="po_old", creator_id="usr_riya", amount_paise=100, status="pending_review", at=now - 90 * DAY, token_id="t"), *[M.Payout(creator_id="usr_riya", amount_paise=100, status="paid", at=now - i, token_id="t") for i in range(101)],
        M.PrivacyRequest(id="dsr_old", user_id="usr_riya", kind="access", status="pending", at=now - 90 * DAY), *[M.PrivacyRequest(user_id="usr_riya", kind="access", status="done", at=now - i) for i in range(101)])
    assert get("/admin/payouts")[0]["id"] == "po_old" and get("/admin/privacy")[0]["id"] == "dsr_old"
    assert len(get("/admin/payouts?offset=100")) >= 2      # the rest is reached with "Show more"


def test_the_first_page_counts_what_needs_somebody(client, admin, riya):
    look = lambda: (client.get("/admin/overview", headers=admin).json(), client.get("/admin/reports-count", headers=admin).json())
    o0, n0 = look(); order = lambda **k: M.Order(**({"user_id": "u4", "kind": "tip", "ref_id": "x", "amount": 10000, "fee": 800, "provider": "razorpay", "status": "paid", "test_mode": False, "paid_at": M.now_ms()} | k))
    put(*[M.Report(reporter_id="u4", target="post:x", reason="spam", status=s) for s in ("open", "escalated", "removed")],
        order(), order(test_mode=True), order(provider="credits"), order(id="ord_back"), *[M.Ticket(code=f"WL{s}", reporter_id="u4", category="other", status=s) for s in ("escalated", "assigned", "closed")],
        M.Ticket(code="WLback", reporter_id="u4", category="refund", target_id="ord_back"))
    o1, n1 = look()
    assert {k: n1[k] - n0[k] for k in n1} == {"open": 1, "escalated": 1, "decided": 1} and o1["openReports"] - o0["openReports"] == 2
    assert (o1["gross"] - o0["gross"], o1["fees"] - o0["fees"]) == (200, 16)      # not the test payment, not the one paid from credits
    waits = lambda o, k: next(w["n"] for w in o["work"] if w["key"] == k)      # noqa: E731
    assert waits(o1, "tickets") - waits(o0, "tickets") == 3 and waits(o1, "reports") - waits(o0, "reports") == 2
    assert client.get("/admin/reports-count", headers=riya).status_code == 403


def test_the_first_page_shows_what_is_offered_and_earned(client, admin):
    from app import models_shop as S
    from app.models_ads import Campaign
    from tests.test_admin_roles import as_role
    look = lambda h=admin: client.get("/admin/overview", headers=h).json()      # noqa: E731
    before = look(); now = M.now_ms(); camp = lambda **k: Campaign(**({"advertiser_id": "adv_x", "name": "x", "budget": 100, "status": "active", "start_at": now - DAY, "end_at": now + DAY} | k))      # noqa: E731
    order = lambda **k: M.Order(**({"user_id": "u4", "kind": "subscription", "ref_id": "x", "amount": 10000, "fee": 0, "provider": "razorpay", "status": "paid", "test_mode": False, "paid_at": now} | k))      # noqa: E731
    put(S.ShopKind(id="wl_top", name="WL top"), S.ShopStore(id="wl_s", owner_id="u4", name="WL", state="open"), *[M.Product(id=f"wl_p{i}", creator_id="u4", title="x") for i in range(3)],
        camp(), camp(end_at=now - 1), camp(status="paused"), order(), order(test_mode=True), order(kind="tip", creator_id="u2", fee=800), order(kind="ad_topup"))
    put(S.ShopKind(id="wl_kid", name="WL kid", parent_id="wl_top"))
    put(*[S.ShopItem(product_id=f"wl_p{i}", store_id="wl_s", kind_id="wl_kid", state=s) for i, s in enumerate(("live", "live", "waiting"))])
    after = look(); d = lambda k: after["offered"][k] - before["offered"][k]      # noqa: E731
    assert (d("products"), d("stores"), d("campaigns")) == (2, 1, 1) and {"name": "WL top", "n": 2} in after["offered"]["kinds"]
    assert after["periods"]["day"]["oursPaise"] - before["periods"]["day"]["oursPaise"] == 10800
    assert "products" not in look(as_role(client, "support"))["offered"]


def test_what_creators_are_owed_counts_all_of_them(client, admin):
    money_on(client, admin); paid_order(100000); paid_order(50000, creator="u2")
    all_, one = (client.get(f"/admin/books/liability?limit={n}", headers=admin).json() for n in (200, 1))
    assert len(one["creators"]) == 1 and one["count"] == all_["count"] == len(all_["creators"]) >= 2
    assert {k: one[k] for k in one if k.endswith("otal")} == {k: all_[k] for k in all_ if k.endswith("otal")} and one["total"] == sum(c["owed"] for c in all_["creators"])


def test_a_upi_id_that_was_off_comes_back_off(client, admin):
    add(client, admin, "one@bank"); d = ids(add(client, admin, "two@bank", on=False))
    assert d["one@bank"]["default"] and not d["two@bank"]["on"] and not d["two@bank"]["default"]


def test_towns_are_found_by_name_and_owner(client, admin):
    now = M.now_ms(); put(*[M.Town(name=f"Older {i}", owner_id="u4", at=1 + i) for i in range(101)], M.Town(id="town_q", name="Kaveri walkers", owner_id="usr_riya", suspended=True, at=now))
    get = lambda q: [t["id"] for t in client.get("/admin/towns" + q, headers=admin).json()]
    assert "town_q" not in get("") and get("?q=kaveri") == ["town_q"] and "town_q" in get("?q=@riya") and "town_q" in get("?suspended=true") and get("?q=%25") == []
    assert client.get("/admin/chat-stats", headers=admin).json()["townsSuspended"] >= 1


def test_child_safety_cases_not_reported_yet_come_first(client, admin):
    from app.kvutil import kv_put
    first, second = _case(media="mf_wl1"), _case(media="mf_wl2")
    with SessionLocal() as db: kv_put(db, "childsafety", f"case:{first}", {"reports": [{"number": "1"}]}); db.commit()
    d = client.get("/admin/child-safety/cases", headers=admin).json(); at = [c["id"] for c in d["items"]]
    assert at.index(second) < at.index(first) and d["total"] - d["notReported"] >= 1 and d["total"] >= 2
    assert client.get(f"/admin/child-safety/cases?offset={d['total']}", headers=admin).json()["items"] == []


def test_the_welcome_words_can_be_read_back(client, admin):
    words = {"en": "Hello", "ta": "வணக்கம்"}
    assert client.put("/admin/help/welcome", headers=admin, json=words).status_code == 200 and client.get("/admin/help/welcome", headers=admin).json() == words


def test_put_back_only_the_change_that_was_chosen(client, admin):
    K = "/admin/features/{}/zoneHeat"; why = {"reason": "a test of the history"}
    for m in ("off", "on"): assert client.put(K.format("modes"), headers=admin, json={"mode": m, **why}).status_code == 200
    from app.feature_registry import history
    with SessionLocal() as db: at = history(db)["zoneHeat"][0]["at"]
    assert client.post(K.format("history") + "/rollback", headers=admin, json={"index": 0, "at": at - 1, **why}).status_code == 409
    assert client.post(K.format("history") + "/rollback", headers=admin, json={"index": 0, "at": at, **why}).status_code == 200


def test_the_panel_gets_names_and_languages_to_choose_from(client, admin):
    d = client.get("/admin/places/languages", headers=admin).json(); assert {"ta", "te", "hi"} <= set(d["known"]) and all(set(s["languages"]) <= set(d["known"]) for s in d["states"])
    d = client.get("/admin/marketing", headers=admin).json(); assert set(d["names"]) <= set(d["keys"]) and all(d["names"].values())
