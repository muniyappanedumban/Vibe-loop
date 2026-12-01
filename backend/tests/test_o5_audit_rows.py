"""Security O5 (dynamic audit rows): each critical admin action, really carried out through its route, leaves an audit row naming the
staff member who did it, written in the same request. (The static walk proves every admin write CALLS audit(); this proves the row lands.)"""
import pytest
from sqlalchemy import func, select
from app import models as M
from app.db import SessionLocal

ACTIONS = [   # (what, method, path, body)
    ("feature switch", "put", "/admin/kv/flag/o5_probe", {"on": False}),
    ("kill switch on", "put", "/admin/kv/kill/chat", {"on": True}),
    ("money settings", "put", "/admin/money/settings", {"money": True}),
    ("provider keys", "put", "/admin/integrations", {"razorpay": {"mode": "test", "keyId": "rzp_test_o5", "keySecret": "o5secretvalue"}}),
    ("approval settings", "put", "/admin/approvals/settings", {"expiryHours": 48}),
    ("ads policy", "put", "/admin/ads/policy", {"maxPerUserDay": 5}),
    ("sign out everywhere", "post", "/admin/users/usr_riya/sessions/revoke", None),
    ("2FA reset", "post", "/admin/users/usr_riya/2fa-reset", {"reason": "locked out, checked by phone"}),
]

def rows():
    with SessionLocal() as db: return db.scalar(select(func.count()).select_from(M.Audit))
def last():
    with SessionLocal() as db: return db.scalars(select(M.Audit).order_by(M.Audit.id.desc()).limit(1)).one()

@pytest.mark.parametrize("what,method,path,body", ACTIONS, ids=[a[0] for a in ACTIONS])
def test_a_critical_action_leaves_its_audit_row(client, admin, what, method, path, body):
    n = rows(); r = getattr(client, method)(path, headers=admin, **({"json": body} if body is not None else {}))
    assert r.status_code == 200, (what, r.status_code, r.text[:200])
    assert rows() > n, f"{what}: done, but no audit row"
    a = last(); assert a.actor == "@vibeloop.staff", a.actor          # the signed-in owner who did it
    assert "o5secretvalue" not in (a.detail or ""), "a secret was written into the audit log"
