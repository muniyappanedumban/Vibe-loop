# Promotion Centre · app ↔ server contract

Agreed by vibeloop2 (app) and vibeloop3 (server) on 27 Nov 2026, following the gap map in #213.
Owner decisions, as relayed by vibeloop2:
- (a) **Hush stays ad-free.** No promos or ads on any Hush surface; official announcements are allowed there.
- (b) **Non-skippable ads** are behind `promotions.nonSkippable`, which is off by default. When on: at most 6 s, at most 2 per account per day (enforced by the server), and never during calls, sign-in, payments or security screens.

The app treats a missing endpoint as "show nothing".

## 1. Announcements: display rules and acknowledgement
`GET /announcements/pending?trigger=launch|login|switch|home&deviceId=<install UUID>` returns a list of:
`{id, version, title, body, media?, cta?{label, deepLink}, priority: security|essential|official, requireAck, display: modal|banner, once: account|device|always, expiresAt?}`

`POST /announcements/{id}/ack {version, deviceId, action: ack|dismiss|cta}` is idempotent per (id, version, account, device). It returns `{ok, counted}`.

The server applies audience, ZoneLock, the kill switch, once-rules and acks. The kill switch and user preferences never filter `security` items. Hush allows announcements only.

Rules the server enforces:
- A `banner` never has `requireAck`; anything that must be acknowledged is a `modal`.
- An ack is counted only for an active announcement the person is in the audience of. Acks are rate limited: on HTTP 429 the app drops the request and does not retry in a loop.
- Location: a country or state list reaches the people in it. People whose country or state is unknown still get it, unless staff made the rule strict; then an unknown location is never shown.
- Every edit by staff (rules or text) is a new `version`, so it is shown, and acknowledged, again.

## 2. Promotions
`GET /promos/slot?surface=feed|explore|flicks|blinks|web&state=&pin=&deviceId=` returns:
`{item?: {id, version, brand{id,name,logo,verified}, label, labelText, format, media, cta, skippable, skipAfterSec, maxSec, priority}, reason}`

`POST /promos/events {events:[{eventId, promoId, version, type: serve|render|view2s|click|skip|hide|report|complete|close, at, deviceId}]}`. `eventId` is the dedupe key.

Rules:
- Never in Hush.
- Teens never get adults-only promos, and the app never shows them full-screen promos.

## 3. In-app messages
`GET /inapp/messages?screen=<route>&module=glow|hush&deviceId=` returns a list of:
`{id, version, kind: toast_top|toast_bottom|banner|card|popup|fullscreen, text, title?, colors?{fg,bg}, icon?, brandId?, cta?, durationSec, dismissible, priority}`

Events go through `/promos/events` (types render, click, dismiss). Hush gets non-commercial kinds only.

## 4. Kill switch and format switches
`/app-config.promotions = {enabled, killedAt?, nonSkippable, maxNonSkipSec, formats:{<format>: bool}}`

When promotions are off (`enabled: false`) or stopped (`killedAt` set), the app hides every promo and ad surface at once and still shows `security` announcements. The server does the same on its side: no promotion, no in-app message, no business ad from `/ads/slot`, no "From VibeLoop" promo from `/promos`, and no Spark Boost is applied or charged.

`formats` keys are formats that exist, and one that is off is never served:
- Promotion Centre: `image`, `video`, `banner`, `card`, `text`, `fullscreen`, `toast` (covers `toast_top` and `toast_bottom`), `popup`.
- Business ads: `image`, `video`, `carousel`, `blink`, `flick`, `click_to_chat`, `lead_form`.

## 5. ZoneLock
- The app sends `state` / `pin` only when the user set them or granted location.
- Strict-mode items are never served without a matching location.
