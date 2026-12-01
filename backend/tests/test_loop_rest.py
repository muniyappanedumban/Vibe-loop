"""What an anonymous Loop reaction could still be told by, beside the label (test_loop_consent): its time, its place, its words, a 404."""
import json
import pytest
from sqlalchemy import select
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.serial import reactions_json, reactor
from tests.conftest import login

D = {"title": "T", "hook": "h", "caption": "", "hue": 1, "durationSec": 30, "synthetic": False}


@pytest.fixture
def lid(client, riya):
    i = client.post("/loops", headers=riya, json={"title": "Rest loop", "template": "Comedy short", "draft": D}).json()["id"]
    with SessionLocal() as db: db.get(M.Loop, i).members = [{"id": f"m{k}", "name": f"F{k}", "hue": 1, "joinedAt": 1} for k in (1, 2)]; db.commit()
    return i


def fan(client, i): return login(client, f"fan{i}@demo.vibeloop.app")


def react(client, lid, i, **k):
    r = client.post(f"/loops/{lid}/reactions", headers=fan(client, i), json={"version": "A", "kind": "share", "text": "hello there", **k}); assert r.status_code == 200, r.text
    return r.json()


def test_mine_is_said_to_oneself_only_and_the_time_to_nobody(client, riya, lid):
    own = react(client, lid, 1, anonymous=True)["reactions"][0]; assert own["mine"] is True
    with SessionLocal() as db: row = db.scalar(select(M.Reaction).where(M.Reaction.loop_id == lid)); row.at += 12345; at, label = row.at, reactor(row); db.commit()
    for h, mine in ((riya, False), (fan(client, 2), False), (fan(client, 1), True)):
        rs = client.get(f"/loops/{lid}", headers=h).json()["reactions"]
        assert [(r["mine"], r["memberId"]) for r in rs] == [(mine, label)] and str(at) not in json.dumps(rs)
    boot = next(x for x in client.get("/bootstrap", headers=riya).json()["loops"] if x["id"] == lid)["reactions"]
    assert boot[0]["mine"] is False and str(at) not in json.dumps(boot)


def test_place_and_time():
    l = M.Loop(id="x", opened_at=1000, window_hours=1); end = 1000 + 3600_000
    mk = lambda who, text, at, anon=True: M.Reaction(id=f"r{who}", loop_id="x", member_id=who, version="A", kind="share", text=text, at=at, anonymous=anon)
    out = lambda o: [(x["text"], x["at"], x["mine"]) for x in reactions_json(l, sorted((mk("m1", "bb", 1000 + o[0]), mk("m2", "aa", 1000 + o[1]), mk("m3", "cc", 1000 + o[2])), key=lambda r: r.at), None)]
    assert out((1, 2, 3)) == out((3, 1, 2)) == out((2, 3, 1)) == [("aa", 1000, False), ("bb", 1000, False), ("cc", 1000, False)]
    assert [reactions_json(l, [mk("m1", "a", t)], None)[0]["at"] <= end for t in (end, end + 1, end + 10**9)] == [True, False, False]
    assert reactions_json(l, [mk("m1", "a", 1234, False)], "m1")[0]["at"] == 1234
    for v in (None, "", "m2"): assert reactions_json(l, [mk("m1", "a", 1234)], v)[0]["mine"] is False


def test_members_get_neither_notes_nor_the_fail_reason(client, riya, lid):
    d = client.patch(f"/loops/{lid}", headers=riya, json={"note": "only for me", "failReason": "too slow"}).json(); assert d["notes"] == ["only for me"] and d["failReason"] == "too slow"
    for got in (client.get(f"/loops/{lid}", headers=fan(client, 1)).json(), react(client, lid, 1)):
        assert (got["notes"], got["failReason"], got["invite"]) == ([], None, None)
    assert client.get(f"/loops/{lid}", headers=riya).json()["notes"] == ["only for me"]


