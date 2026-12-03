# 19 · Hush encryption: threat model

Status as of 26 Nov 2026, develop @ cd99712. Written from the code, not from plans:
`mobile/src/chat/e2ee.ts`, `mobile/src/chat/useChat.ts`, `mobile/src/chat/screens/Chats.tsx`,
`backend/app/routes_v6.py` (key directory), `backend/app/routes_chat.py` (encrypted send), `backend/app/models.py`
(`DeviceKey`, `ChatMsg.enc`). Status words: VERIFIED / IMPLEMENTED_NOT_VERIFIED / PARTIAL / MISSING / UNKNOWN.

**29 Nov 2026 (found by reading the code, not run on a phone):** the phone apps had no secure random source, so no key could be made there and their messages were not end-to-end encrypted. Screens say "encrypted" only through `mobile/src/lib/encryptionWords.ts`. Make no public claim before the fix, its emulator run and an outside review.

**Honest summary:** Hush has automatic 1:1, text-only, per-message public-key encryption (NaCl `box`). `features.e2ee` is on in the base config, devices publish keys when Hush loads, and a 1:1 text message is encrypted whenever both people have a key. It has no forward secrecy, no group or media encryption, no multi-device support, no key-change warning, and it has not been reviewed by an outside cryptographer.
Do not market it as "Signal-grade" or "end-to-end encrypted chats" without these qualifiers. vlq #54 (Sealed) is the upgrade path.

## 1. What is built

| Piece | How it works in code | Status |
|---|---|---|
| Algorithm | `tweetnacl` `nacl.box`: X25519 key agreement + XSalsa20-Poly1305, random 24-byte nonce per message | IMPLEMENTED_NOT_VERIFIED |
| Key generation | One key pair per signed-in account on the device, created on first use (`ensureKeys`, called when Hush loads and from Hush Settings) | IMPLEMENTED_NOT_VERIFIED |
| Private key storage | `expo-secure-store` on iOS/Android. **On web it is `localStorage`** (readable by any script on the origin) | PARTIAL (web is weak) |
| Key directory | `PUT /keys` (32-byte base64, at most 5 devices per user), `GET /users/{id}/keys` (newest first, hidden from blocked users), `DELETE /keys/{deviceId}` | IMPLEMENTED_NOT_VERIFIED |
| Which chats | 1:1 only. The app encrypts when `features.e2ee` is on, the conversation is not a group, both people have keys (`conv_e2ee`), the message is plain text, and it is **not a reply** (`Chats.tsx`) | PARTIAL |
| Wire format | `{v:1, nonce, box, senderKey}`; the server checks base64 sizes and refuses `enc` together with text or attachments | IMPLEMENTED_NOT_VERIFIED |
| Server storage | `ChatMsg.enc` (opaque JSON); `text` is set to `"[encrypted]"`; push and notification bodies say "New message" | IMPLEMENTED_NOT_VERIFIED |
| Fingerprint | Hush Settings shows the first 24 characters of your own public key in groups of 4. **There is no screen to compare a contact's key** | PARTIAL |
| Admin view | `GET /admin/e2ee` (security permission): counts only (users with keys, devices, encrypted 1:1 conversations, encrypted messages) | IMPLEMENTED_NOT_VERIFIED |

## 2. Assets and who we defend against

| Asset | Protected from | Not protected from |
|---|---|---|
| Text of encrypted 1:1 messages | Database or backup leak; staff reading the DB; push providers (FCM/Expo); a passive network observer (TLS also applies) | A malicious or compromised server that swaps public keys (see T1); anyone holding the unlocked phone; a later theft of the long-term private key (no forward secrecy, T3) |
| Group messages, replies, photos, videos, voice notes, Moods, polls, Snaps | — | Readable by the server and anyone with DB/disk access (not encrypted) |
| Metadata: who talks to whom, when, how often, message sizes, IPs in logs | — | The server sees and stores all of it |

## 3. Threats

| # | Threat | Today | Mitigation / plan |
|---|---|---|---|
| T1 | **Key substitution (MITM by the server)**: the server returns its own public key for a contact. Trust is on first use, with no verification | Open. The client caches the first key it fetches in memory and never warns about a change | Safety-number comparison screen plus a key-change warning (vlq #54) |
| T2 | **Multi-device**: `peerKey` uses only the contact's newest device key | Messages can only be read on that one device. Older devices show nothing. If a contact reinstalls, older messages can't be decrypted | Per-device fan-out or Sealed sessions (vlq #54) |
| T3 | **No forward secrecy**: one long-term key pair, so a leaked private key decrypts every past and future message | Open | Double ratchet (vlq #54) |
| T4 | **Web private key in localStorage**: XSS or a malicious extension can read it | Open for web/PWA users | Non-extractable WebCrypto keys, or turn E2EE off on web |
| T5 | **Device loss**: no key backup, so history is unreadable on a new phone | Accepted (by design) | Optional encrypted backup (MISSING) |
| T6 | **Metadata exposure** | Accepted | Out of scope for this design; disclose it in the Privacy Promise |
| T7 | **Moderation blind spot**: staff can't read encrypted content, so abuse needs user reports that include evidence | Accepted. Speak Up `message` reports only work if the reporter adds evidence | Reporting flow that lets the reporter attach the decrypted message (MISSING) |
| T8 | **Replay or reorder**: no message counters inside the box | UNKNOWN impact. Message ids are server-assigned | Ratchet counters (vlq #54) |
| T9 | **Implementation review** | No external audit, no test vectors in the mobile tests | Independent review before any security claims in marketing |
| T10 | **Legal: IT Rules 2021 first-originator traceability** for significant social media intermediaries (5 M+ users) | Not applicable at today's size | Legal decision needed before that size (see 26_SECURITY_PRIVACY_COMPLIANCE.md) |

## 4. Rules for product and marketing

- Say nothing in public yet; in the app, only what `encryptionWords.ts` says for that chat or device. Don't claim encrypted groups, media, calls or backups.
- Calls: WebRTC media is DTLS-SRTP encrypted in transit. Whether it is end-to-end depends on the TURN relay, which can't read SRTP. **UNKNOWN**: there's no written verification. Make no claim until it's reviewed.
- Any change to `e2ee.ts`, `routes_v6.py` keys or `EncIn` needs a second reviewer and an update to this file.

## 5. Open questions (UNKNOWN)

- `features.e2ee` defaults to **on** in `config_resolver.BASE`. Whether a staging config layer overrides it is config, not code; check Admin → Switches.
- Whether any build ships web chat to real users (affects T4).
- The legal position on traceability vs E2EE at scale (counsel).
