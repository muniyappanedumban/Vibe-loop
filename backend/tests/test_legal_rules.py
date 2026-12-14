"""Owner decision 39: the six legal items as admin settings and the legal approval register, behind legalRules (OFF)."""
import pathlib, re
from app.config_resolver import BASE
from app.feature_registry import META
from app import legal_rules as L
from app.db import SessionLocal
from tests.conftest import login

APP = pathlib.Path(__file__).resolve().parents[1] / "app"


def _admin(client): return login(client, "admin@vibeloop.app")


def _on(client, admin_h):
    r = client.put("/admin/config/base", headers=admin_h, json={"features": {"legalRules": True}}); assert r.status_code == 200, r.text


def test_off_by_default_and_registered():
    assert BASE["features"]["legalRules"] is False and META["legalRules"][2] == "protected"
    assert "from . import legal_rules" in (APP / "main.py").read_text()


def test_rules_read_while_off_and_writes_refused(client):
    admin_h = _admin(client)
    r = client.get("/admin/legal/rules", headers=admin_h).json()
    assert r["on"] is False and all(r["rules"].values()) and set(r["rules"]) == set(L.RULES)
    assert client.put("/admin/legal/rules", json={"rules": {"keepPurchased": False}, "reason": "x" * 12}, headers=admin_h).json()["detail"] == {"feature": "legalRules"}
    assert client.post("/admin/legal/approvals", json={"item": "rji", "decision": "approved", "counsel": "Adv. K"}, headers=admin_h).status_code == 403


def test_turning_a_rule_off_needs_a_reason_and_register_is_append_only(client):
    admin_h = _admin(client)
    _on(client, admin_h)
    assert client.put("/admin/legal/rules", json={"rules": {"noAdultContent": False}}, headers=admin_h).status_code == 422
    assert client.put("/admin/legal/rules", json={"rules": {"bogus": True}}, headers=admin_h).status_code == 422
    r = client.put("/admin/legal/rules", json={"rules": {"keepPurchased": False}, "reason": "counsel advice 12 Dec"}, headers=admin_h)
    assert r.status_code == 200 and r.json()["rules"]["keepPurchased"] is False
    for d in ("pending", "approved"):
        assert client.post("/admin/legal/approvals", json={"item": "rjiMatchedAudience", "decision": d, "counsel": "Adv. K"}, headers=admin_h).status_code == 200
    reg = client.get("/admin/legal/approvals", headers=admin_h).json()
    assert [e["decision"] for e in reg] == ["approved", "pending"] and _approved()
    assert client.get("/admin/compliance/overview", headers=admin_h).json()["legalRules"]["on"] is True


def test_no_price_by_sensitive_trait(client):
    admin_h = _admin(client)
    _on(client, admin_h)
    r = client.put("/admin/slabs", json=[{"key": "religionDiscount", "minFollowers": 0}], headers=admin_h)
    assert r.status_code == 422 and r.json()["detail"]["rule"] == "noTraitPricing"


def test_no_card_number_columns_anywhere():
    """L1447: no table stores a card number or CVV (hosted payment page only)."""
    bad = re.compile(r"mapped_column|Column")
    hits = [f"{p.name}:{l.strip()[:80]}" for p in APP.glob("models*.py") for l in p.read_text().splitlines()
            if bad.search(l) and re.search(r"\b(card_?number|card_?no|cvv|cvc|pan_number)\b", l, re.I)]
    assert hits == []


def _approved():
    with SessionLocal() as db: return L.approved(db, "rjiMatchedAudience")


def test_admin_billing_and_content_areas_open_real_pages():
    """Owner decision 33: each M068/M069 area names an admin page that exists (no second copy)."""
    from app.catalog10k import AREA_PAGE, modules
    app = (APP.parents[1] / "admin" / "src" / "App.tsx").read_text()
    pages = set(re.findall(r"^\s*\['([a-z0-9]+)',\s*'", app[app.index("export const PAGES = ["):], re.M))
    names = {a["key"] for m in modules() if m["key"] in ("M068", "M069") for a in m["areas"]}
    assert set(AREA_PAGE) == names and set(AREA_PAGE.values()) <= pages