def test_the_notice_has_no_words_of_an_anonymous_one(client, lid):
    def bodies():      # notices of one Loop may be grouped into one (notice_grouping): ask after each reaction, and that the words never appear anywhere
        with SessionLocal() as db: return [f"{x.title} {x.body}" for x in db.scalars(select(M.Notice).where(M.Notice.kind == "reaction")).all() if (x.params or {}).get("id") == lid]
    react(client, lid, 1, anonymous=True, text="only I write like this"); after = bodies(); assert after and any("Anonymous" in x for x in after) and not any("only I write" in x for x in after)
    react(client, lid, 2, text="with my name"); now = bodies(); assert not any("only I write" in x for x in now) and any("with my name" in x for x in now), now      # the named words still reach the owner


def test_the_extras(client, riya, lid, monkeypatch, request):
    monkeypatch.setitem(BASE["features"], "loopExtras", True); __import__("app.cache", fromlist=["cache"]).cache.clear(); request.addfinalizer(__import__("app.cache", fromlist=["cache"]).cache.clear); g = lambda p: client.get(f"/loops/{lid}/{p}", headers=riya).json()      # the cache is cleared: the Loop was made before, with the switch off
    react(client, lid, 1, anonymous=True, kind="skip"); react(client, lid, 2, text="named one")
    assert sum(map(sum, g("heatmap")["grid"])) == 1
    assert {x["kind"]: (x["by"] is None, x["at"] is None) for x in g("highlights")["items"]} == {"skip": (True, True), "share": (False, False)}
    with SessionLocal() as db: at = db.scalar(select(M.Reaction.at).where(M.Reaction.loop_id == lid, M.Reaction.anonymous == True))  # noqa: E712
    client.post(f"/loops/{lid}/resend", headers=riya, json={"version": "A", "draft": {}})
    with SessionLocal() as db: kept = db.get(M.KV, ("loopx", f"resends:{lid}")).value["items"][-1]["reactions"]
    assert len(kept) == 2 and all(r["at"] != at for r in kept if r["kind"] == "skip")


def test_kudos_answers_the_same_after_the_person_left(client, riya, lid, monkeypatch, request):
    monkeypatch.setitem(BASE["features"], "loopExtras", True); __import__("app.cache", fromlist=["cache"]).cache.clear(); request.addfinalizer(__import__("app.cache", fromlist=["cache"]).cache.clear)      # the Loop was made before: its resolved config is cached
    react(client, lid, 1, anonymous=True); react(client, lid, 2)
    with SessionLocal() as db:
        rid = {r.member_id: r.id for r in db.scalars(select(M.Reaction).where(M.Reaction.loop_id == lid)).all()}
        db.get(M.Loop, lid).members = []; db.commit(); had = (db.get(M.KV, ("loopx", "kudosu:m1")) or M.KV(value={"points": 0})).value["points"]
    k = lambda i: client.post(f"/loops/{lid}/kudos", headers=riya, json={"reactionId": rid[i]})
    r = k("m1"); assert (r.status_code, r.json()) == (200, {"ok": True}) and k("m1").status_code == 409
    assert k("m2").status_code == 404
    with SessionLocal() as db: assert (db.get(M.KV, ("loopx", "kudosu:m1")) or M.KV(value={"points": 0})).value["points"] == had


def test_a_named_one_still_makes_a_card(client, riya, lid, monkeypatch, request):
    """9f1350f9 took the only "Tough crowd" out of test_loop_extras, rightly: that one was anonymous. The rule itself is asked here."""
    monkeypatch.setitem(BASE["features"], "loopExtras", True); __import__("app.cache", fromlist=["cache"]).cache.clear(); request.addfinalizer(__import__("app.cache", fromlist=["cache"]).cache.clear)      # the Loop was made before: its resolved config is cached
    react(client, lid, 1, kind="skip", text="too slow"); react(client, lid, 2, kind="skip", text="too slow", anonymous=True)
    ps = {p["memberId"]: (p["persona"], p["reactions"]) for p in client.get(f"/loops/{lid}/personas", headers=riya).json()["items"]}
    assert ps == {"m1": ("Tough crowd", 1), "m2": ("Quiet", 0)}
