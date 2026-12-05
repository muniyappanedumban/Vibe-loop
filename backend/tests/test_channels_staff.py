"""Staff are ordinary people in a Hush channel. Their way in is /admin: with moderation permission, for a private channel only with an open report, every time in the audit log."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_admin_roles import as_role
from tests.conftest import login

@pytest.fixture()
def ch(client, riya):
    made = {}
    for public in (True, False):
        c = client.post("/channels", headers=riya, json={"name": f"Zebra {'open' if public else 'inner'}", "public": public}).json()
        p = client.post(f"/channels/{c['id']}/posts", headers=riya, json={"text": "inside words"}).json(); made[public] = (c["id"], p["id"])
    return made
def member(client, cid, uid="u1"):
    h = login(client, f"{uid}@demo.vibeloop.app"); client.post(f"/channels/{cid}/subscribe", headers=h); return h
def report(client, h, kind, tid):
    return client.post("/speakup", headers=h, json={"category": "harassment", "targetType": kind, "targetId": tid, "details": "bad"})
def log(action):
    with SessionLocal() as db: return [a.detail for a in db.query(M.Audit).filter_by(action=action)]
def close(code):
    with SessionLocal() as db: db.query(M.Ticket).filter_by(code=code).one().status = "closed"; db.commit()
ROLES = ["moderator", "support", "finance_admin", "super_admin"]

@pytest.mark.parametrize("role", ROLES)
def test_in_the_app_staff_read_and_delete_nothing_that_is_not_theirs(client, ch, role):
    h = as_role(client, role); cid, pid = ch[False]
    assert client.get(f"/channels/{cid}/posts", headers=h).status_code == 403
    for c, p in ch.values(): assert client.delete(f"/channels/{c}/posts/{p}", headers=h).status_code == 403
    assert client.get(f"/channels/{ch[True][0]}/posts", headers=h).status_code == 200      # public: like everybody

def test_the_owner_of_the_platform_too(client, admin, ch):
    cid, pid = ch[False]; assert client.get(f"/channels/{cid}/posts", headers=admin).status_code == 403 and client.delete(f"/channels/{cid}/posts/{pid}", headers=admin).status_code == 403

def test_members_and_owners_as_before(client, riya, ch):
    cid, pid = ch[False]; m = member(client, cid)
    assert client.get(f"/channels/{cid}/posts", headers=m).json()["items"][0]["text"] == "inside words"
    assert client.delete(f"/channels/{cid}/posts/{pid}", headers=m).status_code == 403
    assert client.delete(f"/channels/{cid}/posts/{pid}", headers=riya).status_code == 200

@pytest.mark.parametrize("role", ROLES + ["owner"])
def test_a_suspended_channel_is_gone_from_the_app_for_everybody(client, admin, riya, ch, role):
    cid, _ = ch[True]; client.post(f"/admin/channels/{cid}/suspend", headers=admin, json={"suspended": True, "note": "spam"})
    h = admin if role == "owner" else as_role(client, role)
    assert client.get(f"/channels/{cid}", headers=h).status_code == 404 and client.get(f"/channels/{cid}", headers=riya).status_code == 404
    assert cid in [c["id"] for c in client.get("/admin/channels", headers=admin).json()]
    client.post(f"/admin/channels/{cid}/suspend", headers=admin, json={"suspended": False, "note": "fine"}); assert client.get(f"/channels/{cid}", headers=riya).status_code == 200

def test_a_private_channel_opens_at_the_desk_only_while_a_report_is_open(client, riya, ch):
    cid, pid = ch[False]; mod = as_role(client, "moderator"); url = f"/admin/channels/{cid}/posts"
    assert client.get(url, headers=mod).status_code == 403 and log("channel.staff_read") == []
    r = report(client, member(client, cid), "channel", cid); assert r.status_code == 200, r.text
    got = client.get(url, headers=mod).json(); assert got["items"][0]["text"] == "inside words" and got["report"] == r.json()["ticket"]
    assert len(log("channel.staff_read")) == 1 and r.json()["ticket"] in log("channel.staff_read")[0] and "inside words" not in str(log("channel.staff_read"))
    client.get(url, headers=mod); assert len(log("channel.staff_read")) == 2
    close(r.json()["ticket"]); assert client.get(url, headers=mod).status_code == 403

def test_a_report_about_another_channel_opens_nothing(client, riya, ch):
    report(client, member(client, ch[True][0]), "channel", ch[True][0]); assert client.get(f"/admin/channels/{ch[False][0]}/posts", headers=as_role(client, "moderator")).status_code == 403
def test_a_report_about_one_update_opens_that_update_only(client, riya, ch):
    cid, pid = ch[False]; other = client.post(f"/channels/{cid}/posts", headers=riya, json={"text": "never reported"}).json()["id"]
    assert report(client, member(client, cid), "chan_post", pid).status_code == 200; mod = as_role(client, "moderator")
    assert [p["id"] for p in client.get(f"/admin/channels/{cid}/posts", headers=mod).json()["items"]] == [pid]
    assert client.post(f"/admin/channels/{cid}/posts/{other}/remove", headers=mod, json={"note": "abc"}).status_code == 403 and log("channel.staff_refused")[-1].endswith(other)
    assert client.post(f"/admin/channels/{cid}/posts/{pid}/remove", headers=mod, json={"note": "abc"}).status_code == 200
    assert report(client, member(client, cid), "channel", cid).status_code == 200      # a report about the channel opens the rest
    assert [p["id"] for p in client.get(f"/admin/channels/{cid}/posts", headers=as_role(client, "moderator")).json()["items"]] == [other]

def test_staff_cannot_open_the_door_themselves(client, riya, ch):
    cid, pid = ch[False]; mod = as_role(client, "moderator"); client.post(f"/channels/{cid}/subscribe", headers=mod)
    for kind, tid in (("channel", cid), ("chan_post", pid)): assert report(client, mod, kind, tid).status_code == 200
    assert client.get(f"/admin/channels/{cid}/posts", headers=mod).status_code == 403
    assert report(client, member(client, cid), "channel", cid).status_code == 200      # somebody else's
    assert client.get(f"/admin/channels/{cid}/posts", headers=as_role(client, "moderator")).status_code == 200

@pytest.mark.parametrize("kind", ["chan_post", "channel"])
@pytest.mark.parametrize("action", ["remove_content", "warn", "suspend_user"])
@pytest.mark.parametrize("own", [True, False])
def test_staff_act_on_somebody_elses_report_only(client, ch, kind, action, own):
    cid, pid = ch[False]; mod = as_role(client, "super_admin"); client.post(f"/channels/{cid}/subscribe", headers=mod); m = member(client, cid)      # acting on a ticket needs support.write, which moderators no longer have
    code = report(client, mod if own else m, kind, pid if kind == "chan_post" else cid).json()["ticket"]
    with SessionLocal() as db: tid = db.query(M.Ticket).filter_by(code=code).one().id
    r = client.patch(f"/admin/speakup/{tid}", headers=mod, json={"action": action, "note": "x"})
    here = bool(client.get(f"/channels/{cid}/posts", headers=m).json().get("items"))
    if own: assert r.status_code == 403 and here and log("speakup.own_refused") == [f"{code} {action}"] and log("speakup.update") == [], (r.text, log("speakup.own_refused"))
    elif (kind, action) == ("channel", "remove_content"): assert r.status_code in (400, 404) and here      # a channel is suspended on its own page
    else: assert r.status_code == 200, r.text

@pytest.mark.parametrize("filer,code", [("u5", 403), ("usr_admin", 200)])
def test_a_legal_order_counts_only_if_another_person_filed_it(client, ch, filer, code):
    """No route makes this row today: LegalOrderIn can't name a channel (morning list). Held in case that changes."""
    cid, _ = ch[False]
    with SessionLocal() as db: db.add(M.Ticket(code="SU-LEGAL", reporter_id=filer, category="legal_order", target_type="channel", target_id=cid, details="x")); db.commit()
    mod = as_role(client, "moderator")      # u5
    assert client.get(f"/admin/channels/{cid}/posts", headers=mod).status_code == code

