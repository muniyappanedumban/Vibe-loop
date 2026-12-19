"""/admin/search only returns the sections the caller may read."""
import pytest
from app import models as M, perms as P
from app.db import SessionLocal
from tests.test_staff_security import staff

NEED = {"audit": "audit.read", "promos": "marketing.read", "uploads": "ops.read"}


@pytest.fixture
def seeded(client):
    with SessionLocal() as db:
        db.add(M.Audit(actor="@x", action="zqprobe.act", detail="zqprobe secret detail"))
        db.add(M.Promo(id="zqprobe_promo", title="zqprobe promo", body="b", placement="feed", active=True))
        db.add(M.MediaFile(id="zqprobefile", owner_id="usr_riya", mime="image/png", size=1, kind="image", name="zqprobe.png"))
        db.add(M.Post(id="zqopen", author_id="usr_riya", kind="thought", text="zqprobe open")); db.add(M.Post(id="zqhidden", author_id="usr_riya", kind="thought", text="zqprobe hidden", hidden=True))
        db.commit()


@pytest.mark.parametrize("role", [r for r in P.EDITABLE_ROLES if r != "custom"])
def test_every_default_role(client, seeded, role):
    h, _ = staff(client, "u1@demo.vibeloop.app", role)
    mine = P.expand_actions(set(P.DEFAULT_MATRIX[role]))
    r = client.get("/admin/search?q=zqprobe", headers=h)
    if "users.read" not in mine:
        assert r.status_code == 403; return
    d = r.json()
    for k, need in NEED.items(): assert bool(d[k]) is (need in mine), (role, k, d[k])
    want = {"zqopen"} | ({"zqhidden"} if "moderation.read" in mine else set()) if "content.read" in mine else set()
    assert {p["id"] for p in d["posts"]} == want, role
    if "audit.read" not in mine: assert "secret detail" not in r.text


def test_some_role_is_denied_each_section_or_this_proves_nothing():
    for need in (*NEED.values(), "content.read"):
        assert any("users.read" in P.expand_actions(set(g)) and need not in P.expand_actions(set(g)) for g in P.DEFAULT_MATRIX.values())


def test_owner_sees_all(client, admin, seeded):
    d = client.get("/admin/search?q=zqprobe", headers=admin).json()
    assert d["audit"] and d["promos"] and d["uploads"]



def test_admin_search_is_audited(client, admin):
    """19 Dec spec: every staff search leaves an audit row with the words searched."""
    assert client.get("/admin/search?q=zzauditprobe", headers=admin).status_code == 200
    rows = client.get("/admin/search?q=zzauditprobe", headers=admin).json()["audit"]
    assert any(r["action"] == "admin.search" and r["detail"] == "zzauditprobe" for r in rows)
