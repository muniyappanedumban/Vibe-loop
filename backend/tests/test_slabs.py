"""§5 slab engine: every type, gap/overlap rejection, per-SKU stored slabs via draft → publish, quotes frozen,
rollback restores slabs for future quotes only, approved-range checks cover slab unit prices."""
import pytest
from app import slabs as S, price_book as PB
pytestmark = pytest.mark.usefixtures("dated")   # adult-only gates ask a known age; the seed has none on purpose


def test_types():
    c = S.compute
    assert c({"type": "flat", "amount": 900}, 7)["total"] == 900
    assert c({"type": "per_unit", "unit": 200}, 5)["total"] == 1000
    assert c({"type": "time", "unit": 9900, "per": "day"}, 3)["total"] == 29700
    tiers = [{"from": 1, "to": 10, "unit": 500}, {"from": 11, "to": 50, "unit": 400}, {"from": 51, "unit": 300}]
    assert c({"type": "graduated", "tiers": tiers}, 60)["total"] == 24000
    assert c({"type": "volume", "tiers": tiers}, 60)["total"] == 18000 and c({"type": "volume", "tiers": tiers}, 10)["total"] == 5000
    p = c({"type": "pct_cap", "bps": 500, "min": 100, "cap": 5000}, 200000)
    assert p["total"] == 5000 and p["lines"][0]["capped"]
    assert c({"type": "pct_cap", "bps": 500, "min": 100, "cap": 5000}, 1000)["total"] == 100
    pk = {"type": "package", "packs": [{"qty": 10, "amount": 900}, {"qty": 50, "amount": 4000}]}
    assert c(pk, 50)["total"] == 4000
    with pytest.raises(S.SlabError): c(pk, 11)
    fr = c({"type": "free", "free": 3, "then": {"type": "per_unit", "unit": 100}}, 5)
    assert fr["total"] == 200 and fr["lines"][0]["amount"] == 0


@pytest.mark.parametrize("bad", [
    {"type": "graduated", "tiers": [{"from": 1, "to": 10, "unit": 5}, {"from": 12, "unit": 4}]},
    {"type": "graduated", "tiers": [{"from": 1, "to": 10, "unit": 5}, {"from": 10, "unit": 4}]},
    {"type": "graduated", "tiers": [{"from": 1, "unit": 5}, {"from": 2, "unit": 4}]},
    {"type": "per_unit", "unit": -1}, {"type": "per_unit", "unit": 1.5}, {"type": "nope"},
    {"type": "pct_cap", "bps": 20000, "cap": 1}, {"type": "pct_cap", "bps": 100, "min": 10, "cap": 5},
    {"type": "package", "packs": [{"qty": 1, "amount": 1}, {"qty": 1, "amount": 2}]},
    {"type": "free", "free": 1, "then": {"type": "flat", "amount": 1}},
    {"type": "time", "unit": 1, "per": "year"}])
def test_rejected(bad):
    with pytest.raises(S.SlabError): S.validate(bad)


def test_stored_slab_publish_quote_rollback(client, admin, riya):
    code = "jobs.freelance_requirement_posting"
    tiers = [{"from": 1, "to": 2, "unit": 500}, {"from": 3, "unit": 400}]
    # unit price outside the approved ₹1–₹9 range is refused even inside a slab
    assert client.put(f"/admin/prices/{code}", json={"slab": {"type": "per_unit", "unit": 1500}}, headers=admin).status_code == 409
    assert client.put(f"/admin/prices/{code}", json={"slab": {"type": "graduated", "tiers": [{"from": 2, "unit": 5}]}}, headers=admin).status_code == 400
    assert client.put(f"/admin/prices/{code}", json={"slab": {"type": "graduated", "tiers": tiers}}, headers=admin).status_code == 200
    sim = client.post("/admin/prices/simulate", json={"code": code, "qty": 4}, headers=admin).json()
    assert sim["total"] == 1800  # draft preview
    q0 = client.post("/pricing/quote", headers=riya, json={"items": [{"code": code, "qty": 4}]}).json()
    assert q0["total"] == 2000  # not live yet: ₹5 × 4
    from tests.test_price_book import second
    v = second(client, client.post("/admin/prices/publish", json={"note": "slab"}, headers=admin))["version"]
    q1 = client.post("/pricing/quote", headers=riya, json={"items": [{"code": code, "qty": 4}]}).json()
    assert q1["total"] == 1800 and q1["lines"][0]["slab"]["type"] == "graduated"
    second(client, client.post("/admin/prices/rollback", json={"version": v - 1}, headers=admin))
    assert client.post("/pricing/quote", headers=riya, json={"items": [{"code": code, "qty": 4}]}).json()["total"] == 2000
    # the accepted quote keeps its own frozen lines
    from app.db import SessionLocal
    db = SessionLocal(); row = db.get(PB.ServiceQuote, q1["id"])
    assert row.total == 1800 and row.lines[0]["amount"] == 1800 and row.lines[0]["slab"]["type"] == "graduated"
    db.close()
