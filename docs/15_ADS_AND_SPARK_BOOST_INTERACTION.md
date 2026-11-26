# 15 · Ads and organic content (Boosts, Blinks/Sparks, feed)

How paid ads, admin "Boosts" and organic content share the screen, from the real code. In the code, **Spark** means a Blink (story). **Boost** means an admin-created sponsored card (`routes_ads.py`).

There is no separate "Spark Boost" product (paying to boost your own Blink). Creators who want reach run a business campaign that sponsors one of their posts (`sponsored_post`, or `profile_promotion` for the profile). This is listed as a gap at the end.

**Code:**
- `routes_ads.py`: the `/ads/slot` entry point and admin Boosts.
- `routes_advertisers.py` (Adworks): campaigns, delivery and events.
- `ads_auction.py` (ADS-1): the auction.
- `routes_ad_creatives.py` (ADS-2, #89): ad formats.
- `routes_ad_measure.py` (ADS-3, #92): measurement and tests.
- `routes_ad_billing.py` (ADS-4, #81): billing.
- Organic ranking lives in `routes_feed.py` and `routes_ranking.py`.

## 1. One slot API, two sources

The client asks `GET /ads/slot?place=feed|explore|flicks|blinks`. The server answers in this order:

1. **Paid business campaigns**, chosen by `campaign_for_slot` (the auction below). If one wins, it is returned with a sealed price token.
2. Otherwise, **admin Boosts**. These appear only if the viewer's creator slab (follower tier) has Boosts enabled for this placement. One active Boost is picked at random.
3. Otherwise, `{"ad": null}`.

`place=chat_list` always returns null. **Hush, calls and Vault never show ads.** That rule lives in the server (`PLACEMENTS` excludes them), not only in the client.

## 2. How ads sit between organic items

**Ranking is separate.** The organic ranking (For You: engagement with time decay, plus a boost for people you follow and friends) never sees ads, and ads never change organic ranking. A sponsored item is *inserted* by the client.

**Spacing.** The slot response carries the admin policy (KV `ads/policy`):
- `frequency` is `minSpacing`: one sponsored item every N organic items (6 by default);
- `maxPerSession`: 3 by default;
- `maxPerUserDay`: 6 by default, enforced on the server from impressions.

**Labels.** Every ad carries `label: "Sponsored"` and the sponsor's name. The client must show both.

**Placements and formats** (ADS-2):

| Placement | Shown | Formats allowed |
|---|---|---|
| feed / explore | in the scroll | image, video ≤60 s, carousel 2–10, click-to-chat, lead form, legacy sponsored post |
| flicks | between short videos | video, Flick (5–60 s) |
| blinks | between Blinks (stories) | Blink ad (≤15 s photo/video) |

A campaign that has creatives serves only an **approved** creative that fits the placement. Legacy campaigns serve their sponsored post.

## 3. Auction (ADS-1)

For each campaign that is eligible for this viewer and placement:

**Eligibility checks:**
- status is active, the time window is open, and the placement is booked;
- country targeting matches;
- adults-only and restricted categories are never shown to teens;
- interest targeting applies only when personalization is on;
- there are funds: wallet + credit line, within the monthly spend limit (#81);
- a creative fits the slot (#89);
- the viewer is in this campaign's arm of a running A/B test (#92).

**Ranking:**
- **eCPM:** `cpm = maxBid`, `cpc = maxBid × pCTR × 1000`, `cpv = maxBid × pView × 1000`. pCTR and pView are smoothed with a Bayesian prior (`ctrPrior` 1%, `viewPrior` 30%, weight 200 impressions).
- **Quality score** (0.2–2.0): `0.6 + relevance + 0.8 × engagement − 0.1 × reports`.
  - Relevance is 0.3 when the viewer's chosen interests overlap the targeting, 0.15 when the campaign is untargeted, and 0 when there is no overlap.
  - When personalization is off (always the case for teens), relevance is a flat 0.15 for everyone.
- **Rank** = eCPM × quality. The floor is `floorCpm`, ₹50 per 1,000 by default. A campaign is skipped when it is over its frequency cap (3 per day by default) or pacing ahead of the day (even pacing allows 10% plus one impression of slack).
- **Price:** the winner pays a **second price**, just enough to keep its rank above the runner-up, or the floor if there is no runner-up. It is never more than its own bid, and it is converted back to the billing unit. The price is sealed in an HMAC token, and `POST /ads/campaigns/{id}/event` charges exactly that price: CPM on impression, CPC on click, CPV on a view of 2 s or more.

`GET /admin/ads/auction/preview?userId&place` (moderation) explains, for a viewer, who competes and why the winner wins. Nothing is charged.

## 4. Money (see doc 16)

- A top-up is a liability (`advertiser_wallet`). Each charged event moves its cost to `revenue_ads`, and a refund for invalid traffic reverses it.
- A monthly tax invoice moves the GST part to `tax_payable` (#81).
- Running out of funds or hitting the spend limit pauses delivery for that campaign without completing it. Delivery resumes after a top-up or at the start of the next month.

## 5. Privacy

- No targeting on messages, moods, health, contacts or any Hush content.
- Teens:
  - never get interest targeting, adults-only ads or lead forms;
  - never get click ids;
  - are never matched to conversions.
- Users can turn personalized ads off (`/me/ad-preferences`).
- Measurement (#92) reports aggregate data only, and hides groups under 20 people.
- The public **Ad Library** (`/ads/library`) shows every ad from the last 90 days with spend and impression *ranges*.

## 6. Gaps

- **Spark Boost** (a creator paying to promote their own Blink straight from the Blink viewer) is not built. Today a creator would need a business account and a campaign with a Blink-format creative. A one-tap "Boost this Blink" flow could create that campaign for them.
- Admin Boosts don't use the auction or billing. They are house ads with random rotation.
- There is no server-side check that the client really placed one ad per `minSpacing` organic items. The daily and session caps are enforced on the server.
