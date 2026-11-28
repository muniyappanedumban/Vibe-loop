# Admin panel page audit (vlq #375, 29 Nov 2026)

Headless Chromium opened every admin page (signed in as the seeded owner) on develop + task/admin-remarks-dendo-80 against a local seeded API,
recording JS errors and failing API calls (4xx/5xx except 401).

Pages: 97 · with errors: 1

| Page | Label | Problems | First text |
|---|---|---|---|
| dashboard | Mission Control | — | Live API · v1.0.0 Sign out STAFF CONSOLE Good morning — here’s the state of the  |
| users | Members | — | 0 Sign out 22 accounts Live API USER ROLE 2FA STATUS LAST SEEN JOINED RK Riya Ka |
| moderation | Mod Queue | — | 1.0.0 Sign out Open 2 Escalated to T&S lead 0 Resolved 0 Review queue Live API O |
| payouts | Cashouts | — | 0.0 Sign out Each decision needs a one-time approval token issued by the API (si |
| health | Vitals | — | Sign out Measured 1:18:56 AM on API process 64047 (dev) in 95.5 ms. Refresh Vibe |
| costs | Burn Rate | — | 1.0.0 Sign out Demo data — the backend has no cost metering yet. AI spend (MTD)  |
| flags | Switchboard | — |  · v1.0.0 Sign out Feature flags Live API Private Loops testing Creators can ope |
| audit | Paper Trail | — |  · v1.0.0 Sign out 3 entries · append-only Live API Server-side search over the  |
| privacy | Privacy Desk | — | PI · v1.0.0 Sign out Data subject requests Live API ID USER TYPE RECEIVED STATUS |
| retention | Retention | — | 1.0.0 Sign out Retention windows Days to keep each kind of data (0 = keep foreve |
| remarks | App Remarks | — |  · v1.0.0 Sign out Remarks shown in the apps Write what people see when a screen |
| abuse | Spam Shield | — |  · v1.0.0 Sign out Rules and limits live in User App Settings → Global → spam.*: |
| appeals | Appeals | — | 0 Sign out 0 open appeals Live API open upheld reversed all Members appeal from  |
| scan | Scan Queue | — |  v1.0.0 Sign out With safety.scanUploads on, new uploads are held until the Scan |
| incidents | Incidents | — | 1.0.0 Sign out Playbooks: docs/RUNBOOK.md. Auto-opened for blocklisted uploads,  |
| extras | Extras | — | Sign out Turn each add-on on or off (globally or per country) in User App Settin |
| revenue | Revenue Pulse | — |  API · v1.0.0 Sign out Gross creator sales ₹0 Live · all time Platform fee 10% s |
| analytics | Pulse Analytics | — | Live API · v1.0.0 Sign out Window 7 days 30 days 90 days DAU 1 2026-11-29 WAU 1  |
| bi | Business Intel | — | ve API · v1.0.0 Sign out Window 7 days 30 days 90 days New accounts 19 21 total  |
| trends | Regional Trends | — | Live API · v1.0.0 Sign out Region 6h 24h 7d 0 people viewed posts in this window |
| feedsearch | Feed & Search | — |  API · v1.0.0 Sign out Feed & Search Glow Hush / Recommendations Search Glow and |
| sounds | Sound Library | — |  API · v1.0.0 Sign out Add a library sound Only add audio you have the rights to |
| obart | Onboarding Art | — | ve API · v1.0.0 Sign out Onboarding illustrations Shown above each Get started s |
| gifs | GIF Review | — |  v1.0.0 Sign out GIFs waiting for review Approve only GIFs that follow the commu |
| connect | Vibe Connect | — | PI · v1.0.0 Sign out AI usage and cost 2026-11 · ₹0 this month No paid AI provid |
| statusnotices | Status Page | — |  · v1.0.0 Sign out Public status right now operational · api: operational · data |
| location | Maps & Location | — | Live API · v1.0.0 Sign out Location features are opt-in and approximate by defau |
| announcements | Megaphone | — | 1.0.0 Sign out Compose Title Message Audience Everyone Creators Fans Staff Broad |
| campaigns | Campaigns | — | 1.0.0 Sign out New campaign Also send push Creators only Include teens Preview a |
| roles | Role Matrix | — |  · v1.0.0 Sign out Role × permission matrix Live API Click a cell to grant or re |
| navigation | Nav Builder | — |  · v1.0.0 Sign out Config layer Live API Config V1 Saved Layers merge base → cou |
| themes | Theme Studio | — | PI · v1.0.0 Sign out Config layer Live API Config V1 Saved Layers merge base → c |
| presets | Filter Presets | — | ve API · v1.0.0 Sign out Filter presets 0/60 No presets yet — the app uses its b |
| catalog10k | Feature Catalogue (10k) | — | Catalogue (10k) Live API · v1.0.0 Sign out Entire catalogue Live 10,000 entries. |
| userapp | User App Settings | — | ngs Live API · v1.0.0 Sign out Config layer Live API Config V1 Saved Layers merg |
| switches | All Switches | — | PI · v1.0.0 Sign out Config layer Live API Config V1 Saved Layers merge base → c |
| screens | Screen Switches | — | Live API · v1.0.0 Sign out Config layer Live API Config V1 Saved Layers merge ba |
| limits | Feature Dials | — |  API · v1.0.0 Sign out Config layer Live API Config V1 Saved Layers merge base → |
| zones | Zones | — | gn out Zones Live API Saved A country belongs to the first zone that lists it; * |
| geo | India Locations | — | Live API · v1.0.0 Sign out India locations 6 districts · 6 PIN codes · 12 demo r |
| slabs | Tiers | — | gn out Creator slabs Live API Saved A creator is placed in the first slab whose  |
| languages | Lingo | — | gn out Available languages Live API Saved en as bn brx doi gu hi kn ks kok mai m |
| i18n | Translations | — | PI · v1.0.0 Sign out Languages 46 keys English names (rename without a release)  |
| preview | Preview Room | — | PI · v1.0.0 Sign out Context Live API Config V1 Country Apply Slab auto (new use |
| otp | Login Watch | — |  · v1.0.0 Sign out OTP requests (last 200) 0 0 identifiers Verified 0 — Rate-lim |
| identity | ID Desk | — | 0 Sign out Emails with accounts 21 22 accounts Emails at cap 0 Cap is 5 per emai |
| chat | Hush & Hoods | — | PI · v1.0.0 Sign out Conversations 4 Messages 14 Pending requests 3 Friend + mes |
| channels | Channels | — | 0.0 Sign out Broadcast channels One-to-many Hush channels. Only the owner posts; |
| realtime | Realtime Monitor | — | r Live API · v1.0.0 Sign out Open sockets 0 WebSocket /ws Online users 0 with ≥1 |
| render | Render Queue | — | PI · v1.0.0 Sign out Queued 0 0 running Rendered 0 Failed 0 after 3 attempts Ski |
| calls | Call Log | — | 0.0 Sign out 3 calls Live API All statuses ringing answered ended missed rejecte |
| push | Push Center | — |  · v1.0.0 Sign out Push tokens 0 iOS 0 · Android 0 · Web 0 Sent · 24h 0 Failed · |
| e2ee | E2EE & Keys | — |  · v1.0.0 Sign out Members with keys 2 Devices 2 public keys registered Encrypte |
| finance | Finance Centre | — | ve API · v1.0.0 Sign out Gross paid volume ₹0 0 live orders Platform revenue ₹0  |
| workpricing | Work Pricing | HTTP 404 /admin/prices | PI · v1.0.0 Sign out Work pricing The price book (#278) isn't on this server yet |
| sparkboost | Spark Boost | — |  · v1.0.0 Sign out Spark Boost settings Price per 1,000 boosted views (₹) Minimu |
| adsdesk | Ads Desk | — | 0.0 Sign out Ads revenue SANDBOX · Test Money Ad spend (all campaigns) ₹0 Impres |
| reach | Vibe Reach | — |  v1.0.0 Sign out Vibe Reach Last 7 days Last 30 days Last 90 days Last 365 days  |
| monetization | Earning eligibility | — | ibility Live API · v1.0.0 Sign out Monetization eligibility 18+ Always Required  |
| promocentre | Promotion Centre | — | e Live API · v1.0.0 Sign out Promotion Centre Promotions Brands Announcement rul |
| approvals | Approvals | — | 1.0.0 Sign out Approvals pending executed failed rejected expired Money actions  |
| txmon | Tx Monitor | — |  v1.0.0 Sign out Payment health 1h 24h 7d No orders in this window. Transactions |
| kyc | KYC Desk | — | 0.0 Sign out KYC required for payouts When on (recommended), a creator can't req |
| cashflow | Cashflow | — | 0.0 Sign out Money is switched off — the app hides every money screen and the AP |
| refunds | Refund Desk | — |  · v1.0.0 Sign out Recording a refund doesn't move money. Refund in the Razorpay |
| recon | Reconcile | — | 1.0.0 Sign out Ledger self-check Checks every order: stale unpaid, fees, missing |
| earn | Earn & Books | — | PI · v1.0.0 Sign out Monetization queue Creator liability Creator statement Sett |
| money | Money switches | — | ve API · v1.0.0 Sign out Master switch Live API Money OFF Money Off = the app hi |
| paymethods | Payment Methods | — | Live API · v1.0.0 Sign out UPI UPI on UPI intent (open a UPI app) UPI collect (e |
| plans | Backstage Pass | — | ve API · v1.0.0 Sign out Backstage Pass plans · 2 Live API Saved Prices are in e |
| countries | Country pricing | — | Live API · v1.0.0 Sign out Country pricing · 4 Live API Saved Each country liste |
| boosts | Boosts | — | Sign out Ad slabs Live API Saved Boosts appear only for viewers in an enabled sl |
| stash | Stash | — | gn out Stash products · 3 Live API PRODUCT CREATOR PRICE KIND STOCK STATUS Free  |
| plugs | Plugs | — | gn out Keys you enter are encrypted; we never show them again. Saved secrets app |
| allkeys | All Keys | — | 0.0 Sign out All Keys 1 Set 21 Missing 2 To Fix Dev Every key VibeLoop depends o |
| promos | Promos | — | Sign out Promos Live API Feature promos New promo Our own brand promotions — sho |
| uploads | Uploads | — | 0 Sign out 0 files Live API Upload file Resumable uploads up to 1 GB (5 MB chunk |
| pages | Page Studio | — |  · v1.0.0 Sign out Pages Live API Get the Apps New Help Hub, Hit Us Up, House Ru |
| blog | The Loopdown / Fresh Wire | — | opdown / Fresh Wire Live API · v1.0.0 Sign out The Loopdown · Hush Notes · Fresh |
| reviews | Reviews Desk | — | PI · v1.0.0 Sign out Feature switches Live API Reviews Master switch for all rev |
| speakup | Speak Up Desk | — |  API · v1.0.0 Sign out Speak Up desk Live API Speak Up Reports and tickets from  |
| grievance | Grievance Desk | — | ve API · v1.0.0 Sign out Queue Mine Overdue TICKET CATEGORY DUE ASSIGNEE SU-7KQ2 |
| helpcentre | Help Centre | — |  · v1.0.0 Sign out Help centre Support hours Categories & welcome Contacts Stats |
| supportdesk | Vibe Desk | — | 1.0.0 Sign out Vibe Desk Tickets Departments & routing Reports Support tickets s |
| compliance | Compliance | — |  v1.0.0 Sign out Needs attention Grievance officer page not published (IT Rules  |
| pulse | Vibe Pulse | — |  v1.0.0 Sign out Vibe Pulse Last 1 day Last 7 days Last 30 days Last 90 days Act |
| creators | Creator Desk | — | PI · v1.0.0 Sign out Creators Most followers Most active Most reported CREATOR F |
| hooddesk | Hood Desk | — | 1.0.0 Sign out Hood management Open Staff never see Hood messages here — only wh |
| copyright | Copyright Desk | — | ve API · v1.0.0 Sign out 0 notices open taken down countered rejected restored A |
| rights | Rights Registry | — | Live API · v1.0.0 Sign out Rights registry pending review 0 approved 0 suspended |
| uploadrights | Upload Rights | — |  API · v1.0.0 Sign out Upload rights queue open approved rejected taken down Not |
| stickers | Sticker Watch | — |  API · v1.0.0 Sign out 0 stickers All kinds quiz slider question countdown link  |
| settings | Cockpit | — | 0 Sign out General Security Moderation Monetisation Notifications Content Privac |
| emoji | VibeMoji Vault | — | ve API · v1.0.0 Sign out Reaction set Shown on Loops, Sparks and chat Vibe Heart |
| features | Trendcheck | — |  v1.0.0 Sign out Unique capabilities 337 200 PRD + 150 social − 13 overlaps Prev |
| search | Seek | — |  out Search Users (name, email, @handle), posts, Loops, promos, uploads and audi |
| learn | Levelup | — | 0 Sign out STAFF GUIDES How VibeLoop admin works Short how-tos for the jobs staf |

## Findings
- No admin page crashes. The one failing call is Work Pricing → /admin/prices (404) because the price book (#278) is not merged yet; the page says so.
- "Empty" sections on staging are pages with no data yet (render queue, OTP log, presets, rights, finance totals) — the controls exist; they fill as the app is used.
- Revenue Pulse: demo USD chart replaced by real paid orders in ₹ (this branch).

