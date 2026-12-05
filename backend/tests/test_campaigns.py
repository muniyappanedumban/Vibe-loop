from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def consent_all(but=()):
    """Marketing consent (ENT-11) for every account except `but` — campaigns reach only people who agreed."""
    from app.consents import ConsentRecord, versions
    with SessionLocal() as db:
        v = versions(db)["marketing"]
        db.add_all(ConsentRecord(user_id=u, document="marketing", version=v, accepted=True) for u in db.scalars(__import__("sqlalchemy").select(M.User.id)) if u not in but)
        db.commit()


def mkt(client, uid="u5"):
    db = SessionLocal(); u = db.get(M.User, uid); u.role = "marketing_admin"; db.commit(); email = u.email; db.close()
    return login(client, email)


def test_four_eyes_send_and_stats(client, admin):
    consent_all()
    from app.perms import STAFF_ROLES
    db = SessionLocal(); n0 = db.query(M.User).filter(M.User.suspended == False, M.User.role.not_in(STAFF_ROLES)).count(); db.close()  # noqa: E712   # the people campaigns.py reaches (no account has the role "user")
    assert n0 >= 1
    c = client.post("/admin/campaigns", json={"title": "Diwali drop", "body": "New stickers are live", "route": "Feed"}, headers=admin).json()
    assert c["status"] == "draft"
    assert client.post(f"/admin/campaigns/{c['id']}/approve", headers=admin).status_code == 403  # own campaign
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "owner"; db.commit(); email = u.email; db.close()
    other = login(client, email)
    prev = client.post("/admin/campaigns/preview", json={}, headers=admin).json()["audience"]
    assert 1 <= prev <= n0      # reaches real people, and never staff
    done = client.post(f"/admin/campaigns/{c['id']}/approve", headers=other).json()
    assert done["status"] == "sent" and done["targeted"] == prev and done["approvedBy"]
    db = SessionLocal()
    ns = db.query(M.Notice).filter_by(kind="campaign").all(); assert len(ns) == prev
    assert not any(db.get(M.User, n.user_id).role in ("owner", "admin") for n in ns)
    ns[0].read = True; db.commit(); db.close()
    lst = client.get("/admin/campaigns", headers=admin).json()
    assert lst[0]["opened"] == 1
    # throttle: a second campaign right away reaches nobody already messaged today
    c2 = client.post("/admin/campaigns", json={"title": "Again", "body": "Second one"}, headers=admin).json()
    assert client.post(f"/admin/campaigns/{c2['id']}/approve", headers=other).json()["targeted"] == 0
    db = SessionLocal(); acts = {a.action for a in db.query(M.Audit).filter(M.Audit.action.like("campaign.%"))}; db.close()
    assert {"campaign.create", "campaign.approve", "campaign.sent"} <= acts

def test_schedule_segment_cancel(client, admin):
    from app import campaigns
    consent_all()
    db = SessionLocal(); u = db.get(M.User, "u4"); u.state = "LD"; t = db.get(M.User, "u6"); t.state = "LD"; t.profile = {**(t.profile or {}), "teen": True}; db.commit(); db.close()
    assert client.post("/admin/campaigns/preview", json={"states": ["LD"]}, headers=admin).json()["audience"] == 1  # teen excluded
    assert client.post("/admin/campaigns/preview", json={"states": ["LD"], "includeTeens": True}, headers=admin).json()["audience"] == 2
    later = M.now_ms() + 3_600_000
    c = client.post("/admin/campaigns", json={"title": "Pongal", "body": "Happy Pongal", "segment": {"states": ["LD"]}, "sendAt": later}, headers=admin).json()
    db = SessionLocal(); x = db.get(M.User, "u5"); x.role = "owner"; db.commit(); email = x.email; db.close()
    other = login(client, email)
    assert client.post(f"/admin/campaigns/{c['id']}/approve", headers=other).json()["status"] == "scheduled"
    db = SessionLocal(); assert campaigns.send_due(db) == 0
    db.get(campaigns.Campaign, c["id"]).send_at = M.now_ms() - 1; db.commit(); assert campaigns.send_due(db) == 1; db.close()
    c3 = client.post("/admin/campaigns", json={"title": "Nope", "body": "cancel me"}, headers=admin).json()
    assert client.post(f"/admin/campaigns/{c3['id']}/cancel", headers=admin).json()["status"] == "cancelled"
    assert client.post(f"/admin/campaigns/{c3['id']}/approve", headers=other).status_code == 409

