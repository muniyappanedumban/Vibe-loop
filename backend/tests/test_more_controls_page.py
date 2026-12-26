"""The admin page "More controls" (admin/src/pages/MoreControls.tsx): each address it reads answers staff, never a person, and takes the body the page sends."""
import time
import pytest

READS = {"/admin/shop/loyalty": ("on", "per100", "cap", "days", "worth"), "/admin/shop-brands": ("on", "kinds", "items", "note"), "/admin/adpools": ("on", "products", "houseCampaigns"),
         "/admin/features/where-events": ("events", "version", "pending"), "/admin/rji/connectors": ("services", "note"), "/admin/rji/own-computer": ("minutesPerTask", "tasksPerDay", "who", "note"),
         "/admin/search/meaning": ("ready",), "/admin/addons/b16/night-questions": ("builtIn", "custom"), "/admin/site-reports": ("reports",),
         "/admin/pulse/churn": ("activeBefore", "churned", "churnRate"), "/admin/pulse/arpu": ("months", "note"), "/admin/money/order-history/unexpected": ("items",)}
WHY = "Checked by the owner"


@pytest.mark.parametrize("path", READS)
def test_reads(client, admin, riya, path):
    assert client.get(path, headers=riya).status_code in (403, 404)
    r = client.get(path, headers=admin); assert r.status_code == 200, r.text
    assert not [k for k in READS[path] if k not in r.json()]


def _ok(r): assert r.status_code in (200, 201, 202), r.text; return r.json()


def test_writes(client, admin):
    _ok(client.put("/admin/shop/loyalty", headers=admin, json={"on": False, "per100": 2, "cap": 500, "days": 365, "worth": 100}))
    q = "What made you smile today?"; _ok(client.post("/admin/addons/b16/night-questions", headers=admin, json={"text": q}))
    row = next(x for x in client.get("/admin/addons/b16/night-questions", headers=admin).json()["custom"] if x["text"] == q); _ok(client.delete(f"/admin/addons/b16/night-questions/{row['id']}", headers=admin))
    own = client.get("/admin/rji/own-computer", headers=admin).json(); _ok(client.put("/admin/rji/own-computer", headers=admin, json={k: own[k] for k in ("minutesPerTask", "tasksPerDay", "who")}))
    _ok(client.put("/admin/rji/connectors", headers=admin, json={"service": "github", "clientId": "abc"})); s = client.get("/admin/rji/connectors", headers=admin); assert "secret" not in [k for x in s.json()["services"] for k in x]
    _ok(client.put("/admin/rji/connectors", headers=admin, json={"service": "github", "clientId": ""}))
    v = client.get("/admin/features/where-events", headers=admin).json()["version"]
    b = {"name": "Flood in the state", "keys": ["shopBrands"], "endsAt": int(time.time() * 1000) + 3_600_000, "place": {"state": {"TN": "off"}}, "reason": WHY, "version": v}
    r = client.put("/admin/features/where-events", headers=admin, json=b); assert r.status_code in (200, 202), r.text
    assert client.get("/admin/gst/gstr1?month=2026-11", headers=admin).status_code == 200


def test_steps(client, admin, monkeypatch):
    from app import approval_flows as F, realtime
    assert client.get("/admin/approvals/flows", headers=admin).status_code == 404      # answers only while its switch is on
    old = realtime.feature; monkeypatch.setattr(realtime, "feature", lambda db, u, k, side=None: True if k in (F.KEY, "adCoupons") else old(db, u, k))
    q = client.get("/admin/approvals/flows", headers=admin).json(); a = q["actions"][0]
    assert _ok(client.put("/admin/approvals/flows", headers=admin, json={"steps": {a: ["finance.write"]}})) is not None; _ok(client.put("/admin/approvals/flows", headers=admin, json={"steps": q["steps"]}))
    now = int(time.time() * 1000); r = client.post("/admin/money/ad-coupons", headers=admin, json={"code": "PAGE26", "amount": 5000, "max": 3, "startAt": now, "endAt": now + 86_400_000, "verifiedOnly": True, "reason": WHY})
    assert r.status_code == 202, r.text      # always a second person
    assert client.get("/admin/money/ad-coupons", headers=admin).json() == []
