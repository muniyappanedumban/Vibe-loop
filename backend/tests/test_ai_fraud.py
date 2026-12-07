"""R71 fraud model: OFF = the list as before; ON = the likeliest first, never a decision; learns only from what staff decided. Odd ad clicks: OFF by default."""
import random, time
import pytest
from app import ai, ai_fraud as F, config, models as M, models_ads as A
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_risk import RiskFlag

DAY = 86_400_000


def rows(n=200, seed=7):
    """Staff confirmed the young accounts' spikes and dismissed the old ones'."""
    r = random.Random(seed); out = []
    for i in range(n):
        y = i % 2
        out.append({"source": "decision", "y": y, "x": {"kind": "earnings_spike", "severity": "medium",
                    "evidence": {"earned24h": r.randrange(200_000, 900_000), "accountAgeDays": r.uniform(0.5, 3) if y else r.uniform(60, 900), "authorId": f"u{i}"}}})
    return out


def test_learns_small_fast_and_past_the_floor():
    blob = F.train(rows()); held = rows(80, 11)
    assert len(blob) < 100_000 and b"u1" not in blob and F.score(blob, held) >= 0.7
    t = time.perf_counter()
    for r in held * 13: F.predict(blob, r["x"])
    assert (time.perf_counter() - t) * 1000 / (80 * 13) < 10
    a = F.predict(blob, held[1]["x"]); assert a["score"] > 0.5 and "the account's age" in a["why"]


def test_signs_hold_no_ids_and_survive_odd_evidence():
    s = F.signs({"kind": "k", "severity": "low", "evidence": {"payer": "u1", "between": ["a"], "ratio": 1.0, "clicks": -1, "devices": True, "sales30d": float("nan"), "campaigns": 40}})
    assert s == ["kind=k", "severity=low", "campaigns~5", "ratio~10t"]


def test_too_few_decisions_refuse_and_say_so(client, admin):
    with pytest.raises(ValueError): F.train(rows(30))
    r = client.post("/admin/ai/models/fraud/train", json={"mode": "glow"}, headers=admin)
    assert r.status_code == 409 and "20 confirmed" in r.json()["detail"]


def test_off_is_the_old_list_on_sorts_it_and_changes_no_flag(client, admin, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); now = M.now_ms()
    with SessionLocal() as db:
        for i, sev in enumerate(("high", "low", "medium")):
            db.add(RiskFlag(id=f"rf_ai{i}", kind="repeat_refunds", severity=sev, subject_type="user", subject_id="u4", evidence={"refunds30d": 3}, dedupe=f"ai{i}", at=now + i))
        db.commit()
    def ids(**q): return [x["id"] for x in client.get("/admin/risk/flags", params=q, headers=admin).json() if x["id"].startswith("rf_ai")]
    assert ids(sort="likely") == ["rf_ai2", "rf_ai1", "rf_ai0"]
    assert all("likely" not in x for x in client.get("/admin/risk/flags", headers=admin).json())
    monkeypatch.setitem(BASE["features"], "ai_fraud", True)
    assert ids(sort="likely") == ["rf_ai0", "rf_ai2", "rf_ai1"] and ids() == ["rf_ai2", "rf_ai1", "rf_ai0"]
    assert ids(sort="likely", limit=1) == ["rf_ai0"]
    assert client.get("/admin/risk/flags", headers=riya).status_code == 403
    with SessionLocal() as db:
        assert {db.get(RiskFlag, f"rf_ai{i}").status for i in range(3)} == {"open"}


def test_odd_ad_clicks_only_when_turned_on_and_once_a_day(client, admin):
    from app.routes_advertisers import day
    now = M.now_ms(); t = now - DAY     # yesterday is what it looks at
    with SessionLocal() as db:
        for i in range(3): db.add(A.Campaign(id=f"cmp_f{i}", advertiser_id="adv_f", name="x", budget=1, start_at=now - DAY, end_at=now + DAY, status="active"))
        db.add(A.Campaign(id="cmp_old", advertiser_id="adv_f", name="x", budget=1, start_at=now - 9 * DAY, end_at=now - 5 * DAY, status="completed"))
        us = ("u1", "u4", "u5")
        for u in us[1:]: db.get(M.User, u).created_at = now - DAY
        db.get(M.User, "u1").created_at = now - 400 * DAY
        for u in us: db.add(A.AdEvent(campaign_id="cmp_f0", user_id=u, kind="click", dedupe=f"f0{u}", day=day(t), at=t)); db.add(A.AdEvent(campaign_id="cmp_old", user_id=u, kind="click", dedupe=f"o{u}", day=day(t), at=t))
        for i in (1, 2): db.add(A.AdEvent(campaign_id=f"cmp_f{i}", user_id="u1", kind="click", dedupe=f"f{i}", day=day(t), at=t))
        db.commit()
    lim = {"adClicksMin": 3, "adClicksNewShare": 0.6, "adClicksPerPerson": 3}
    assert client.put("/admin/risk/settings", json=lim, headers=admin).status_code == 200
    assert "ad_clicks" not in client.post("/admin/risk/scan", headers=admin).json()["byKind"]
    client.put("/admin/risk/settings", json={"adClickCheck": True}, headers=admin)
    assert client.post("/admin/risk/scan", headers=admin).json()["byKind"]["ad_clicks"] == 2
    with SessionLocal() as db: db.query(RiskFlag).filter(RiskFlag.subject_id == "u1", RiskFlag.kind == "ad_clicks").update({"dedupe": "moved"}); db.commit()
    assert "ad_clicks" not in client.post("/admin/risk/scan", headers=admin).json()["byKind"]      # yesterday was looked at already
    got = {x["subjectId"]: x for x in client.get("/admin/risk/flags", params={"kind": "ad_clicks"}, headers=admin).json()}
    assert got["cmp_f0"]["evidence"] == {"clicks": 3, "fromNewAccounts": 2} and got["u1"]["evidence"] == {"campaigns": 3}
    assert client.post(f"/admin/risk/flags/{got['cmp_f0']['id']}/resolve", json={"action": "hold", "note": "no account here"}, headers=admin).status_code == 400