def test_rbac(client, admin):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "moderator"; db.commit(); email = u.email; db.close()
    mod = login(client, email)
    assert client.get("/admin/campaigns", headers=mod).status_code == 403
    assert client.post("/admin/campaigns", json={"title": "x" * 5, "body": "y" * 5}, headers=mod).status_code == 403


def test_only_people_who_agreed_to_marketing(client, admin):
    from app import campaigns
    from app.consents import ConsentRecord, versions
    consent_all(but=("u4",))
    with SessionLocal() as db:
        v = versions(db)["marketing"]
        db.add(ConsentRecord(user_id="u5", document="marketing", version=v, accepted=False)); db.commit()   # withdrew: latest record wins
        db.add(ConsentRecord(user_id="u6", document="marketing", version="2020-01-01", accepted=True)); db.commit()  # old version only? latest is this one
        ids = set(campaigns.audience(db, {"includeTeens": True}, M.now_ms()))
    assert "u4" not in ids and "u5" not in ids and "u6" not in ids and ids


def test_district_and_pin_targeting(client, admin):
    consent_all()
    with SessionLocal() as db:
        for uid, st, dist, pin in (("u4", "TN", "Coimbatore", "641001"), ("u5", "TN", "Chennai", "600001"), ("u6", "KA", "Coimbatore", "560001")):
            u = db.get(M.User, uid); u.state = st; u.profile = {**(u.profile or {}), "district": dist, "pin": pin}
        db.commit()
    prev = lambda seg: client.post("/admin/campaigns/preview", json=seg, headers=admin).json()["audience"]  # noqa: E731
    assert prev({"pins": ["641001"]}) == 1
    assert prev({"districts": ["tn:coimbatore"]}) == 1          # state-qualified: only Tamil Nadu's Coimbatore
    assert prev({"districts": ["Coimbatore"]}) == 2             # bare name: any state
    assert client.post("/admin/campaigns/preview", json={"pins": ["12345"]}, headers=admin).status_code == 422


def test_a_large_campaign_goes_out_in_batches(client, admin, monkeypatch):
    """Nobody is left out or told twice, also when it stops halfway; a stop holds it, a cancel ends it."""
    from app import campaigns as C
    from sqlalchemy import func, select
    consent_all(); monkeypatch.setattr(C, "PAGE", 2)
    with SessionLocal() as db:
        want = C.audience(db, {}, M.now_ms()); assert len(want) > 4 and not want.more and C.audience(db, {}, M.now_ms(), seconds=1e-9).more
        for cid in ("cmp_big", "cmp_cut"): db.add(C.Campaign(id=cid, title="t", body="b", segment={}, status="scheduled", created_by="x", created_handle="@x", approved_by="@y", at=1 if cid == "cmp_big" else 2))
        db.commit(); cut = db.get(C.Campaign, "cmp_cut"); cut.status = "draft"; db.commit()
        C.send_due(db); c = db.get(C.Campaign, "cmp_big"); assert c.status == "sending" and c.targeted <= 2
        c = db.get(C.Campaign, "cmp_big", with_for_update=True); C.send(db, c); db.rollback()      # a batch that never arrived
        for _ in range(200):
            if not C.send_due(db): break
        got = list(db.scalars(select(M.Notice.user_id).where(M.Notice.kind == "campaign")))
        assert sorted(got) == sorted(want) and db.get(C.Campaign, "cmp_big").targeted == len(want) and not db.get(M.KV, (C.PLACE, "cmp_big"))
        db.query(M.Notice).filter_by(kind="campaign").delete(); cut.status = "scheduled"; db.commit(); C.send_due(db)
        assert client.post("/admin/campaigns/cmp_cut/cancel", headers=admin).json()["status"] == "cancelled" and C.send_due(db) == 0
        assert db.scalar(select(func.count()).select_from(M.Notice).where(M.Notice.kind == "campaign")) <= 2


def test_a_batch_that_always_fails_ends_the_campaign(client, monkeypatch):
    from app import campaigns as C
    def broken(*a): raise RuntimeError("no")
    monkeypatch.setattr(C, "some", broken); monkeypatch.setattr(C, "TRIES", 3)
    with SessionLocal() as db:
        db.add(C.Campaign(id="cmp_bad", title="t", body="b", segment={}, status="scheduled", created_by="x", created_handle="@x")); db.commit()
        for want in ("scheduled", "scheduled", "cancelled"):
            assert C.send_due(db) == 0; db.expire_all(); assert db.get(C.Campaign, "cmp_bad").status == want
        assert "failed 3 times" in db.get(C.Campaign, "cmp_bad").note and not db.get(M.KV, (C.PLACE, "cmp_bad"))
