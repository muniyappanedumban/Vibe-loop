"""Rights on EVERY admin address, really asked (not read from the code): an ordinary person, a staff person who was given nothing,
and the auditor (reads everything, changes nothing). A new admin route without perm() turns this red."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_staff_2fa_everywhere import addresses
from tests.test_trust_safety import cfg

OWN = {"/admin/me/permissions"}      # what may I do: every staff person may ask that about themselves

def staff(client, admin, role):
    cfg(client, admin, {"security": {"granularRoles": True, "staffMfaRequired": False}}); h = login(client, "u1@demo.vibeloop.app")
    with SessionLocal() as db: db.get(M.User, client.get("/me", headers=h).json()["id"]).role = role; db.commit()
    return h

def lines(xs): return "\n".join(f"{m} {p} {c}" for m, p, c in xs)

def answered(client, h, todo):
    out = []
    for m, p in todo:
        r = client.request(m.upper(), p, headers=h, **({} if m in ("get", "delete") else {"json": {}}))
        if r.status_code not in (401, 403): out.append((m, p, r.status_code))
    return out

@pytest.mark.timeout(900)
def test_an_ordinary_person_gets_nothing(client, admin, riya):
    assert answered(client, riya, addresses()) == []

@pytest.mark.timeout(900)
def test_staff_without_a_right_gets_nothing(client, admin):
    assert lines(x for x in answered(client, staff(client, admin, "custom"), addresses()) if x[1] not in OWN) == ""

@pytest.mark.timeout(900)
def test_the_auditor_changes_nothing(client, admin):
    h = staff(client, admin, "auditor"); assert client.get("/admin/audit", headers=h).status_code == 200
    assert lines(answered(client, h, [x for x in addresses() if x[0] != "get"])) == ""

def test_sums_of_money_only_for_finance(client, admin):
    assert client.get("/admin/overview", headers=admin).json()["gross"] is not None
    v = client.get("/admin/overview", headers=staff(client, admin, "moderator")).json()
    assert v["users"] and (v["gross"], v["fees"], v["pendingPayouts"]) == (None, None, None)
