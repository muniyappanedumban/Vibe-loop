# 21 · Realtime, notifications and calls

Status as of 26 Nov 2026, develop @ c8b5174. Covers the WebSocket gateway, presence, notice grouping, push, 1:1 and
group calls, and the app clients. The wire contract (flags, frames, payloads) is in
[`API_V6_REALTIME_PARITY.md`](API_V6_REALTIME_PARITY.md); this doc does not repeat it. Status words as in
`docs/18_MAPS_LOCATION_PRIVACY.md`.

## 1. What exists

| Capability | Code | Admin control | Status |
|---|---|---|---|
| WebSocket gateway `/ws` | `backend/app/realtime.py` | `features.realtime` | IMPLEMENTED_NOT_VERIFIED. WS connect was load-tested on staging (`docs/SCALING.md` §2b) |
| Redis fan-out across processes | `realtime.py` (channel `vl:rt`) | `REDIS_URL` (set on staging, `deploy/staging/docker-compose.yml`) | IMPLEMENTED_NOT_VERIFIED |
| Presence / last seen | `realtime.py` (`vl:on:{uid}`, 90 s TTL) | ghost mode, `last_seen_visible` | IMPLEMENTED_NOT_VERIFIED |
| Typing relay | `realtime.handle` | `features.typing`, Hush `typingVisible` | IMPLEMENTED_NOT_VERIFIED |
| Read / delivered receipts | `realtime.handle` → `backend/app/receipts.py` | `features.readReceipts` | IMPLEMENTED_NOT_VERIFIED |
| Notice grouping ("Quiet Stack") | `backend/app/notice_grouping.py` | `features.noticeGrouping`, `limits.noticeGroupWindowMin` | IMPLEMENTED_NOT_VERIFIED (`backend/tests/test_notice_dedup.py`) |
| Push via Expo | `backend/app/push.py` | `features.push` | BLOCKED_EXTERNAL: app builds need EAS/Firebase push credentials (`mobile/src/lib/push.ts`); whether staging builds have them is UNKNOWN |
| Push via FCM directly | `push.py` | — | MISSING: FCM tokens are stored, sends are logged as `skipped` |
| 1:1 voice/video calls | `backend/app/calls.py` | `features.calls`, `defaults.hush.callTypes`, Hush `whoCanCall` | IMPLEMENTED_NOT_VERIFIED (`backend/tests/test_calls_v2.py`) |
| TURN relay | coturn in `deploy/staging/docker-compose.yml`, `deploy/staging/turnserver.conf`; credentials in `calls.ice_servers` | Plugs → `turn` | IMPLEMENTED_NOT_VERIFIED; calls/TURN not load-tested (`docs/SCALING.md` §2b) |
| Group calls (mesh) | `backend/app/group_calls.py` | `features.groupCalls`, `limits.groupCallMax` | IMPLEMENTED_NOT_VERIFIED (`backend/tests/test_group_calls.py`) |
| SFU for bigger calls | — | — | BLOCKED_EXTERNAL (needs its own server ports; `group_calls.py` docstring) |
| Watch party frames | `routes_signature.handle_party` | — | IMPLEMENTED_NOT_VERIFIED (not reviewed for this doc) |

## 2. WebSocket gateway

From `backend/app/realtime.py`:

- **Auth.** `GET /ws?token=<access JWT>`. The token is decoded, and the user's `token_version` must match. Bad token →
  close code **4401**; suspended user or `features.realtime` off → **4403**. The socket is accepted first, then closed
  with the code.
- **Limits.** Frames up to 64 KB (`MAX_FRAME`), 30 frames per second (`FRAMES_PER_SEC`; excess → `error` `slow_down`).
  Non-JSON or missing `type` → `error` `bad_frame`.
- **Fan-out.** `publish(user_ids, event)` works from sync handlers and async code. With `REDIS_URL`, events go to Redis
  channel `vl:rt` and each process delivers to its own sockets (one subscriber thread per process). If Redis publish
  fails, delivery falls back to local sockets only. Without Redis, only the local process delivers.
- **Presence.** Per user a Redis hash `vl:on:{uid}` of node → heartbeat time, TTL 90 s. "Offline" is announced only
  when no process still holds a socket. Ghost users do not announce presence or typing. Presence goes to
  `presence_targets(uid)`.
- **Notices.** A SQLAlchemy hook collects new `Notice` rows per session and publishes `notice.new` after commit.
- **Admin.** `GET /admin/realtime` (`ops`): counts for this process only, by event type, with Redis on/off and node id.

### Frames the server accepts (client → server)

`ping`, `typing`, `read`, `delivered`, `call.*` (handed to `calls.handle`), `party.*` (handed to
`routes_signature.handle_party`). Anything else → `error` `unknown`.

### Event types found in server code (server → client)

Found by searching `backend/app` for `"type": "…"` literals:

