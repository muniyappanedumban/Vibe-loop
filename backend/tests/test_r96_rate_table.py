"""R96 write-rate table (vibeloop2): every write bucket's per-person and per-IP limit is an admin key, inside a security floor/ceiling
(per person d/10..d*10, per IP d/10..d*100; reports never below the default). Defaults = the code values."""
from app import config
from app.config_resolver import BASE
from app.ratelimit import WRITE_LIMITS, ADMIN_KEYS, rate_keys, rate_range, admin_limits, limiter
from app.user_app import SETTINGS
from app.db import SessionLocal


def test_every_bucket_is_a_key_with_the_code_default_and_its_range():
    d = {s["path"]: s for s in SETTINGS}
    for b, (pu, pi, _) in WRITE_LIMITS.items():
        ku, ki = rate_keys(b); (ul, uh), (il, ih) = rate_range(b)
        assert d[ku]["default"] == pu and d[ki]["default"] == pi, b
        if b not in ADMIN_KEYS: assert (d[ku]["min"], d[ku]["max"], d[ki]["min"], d[ki]["max"]) == (ul, uh, il, ih), b
        assert ul >= 1 and il >= 1 and uh > pu and ih > pi, b       # never off (0), never only lowerable
    assert rate_range("report")[0][0] == WRITE_LIMITS["report"][0]   # reporting harm is never made harder
    assert rate_range("game_tick")[0][0] == WRITE_LIMITS["game_tick"][0]   # live games keep their tick rate


def _set(monkeypatch, bucket, v):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    lim = dict(BASE["limits"]); rate = dict(lim.get("rate") or {}); rate[bucket] = {**(rate.get(bucket) or {}), "perUser": v}; lim["rate"] = rate
    monkeypatch.setitem(BASE, "limits", lim)


def test_clamped_to_the_floor_and_ceiling(monkeypatch):
    def got(bucket, v):
        _set(monkeypatch, bucket, v)
        with SessionLocal() as db: return admin_limits(db, bucket)[0]      # a fresh session each time (no per-request config memo)
    assert got("comment", 0) == WRITE_LIMITS["comment"][0]       # 0/unset: the code value
    (lo, hi), _ = rate_range("comment")
    for v in (1, 10**9): assert lo <= got("comment", v) <= hi, v          # out of range: never past the floor/ceiling (the resolver drops it, admin_limits clamps)
    assert got("comment", lo) == lo and got("comment", hi) == hi
    assert got("comment", "junk") == WRITE_LIMITS["comment"][0]
    assert got("report", 1) == WRITE_LIMITS["report"][0]


def test_the_admin_value_is_what_a_route_enforces(client, riya, monkeypatch):
    from app import models as M
    with SessionLocal() as db: db.merge(M.Post(id="p_rate", author_id="usr_riya", kind="thought", text="rate table")); db.commit()
    floor = rate_range("comment")[0][0]; _set(monkeypatch, "comment", floor)
    try:
        codes = [client.post("/posts/p_rate/comments", headers=riya, json={"text": f"different words number {i} here"}).status_code for i in range(floor + 1)]
    finally: limiter.reset()
    assert all(c in (200, 201) for c in codes[:floor]) and codes[floor] == 429, codes
