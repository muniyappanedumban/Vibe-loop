# Campaign delivery and frequency rules (Vibe Reach spec §14, 28 Nov 2026)
Status: describes code on develop + the open ads stack (#290 → #309 → #311 → #384 → #313, #478). VERIFIED rows were read in code.

## Lifecycle (Adworks `routes_advertisers.py`)
draft → (submit: needs verified business + spendable ≥ budget or daily cap) → pending (review) → approved (CPM rate locked)
→ active (in window) → paused ⇄ approved/active → completed (budget spent or end passed) · rejected / changes → edit → submit
again · cancelled (stop) keeps all records · delete only for drafts that never ran (IN PR #478). Rest VERIFIED.

## Who is eligible for a slot (`eligible()`, checked every time `/ads/slot` fills)
1. Placements: Glow feed/explore/flicks/blinks (VERIFIED). Owner decision 28 Nov: Hush placements hush_inbox, hush_moods,
   hush_channels, hush_directory behind a master + per-placement admin switch, default OFF, after vibeloop6's safety sign-off;
   never in threads, calls, Vault/locked chats, payments, security, support or sign-in. MISSING (server: vibeloop3/vibeloop1)
2. In the campaign window and status active; at least one creative approved for that placement. VERIFIED
3. Viewer not under 18 for adults-only / restricted categories; teens never get personalised targeting. VERIFIED
4. Targeting: countries, interests (only interests people chose), plus #384 langs, cities, app version, IST hours;
   ZoneLock state/PIN with strict fail-closed (#309). IN PR
5. Viewer hasn't hidden the ad; not in a running A/B arm for another variant. VERIFIED
6. Marketing consent respected for promotional pushes (#306). IN PR

## Frequency and pacing (KV `ads/policy`, admin Ads Desk)
maxPerUserDay 6 · maxPerSession 3 · minSpacing 6 items between sponsored items (placed by the app) · per-campaign
`freqCapPerDay` on the bid (1–50) · daily cap per campaign (budget pacing) · monthly spend limit per business. VERIFIED

## Ranking among eligible campaigns
Second-price auction on bid × quality (`ads_auction.py`); the cleared price is sealed in the delivery token and is the
only price an event can charge. Owned-brand promotions (Promotion Centre) use their own ladder
essential > official > internal > external > commercial and never mix with paid auction slots. VERIFIED

## Charging
Only measurable events with a valid token: impression (CPM), click (CPC), view (CPV); never complete, skip, dismiss or
invalid traffic. Spend debits the prepaid wallet atomically per campaign (row lock) and stops at budget. No guaranteed reach.

## Emergency controls
Per-campaign pause/stop (advertiser + staff), Promotion Centre kill switch, Vibe Reach stop-all (IN PR #412). Read-only mode
(IN PR #464) pauses all writes including new campaigns while keeping reads.