| Area | Events |
|---|---|
| Session | `hello`, `pong`, `error` |
| Presence and chat | `presence`, `typing`, `receipt`, `conv.updated`, `message.screenshot` |
| Notices | `notice.new`, `notice.update` |
| 1:1 calls | `call.invite`, `call.ringing`, `call.answer`, `call.reject`, `call.ice`, `call.end`, `call.state` |
| Group calls | `call.group.ring`, `call.group.state`, `call.group.joined`, `call.group.left`, `call.group.signal`, `call.group.status`, `call.group.ended`, `call.group.exists` |
| Watch party | `party.start`, `party.sync`, `party.react`, `party.end` |

Other events may be built with a variable `type` and so were not found this way: UNKNOWN whether the list is complete.

## 3. Notices and grouping

`backend/app/notice_grouping.py`: a `before_flush` hook looks for an **unread** notice for the same user, kind and
target inside the window (default **360 min**). If found, the new notice is folded in (count +1, newest title/body,
`at` bumped) and no new row is inserted, so no extra realtime event or push is sent. The merged notice is re-sent as
`notice.update`. Groupable kinds: `reaction`, `blink`, `ping`, `comment`, `mention`, `like`, `echo`, `post_view`.
Actionable kinds (follow requests, friend, approval, earning, copyright, system, call…) are never grouped.

## 4. Push

From `backend/app/push.py`:

- Endpoints: `POST /push/token`, `DELETE /push/token`, `GET /admin/push/stats`, `POST /admin/push/test`.
- Sends go to the Expo Push API (`https://exp.host/--/api/v2/push/send`) from an in-process thread pool of 4 workers,
  never on the request path. Every attempt is logged in `push_sends`.
- Push kinds: `message`, `mention`, `friend`, `follow_request`, `call`, `call_invite`, `test` (`PUSH_KINDS`).
- Quiet hours per user (default 22:00–07:00, offset 330 min = IST) and Hush toggles (`messages`, `groups`, `calls`,
  `moods`, `previews`). With previews off, message pushes are sent with a generic body.
- Limits recorded in `docs/SCALING.md` §1/§4.3: the queue is in-process and at-most-once; sends queued at crash are lost.
- iOS/Android notification categories with actions: not found. Android uses one channel, `default`
  ("Messages & activity", high importance) (`mobile/src/lib/push.ts`).

## 5. Calls

**1:1** (`backend/app/calls.py`). WebRTC signaling over `/ws`. Ring timeout 60 s, then the call is marked missed.
Who can call: not blocked, callee not suspended, Hush `whoCanCall` (default `friends`; `nobody`; `everyone` also needs
an existing non-request 1:1 chat and open messaging). Media must be `audio` or `video` and enabled in
`defaults.hush.callTypes`. Call log: `GET /calls`; admin `GET /admin/calls`.

**ICE / TURN.** `GET /rtc/ice` returns STUN servers from app-config plus TURN from Plugs → `turn`. With a shared
secret, credentials are TURN REST style: username `<expiry>:<userId>`, HMAC-SHA1 password, **TTL 3600 s**. coturn on
staging: port 3478, relay ports 49160–49200 UDP, `use-auth-secret`, no TLS/DTLS, private and loopback peer ranges
denied, `user-quota=12` (`deploy/staging/turnserver.conf`). TURN over TLS (443) is therefore not offered: networks that
block UDP 3478 may fail to connect.

**Group calls** (`backend/app/group_calls.py`). Mesh in Hush groups: everyone connects to everyone. Default 4
participants, configurable 2–6 (`limits.groupCallMax`). The joiner sends offers to existing participants. Offline
members get a push. `GET /calls/group/active`, `GET /admin/calls/group`.

## 6. App side

- `mobile/src/lib/realtime.ts`: connects only when online and `feature('realtime')`; URL `ws(s)://…/ws?token=`.
  Pings every 25 s. Reconnect backoff 2^n s, capped at 30 s; reset after a socket stayed up 10 s. On 4401/4403 it
  stops (no reconnect storm) and the app polls instead. Reconnects when the app becomes active or the token changes.
  Keeps `typing` (shown for 6 s) and `presence` in a store; other events reach `onEvent(type)` handlers.
- `mobile/src/lib/push.ts`: registers only when `feature('push')`; asks permission; tries the Expo token, then the raw
  device token (sent as `provider: fcm`, which the server does not send to). Web is not supported.

## 7. Open items

1. Add push credentials to app builds and verify delivery on a device (BLOCKED_EXTERNAL).
2. FCM direct sends (MISSING) — or keep Expo only and stop storing FCM tokens.
3. Durable push queue (`docs/SCALING.md` §4.3).
4. TURN over TLS/443 and a calls test on mobile data (not verified).
5. Single global `vl:rt` channel limits scale to about tens of nodes (`docs/SCALING.md` §4.5).
