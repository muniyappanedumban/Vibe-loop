"""Owner decision 51: a boosted impression costs when it was seen, not when it was handed out."""
import pytest
from app import models as M, spark_boost as SB
from app.db import SessionLocal
from tests.conftest import login
from tests.test_spark_boost import creator_wallet, fake_provider, item, on, post  # noqa: F401

def saw(c, h, it, kind=None): return c.post("/boosts/seen", headers=h, json={"events": [{"eventId": "e", "boostId": it["boostToken"], "kind": kind or it["boostSeen"], "at": 1}]})

@pytest.fixture(autouse=True)
def seen_on(monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "boostSeen", True); monkeypatch.setitem(BASE["features"], "adsManager", True); cache.clear()

@pytest.fixture()
def b(client, admin, riya, dated):
    on(client, admin); h, adv = creator_wallet(client, admin); pid = post("u5")
    r = client.post("/boosts", json={"targetKind": "post", "targetId": pid, "budget": 10000}, headers=h); assert r.status_code == 200, r.text
    return r.json()["id"], pid, adv["id"]
def spent(bid):
    with SessionLocal() as db: x = db.get(SB.SparkBoost, bid); return x.spent, x.impressions
def change(model, i, **kw):
    with SessionLocal() as db:
        for k, v in kw.items(): setattr(db.get(model, i), k, v)
        db.commit()

def test_handed_out_costs_nothing(client, riya, b):
    for _ in range(3): assert item(client, riya, b[1])["boostSeen"] == "drop"
    assert spent(b[0]) == (0, 0)
def test_seen_costs_once(client, riya, b):
    it = item(client, riya, b[1]); assert saw(client, riya, it).json() == {"counted": 1} and saw(client, riya, it).json() == {"counted": 0} and spent(b[0]) == (10, 1)
def test_somebody_elses_proof_counts_nothing(client, riya, b):
    assert saw(client, login(client, "u4@demo.vibeloop.app"), item(client, riya, b[1])).json() == {"counted": 0} and spent(b[0]) == (0, 0)
def test_another_kind_counts_nothing(client, riya, b): assert saw(client, riya, item(client, riya, b[1]), "blink").json() == {"counted": 0} and spent(b[0]) == (0, 0)
def test_a_made_up_or_changed_proof(client, riya, b):
    t = item(client, riya, b[1])["boostToken"]
    for x in ("", "x", b[0], t[:-3], "A" + t[1:], SB.base64.urlsafe_b64encode(b"[1]").decode()): assert saw(client, riya, {"boostToken": x, "boostSeen": "drop"}).json() == {"counted": 0}
    assert spent(b[0]) == (0, 0)
@pytest.mark.parametrize("at,ok", [(0, True), (SB.TOKEN_MS, True), (SB.TOKEN_MS + 1, False), (-1, False)])
def test_how_long_a_proof_holds(at, ok): assert (SB.unseal(SB.seal("b", "u", "drop", 10**12), "u", "drop", 10**12 + at) == "b") is ok
@pytest.mark.parametrize("why", ["hidden", "circle", "stopped", "dial", "block", "window", "empty", "off", "private", "scheduled", "elses"])
def test_what_changed_since_it_was_handed_out(client, admin, riya, b, why):
    it = item(client, riya, b[1])
    if why == "hidden": change(M.Post, b[1], hidden=True)
    elif why == "scheduled": change(M.Post, b[1], publish_at=2**45)
    elif why == "elses": change(M.Post, b[1], author_id="u4")
    elif why == "circle": change(M.Post, b[1], audience="circle")
    elif why == "stopped": change(SB.SparkBoost, b[0], status="stopped")
    elif why == "window": change(SB.SparkBoost, b[0], ends_at=M.now_ms() - 1)
    elif why == "dial": client.put("/me/feed-dial", json={"friends": 0.5, "hype": 0.5, "boosts": False}, headers=riya)
    elif why == "block":
        with SessionLocal() as db: db.add(M.Edge(user_id="u5", kind="block", target="usr_riya")); db.commit()
    elif why == "empty":
        from app.routes_advertisers import wallet, wallet_add
        with SessionLocal() as db: wallet_add(db, b[2], "spend", -wallet(db, b[2]), idem="empty"); db.commit()
    elif why == "private":
        with SessionLocal() as db: u = db.get(M.User, "u5"); u.profile = {**(u.profile or {}), "social_private": True}; u.settings = {**(u.settings or {}), "privateAccount": True}; db.commit()
        with SessionLocal() as db: assert SB.private(db, "u5")
    else: client.post("/admin/promotions/kill", headers=admin)
    r = saw(client, riya, it); assert (r.status_code == 404 if why == "off" else r.json() == {"counted": 0}) and spent(b[0]) == (0, 0)
