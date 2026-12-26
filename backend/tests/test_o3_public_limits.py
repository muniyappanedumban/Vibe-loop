"""Security O3: the six public routes that had no rate limit refuse past their per-IP limit with 429 + Retry-After. Limits are shrunk
to 2 here; the real ones (ratelimit.IP_LIMITS) are generous because many people share one IP."""
import pytest
from app import ratelimit as RL

CALLS = [("partner_feed", "post", "/partner-api/compare/feed", {"items": []}),      # R143 (vibeloop8)
         ("help_search", "get", "/support/help/search?q=pay", None),
         ("trust_catalogue", "get", "/trust/seals/catalogue", None),   # R123 (vibeloop8), CE 4 Dec
         ("theme_preview", "get", "/themes/ABCDEF", None),   # R114 Appearance (92bc8640f), CE 4 Dec
         ("passkey", "post", "/auth/passkey/begin", None),   # passkeys (vibeloop2)
         ("promo_link", "get", "/l/00000000", None),   # short links (vibeloop2)
         ("geo", "get", "/geo/pin/636701", None),
         ("geo", "get", "/geo/zones-of?state=TN", None),
         ("measure", "post", "/measure/conversions", {"events": []}),
         ("measure", "get", "/measure/px.gif?p=x&e=view&eid=e1", None),
         ("sandbox_pay", "get", "/sandbox/pay/ord_x?t=bad", None),
         ("sandbox_pay", "post", "/sandbox/pay/ord_x?t=bad", None),
         ("cert_verify", "get", "/certificates/VL-INT-0000000000000000", None),      # R78 internship certificate check (vibeloop2)
         ("public_legal", "get", "/public/legal", None),
         ("own_events", "post", "/own-apps/events/other", {}),      # signed messages of our own apps (own_apps.py)
         ("web_promo", "get", "/public/promos/web", None),      # Campaign Mirror on the public site (vibeloop4)
         ("story3d_guest", "post", "/_site/invitation/none/reply", None),      # an answer to a 3D invitation (vibeloop3)
         ("story3d_guest", "post", "/_site/invitation/none/report", None),
         ("site_visit", "post", "/public/site/visit", {"site": "landing", "page": "/"}),      # website page-open counter (vibeloop5)
         ("track_link", "get", "/t/no-such-link", None),      # shared order/ride tracking page (vibeloop10)
         ("track_link", "post", "/t/no-such-link", {"password": ""}),
         ("site_form", "post", "/_site/s/no-such-site/form", {"name": "A", "contact": "a@b.in", "message": "Hello there"}),      # LoopVib Sites contact form (vibeloop9)
         ("public_festival", "get", "/public/festival", None),      # the day's line on the website's home page (LoopVib15, 26 Dec)
         ("help_vote", "post", "/public/help/ask/vote", {"slug": "pay", "helpful": True})]      # Ask LoopVib was-this-helpful (vibeloop8 fold)      # R111a registered business name (vibeloop3; CE 2 Dec: new public bucket)

@pytest.mark.parametrize("bucket,method,url,body", CALLS, ids=[c[2].split("?")[0] for c in CALLS])
def test_a_public_route_refuses_past_its_limit(client, monkeypatch, bucket, method, url, body):
    monkeypatch.setitem(RL.IP_LIMITS, bucket, (2, 60))
    from app.config_resolver import BASE
    for k in ("adsManager", "adworks.measure"): monkeypatch.setitem(BASE["features"], k, True)      # OFF, the measuring routes answer 403 before any limit
    call = lambda: getattr(client, method)(url, **({"json": body} if body is not None else {}))   # noqa: E731
    first = [call().status_code for _ in range(2)]
    assert 429 not in first, first                      # within the limit: whatever the route itself answers
    r = call(); assert r.status_code == 429 and int(r.headers["retry-after"]) > 0, (r.status_code, r.text[:200])

def test_every_bucket_is_used_and_generous():
    assert {c[0] for c in CALLS} == set(RL.IP_LIMITS)
    assert all(n >= 30 for n, _ in RL.IP_LIMITS.values())
