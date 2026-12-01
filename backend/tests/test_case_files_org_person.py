"""vibeloop3's LOW on 9ecbc4da: the org and person case-file routes (6a274fcc) get their own access test. A file opens only for staff with the
desk's permission, only through the case it stands in; another role, a person, another case or a file outside the case get nothing."""
from app import models as M, models_ads as A
from app.db import SessionLocal
from tests.test_admin_roles import as_role
from tests.test_media_unpublished import OTHER, login, place  # noqa: F401


def _plant(client, riya, place):
    up = place.upload(client, riya); url = up["url"]; other = place.upload(client, riya)["url"]
    with SessionLocal() as db:
        adv = A.Advertiser(owner_id="usr_riya", business_name="B", email="a@b.co", category="food", status="verified"); db.add(adv); db.flush(); oid = adv.id
        db.merge(M.KV(ns="org", key=oid, value={"verification": {"evidence": [url]}}))
        db.merge(M.KV(ns="pro_verify", key="usr_riya", value={"evidence": [url]})); db.commit()
    return url.split("/")[-1], other.split("/")[-1], oid


def test_org_and_person_case_files_open_only_for_their_desk(client, riya, admin, place):
    name, outside, oid = _plant(client, riya, place)
    org, person = f"/admin/case-files/org/{oid}/{name}", f"/admin/case-files/person/usr_riya/{name}"
    for p in (org, person):
        r = client.get(p, headers=admin); assert r.status_code in (200, 307) and r.headers.get("cache-control", "no-store") == "no-store", (p, r.status_code)
        assert client.get(p).status_code == 401 and client.get(p, headers=login(client, OTHER)).status_code in (403, 404), p
        assert client.get(p, headers=riya).status_code in (403, 404), p              # the owner uses /me/… or /media/…, never the staff door
    assert client.get(org, headers=as_role(client, "moderator")).status_code == 403          # org proofs: finance
    assert client.get(person, headers=as_role(client, "finance_admin")).status_code == 403   # person proofs: moderation
    for p in (f"/admin/case-files/org/nope/{name}", f"/admin/case-files/person/u1/{name}",
              f"/admin/case-files/org/{oid}/{outside}", f"/admin/case-files/person/usr_riya/{outside}"):
        assert client.get(p, headers=admin).status_code == 404, p                      # another case, or a file the case doesn't list
