# Dependency and licence audit

Status as of 27 Nov 2026, develop @ 4017456. The scan ran offline on this commit: **pip-licenses** on the hashed `backend/requirements.lock` (Python 3.12, the image's Python) and **license-checker-rseidelsohn** (`--production`) in `admin/`, `mobile/` and `landing/`. Container images and FFmpeg were checked by hand (`ffmpeg -buildconf` in `python:3.12-slim`).
Owner policy: open-source only, licence-verified. **Nothing was removed.** Items that need a decision are marked **OWNER_REVIEW**.
Notices file: [THIRD_PARTY_NOTICES](../../THIRD_PARTY_NOTICES), regenerated with `scripts/gen_third_party_notices.py`. Related: [SUPPLY_CHAIN_SECURITY_AUDIT.md](../SUPPLY_CHAIN_SECURITY_AUDIT.md) (CVEs, SBOM), [MEDIA_ASSETS_AUDIT.md](MEDIA_ASSETS_AUDIT.md) (fonts, icons, sounds).

## Summary

| Scope | Components |
|---|---|
| backend (pip, incl. transitive) | 49 |
| admin (npm production, incl. transitive) | 3 |
| mobile (npm production, incl. transitive) | 549 |
| landing (npm production, incl. transitive) | 9 |
| container images and system programs | 8 |
| **Total** | **618** |

| Approval flag | Count |
|---|---|
| APPROVED | 609 |
| APPROVED with attribution | 1 |
| OWNER_REVIEW | 7 |
| FIXED (since the scan) | 1 (Redis → Valkey, #178) |

## Needs owner review

| Scope | Component | Version | Licence | Why flagged | Options |
|---|---|---|---|---|---|
| backend (pip) | certifi | 2026.11.20 | Mozilla Public License 2.0 (MPL 2.0) | OWNER_REVIEW (MPL-2.0: file-level copyleft; unmodified use) | MPL-2.0, unmodified CA bundle; keep the notice |
| backend (pip) | psycopg | 3.3.9 | LGPL-3.0-only | OWNER_REVIEW (LGPL: weak copyleft; dynamic use, unmodified) | Fine for unmodified use as a library (LGPL-3.0); keep the notice |
| backend (pip) | psycopg-binary | 3.3.9 | LGPL-3.0-only | OWNER_REVIEW (LGPL: weak copyleft; dynamic use, unmodified) | Same as psycopg (bundles libpq, PostgreSQL License) |
| mobile (npm) | lightningcss-darwin-arm64 | 1.33.0 | MPL-2.0 | OWNER_REVIEW (MPL-2.0: file-level copyleft; unmodified use) | Same; build-time only, not shipped |
| mobile (npm) | lightningcss | 1.33.0 | MPL-2.0 | OWNER_REVIEW (MPL-2.0: file-level copyleft; unmodified use) | Build-time CSS tool (Expo web); MPL-2.0, unmodified |
| container image | FFmpeg | 7.1.5 (Debian 13) | GPL-2.0-or-later (Debian build: --enable-gpl, libx264) | OWNER_REVIEW (GPL) | OK to use as an external program; when distributing the image, offer source (Debian source package) and keep this notice. An LGPL-only build without x264 is the stricter alternative |
| container image | Redis | redis:7.4-alpine | RSALv2 / SSPLv1 | **FIXED in #178** (Redis replaced by Valkey 8, BSD-3-Clause, in dev/staging/prod compose) | Was: switch to **Valkey** (BSD-3-Clause, protocol-compatible fork) or pin Redis 7.2 (BSD-3); Redis 8 adds an AGPLv3 option |
| container image | Alpine Linux | base | various OSS (musl MIT, BusyBox GPL-2.0) | OWNER_REVIEW (GPL) | Unmodified OS packages; standard for container images |

Not open source but present in the Android build:

- **Google Play services / Firebase Cloud Messaging** (proprietary Google SDKs pulled in by `expo-notifications` on Android for push). OWNER_REVIEW against the open-source-only policy. The alternative is no FCM, which means no background push on Android.
- **Expo push service** (hosted, Expo) relays push tokens; a hosted service, not a bundled dependency.

## Telemetry and network behaviour

| Component | Behaviour | Default |
|---|---|---|
| sentry-sdk | Sends error reports to Sentry | **Off**: only when `SENTRY_DSN` is set |
| expo (CLI) | Anonymous usage telemetry during builds | Developer machines and CI. Set `EXPO_NO_TELEMETRY=1` |
| expo-updates | Checks for over-the-air updates | Only if updates are enabled in `app.config.js` (UNKNOWN for staging; check `updates.enabled`) |
| expo-notifications | Push tokens to the Expo push service and FCM | On when push is used |
| All other listed packages | No telemetry found in the scan | — |

## Full inventory

Purpose: `direct dependency` or a named role for direct deps, otherwise `transitive`.

| Scope | Component | Version | Licence | Purpose | Telemetry | Approval |
|---|---|---|---|---|---|---|
| backend (pip) | alembic | 1.20.1 | MIT | DB migrations | none known | APPROVED (permissive) |
| backend (pip) | annotated-doc | 0.0.7 | MIT | transitive | none known | APPROVED (permissive) |
| backend (pip) | annotated-types | 0.8.0 | MIT | transitive | none known | APPROVED (permissive) |
| backend (pip) | anyio | 4.16.0 | MIT | transitive | none known | APPROVED (permissive) |
| backend (pip) | certifi | 2026.11.20 | Mozilla Public License 2.0 (MPL 2.0) | transitive | none known | OWNER_REVIEW (MPL-2.0: file-level copyleft; unmodified use) |
| backend (pip) | cffi | 2.1.1 | MIT-0 | transitive | none known | APPROVED (permissive) |
| backend (pip) | charset-normalizer | 3.5.3 | MIT | transitive | none known | APPROVED (permissive) |
| backend (pip) | click | 8.5.1 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| backend (pip) | cryptography | 50.0.2 | Apache-2.0 OR BSD-3-Clause | Fernet secrets at rest | none known | APPROVED (permissive) |
| backend (pip) | execnet | 2.1.2 | MIT | transitive | none known | APPROVED (permissive) |
| backend (pip) | fastapi | 0.165.0 | MIT | web framework | none known | APPROVED (permissive) |
| backend (pip) | gunicorn | 27.0.1 | MIT | process manager | none known | APPROVED (permissive) |
| backend (pip) | h11 | 0.16.0 | MIT License | transitive | none known | APPROVED (permissive) |
| backend (pip) | httpcore | 1.0.9 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| backend (pip) | httptools | 0.9.0 | MIT | transitive | none known | APPROVED (permissive) |
| backend (pip) | httpx | 0.29.0 | BSD-3-Clause | HTTP client for providers | none known | APPROVED (permissive) |
| backend (pip) | idna | 3.20 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| backend (pip) | iniconfig | 2.3.1 | MIT | transitive | none known | APPROVED (permissive) |
| backend (pip) | Mako | 1.4.3 | MIT | transitive | none known | APPROVED (permissive) |
| backend (pip) | MarkupSafe | 3.0.4 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| backend (pip) | opentelemetry-api | 1.45.2 | Apache-2.0 | transitive | none known | APPROVED (permissive) |
| backend (pip) | packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | transitive | none known | APPROVED (permissive) |
| backend (pip) | pillow | 13.0.0 | MIT-CMU | transitive | none known | APPROVED (permissive) |
| backend (pip) | pluggy | 1.7.0 | MIT License | transitive | none known | APPROVED (permissive) |
| backend (pip) | psycopg | 3.3.9 | LGPL-3.0-only | PostgreSQL driver | none known | OWNER_REVIEW (LGPL: weak copyleft; dynamic use, unmodified) |
| backend (pip) | psycopg-binary | 3.3.9 | LGPL-3.0-only | PostgreSQL driver (binary wheel) | none known | OWNER_REVIEW (LGPL: weak copyleft; dynamic use, unmodified) |
| backend (pip) | pycparser | 3.12 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| backend (pip) | pydantic | 2.14.4 | MIT | transitive | none known | APPROVED (permissive) |
| backend (pip) | pydantic_core | 2.50.5 | MIT | transitive | none known | APPROVED (permissive) |
| backend (pip) | Pygments | 2.21.0 | BSD-2-Clause | transitive | none known | APPROVED (permissive) |
| backend (pip) | PyJWT | 2.15.1 | MIT | JWT access tokens | none known | APPROVED (permissive) |
| backend (pip) | pytest | 9.2.0 | MIT | tests (dev) | none known | APPROVED (permissive) |
| backend (pip) | pytest-timeout | 2.4.0 | DFSG approved; MIT License | tests (dev) | none known | APPROVED (permissive) |
| backend (pip) | pytest-xdist | 3.8.0 | MIT | tests (dev) | none known | APPROVED (permissive) |
| backend (pip) | python-dotenv | 1.2.4 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| backend (pip) | python-multipart | 0.0.34 | Apache-2.0 | uploads | none known | APPROVED (permissive) |
| backend (pip) | PyYAML | 6.0.4 | MIT License | transitive | none known | APPROVED (permissive) |
| backend (pip) | redis | 8.2.0 | MIT | rate limits / realtime (optional) | none known | APPROVED (permissive) |
| backend (pip) | reportlab | 5.1.2 | BSD License | LifeReel PDF | none known | APPROVED (permissive) |
| backend (pip) | sentry-sdk | 3.0.1 | MIT | error tracking (only when SENTRY_DSN set) | Sends errors to Sentry ONLY if SENTRY_DSN is set (off by default) | APPROVED (permissive) |
| backend (pip) | SQLAlchemy | 2.1.9 | MIT | transitive | none known | APPROVED (permissive) |
| backend (pip) | starlette | 1.10.0 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| backend (pip) | typing-inspection | 0.4.5 | MIT | transitive | none known | APPROVED (permissive) |
| backend (pip) | typing_extensions | 4.16.0 | PSF-2.0 | transitive | none known | APPROVED (permissive) |
| backend (pip) | urllib3 | 2.8.0 | MIT | transitive | none known | APPROVED (permissive) |
| backend (pip) | uvicorn | 0.54.0 | BSD-3-Clause | ASGI server | none known | APPROVED (permissive) |
| backend (pip) | uvloop | 0.23.0 | Apache Software License; MIT License | transitive | none known | APPROVED (permissive) |
| backend (pip) | watchfiles | 1.3.0 | MIT License | transitive | none known | APPROVED (permissive) |
| backend (pip) | websockets | 17.4 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| admin (npm) | react-dom | 19.3.1 | MIT | direct dependency | none known | APPROVED (permissive) |
| admin (npm) | react | 19.3.1 | MIT | direct dependency | none known | APPROVED (permissive) |
| admin (npm) | scheduler | 0.28.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | 2g | 1.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/code-frame | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/compat-data | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/core | 7.29.13 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/generator | 7.29.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-annotate-as-pure | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-compilation-targets | 7.29.13 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-create-class-features-plugin | 7.29.13 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-create-regexp-features-plugin | 7.29.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-define-polyfill-provider | 0.6.8 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-globals | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-member-expression-to-functions | 7.29.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-module-imports | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-module-transforms | 7.29.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-optimise-call-expression | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-plugin-utils | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-remap-async-to-generator | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-replace-supers | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-skip-transparent-expression-wrappers | 7.29.13 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-string-parser | 7.29.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-validator-identifier | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-validator-option | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helper-wrap-function | 7.29.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/helpers | 7.29.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/parser | 7.29.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-proposal-decorators | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-proposal-export-default-from | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-syntax-decorators | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-syntax-dynamic-import | 7.8.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-syntax-export-default-from | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-syntax-flow | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-syntax-jsx | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-syntax-nullish-coalescing-operator | 7.8.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-syntax-optional-chaining | 7.8.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-syntax-typescript | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-async-generator-functions | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-async-to-generator | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-block-scoping | 7.29.13 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-class-properties | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-class-static-block | 7.29.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-classes | 7.29.11 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-destructuring | 7.29.13 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-export-namespace-from | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-flow-strip-types | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-for-of | 7.29.13 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-logical-assignment-operators | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-modules-commonjs | 7.29.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-named-capturing-groups-regex | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-nullish-coalescing-operator | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-object-rest-spread | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-optional-catch-binding | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-optional-chaining | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-parameters | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-private-methods | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-private-property-in-object | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-react-display-name | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-react-jsx-development | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-react-jsx | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-react-pure-annotations | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-runtime | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-typescript | 7.29.9 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/plugin-transform-unicode-regex | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/preset-typescript | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/runtime | 7.29.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/template | 7.29.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/traverse | 7.29.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @babel/types | 7.29.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @config-plugins/react-native-webrtc | 15.0.2 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | @expo/cli | 58.1.20 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/code-signing-certificates | 0.0.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/config-plugins | 58.0.13 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/config-types | 58.0.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/config | 58.0.12 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/devcert | 1.2.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/devtools | 58.0.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/dom-webview | 58.0.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/env | 2.6.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/fingerprint | 0.21.10 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/image-utils | 0.12.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/inline-modules | 0.2.10 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/json-file | 11.2.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/local-build-cache-provider | 58.0.12 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/log-box-utils | 58.0.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/log-box | 58.0.15 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/metro-config | 58.0.22 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/metro-file-map | 58.0.6 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/metro-runtime | 58.0.17 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | @expo/metro | 58.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/osascript | 2.8.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/package-manager | 1.14.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/platforms | 58.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/plist | 0.10.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/prebuild-config | 58.0.20 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/require-utils | 58.0.6 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/router-server | 58.0.22 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/schema-utils | 58.0.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/sdk-runtime-versions | 1.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/spawn-async | 1.8.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/sudo-prompt | 9.3.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/ws-tunnel | 2.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @expo/xcpretty | 4.4.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @isaacs/ttlcache | 1.4.1 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @jest/schemas | 29.6.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @jest/types | 29.6.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @jridgewell/gen-mapping | 0.3.13 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @jridgewell/remapping | 2.3.5 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @jridgewell/resolve-uri | 3.1.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @jridgewell/source-map | 0.3.11 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @jridgewell/sourcemap-codec | 1.6.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @jridgewell/trace-mapping | 0.3.31 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @noxcturnal/noxcturnal-darwin-arm64 | 0.1.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @oxc-project/types | 0.154.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-native-async-storage/async-storage | 2.2.0 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | @react-native-community/netinfo | 12.0.1 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | @react-native/asset-utils | 0.88.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-native/babel-plugin-codegen | 0.88.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-native/codegen | 0.88.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-native/community-cli-plugin | 0.88.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-native/debugger-frontend | 0.88.1 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-native/debugger-shell | 0.88.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-native/dev-middleware | 0.88.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-native/gradle-plugin | 0.88.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-native/js-polyfills | 0.88.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-native/normalize-colors | 0.74.89 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-native/normalize-colors | 0.88.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-native/virtualized-lists | 0.88.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-navigation/bottom-tabs | 7.22.0 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | @react-navigation/core | 7.25.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-navigation/elements | 2.9.46 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @react-navigation/native-stack | 7.21.1 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | @react-navigation/native | 7.5.2 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | @react-navigation/routers | 7.6.6 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @sinclair/typebox | 0.27.12 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @types/emscripten | 1.41.6 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @types/istanbul-lib-coverage | 2.0.6 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @types/istanbul-lib-report | 3.0.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @types/istanbul-reports | 3.0.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @types/node | 26.6.6 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @types/react | 19.3.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @types/yargs-parser | 21.0.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @types/yargs | 17.0.35 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @ungap/structured-clone | 1.4.0 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @xmldom/xmldom | 0.8.15 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | @xmldom/xmldom | 0.9.12 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | abort-controller | 3.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | accepts | 1.3.8 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | accepts | 2.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | acorn | 8.19.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | agent-base | 7.1.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | agent-cli-detector | 0.1.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | anser | 1.4.10 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ansi-escapes | 4.3.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ansi-regex | 4.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ansi-regex | 5.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ansi-styles | 3.2.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ansi-styles | 4.3.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ansi-styles | 5.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | arg | 4.1.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | arg | 5.0.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | argparse | 2.0.1 | Python-2.0 | transitive | none known | APPROVED (permissive) |
| mobile (npm) | asap | 2.0.6 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | babel-plugin-polyfill-corejs2 | 0.4.17 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | babel-plugin-polyfill-corejs3 | 0.13.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | babel-plugin-polyfill-regenerator | 0.6.8 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | babel-plugin-react-compiler | 1.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | babel-plugin-react-native-web | 0.21.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | babel-plugin-syntax-hermes-parser | 0.36.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | babel-plugin-transform-flow-enums | 0.0.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | babel-preset-expo | 58.0.25 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | badgin | 1.2.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | balanced-match | 4.0.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | barcode-detector | 3.2.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | base64-js | 1.5.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | baseline-browser-mapping | 2.11.37 | Apache-2.0 | transitive | none known | APPROVED (permissive) |
| mobile (npm) | big-integer | 1.6.52 | Unlicense | transitive | none known | APPROVED (permissive) |
| mobile (npm) | boolbase | 1.0.0 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | bplist-creator | 0.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | bplist-parser | 0.3.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | brace-expansion | 5.0.13 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | braces | 3.0.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | browserslist | 4.29.5 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | bser | 2.1.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | buffer-from | 1.1.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | bytes | 3.1.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | camelcase | 5.3.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | camelcase | 6.3.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | caniuse-lite | 1.0.30001826 | CC-BY-4.0 | transitive | none known | APPROVED with attribution (CC-BY-4.0 data) |
| mobile (npm) | chalk | 2.4.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | chalk | 4.1.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ci-info | 3.9.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | cli-cursor | 2.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | cli-spinners | 2.9.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | cliui | 6.0.0 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | cliui | 8.0.1 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | clone | 1.0.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | color-convert | 1.9.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | color-convert | 2.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | color-name | 1.1.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | color-name | 1.1.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | color-string | 1.9.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | color | 4.2.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | commander | 12.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | commander | 2.20.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | commander | 7.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | compressible | 2.0.18 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | compression | 1.8.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | connect | 3.7.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | content-type | 2.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | convert-source-map | 2.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | core-js-compat | 3.51.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | cross-fetch | 3.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | cross-spawn | 7.0.6 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | css-in-js-utils | 3.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | css-select | 5.2.2 | BSD-2-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | css-tree | 1.1.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | css-what | 6.2.2 | BSD-2-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | csstype | 3.2.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | debug | 2.6.9 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | debug | 3.2.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | debug | 4.3.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | debug | 4.4.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | decamelize | 1.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | defaults | 1.0.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | define-lazy-prop | 2.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | depd | 2.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | destroy | 1.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | detect-libc | 2.1.2 | Apache-2.0 | transitive | none known | APPROVED (permissive) |
| mobile (npm) | dijkstrajs | 1.0.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | dnssd-advertise | 1.1.6 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | dom-serializer | 2.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | domelementtype | 2.3.0 | BSD-2-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | domhandler | 5.0.3 | BSD-2-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | domutils | 3.2.2 | BSD-2-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ee-first | 1.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | electron-to-chromium | 1.5.486 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | emoji-regex | 8.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | encodeurl | 1.0.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | encodeurl | 2.0.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | entities | 4.5.0 | BSD-2-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | error-stack-parser | 2.1.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | es-errors | 1.3.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | escalade | 3.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | escape-html | 1.0.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | escape-string-regexp | 1.0.5 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | escape-string-regexp | 4.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | etag | 1.8.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | event-target-shim | 5.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-application | 58.1.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-asset | 58.0.21 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-audio | 58.0.12 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | expo-build-properties | 58.0.12 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | expo-camera | 58.0.14 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | expo-clipboard | 58.0.4 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | expo-constants | 58.0.16 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-document-picker | 58.0.5 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | expo-eas-client | 58.0.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-file-system | 58.0.13 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | expo-font | 58.0.12 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-image-loader | 58.0.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-image-picker | 58.0.10 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | expo-json-utils | 58.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-keep-awake | 58.0.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-linear-gradient | 58.0.4 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | expo-local-authentication | 58.0.3 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | expo-location | 58.0.22 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | expo-manifests | 58.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-modules-autolinking | 58.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-modules-cli | 0.5.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-modules-core | 58.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-modules-jsi | 58.0.23 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-modules-macros | 0.33.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-notifications | 58.1.9 | MIT | direct dependency | Push tokens via Expo push service / FCM (Google Play services on Android) | APPROVED (permissive) |
| mobile (npm) | expo-secure-store | 58.0.3 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | expo-server | 58.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-speech | 58.0.4 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | expo-status-bar | 58.0.5 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | expo-structured-headers | 58.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-updates-interface | 58.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | expo-updates | 58.0.22 | MIT | direct dependency | Checks the Expo update server for OTA updates when enabled in app config | APPROVED (permissive) |
| mobile (npm) | expo-video | 58.0.14 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | expo | 58.0.25 | MIT | direct dependency | Expo CLI usage telemetry at build time (EXPO_NO_TELEMETRY=1 disables); none in the app runtime | APPROVED (permissive) |
| mobile (npm) | exponential-backoff | 3.1.3 | Apache-2.0 | transitive | none known | APPROVED (permissive) |
| mobile (npm) | fast-deep-equal | 3.1.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | fb-dotslash | 0.5.8 | (MIT OR Apache-2.0) | transitive | none known | APPROVED (permissive) |
| mobile (npm) | fb-watchman | 2.0.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | fbjs-css-vars | 1.0.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | fbjs | 3.0.5 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | fdir | 6.5.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | fetch-nodeshim | 0.4.10 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | fill-range | 7.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | finalhandler | 1.1.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | find-up | 4.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | flow-enums-runtime | 0.0.6 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | flow-estree | 0.327.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | flow-estree | 0.331.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | flow-parser | 0.327.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | flow-parser | 0.331.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | fresh | 0.5.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | function-bind | 1.1.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | gensync | 1.0.0-beta.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | get-caller-file | 2.0.5 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | graceful-fs | 4.2.12 | BlueOak-1.0.0 | transitive | none known | APPROVED (permissive) |
| mobile (npm) | has-flag | 3.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | has-flag | 4.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | hasown | 2.0.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | hermes-compiler | 260318099.0.5 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | hermes-estree | 0.36.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | hermes-parser | 0.36.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | hosted-git-info | 7.0.2 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | http-errors | 2.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | https-proxy-agent | 7.0.6 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | hyphenate-style-name | 1.1.0 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ignore | 5.3.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | immer | 11.2.10 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | inherits | 2.0.4 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | inline-style-prefixer | 7.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | invariant | 2.2.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | is-arrayish | 0.3.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | is-core-module | 2.18.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | is-docker | 2.2.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | is-fullwidth-code-point | 3.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | is-number | 7.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | is-plain-obj | 2.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | is-wsl | 2.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | isexe | 2.0.0 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | jest-get-type | 29.6.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | jest-util | 29.7.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | jest-validate | 29.7.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | jest-worker | 29.7.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | jimp-compact | 0.16.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | js-tokens | 4.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | js-yaml | 4.3.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | jsc-safe-url | 0.2.4 | 0BSD | transitive | none known | APPROVED (permissive) |
| mobile (npm) | jsesc | 3.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | json5 | 2.2.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | kleur | 3.0.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | lan-network | 0.2.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | leven | 3.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | lightningcss-darwin-arm64 | 1.33.0 | MPL-2.0 | transitive | none known | OWNER_REVIEW (MPL-2.0: file-level copyleft; unmodified use) |
| mobile (npm) | lightningcss | 1.33.0 | MPL-2.0 | transitive | none known | OWNER_REVIEW (MPL-2.0: file-level copyleft; unmodified use) |
| mobile (npm) | locate-path | 5.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | lodash.debounce | 4.0.8 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | lodash.throttle | 4.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | log-symbols | 2.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | loose-envify | 1.4.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | lru-cache | 10.4.3 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | lru-cache | 5.1.1 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | makeerror | 1.0.12 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | mdn-data | 2.0.14 | CC0-1.0 | transitive | none known | APPROVED (permissive) |
| mobile (npm) | memoize-one | 5.2.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | memoize-one | 6.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | merge-options | 3.0.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | merge-stream | 2.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | metro-babel-transformer | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | metro-cache-key | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | metro-cache | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | metro-config | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | metro-core | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | metro-file-map | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | metro-minify-terser | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | metro-resolver | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | metro-runtime | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | metro-source-map | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | metro-symbolicate | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | metro-transform-plugins | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | metro-transform-worker | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | metro | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | micromatch | 4.0.8 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | mime-db | 1.52.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | mime-db | 1.54.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | mime-types | 2.1.35 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | mime-types | 3.0.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | mime | 1.6.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | mimic-fn | 1.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | minimatch | 10.2.6 | BlueOak-1.0.0 | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ms | 2.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ms | 2.1.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ms | 2.1.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | multitars | 1.0.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | nanoid | 3.3.20 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | negotiator | 0.6.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | negotiator | 0.6.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | negotiator | 1.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | node-fetch | 2.7.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | node-forge | 1.4.3 | (BSD-3-Clause OR GPL-2.0) | transitive | none known | APPROVED (dual-licensed; use the permissive option) |
| mobile (npm) | node-int64 | 0.4.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | node-releases | 2.0.64 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | noxcturnal | 0.1.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | npm-package-arg | 11.0.3 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | nth-check | 2.1.1 | BSD-2-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | nullthrows | 1.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ob1 | 0.87.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | object-assign | 4.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | on-finished | 2.3.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | on-finished | 2.4.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | on-headers | 1.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | onetime | 2.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | open | 8.4.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ora | 3.4.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | p-limit | 2.3.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | p-locate | 4.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | p-try | 2.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | parse-png | 2.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | parseurl | 1.3.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | path-exists | 4.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | path-key | 3.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | path-parse | 1.0.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | picocolors | 1.1.1 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | picomatch | 2.3.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | picomatch | 4.0.7 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | plist | 3.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | pngjs | 3.4.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | pngjs | 5.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | postcss-value-parser | 4.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | postcss | 8.5.33 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | pretty-format | 29.7.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | proc-log | 4.2.0 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | progress | 2.0.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | promise | 7.3.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | promise | 8.3.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | prompts | 2.4.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | prop-types | 15.8.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | qrcode | 1.5.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | range-parser | 1.2.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | react-devtools-core | 6.1.5 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | react-dom | 19.3.0 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | react-freeze | 1.0.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | react-is | 16.13.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | react-is | 18.3.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | react-is | 19.3.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | react-native-qrcode-svg | 6.3.54 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | react-native-safe-area-context | 5.11.1 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | react-native-screens | 4.30.1 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | react-native-svg | 15.16.0 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | react-native-web | 0.21.4 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | react-native-webrtc | 155.0.1 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | react-native | 0.88.1 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | react-refresh | 0.14.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | react | 19.3.0 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | regenerate-unicode-properties | 10.3.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | regenerate | 1.5.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | regenerator-runtime | 0.13.11 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | regexpu-core | 6.5.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | regjsgen | 0.8.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | regjsparser | 0.14.1 | BSD-2-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | require-directory | 2.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | require-main-filename | 2.0.0 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | resolve-from | 5.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | resolve-workspace-root | 2.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | resolve | 1.22.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | restore-cursor | 2.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | safe-buffer | 5.2.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | sandbox-cli-detector | 0.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | sax | 1.6.1 | BlueOak-1.0.0 | transitive | none known | APPROVED (permissive) |
| mobile (npm) | scheduler | 0.28.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | semver | 6.3.2 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | semver | 7.8.6 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | send | 0.19.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | serialize-error | 2.1.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | serve-static | 1.16.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | set-blocking | 2.0.0 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | setimmediate | 1.0.5 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | setprototypeof | 1.2.0 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | sf-symbols-typescript | 2.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | shebang-command | 2.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | shebang-regex | 3.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | shell-quote | 1.12.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | signal-exit | 3.0.7 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | simple-plist | 1.3.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | simple-swizzle | 0.2.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | sisteransi | 1.0.5 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | slugify | 1.6.9 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | source-map-js | 1.2.2 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | source-map-support | 0.5.21 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | source-map | 0.5.7 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | source-map | 0.6.1 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | stackframe | 1.3.4 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | stacktrace-parser | 0.1.11 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | standard-navigation | 0.0.9 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | statuses | 1.5.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | statuses | 2.0.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | stream-buffers | 2.2.0 | Unlicense | transitive | none known | APPROVED (permissive) |
| mobile (npm) | string-width | 4.2.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | strip-ansi | 5.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | strip-ansi | 6.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | structured-headers | 0.4.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | styleq | 0.1.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | supports-color | 5.5.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | supports-color | 7.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | supports-color | 8.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | supports-hyperlinks | 2.3.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | supports-preserve-symlinks-flag | 1.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | tagged-tag | 1.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | terminal-link | 2.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | terser | 5.51.2 | BSD-2-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | text-encoding | 0.7.0 | (Unlicense OR Apache-2.0) | transitive | none known | APPROVED (permissive) |
| mobile (npm) | throat | 5.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | tinyglobby | 0.2.17 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | tmpl | 1.0.5 | BSD-3-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | to-regex-range | 5.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | toidentifier | 1.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | toqr | 0.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | tr46 | 0.0.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | tweetnacl-util | 0.15.1 | Unlicense | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | tweetnacl | 1.0.3 | Unlicense | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | type-fest | 0.21.3 | (MIT OR CC0-1.0) | transitive | none known | APPROVED (permissive) |
| mobile (npm) | type-fest | 0.7.1 | (MIT OR CC0-1.0) | transitive | none known | APPROVED (permissive) |
| mobile (npm) | type-fest | 5.10.0 | (MIT OR CC0-1.0) | transitive | none known | APPROVED (permissive) |
| mobile (npm) | typescript | 6.0.3 | Apache-2.0 | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ua-parser-js | 1.0.41 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | undici-types | 8.9.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | unicode-canonical-property-names-ecmascript | 2.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | unicode-match-property-ecmascript | 2.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | unicode-match-property-value-ecmascript | 2.2.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | unicode-property-aliases-ecmascript | 2.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | unpipe | 1.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | update-browserslist-db | 1.4.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | use-latest-callback | 0.2.6 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | use-sync-external-store | 1.7.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | utils-merge | 1.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | validate-npm-package-name | 5.0.1 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | vary | 1.1.2 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | vlq | 1.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | walker | 1.0.8 | Apache-2.0 | transitive | none known | APPROVED (permissive) |
| mobile (npm) | warn-once | 0.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | wcwidth | 1.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | webidl-conversions | 3.0.1 | BSD-2-Clause | transitive | none known | APPROVED (permissive) |
| mobile (npm) | whatwg-fetch | 3.6.20 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | whatwg-url-minimum | 0.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | whatwg-url | 5.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | which-module | 2.0.1 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | which | 2.0.2 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | wrap-ansi | 6.2.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | wrap-ansi | 7.0.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ws | 7.5.14 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | ws | 8.23.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | xcode | 4.0.0 | Apache-2.0 | transitive | none known | APPROVED (permissive) |
| mobile (npm) | xml2js | 0.6.0 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | xmlbuilder | 11.0.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | xmlbuilder | 15.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | y18n | 4.0.3 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | y18n | 5.0.8 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | yallist | 3.1.1 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | yargs-parser | 18.1.3 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | yargs-parser | 21.1.1 | ISC | transitive | none known | APPROVED (permissive) |
| mobile (npm) | yargs | 15.4.1 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | yargs | 17.7.3 | MIT | transitive | none known | APPROVED (permissive) |
| mobile (npm) | zustand | 5.1.0 | MIT | direct dependency | none known | APPROVED (permissive) |
| mobile (npm) | zxing-wasm | 3.1.7 | MIT | transitive | none known | APPROVED (permissive) |
| landing (npm) | @types/react | 19.3.3 | MIT | transitive | none known | APPROVED (permissive) |
| landing (npm) | cookie | 1.1.1 | MIT | transitive | none known | APPROVED (permissive) |
| landing (npm) | csstype | 3.2.4 | MIT | transitive | none known | APPROVED (permissive) |
| landing (npm) | react-dom | 19.3.1 | MIT | direct dependency | none known | APPROVED (permissive) |
| landing (npm) | react-router-dom | 7.18.7 | MIT | direct dependency | none known | APPROVED (permissive) |
| landing (npm) | react-router | 7.18.7 | MIT | transitive | none known | APPROVED (permissive) |
| landing (npm) | react | 19.3.1 | MIT | direct dependency | none known | APPROVED (permissive) |
| landing (npm) | scheduler | 0.28.0 | MIT | transitive | none known | APPROVED (permissive) |
| landing (npm) | set-cookie-parser | 2.7.3 | MIT | transitive | none known | APPROVED (permissive) |
| container image | FFmpeg | 7.1.5 (Debian 13) | GPL-2.0-or-later (Debian build: --enable-gpl, libx264) | render worker + video metadata strip, run as a separate program (subprocess); not linked | none | OWNER_REVIEW (GPL) |
| container image | Redis | redis:7.4-alpine | RSALv2 / SSPLv1 | cache, rate limits, realtime fan-out | none | FIXED in #178 (replaced by Valkey 8, BSD-3-Clause) |
| container image | PostgreSQL | postgres:16-alpine | PostgreSQL License | database | none | APPROVED (permissive, OSI-approved) |
| container image | coturn | 4.6 | BSD-3-Clause | TURN relay for calls | none | APPROVED (permissive) |
| container image | Caddy | 2-alpine | Apache-2.0 | TLS reverse proxy + static admin/web app | none | APPROVED (permissive) |
| container image | python | 3.12-slim | PSF-2.0 | API runtime image | none | APPROVED (permissive) |
| container image | Node.js | 22/24-alpine | MIT | build stage only | none | APPROVED (permissive) |
| container image | Alpine Linux | base | various OSS (musl MIT, BusyBox GPL-2.0) | image base OS | none | OWNER_REVIEW (GPL) |