def test_a_refused_attempt_is_written_down(client, ch):
    cid, pid = ch[False]; mod = as_role(client, "moderator")
    client.get(f"/admin/channels/{cid}/posts", headers=mod); client.post(f"/admin/channels/{cid}/posts/{pid}/remove", headers=mod, json={"note": "abc"})
    assert sorted(log("channel.staff_refused")) == sorted([f"{cid} read", f"{cid} remove {pid}"])      # the rows come back in no set order and log("channel.staff_read") == []

def test_the_owner_is_told_about_a_suspension_and_why(client, admin, riya, ch):
    cid, _ = ch[False]; client.post(f"/admin/channels/{cid}/suspend", headers=admin, json={"suspended": True, "note": "spam links"})
    with SessionLocal() as db: n = db.query(M.Notice).filter_by(user_id="usr_riya", body="spam links").one(); assert "suspended" in n.title.lower()
def test_a_public_one_needs_the_permission_and_is_logged(client, ch):
    cid, _ = ch[True]; assert client.get(f"/admin/channels/{cid}/posts", headers=as_role(client, "moderator")).status_code == 200 and len(log("channel.staff_read")) == 1

@pytest.mark.parametrize("role", ["finance_admin", "marketing_admin"])
def test_without_the_permission_the_desk_is_closed(client, ch, role):
    cid, pid = ch[True]; h = as_role(client, role)
    assert client.get(f"/admin/channels/{cid}/posts", headers=h).status_code == 403
    assert client.post(f"/admin/channels/{cid}/posts/{pid}/remove", headers=h, json={"note": "abc"}).status_code == 403 and log("channel.staff_read") == []

