"""Bulk group invitations from lead forms (owner spec §11): accept/decline, never silent add, cap, blocks, ≤1,000 per batch."""
from app import models as M, routes_leadforms as L
from app.db import SessionLocal
from tests.test_lead_forms import person, setup
from tests.test_lead_billing import WHY, RIYA
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date


def group():
    with SessionLocal() as db:
        c = M.Conv(title="Chai lovers", group=True, members=[RIYA], created_by=RIYA, state={RIYA: {}}); db.add(c); db.commit(); return c.id

def respond(client, code, h, i, mkt=True):
    return client.post(f"/f/{code}", json={"values": {"name": f"P{i}", "phone": f"97{i:08d}", "guests": "2"}, "consent": True, "marketingOptIn": mkt}, headers=h)


def test_invite_then_accept_or_decline_never_silent(client, admin, riya):
    gid = group(); f, code = setup(client, admin, riya, join={"kind": "group", "refId": gid})
    a, b, c, d = person("usr_iv_a"), person("usr_iv_b"), person("usr_iv_c"), person("usr_iv_d")
    respond(client, code["web"], a, 1); respond(client, code["web"], b, 2); respond(client, code["web"], c, 3, mkt=False)
    # no account: since 1 Dec an answer needs a sign-in, so this is a row from before (its user_id was never kept)
    rid = client.post(f"/f/{code['web']}", json={"values": {"name": "Anon", "phone": "9700000099", "guests": "1"}, "consent": True, "marketingOptIn": True}, headers=person("usr_iv_old")).json()["id"]
    with SessionLocal() as db: db.get(L.LeadResponse, rid).user_id = None; db.commit()
    r = client.post(f"/lead-forms/{f['id']}/invites", headers=riya, json={"all": True}).json()
    assert r["queued"] == 2 and r["skipped"]["no_consent"] == 1 and r["skipped"]["no_account"] == 1
    with SessionLocal() as db: assert db.get(M.Conv, gid).members == [RIYA]                      # nobody added yet
    assert client.post(f"/lead-forms/{f['id']}/invites", headers=riya, json={"all": True}).json()["skipped"]["duplicate"] == 2
    assert client.get("/me/group-invites", headers=a).json()[0]["title"] == "Chai lovers"
    assert client.post(f"/me/group-invites/{f['id']}/accept", headers=a).json()["result"] == "joined"
    assert client.post(f"/me/group-invites/{f['id']}/decline", headers=b).json()["status"] == "declined"
    assert client.post(f"/me/group-invites/{f['id']}/accept", headers=b).status_code == 404       # declined is final
    with SessionLocal() as db: assert db.get(M.Conv, gid).members == [RIYA, "usr_iv_a"]
    cnt = client.get(f"/lead-forms/{f['id']}/invites", headers=riya).json()
    assert cnt["accepted"] == 1 and cnt["declined"] == 1
    assert client.get(f"/lead-forms/{f['id']}/invites", headers=d).status_code == 404               # only the owner


def test_blocked_full_and_revoke(client, admin, riya):
    gid = group(); f, code = setup(client, admin, riya, join={"kind": "group", "refId": gid})
    x, y, z = person("usr_iv_x"), person("usr_iv_y"), person("usr_iv_z")
    for i, h in enumerate((x, y, z)): respond(client, code["web"], h, 10 + i)
    with SessionLocal() as db: db.add(M.Edge(user_id=RIYA, target="usr_iv_x", kind="block")); db.commit()
    client.put("/admin/leads/settings", headers=admin, json={"joinCaps": {"group": 2}, **WHY})   # owner + 1 more
    r = client.post(f"/lead-forms/{f['id']}/invites", headers=riya, json={"all": True}).json()
    assert r["skipped"]["blocked"] == 1 and r["queued"] == 1 and r["skipped"]["full"] == 1        # existing members count toward the cap
    assert client.delete(f"/lead-forms/{f['id']}/invites", headers=riya).json()["revoked"] == 1
    assert client.get("/me/group-invites", headers=y).json() == []


def test_batch_limit():
    from app import lead_invites as LI
    assert LI.MAX_PER_OP == 1000


def test_the_group_is_chosen_from_those_one_runs(client, admin, riya):
    gid = group(); f, _ = setup(client, admin, riya); url = f"/lead-forms/{f['id']}/join"
    assert {"kind": "group", "refId": gid, "title": "Chai lovers"} in client.get("/lead-forms/join-targets", headers=riya).json()
    assert client.put(url, headers=riya, json={"join": {"kind": "group", "refId": gid}}).json()["join"]["refId"] == gid
    h = person("usr_iv_q"); assert gid not in str(client.get("/lead-forms/join-targets", headers=h).json()) and client.put(url, headers=h, json={"join": None}).status_code == 404
    assert client.put(url, headers=riya, json={"join": {"kind": "group", "refId": "cnv_other"}}).status_code == 403


def test_an_invitation_keeps_the_group_it_named(client, admin, riya):
    one, two = group(), group(); f, code = setup(client, admin, riya, join={"kind": "group", "refId": one}); url = f"/lead-forms/{f['id']}"
    a, b, c = person("usr_iv_k1"), person("usr_iv_k2"), person("usr_iv_k3")
    for i, h in enumerate((a, b, c)): respond(client, code["web"], h, 40 + i)
    assert client.post(f"{url}/invites", headers=riya, json={"all": True}).json()["queued"] == 3
    assert client.put(f"{url}/join", headers=riya, json={"join": {"kind": "group", "refId": two}}).status_code == 200
    assert client.post(f"/me/group-invites/{f['id']}/accept", headers=a).json()["result"] == "joined"
    assert client.put(f"{url}/join", headers=riya, json={"join": None}).status_code == 200
    assert client.post(f"/me/group-invites/{f['id']}/accept", headers=b).json()["result"] == "joined"
    with SessionLocal() as db: assert db.get(M.Conv, one).members == [RIYA, "usr_iv_k1", "usr_iv_k2"] and db.get(M.Conv, two).members == [RIYA]
    assert client.get(f"{url}/invites", headers=riya).json()["pending"] == 1 and client.delete(f"{url}/invites", headers=riya).json()["revoked"] == 1
