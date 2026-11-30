"""ONE LIST rows 361–720 whose server behaviour had no named test (vibeloop2's triage, 1 Dec). Each case names its row."""
from tests.test_v5 import set_features


def test_row557_only_inr_is_the_base_currency(client, admin):
    assert client.put("/admin/money/settings", headers=admin, json={"currency": "USD"}).status_code == 400
    assert "Only INR" in client.put("/admin/money/settings", headers=admin, json={"currency": "EUR"}).json()["detail"]
    assert client.put("/admin/money/settings", headers=admin, json={"currency": "INR"}).status_code == 200


def test_row557_country_pricing_keeps_india(client, admin):
    assert client.put("/admin/money/country-pricing", headers=admin, json={"US": {"currency": "USD", "symbol": "$"}}).status_code == 400


def test_row591_share_counts_and_only_known_targets(client, riya):
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "share me"}).json()["id"]
    a = client.post(f"/posts/{pid}/share", headers=riya, json={"to": "external"}).json()["shares"]
    b = client.post(f"/posts/{pid}/share", headers=riya, json={"to": "chat"}).json()["shares"]
    assert b == a + 1 and client.post(f"/posts/{pid}/share", headers=riya, json={"to": "fax"}).status_code == 400


def test_row618_subscriptions_switch_closes_plans_and_subscribe(client, riya, admin):
    set_features(client, admin, subscriptions=False)
    assert client.get("/money/plans", headers=riya).status_code == 403
    assert client.post("/money/subscribe", headers=riya, json={"planId": "pl_x"}).status_code == 403


def test_row431_regional_trends_rank_only_that_states_listening(client, riya):
    import datetime as dt
    from app import models as M, regional_trends as RT
    from app.db import SessionLocal
    from app.models_signals import PostView
    day = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"); now = M.now_ms()
    with SessionLocal() as db:
        for pid, sound, tag in (("p_tn_sound", "snd_tamil", "kolam"), ("p_ka_sound", "snd_kannada", "dosa")):
            db.add(M.Post(id=pid, author_id="usr_riya", kind="sound", text="", audience="public", sound=sound, tags=[tag], hue=1, at=now))
        viewers = {"TN": ["u1", "u2", "u3"], "KA": ["u4", "u5", "u6"]}; n = 9_100_000      # explicit ids: SQLite runners don't fill BIGINT keys
        for st, ids in viewers.items():
            for v in ids:
                db.get(M.User, v).state = st
                n += 1; db.add(PostView(id=n, post_id="p_tn_sound" if st == "TN" else "p_ka_sound", viewer_id=v, day=day, first_at=now, last_at=now))
        db.commit()
        tn = RT.compute(db, 24, "TN", None)
        assert [s["key"] for s in tn["sounds"]] == ["snd_tamil"] and [t["key"] for t in tn["tags"]] == ["kolam"]
        assert "snd_tamil" not in [s["key"] for s in RT.compute(db, 24, "KA", None)["sounds"]]