def test_reading_permission_does_not_delete(client, ch):
    cid, pid = ch[True]; h = as_role(client, "support")
    assert client.get(f"/admin/channels/{cid}/posts", headers=h).status_code == 200
    assert client.post(f"/admin/channels/{cid}/posts/{pid}/remove", headers=h, json={"note": "abc"}).status_code == 403

@pytest.mark.parametrize("public", [True, False])
def test_removing_is_logged_tells_the_owner_and_needs_the_report_too(client, riya, ch, public):
    cid, pid = ch[public]; url = f"/admin/channels/{cid}/posts/{pid}/remove"; m = member(client, cid)
    if not public:
        assert client.post(url, headers=as_role(client, "moderator"), json={"note": "breaks rules"}).status_code == 403 and client.get(f"/channels/{cid}/posts", headers=m).json()["items"]
        report(client, m, "chan_post", pid)
    assert client.post(url, headers=as_role(client, "moderator"), json={"note": "breaks rules"}).status_code == 200
    assert client.get(f"/channels/{cid}/posts", headers=m).json()["items"] == [] and len(log("channel.staff_delete")) == 1
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id="usr_riya", body="breaks rules").count() == 1

def test_only_someone_who_can_read_it_can_report_it(client, ch):
    cid, pid = ch[False]; s = login(client, "u5@demo.vibeloop.app")
    assert report(client, s, "channel", cid).status_code == 404 and report(client, s, "chan_post", pid).status_code == 404
    assert report(client, s, "channel", "nope").status_code == 404 and report(client, s, "chan_post", "nope").status_code == 404
    assert report(client, s, "channel", ch[True][0]).status_code == 200

def test_the_reports_list_shows_no_words_of_a_private_channel(client, ch):
    cid, pid = ch[False]; report(client, member(client, cid), "chan_post", pid)
    mod = as_role(client, "moderator"); assert "inside words" not in client.get("/admin/speakup", headers=mod).text
    with SessionLocal() as db: tid = db.query(M.Ticket).order_by(M.Ticket.at.desc()).first().id
    assert "inside words" not in client.get(f"/admin/speakup/{tid}", headers=mod).text

@pytest.mark.timeout(900)
def test_no_other_admin_address_shows_the_words(client, admin, riya, ch):
    """Every admin GET that can be asked with the owner, the member, the channel or the post, read by the platform owner's account."""
    from app.main import app
    cid, pid = ch[False]; member(client, cid); client.post(f"/channels/{cid}/posts", headers=riya, json={"text": "inside words again"})      # the member has a notice with these words
    fill = {"uid": ["usr_riya", "u1"], "user_id": ["usr_riya", "u1"], "cid": [cid], "pid": [pid], "id": [cid, "usr_riya"]}; shown, tried = [], 0
    for p, ms in app.openapi()["paths"].items():
        if "get" not in ms or not p.startswith("/admin") or p.startswith("/admin/channels/{cid}/posts"): continue
        names = [x[1:-1] for x in p.split("/") if x.startswith("{")]
        if any(n not in fill for n in names): continue
        for k in range(max([len(fill[n]) for n in names], default=1)):
            url = p
            for n in names: url = url.replace("{%s}" % n, fill[n][min(k, len(fill[n]) - 1)])
            tried += 1
            if "inside words" in client.get(url, headers=admin).text: shown.append(url)
    assert tried > 100 and shown == []


def test_an_own_report_refused_without_an_action_is_logged_too(client, ch):
    cid, pid = ch[False]; mod = as_role(client, "super_admin"); client.post(f"/channels/{cid}/subscribe", headers=mod)
    code = report(client, mod, "chan_post", pid).json()["ticket"]
    with SessionLocal() as db: tid = db.query(M.Ticket).filter_by(code=code).one().id
    assert client.patch(f"/admin/speakup/{tid}", headers=mod, json={"note": "mine"}).status_code == 403
    assert log("speakup.own_refused") == [f"{code} status or note"] and log("speakup.update") == []
