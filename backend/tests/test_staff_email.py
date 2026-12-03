"""Members' emails in staff lists: whole only for staff who may change accounts (features.staffEmailMask)."""
import pytest
from app import cache, config_resolver as R, models as M
from app.db import SessionLocal
from tests.test_admin_roles import as_role

MAIL = "riya@vibeloop.app"


@pytest.fixture()
def mask(monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    def to(on): monkeypatch.setitem(R.BASE["features"], "staffEmailMask", on); cache.clear()
    to(True); return to

def mails(client, h, q):
    """What each of the three answers says about the person, or None where they aren't found."""
    a = [x["email"] for x in client.get("/admin/users", headers=h, params={"q": q}).json() if x["id"] == "usr_riya"]
    b = [x["email"] for x in client.get("/admin/search", headers=h, params={"q": q}).json()["users"] if x["id"] == "usr_riya"]
    return a, b

def test_staff_who_only_look_see_a_masked_address(client, mask):
    h = as_role(client, "support")
    assert mails(client, h, "riya") == (["r***@vibeloop.app"],) * 2 and client.get("/admin/users/usr_riya", headers=h).json()["email"] == "r***@vibeloop.app"
    for q in (MAIL, MAIL.upper()): assert mails(client, h, q) == (["r***@vibeloop.app"],) * 2      # the complete address still finds the person

def test_a_part_of_an_address_finds_nobody(client, mask):
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.email = "zq7secret@vibeloop.app"; db.commit()
    assert mails(client, as_role(client, "support"), "zq7s") == ([], []) and mails(client, as_role(client, "security_admin"), "zq7s") == (["zq7secret@vibeloop.app"],) * 2

def test_who_may_change_accounts_sees_it_and_off_is_as_before(client, admin, mask):
    for h in (admin, as_role(client, "security_admin")): assert mails(client, h, "riya") == ([MAIL],) * 2
    mask(False); assert mails(client, as_role(client, "support"), "riya") == ([MAIL],) * 2
