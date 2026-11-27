# Ads and promotion measurement: QA plan (PROMO-4)

For: QA, and the engineers who sign off ads and promotion measurement before live keys.
Covers: paid ads (Adworks), ad conversions and attribution (ADS-3), Promotion Centre events (our own promotions), and campaign reports (#179, **pending PR #290**).
Each check names the automated test that already covers it, or **manual** where no test exists. Run on staging (sandbox money, test mode).

## 1. What must always be true

1. **Only the server counts or charges.** An ad event counts only with a sealed delivery token from `/ads/slot`, issued for that campaign and that person. Promotion events count only for a promotion the server itself served to that person, today or yesterday, on that device.
2. **Duplicates never count twice.**
   - Ads: an impression counts once per person, campaign and hour. A click, view or completion counts once per day.
   - Promotions: every `eventId` is deduped, with at most 20 events of one type per person, promotion and day.
3. **Refused events are never charged.** With #290 they are counted as invalid traffic, by reason.
4. **Teens are never matched to conversions.** Their conversions are stored unattributed.
5. **No report singles out a person.**
   - Aggregate insights hide groups under 20 people.
   - Campaign breakdowns (#290) fold groups under 20 viewers into "other".
6. **Hush shows no ads.** `/ads/slot?place=chat_list` always returns nothing.
7. Install and lead targets are **targets, not guarantees**, and the wording says so.

## 2. Ad delivery and charging

| # | Check | How | Covered by |
|---|---|---|---|
| A1 | An event without a token, or with an expired or other person's token, is refused | Post the event with a bad token | test_adworks::test_event_needs_a_sealed_token |
| A2 | The second impression in the same hour is not counted or charged | Two impressions in a row | test_adworks::test_campaign_review_delivery_cpm_and_reporting |
| A3 | A charge equals the auction's cleared price, never the client's | Compare `cost` with the token price | test_ads_auction |
| A4 | A click without an impression is refused | Click first | test_campaign_reports (#290) |
| A5 | The session cap is applied | More impressions in one session than `maxPerSession` | manual |
| A6 | Budget and daily cap stop delivery; a cap-out completes the campaign | Small budget | test_adworks, test_ad_billing |
| A7 | Teens and adults-only targeting | A teen account gets no adults-only ad | test_adworks::test_targeting_teens_frequency_and_pause |
| A8 | Never in Hush | `place=chat_list` | test_adworks |

## 3. Conversions and attribution

Attribution is last touch per advertiser: a click within 7 days counts as **click**; otherwise an impression within 1 day counts as **view**; otherwise the conversion is unattributed.

| # | Check | How | Covered by |
|---|---|---|---|
| C1 | Server API conversion with the advertiser key; a wrong key is refused | `POST /measure/conversions` with `X-VL-Key` | test_ad_measure |
| C2 | Pixel conversion with `vlclid` is attributed to the click | Open the pixel URL with the vlclid from a click | test_ad_measure |
| C3 | Matching by email or phone hash only; raw email or phone is refused | Send a raw email | manual (hash matching is tested; raw refusal isn't) |
| C4 | A repeated `eventId` is stored once | Send it twice | test_ad_measure |
| C5 | A click 8 days ago is not attributed; an impression 2 days ago is not attributed | Move event times | manual (no window-edge test yet) |
| C6 | A teen's conversion is stored unattributed | Teen account converts | test_ad_measure |
| C7 | Invalid traffic doesn't make someone a "viewer" for matching | Viewer with only refused events converts | manual (#290 changes the query) |
| C8 | An A/B test always puts the same person in the same arm | Repeat the slot as the same person | test_ad_measure |

## 4. Promotion Centre events (our own promotions)

| # | Check | How | Covered by |
|---|---|---|---|
| P1 | The server records `serve` itself; client `serve` events are ignored | Send `type: serve` | test_promotions::test_events_count_only_for_what_was_served |
| P2 | An event for a promotion never served to that person is ignored | Fresh person posts events | test_promotions |
| P3 | An event from a device the promotion wasn't served to is ignored | Change `deviceId` | test_promotions |
| P4 | More than 20 events of one type per day are not counted | Send 25 clicks | test_promotions |
| P5 | `eventId` is deduped across batches | Resend a batch | test_promotions |
| P6 | Reach shows events, distinct accounts and distinct devices | `/admin/promotions/{id}/reach` | test_promotions |
| P7 | Kill switch: nothing served after the stop; security announcements still shown | Stop, then request slots | test_promo_center::test_kill_switch_spares_security |
| P8 | Push receipt joined to promotion reach | **Not built yet** (open PROMO-4 item) | — |

## 5. Campaign reports (#290)

| # | Check | How | Covered by |
|---|---|---|---|
| R1 | `byDay` clicks exclude views (the old bug) | View without click | test_campaign_reports |
| R2 | A completion needs a view, is counted once a day and is never charged | Complete before and after a view | test_campaign_reports |
| R3 | Invalid traffic by reason; the same refusal within an hour is stored once | Bad token ×3 | test_campaign_reports |
| R4 | Breakdowns fold groups under 20 into "other" | One viewer → "other" | test_campaign_reports |
| R5 | CSV only for the owner or admin; the admin export is audited | Another account requests the CSV | test_campaign_reports |
| R6 | Report totals match the invoice spend and the journal `revenue_ads` | Compare after a test day | manual |

## 6. Sign-off before live keys

- [ ] All automated tests above pass in CI.
- [ ] The manual checks A5, C3, C5, C7 and R6 have been done on staging, and the results are recorded in the release notes.
- [ ] One full staging day: report spend = invoice spend = journal `revenue_ads`, and the nightly reconciliation has 0 errors (see PAYMENT_RECONCILIATION.md).
- [ ] P8 (push receipts) is either built or explicitly accepted as out of scope for launch.
