# Hush "Sealed" end-to-end encryption: library choice and build plan

Queue #54 (owner: vibeloop1). Written 27 November 2026. Decision taken under the owner's delegation; it can be changed.
Today Hush encrypts 1:1 text only, with a simple scheme and no forward secrecy (`mobile/src/chat/e2ee.ts`, `routes_v6.py /keys`). Rule: no custom cryptography.

## Options checked

| Option | Licence | Audit | Web | Native (Expo) | Fit |
|---|---|---|---|---|---|
| **vodozemac (Olm + Megolm) via matrix-sdk-crypto** | Apache-2.0 | Least Authority, March 2022 ([report](https://leastauthority.com/static/publications/LeastAuthority-Matrix_vodozemac_Final_Audit_Report.pdf)) | `@matrix-org/matrix-sdk-crypto-wasm`, used in production by Element Web | UniFFI Swift/Kotlin bindings (Element X); React Native wrapper must be built or adopted | 1:1 forward secrecy, groups, multi-device, cross-signing |
| libsignal | AGPL-3.0 | Protocol formally analysed; no public audit of the library known | No official browser build | Swift/Java only; own Turbo module needed | Strongest protocol; AGPL needs legal sign-off |
| MLS (OpenMLS / ts-mls) | MIT | None completed known | WASM / pure TS | WASM / pure TS | Good for large groups; not audited |
| Community Signal JS ports | GPL / mixed | None | yes | yes | Rejected: unaudited, unmaintained |

The research behind this table ran one web search (the vodozemac audit). The other rows are from general knowledge and **must be rechecked** against the projects' repositories before step 2 below.

## Decision

Use **vodozemac through matrix-sdk-crypto**. It is the only candidate that is audited, Apache-licensed and already runs in production on both the web and native apps.

## Build plan

1. **Server key directory.** matrix-sdk-crypto expects Matrix-style key APIs. Add our own versions to the Hush API, with the same message shapes:
   - device key upload;
   - one-time key claim;
   - to-device message relay;
   - device-list changes.
   Existing `/keys` stays for old clients.
2. **Web first.** Wire `@matrix-org/matrix-sdk-crypto-wasm` into the Expo web build behind a new switch, off by default. Cover:
   - 1:1 Olm sessions;
   - Megolm for groups, rotated every 100 messages or 7 days;
   - encrypted attachments (AES-CTR keys inside the message).
3. **Native.** Build or adopt a React Native binding over the UniFFI bindings. This needs a dev client, prebuild and a config plugin, and adds a Rust toolchain to the build. Verify with Android and iOS release builds.
4. **Verification.** Add cross-signing and the key-change warning in the chat header. Add the safety-number style "verify" screen.
5. **Migration.** Old 1:1 text keeps decrypting with the current scheme. New messages use Sealed once both people's devices support it.
6. **Review before switching on.** Run an independent security review of our binding and the server key directory. The library audit does not cover them.

## Checks before step 2

- Use vodozemac 0.10.0 or later. A 2026 security fix was reported by a third-party package, but not yet confirmed from Matrix's own security notices.
- Megolm gives weaker post-compromise security than Signal sender keys. The rotation policy in step 2 limits this.
- Bundle-size cost of the WASM on the web build, measured with `expo export`.
