"""#175 subscriber-only posts: only creators with an active tier can post them; only paying members (and the author)
see them anywhere — post, comments, reactions, feed, search, public web; never Spark-Boosted."""
import pytest
from tests.conftest import login
from tests.test_earn import on, adult, pay, approve, fake_provider  # noqa: F401


@pytest.fixture(autouse=True)
def members_posts_on(monkeypatch):      # the admin's own switch for members-only posts (off by default)
    from app import config
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("membersPosts", "glow.membersPosts", "earn"): monkeypatch.setitem(BASE["features"], k, True)


def members_post(client, riya):
    r = client.post("/posts", headers=riya, json={"kind": "thought", "text": "Members-only behind the scenes", "audience": "members"})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_needs_tier_then_only_members_see(client, admin, riya):
    on(client, admin); adult("usr_riya")
    assert client.post("/posts", headers=riya, json={"kind": "thought", "text": "x", "audience": "members"}).status_code == 403
    approve(client, admin, riya, "usr_riya", "memberships")
    t = client.post("/me/earn/tiers", json={"name": "Club", "price": 9900}, headers=riya).json()
    pid = members_post(client, riya)
    fan, other = login(client, "u4@demo.vibeloop.app"), login(client, "u5@demo.vibeloop.app")
    assert client.get(f"/posts/{pid}", headers=other).status_code == 404
    assert client.post(f"/posts/{pid}/react", headers=other, json={"key": "fire"}).status_code == 404
    assert client.get(f"/posts/{pid}", headers=riya).status_code == 200  # the author always
    assert client.get("/creators/usr_riya/tiers", headers=other).json()[0]["memberPosts"] == 1  # a reason to join, no content
    o = client.post("/earn/memberships/join", json={"tierId": t["id"]}, headers=fan).json(); pay(o["orderId"])
    assert client.get(f"/posts/{pid}", headers=fan).status_code == 200
    assert pid not in client.get("/@riya").text  # public web profile shows public posts only
    from app import spark_boost as SB
    from app.db import SessionLocal
    import pytest
    from fastapi import HTTPException
    with SessionLocal() as db, pytest.raises(HTTPException) as e: SB._target(db, "post", pid, "usr_riya")
    assert e.value.status_code == 400  # never boosted to non-members
    assert pid not in str(client.get("/feed?mode=fresh", headers=other).json())


def test_switch_to_members_needs_tier(client, admin, riya):
    on(client, admin)
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "hello"}).json()["id"]
    assert client.patch(f"/posts/{p}", headers=riya, json={"audience": "members"}).status_code == 403
