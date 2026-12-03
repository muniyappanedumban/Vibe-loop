# Where the site's claims come from (checked 2026-11-26)

- Feature status: `vibeloop/docs/GAP_REGISTER.md` (2026-11-17) + newer screens in `vibeloop/evidence/baseline/2026-11-26_8c315ae/mobile`
  (blink archive, highlights, wellbeing, personas, privacy dashboard exist in the test build).
- Echo: `backend/app/routes_social2.py` (10-second voice clip, max 3 per post). Echo Chain: no code → Planned.
- Feed Dial: `routes_feed.py`/`routes_social2.py` behind feature flag `feedDial` → Partly built.
- Hush E2EE: GAP_REGISTER "E2EE (1:1) PARTIAL — no ratchet, group E2EE or key-change UX"; no security review found → site says "in testing, not promised".
- Auth contracts: `backend/app/main.py` (/auth/signup, /auth/login), `security.py` password rules, `routes_security.py` MFA + logout. Min age 13: `user_app.py safety.minAge`.
- Privacy "what we store": the data-receipt draft in `docs/API_V5_CONTENT_TRUST.md`.
- Helplines 112 / 1930 / 181: the app's SOS Lane content.
- Brand: icon `mobile/assets/icon.png`; colours `mobile/src/theme/tokens.ts`, `docs/DESIGN_SYSTEM.md`.
- "Crafted in Dharmapuri, Tamil Nadu" and "a product of Dendo": provided by the owner on 2026-11-26.
- Screenshots: real test-build screens; names/numbers are seed data and are labelled "sample data" on the site. The earnings screen was deliberately not used (shows sample ₹ amounts).

## Added 2026-11-26 (v3: company content, no status labels, no demo data)
- Status labels and "not yet" notes removed at the owner's request. Features that aren't built (Echo Chain, video remix, business catalogues, group calls, payouts) are simply not described; nothing unbuilt is claimed.
- Demo-data screenshots removed (all showed seed names/numbers). Kept: onboarding, Drift grid, Moods empty state, Wellbeing, and Vibe Studio with the sample "@handle" placeholder blanked. Other visuals are purpose-built illustrations (src/components/Mock.tsx) with no invented people or numbers.
- Company facts (src/content/company.ts): organisation name "Dendo" and support@dendo.store only — owner asked (2026-11-26) not to publish address, GSTIN or phone.
- Apps and links: verified live on 2026-11-26 — Google Play developer "DENDO" for Dendo, Dendo Restaurant Partner, Dendo Delivery Partner, Nxa Ride, Nxa Ride Partner; App Store ids 6754545236 (Dendo), 6791447323 (Nxa Ride), 6797983546 (Nxa Ride Partner). Product descriptions paraphrase the store listings.
- Store listing name is "Nxa Ride" (app code also says Nexa Ride/Nexaride).
- "Dharmapuri, the first zone Dendo ran" — dendo-user parcel_zone_gate_screen.dart:88. App order (Dendo → Nxa Ride → VibeLoop) follows App Store id order.
- "Growing across metro, tier-2 and tier-3 cities in South India" — Dendo Delivery Partner store listing.
- Logos copied from the app repos: dendo-user/assets/image/{logo,nexa_ride_logo,proudly_from_dharmapuri}.png, dendo-store logo_mark.png, dendo-delivery app_icon.png.
- Privacy policy, terms and cookie policy for VibeLoop were written for this site from VibeLoop's actual data practices. Choices made in drafting (Dharmapuri courts, "we do not sell your data", parental consent under 18) need legal review.
- Founder: not found anywhere in the repos → section hidden until FOUNDER in company.ts is filled with confirmed details.

## Added 2026-11-26 (v4: product pages, founder education, motion)
- /products and /products/{dendo,dendo-restaurant-partner,dendo-delivery-partner,nxa-ride,nxa-ride-partner}: every feature is taken from each app's live Google Play description (fetched 2026-11-26); service areas: Dendo "Bengaluru, Coimbatore and Dharmapuri", Delivery Partner "Tamil Nadu, Karnataka".
- App Store links for Dendo Restaurant Partner (id6754547094) and Dendo Delivery Partner (id6754546419) found via the iTunes Search API; bundle ids match the repos (com.dendo.store, com.dendo.rider).
- Founder education (B.Tech, Sri Krishna College of Technology; M.Tech, PES University), founding date (April 2024) and founder role: confirmed by the owner. Founder location deliberately not shown (owner request).

## Screenshots (v5, 2026-11-26)
Picked from vibeloop/evidence/baseline/2026-11-26_8c315ae/mobile (229 captures) — only screens with no sample people, handles or numbers,
re-exported at 600px wide (JPEG + WebP): onboarding, drift, create-studio (sample @handle placeholder blanked), new-loop, new-mood, moods-home,
hush-privacy, hidden-vault, new-hood, vibemoji, wellbeing, notifications, outbox, languages (internal plan/fee card removed), privacy-safety,
security, two-factor, sos-lane, privacy-data. Rejected: anything showing seed names (Riya, Aanya…), earnings, device lists, "not available"/"not ready"
screens, and the Lockdown screen (encryption status). Vault, Hush and Wellbeing copy now matches these screens (PIN-locked Hidden Vault with decoy PIN,
ghost hours, hidden identity, DM permissions, notification quiet hours, Teen Space, Comment Guard, 8 app languages).
