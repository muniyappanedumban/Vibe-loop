# Production keys, accounts and settings — hand-over checklist

This file lists **names and places only, never values**. Real values go into the AWS server's env file,
GitHub environment secrets or Admin → Plugs (encrypted at rest with `MASTER_KEY`). Never commit a value.

Status today (26 Nov 2026): staging only. Production (vlq #4) is parked until the owner supplies the items below.

## 1. Accounts the owner creates

| # | Account | Why | Unblocks |
|---|---------|-----|----------|
| 1 | AWS (account already used for staging, region ap-south-1) — IAM access for the deploy session | EC2/RDS/S3/CloudFront for prod | Production env, S3 media + CDN, backups |
| 2 | Domain DNS (Hostinger) for `vibeloop.*` | API, admin, media hostnames + TLS | Production URLs |
| 3 | Razorpay **or** Cashfree merchant (KYC done) | Payments, refunds, webhooks | Props, Stash, Backstage Pass, Boosts, ads billing |
| 4 | RazorpayX **or** Cashfree Payouts | Bank transfers to creators | Automatic payouts |
| 5 | MSG91 + DLT registration (entity, header, OTP template) | SMS/email login codes in India | Real sign-in (no demo OTP) |
| 6 | Google Cloud project (Maps SDK + Places) | Location picker, Orbit Map | Maps features |
| 7 | Firebase project (`google-services.json` for prod package) | Android push (FCM) | Push notifications |
| 8 | Expo account (optional access token) | Push via Expo | Push at scale |
| 9 | Google Play Console (package `app.vibeloop.mobile`) | Store release | Public Android app |
| 10 | Apple Developer + App Store Connect API key | iOS release | TestFlight / App Store (vlq #42) |
| 11 | Content-safety scanner (optional, e.g. image hash/NSFW API) | Auto-scan uploads | Scan Queue automation |
| 12 | Error tracking (Sentry-compatible DSN) | Crash + error reports | vlq #93 |

## 2. Server environment (production `.env` on the API host)

| Name | What it is | Notes |
|------|-----------|-------|
| `ENV` | `prod` (the only accepted values are `dev` and `prod`, see `backend/app/config.py`; anything else stops the app at start-up) | Turns off demo OTP and the money sandbox |
| `DATABASE_URL` | Primary Postgres URL | RDS, TLS required |
| `DATABASE_READ_URL` | Read replica URL (optional) | |
| `REDIS_URL` | Redis for rate limits, cache, realtime fan-out | ElastiCache |
| `JWT_SECRET` | Signs access tokens | 64+ random bytes, unique to prod |
| `OTP_SECRET` | Hashes login codes | unique to prod |
| `APPROVAL_SECRET` | Signs one-time approval tokens (Release Gate, maker-checker) | unique to prod |
| `MASTER_KEY` | Fernet key that encrypts provider secrets stored via Admin → Plugs | **Back it up offline**; losing it means re-entering every Plugs key |
| `CORS_ORIGINS` | Allowed web origins (admin URL) | exact hostnames only |
| `TRUST_PROXY` | `1` behind the load balancer | |
| `MEDIA_DIR` | Local media path (until S3 is live) | S3 replaces it (vlq #36) |
| `POSTGRES_PASSWORD` | DB password (compose deployments) | |
| `API_HOST`, `ADMIN_HOST` | Public hostnames for Caddy/TLS | |
| `TURN_PUBLIC_IP`, `TURN_SECRET` | coturn relay for calls | open UDP/TCP 3478 + UDP 49160–49200 |
| `PLATFORM_FEE` | Default fee fallback (0.08) | Admin → Money overrides it |
| `DEMO_OTP` | **Must be unset/off in production** | |
| Pool / timeout tuning | `POOL_SIZE`, `MAX_OVERFLOW`, `POOL_TIMEOUT`, `POOL_RECYCLE`, `PGBOUNCER`, `STATEMENT_TIMEOUT_MS`, `REQUEST_TIMEOUT_SEC`, `RENDER_TIMEOUT_SEC`, `ACCESS_TTL_MIN`, `JWT_LEEWAY_SEC`, `CONFIG_CACHE_TTL_SEC`, `MEDIA_LINK_TTL_SEC` | Defaults are safe; see docs/SCALING.md |

## 3. Admin → Plugs (entered in the admin console, stored encrypted)

| Plug | Plain fields | Secret fields |
|------|-------------|---------------|
| Razorpay | mode, keyId | keySecret, webhookSecret |
| Cashfree | mode, appId | secretKey, webhookSecret |
| RazorpayX (payouts) | mode, keyId, accountNumber | keySecret, webhookSecret |
| Cashfree Payouts | mode, clientId | clientSecret, webhookSecret |
| MSG91 | mode, templateId, sender, enabled | authKey |
| Maps | mode, provider | key |
| TURN | urls, username | credential or sharedSecret |
| Expo push | — | accessToken (optional) |
| Scanner | url, enabled | apiKey |

Switch `mode` from `test` to `live` only after a test-mode end-to-end run (pay → refund → payout) on staging.
Webhook URLs to register at each provider: `https://<API_HOST>/webhooks/razorpay`, `/webhooks/cashfree`, `/webhooks/razorpayx`, `/webhooks/cashfree-payouts`.

## 4. Build and CI secrets (GitHub environment `production`)

| Name | Use |
|------|-----|
| `PROD_KEYSTORE_BASE` (base64 keystore), `PROD_KEYSTORE_PASSWORD`, `PROD_KEY_ALIAS` | Android release signing (`ANDROID_KEYSTORE_PATH/PASSWORD`, `ANDROID_KEY_ALIAS` at build time) — keep the keystore backed up; Play upload key cannot be replaced easily |
| `PROD_HOST`, `PROD_SSH_KEY`, `PROD_SSH_KNOWN_HOSTS` | Deploy over SSH (mirrors the `STAGING_*` secrets) |
| `EXPO_PUBLIC_API_URL` / `VITE_API_URL` | Prod API URL baked into the app and admin |
| `google-services.json` (prod package) | FCM push |

## 5. Go-live order (each step verified on staging first)

1. AWS prod stack (vlq #4) + DNS + TLS; set §2 env; run migrations; create the first owner admin and turn on 2-step sign-in.
2. Rotate every secret so nothing is shared with staging. Confirm `DEMO_OTP` off and sandbox money refused.
3. MSG91 live → real OTP login. Remove demo accounts and demo data (labelled demo-data clear from PR #61).
4. Payment provider live keys → one real ₹1 payment, refund and payout by the owner.
5. Grievance Officer page published (Admin → Pages, slug `grievance-officer`) — see docs/COMPLIANCE.md.
6. S3 + CloudFront media, nightly backups with a tested restore (vlq #95), alerts (vlq #93).
7. Signed production APK → Play internal testing → closed testing → production.