def test_held_by_another_it_is_told_again(client, riya, b):
    it = item(client, riya, b[1])
    with SessionLocal() as db: had = db.get(SB.SparkBoost, b[0], with_for_update=True); assert had and saw(client, riya, it).status_code == 503
    assert saw(client, riya, it).json() == {"counted": 1} and spent(b[0]) == (10, 1)
def test_one_of_two_is_held_the_other_counts(client, admin, riya, b):
    with SessionLocal() as db: p2 = post("u4"); x = SB.SparkBoost(target_kind="post", target_id=p2, author_id="u4", kind="awarded", max_impressions=5, by="t", starts_at=1, ends_at=M.now_ms() + 10**7); db.add(x); db.commit(); two = x.id
    now = M.now_ms(); ev = [{"eventId": i, "boostId": SB.seal(i, "usr_riya", "drop", now), "kind": "drop", "at": 1} for i in (b[0], two)]; tell = lambda: client.post("/boosts/seen", headers=riya, json={"events": ev})  # noqa: E731
    with SessionLocal() as db: had = db.get(SB.SparkBoost, b[0], with_for_update=True); assert had and tell().status_code == 503
    assert spent(two) == (0, 1) and tell().json() == {"counted": 1} and spent(two) == (0, 1)
@pytest.mark.parametrize("n", [0, 21])
def test_a_batch_is_bounded(client, riya, n): assert client.post("/boosts/seen", headers=riya, json={"events": [{"eventId": "e", "boostId": "x", "kind": "drop", "at": 1}] * n}).status_code == 422
def test_a_blink_when_opened(client, admin, riya, dated):
    on(client, admin); h, _ = creator_wallet(client, admin)
    with SessionLocal() as db: s = M.Spark(author_id="u5", hue=1, text="x", at=M.now_ms() - 1000); db.add(s); db.commit(); sid = s.id
    bid = client.post("/boosts", json={"targetKind": "blink", "targetId": sid, "budget": 10000}, headers=h).json()["id"]
    sp = next(x for x in client.get("/bootstrap", headers=riya).json()["social"]["sparks"] if x["id"] == sid); assert sp["boostSeen"] == "blink" and spent(bid) == (0, 0)
    assert saw(client, riya, sp).json() == {"counted": 1} and spent(bid) == (10, 1)
@pytest.mark.parametrize("kind,media,want", [("motion", None, "video"), ("photo", "video", "video"), ("photo", "image", "drop"), ("thought", None, "drop")])
def test_the_kind_is_the_servers(kind, media, want): assert SB.kind_of(M.Post(kind=kind, media_kind=media)) == want
def test_a_blink_that_is_over(client, admin, riya, dated):
    on(client, admin); now = M.now_ms()
    with SessionLocal() as db:
        s = M.Spark(author_id="u5", hue=1, text="x", at=now - 2 * 86_400_000, expires_at=now - 1); db.add(s); db.flush()
        x = SB.SparkBoost(target_kind="blink", target_id=s.id, author_id="u5", kind="awarded", max_impressions=5, by="t", starts_at=1, ends_at=now + 10**7); db.add(x); db.commit(); i = x.id
    assert saw(client, riya, {"boostToken": SB.seal(i, "usr_riya", "blink", now), "boostSeen": "blink"}).json() == {"counted": 0} and spent(i) == (0, 0)
def test_two_boosts_on_one_target_are_always_the_same_one(client, admin):
    with SessionLocal() as db:
        for i in ("bst_z", "bst_a", "bst_m"): db.add(SB.SparkBoost(id=i, target_kind="post", target_id="p_x", author_id="u5", kind="awarded", max_impressions=5, by="t", starts_at=1, ends_at=2**45)); db.flush()
        db.commit(); db.get(SB.SparkBoost, "bst_a").multiplier_bps = 11000; db.commit()      # a row rewritten moves in the table
        assert SB.live(db, "post", ["p_x"])["p_x"].id == "bst_a"

def test_off_it_is_charged_when_handed_out_as_before(client, riya, b, monkeypatch):
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "boostSeen", False); cache.clear()
    it = item(client, riya, b[1]); assert it["boosted"] and "boostToken" not in it and spent(b[0]) == (10, 1)
    assert saw(client, riya, {"boostToken": "x", "boostSeen": "drop"}).status_code == 404
