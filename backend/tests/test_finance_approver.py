"""finance_approver may decide, nothing else: finance.approve on the deciding routes, never finance.write."""
import pytest
from fastapi.routing import APIRoute
from app import models as M, perms as P
from app.db import SessionLocal
from app.main import app
from tests.conftest import login

DECIDE = {("POST", "/admin/approvals/requests/{rid}/approve"), ("POST", "/admin/approvals/requests/{rid}/reject"),
          ("POST", "/admin/money/refund-requests/{tid}/reject"),   # approving one also creates the refund and sets its amount: finance.write
          ("POST", "/admin/payouts/{pid}/decide"), ("POST", "/admin/approvals")}   # the last mints the payout token; see the two tests below
DECIDERS = {"super_admin", "finance_admin", "finance_approver"}      # of the default roles; the owner passes every check
ROLES = sorted(P.DEFAULT_MATRIX)


def keys(dep):
    for d in dep.dependencies:
        if getattr(d.call, "__qualname__", "") == "perm.<locals>.dep": yield d.call.__closure__[d.call.__code__.co_freevars.index("key")].cell_contents
        yield from keys(d)


def routes(rs=None):
    for r in app.routes if rs is None else rs:
        if isinstance(r, APIRoute): yield r
        elif getattr(r, "original_router", None): yield from routes(r.original_router.routes)
        elif getattr(r, "routes", None): yield from routes(r.routes)


def needs(): return {(m, r.path): [k for k in keys(r.dependant) if k] for r in routes() for m in r.methods or ()}


def test_exactly_these_routes_need_approve_only():
    n = needs(); assert len(n) > 1000 and {r for r, k in n.items() if "finance.approve" in k} == DECIDE
    assert all(n[r] == ["finance.approve"] for r in DECIDE)


@pytest.mark.parametrize("role", ROLES)
def test_every_default_role(role):
    g = P.expand_actions(set(P.DEFAULT_MATRIX[role]) & P.ALL); assert ("finance.approve" in g) == (role in DECIDERS)


def test_the_approver_cannot_change_money_any_other_way():
    g = P.expand_actions(set(P.DEFAULT_MATRIX["finance_approver"]) & P.ALL)
    assert not g & {"finance.write", "finance.delete", "finance.export"}


def test_all_other_money_changes_still_need_finance_write():
    for (m, path), k in needs().items():
        if m not in ("GET", "HEAD") and any(x.split(".")[0] == "finance" for x in k) and (m, path) not in DECIDE: assert set(k) & {"finance", "finance.write"}, (m, path, k)


CALLS = [("/admin/approvals/requests/none/approve", {"note": "ok then"}), ("/admin/approvals/requests/none/reject", {"note": "no thanks"}),
         ("/admin/money/refund-requests/none/reject", {"reason": "no thanks"}),
         ("/admin/payouts/none/decide", {"decision": "approved", "approvalToken": "x"})]


@pytest.mark.parametrize("role", ROLES)
def test_over_http(client, role):
    with SessionLocal() as db: db.get(M.User, "u1").role = role; db.commit()
    h = login(client, "u1@demo.vibeloop.app")
    for path, body in CALLS:
        r = client.post(path, headers=h, json=body); refused = r.status_code == 403 and "Requires permission" in r.text
        assert refused == (role not in DECIDERS), (role, path, r.status_code, r.text[:120])
    if role == "finance_approver":
        assert client.post("/admin/money/refund-requests/none/approve", headers=h, json={}).status_code == 403
        assert client.put("/admin/approvals/settings", headers=h, json={"enabled": False}).status_code == 403


def as_role(client, role):
    with SessionLocal() as db: db.get(M.User, "u1").role = role; db.commit()
    return login(client, "u1@demo.vibeloop.app")


@pytest.mark.parametrize("role", ["finance_approver", "finance_admin"])
def test_a_payout_can_be_decided_start_to_finish(client, role):
    with SessionLocal() as db: db.add(M.Payout(id="po_t", creator_id="usr_riya", amount=100, status="pending_review")); db.commit()
    h = as_role(client, role)
    t = client.post("/admin/approvals", headers=h, json={"action": "payout", "payload": "decide:po_t:approved"}); assert t.status_code == 200, t.text
    r = client.post("/admin/payouts/po_t/decide", headers=h, json={"decision": "approved", "approvalToken": t.json()["token"]}); assert r.status_code == 200, r.text


@pytest.mark.parametrize("action,payload", [("payout", "send:po_t"), ("payout", ""), ("refund", "decide:po_t:approved")])
def test_the_approver_gets_no_other_token(client, action, payload):
    r = client.post("/admin/approvals", headers=as_role(client, "finance_approver"), json={"action": action, "payload": payload})
    assert r.status_code in (403, 422), r.text
