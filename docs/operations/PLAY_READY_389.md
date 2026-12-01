# First Google Play release: evidence, blockers, decisions (#389)

Prepared on 30 Nov 2026 on top of #388. **Prepare only.** Nothing was deployed, pushed or changed in Play Console. "Read" = read in the code,
not tried on a phone. The answers below are proposals: the owner approves each one, for the exact build that is uploaded. Not legal advice.
**The release doesn't match the Play answers until the blockers in section 8 are closed.**

**Owner's decisions (30 Nov, to vibeloop1):** 18+; no ads; payments, Lifecard, Fitpair, Mood Weather, Check-in Circle, Habit Buddies and LifeReel off; Wellbeing to be checked; Child safety report option and review login to be prepared.

## 1. Age: 18+ (owner, 30 Nov)
| Point | State |
|---|---|
| Lowest age | **18 in the code** (`first_release.MIN_AGE`), with or without any setting. An admin can't set less; an older saved value or a country layer can't make it lower (tested). More than 18 counts |
| App sign-up (`/auth/register`) | **Always** asks for a date of birth and 18, also with the age gate, `FIRST_RELEASE` or both off (tested). The app always shows the field |
| Old sign-up (`/auth/signup`, the website's form) | Always asks for a date and 18 too (tested). `FIRST_RELEASE=1` closes it, because it doesn't prove the address. Replace the website form before launch |
| Google and one-time codes | Read: they make no account. **Open (vibeloop5 writes it as text): a sign-up begun before the release can still be finished without the 18 check** |
| A date of birth | Is what the person types; it isn't proof of age |

**Plan for accounts of people under 18 (nothing was run; live data unchanged).** Production had 1 user on 30 Nov; no age was read. (1) Right before the release, count read only: marked `teen`, a date of birth under 18, and no date at all.
If all are 0, nothing more is needed. (2) Otherwise the owner decides with legal advice; recommended: tell the person, allow export, then close the account through the normal deletion (with its waiting time, never by a script).
(3) Until then a marked minor stays private and needs a granted consent where the code asks for it. That covers only **30 of 705** user write routes (static count), so it isn't a block: such accounts must be dealt with before launch. (4) Accounts without a date: ask for it (base2 has `/me/birth-date`, which must refuse or report under 18).
Legal basis and reporting: the owner's lawyer. **Play's target age: proposed "18 and over" only**; Restrict Minor Access can then be chosen.

## 2. Ads
**No ads in the first version (the owner's final word, 30 Nov). `NO_ADS=1`.** Play Console: dendo-93 reported that it would set Ads to No (unsent); vibeloop1 hasn't seen it.

| Place | Kind | With NO_ADS=1 |
|---|---|---|
| Glow: feed, explore, Flicks, Blinks (`/ads/slot`) | Business campaigns and our own "Boosts" ads, from our server | none (tested with settings and slabs on) |
| Hush: chat list, Moods, Channels, directory | The app has the places; this server's `/ads/slot` doesn't accept them, so they get nothing. Ads there need a later server | none |
| Promotion Centre (home, explore, launch, feed, Flicks, Blinks, web) and in-app messages | Brands and our own | none (tested) |
| "From VibeLoop" promos | Our own | none (tested) |
| Spark Boost | Paid or awarded reach, labelled "Boosted" | doesn't deliver, can't be bought (tested) |
| "Our apps" (Dendo, Nxa Ride) | Our other apps: treated as ads to be safe | hidden (tested) |
| Announcements | Only "security" ones are shown while promotions are off | others wait |

Not stopped: people's own paid posts, shop tags, deals and lead forms (what users post), advertiser accounts and their top-ups (money must be OFF), and the website's
"Advertisers" pages. Check these before answering "no ads".
There is no ad network, ad SDK or advertising-ID code in `package.json` and `mobile/src`. Proposed Advertising ID answer: **No, only after the merged manifest of the Play build shows no `AD_ID` permission.** An existing manifest of an older build has none, which proves nothing for the new one. If ads come later: new terms and Play answers first, then the open ads faults and a new check of every place.

## 3. Pages
| Page | State |
|---|---|
| `/delete-account` | New, with the app steps and a request by email without the app. DENDO and VibeLoop named. Waiting, kept data and delays match `ERASURE_HOLD` and 39 (erasure may wait) |
| `/child-safety` | New: what isn't allowed (CSAE), reporting, what we do, contact |
| `/privacy`, `/terms` | Drafts: 18+, mobile number and date of birth, location including Orbit, no ads in the first version, delete link |
| `/safety` | Wrong or old lines replaced (live location, teens, guardian consent, reporting) |

All of these are on the website only; on 30 Nov dendo-93 found production's `/delete-account`, `/account-deletion` and `/child-safety` "not found" (404). **They must be live before their links go into Play.**
The owner must approve the words. By dendo-93's report the contact is the Founder at support@dendo.store, and the owner confirmed this ("founder confirmed"). The team must be able to keep the words: someone reads support@dendo.store every day, knows how to handle CSAE reports (remove, keep evidence safely, report as the law says) and can speak for enforcement. No automatic CSAM scanner is connected.
The API has its own older `/delete-account` and `/safety`. Use one page each, and correct the API texts.
With `ERASURE_HOLD=1`, requests are taken but no account is erased. **That can't stay after launch:** Google doesn't accept only freezing an account. Task 39 has to be live, and the hold off, soon after launch, before the first deletion is due.

## 4. Reporting in the app
**"Child safety" is now the first choice in Speak Up** and in Privacy & Safety's report choices. It shows 112, 1098 and "don't download, copy or send". The server marks it urgent (first in the queue) with a 24-hour target (tested); staff can filter it. An older app doesn't have it.
A post's menu has Report post; a Glow profile's menu has Block and Report (Speak Up about that person); chat requests have Block & report; Moods have Report. Post reports have no reasons. Not tried on a phone. The 24 hours are an internal target, not a promise on the page.

## 5. Google review login (written for security review; **not approved, not used, no account, no password**)
Google needs a sign-in that always works and needs no one-time code. It uses what exists: `POST /auth/login`. **No code is skipped, there is no special sign-in, and `DEMO_OTP` stays 0.**
vibeloop3 and vibeloop5 read 4e1c3a93 separately: **not OK.** What they found is repaired here unless it says "open"; both have to read the repair.
- **App:** "Sign in with a password" works for **every** account that already has a password, as the server already does; two-step sign-in is still asked. Limits and alerts stay. Before the release, count read only (by role and `email_verified`, no hashes or addresses) who has a password; anybody unexpected is the owner's decision.
- **Account** (`backend/app/review_account.py`): one reviewer and two test friends, adults by their date, no staff role (and they can't get one), private, hidden. Random @IDs: **never publish them**, or others can use up the sign-in tries (10 in 15 minutes; the limit stays).
- **Who signs in:** only the reviewer, only with the password, only while one is set. Email and phone codes, Google and other devices are refused for all three accounts, in the function where sign-ins end (tested).
- **Limits on write requests:** a short list; **everything else is refused, also routes added later.** A test lists every effective route and fails if a write route has no guard or a new kind of route appears. Allowed: text posts and comments that name nobody (no uploads), messages (no contact cards), reactions, blocks inside the group, reports about the group or nothing (they never count against a real person's post; urgent ones 5 a day), one-to-one calls inside the group, sign-out. Not allowed: uploads, follow and unfollow, email, phone, security, profile, settings, money, deletion, group calls, anybody else.
  **Reading isn't limited** (it can also write read marks and view counters). Plain text can name somebody without telling them.
- **Owner's commands:** `create` (shows the @ID), `password` (hidden typing only; refused if the terminal would show it; at least 16 characters), `off` (password away, sign-ins ended, open codes used up), `status`. All but `status` are in the audit log. No expiry. Use a mailbox that has no other account and that only the owner reads. The owner types the password in Play Console; no session may see it.
- **Open, and it blocks the account:** (1) **a live connection (/ws) that is open when a sign-in ends stays open, for every account (older).** vibeloop2 writes the repair; until then `off` isn't complete without an API restart. (2) The reviewer can't try photos and videos, because uploads are off until the media fault (section 8) is repaired. Google may want to try them. (3) As an outsider, signed in and signed out: check that the group's posts and media don't appear in search, tags, feeds and the public site.
  (4) A race between a sign-in and `off` with two connections isn't tested; muting and reconnecting in calls are refused (`call.state`, `call.reoffer`, `call.reanswer`) and have to be tried. (5) The reviewer can't delete the account: check Google's current rules, the owner decides. (6) Real people's requests to these accounts (follow, group chats). (7) The address lock at the merge (`create` needs `SP.hold`).
- Its Speak Up tickets go to the real staff queue and must never be closed, hidden or delayed automatically. A label for staff isn't built. Check the sign-in before each review; after it, use `off`, and set a new password before the next one.

## 6. Facts for the Play answers (proposals)
**Data safety** (read; the owner checks every line against the build and the live settings):
| Data | Why | Notes |
|---|---|---|
| Name, email, phone, @ID, date of birth | Account, sign-in, safety | Phone is asked for in the app's sign-up. A password hash only if the account has one |
| Photos, videos, audio, files, messages, comments, posts | App functions | Optional. Messages are stored on the server. **Don't claim end-to-end encryption**: it isn't released |
| Approximate and precise location | Place tags, nearby, chat places, Orbit live sharing | Optional. An older manifest asks for both, with no background permission |
| Health information (feature off in this release) | Emergency Card: blood group, allergies, medicines (shown to chosen friends) | Off with NO_HEALTH=1; without it, on by default |
| Other people's contact details | Emergency Card contacts (off with NO_HEALTH), guardian, nominee | No phone contacts access found |
| Purchase history, payout details (KYC, bank) | Only if money is on | Stays OFF: then the answer depends on whether the screens are in the build |
| App activity: views, searches, reactions, time in the app | Functions, ranking, wellbeing | Ad views and clicks only if ads are on |
| Device IDs (push token), device name, IP address | Notifications, safety, sign-in alerts | |
| Error messages from the app | Keeping it working | Sentry is optional on the server; no crash or analytics SDK was found in `package.json` |

Sent to others when switched on: AWS (hosting, storage), Expo and Google FCM (push), MSG91 (codes by SMS/email), payment providers, AI providers (if a key is set), LiveKit/TURN for calls (our host). Whether
each counts as "sharing" or as a service provider is a question for the owner's adviser. Encrypted in transit: production builds use HTTPS; calls and other links must be checked in the build. Deletion can be requested.
**SDKs** (`package.json`): Expo modules, React Native, WebRTC, LiveKit, Matrix crypto, TweetNaCl, NetInfo, AsyncStorage. `google-services.json` is for FCM. **The final bundle's merged manifest and SDK list (Gradle `releaseRuntimeClasspath` and the bundle's dependency data) must be checked. #390's check build (develop) has `allowBackup=true` and library services for location and screen sharing without their permissions: turn backup off, and remove or declare the services**; the manifest above is from an older build (47b9cd33),
not this one. That one also asks for old storage, Bluetooth, microphone, camera, biometrics and a media-playback foreground service (which needs its own Play declaration if it stays). None of it proves the new build.

**Financial features:** the code has tips, gifts, memberships, subscriptions, a shop, payouts with KYC, ad wallets and bill splitting (Hush Tab, Shared Budget: no money moves). No loans were found by reading. All payments stay OFF:
`NO_PAYMENTS=1` makes every money switch count as off, refuses every new order (so also ad-wallet top-ups: no payment page is made) and payouts (tested). Payment pages made before are not given out again either: retry, renewal and order lists (tested; the renewal only by the order of its code). **A link somebody already has still opens at the provider:** check for open orders before the release. Status checks, webhooks, receipts and refunds still work. Auto-recharge: no code that charges by itself was found; the setting is only stored.
Payment, payout and ad screens are still in the app. Proposed answer only after the Play build shows that none can be reached: "My app doesn't provide any financial features". **Hush Tab and Shared Budget** are notes of who spent or owes what. They hold or move no money, link no bank and give no advice, so by reading they aren't a payment, wallet or lending service. They are budgeting tools, though: if Play's form has a matching choice or "Other" fits, declare them, or switch both off (`addons.hush.tab`, `addons.hush.sharedBudget`) for the clearest "no financial features". Recommended: off in the first release; not done, because the owner hasn't asked for it.
**Play Billing:** these digital goods use Razorpay or Cashfree links. Google normally requires Play Billing for digital goods, with regional options. **Payments stay off, with no way to reach a payment page from the Play app,** until this is checked for each item and India's current rules.
**Health:** the Emergency Card holds medical information; add-ons include workouts; Wellbeing shows screen time; Mood is a status. Don't answer "no health features" while the Emergency Card is on. `NO_HEALTH=1` turns **Lifecard (Emergency Card), Fitpair (Workout Pair), Mood Weather, Check-in Circle and Habit Buddies** off in the server (the config says off; Lifecard, Fitpair and Mood Weather answer 403 in the tests; Check-in Circle and Habit Buddies are only read; nothing is deleted). The app hides entries whose switch is off (read). Direct links to the screens still have to be tried on the Play build.
**Wellbeing (read):** screen time, a daily limit, break reminders, a bedtime window with quiet notifications, quiet mode. It stores app use, not sleep, health or stress, and gives no advice. It is a digital-wellbeing tool, so it can stay on. Keep "health", "sleep better" and "stress" out of its texts and the listing. Safety phone numbers (SOS Lane) aren't health tracking.
**Proposed Health answer: "My app does not have any health features"**, only if the five are off in the live config and can't be reached in the Play build, and the owner agrees with the Wellbeing reading. Other add-ons (for example Mood status, gratitude, focus timers, breaks) were searched by name only: look through the Play build's add-on list too. LifeReel is off (`NO_LIFEREEL=1`: opening and sending shared ones too; tested; cards already in chats stay).

**Content rating:** users interact, chat, call, share photos and videos with people they don't know, and may share location. There are anonymous notes in groups. Purchases: only if on. Answer as a social app with user content. Government app: no (owner).

## 7. Store text (owner's approval as reported by dendo-93) against the code (read, no phone test)
| Claim | Result |
|---|---|
| Share photos, videos and moments | Supported (picker, `/posts`, Blinks). Real media on the production build untested |
| Discover posts, follow people | Supported |
| Message friends, join group chats | Supported. "Join" may mean an invitation from a member |
| Make calls | In the code (WebRTC/TURN). **Untested** on two phones with production's TURN. Don't publish this claim before that |
| Make something new, share ideas, find your community | Supported (studios, Hoods). General wording |
| Manage your privacy | Supported, but **open faults weaken it**: media links (blocker 13), LifeReel (below), and the block and visibility items on the PREDEPLOY list |
| Choose who can message you | Supported: everyone, friends or nobody. Test each choice in direct, group and request chats |
| Block or report accounts | Block is on the profile. A person can be reported through Speak Up; a direct "Report account" button on a Glow profile wasn't found. Test it before this claim |
| Dendo, Dharmapuri, support@dendo.store | Matches the website. The owner confirms that the mailbox is read |

Not claimed: age, earning, no ads, end-to-end encryption. Keep it like this. Screenshots and the 1024x500 banner don't exist yet. They must come from the release build with made-up data.

## 8. Blockers
| # | Blocker | Who / needs |
|---|---|---|
| 1 | **No release commit yet:** this branch, 39, sign-up and recovery, payments and the PREDEPLOY list have to become one commit with a green full run | vibeloop1 stacks; vibeloop6 runs; reviews first |
| 2 | Sign-up and recovery: group31's 4 red cases were read by vibeloop5: 3 are the expected red of the reproduction a39bc745; 1 (recovery) looks like a test fault, and the repaired test has to run. Sign-up takeover is open on develop | vibeloop5, then vibeloop6 |
| 3 | 39 (deletion waits for open money): full Postgres run, then merge with the hold | vibeloop2, vibeloop6 |
| 4 | #388: S3 check on the host, memory, restore and rollback rehearsal. Rollback B may not be used: its privacy list is unfinished | vibeloop1, vibeloop2; the owner's cost OK |
| 5 | Review login: rereading by both security readers, the open /ws repair (vibeloop2), and section 5's other open points. Unfinished sign-ups and 18 (vibeloop5). Then the owner's yes before any account exists | vibeloop3, vibeloop5 |
| 6 | Pages: the owner approves the words (lawyer recommended), then they must be live. The website form, "Advertisers" pages and the API's own /safety and /delete-account texts must match | owner, vibeloop1 |
| 7 | Deletion must really happen: 39 live and the hold off before the first due date | owner's word after 39 |
| 8 | The Play build: merged manifest, SDKs, permissions, Data safety, real phones (calls, media, block, report, delete, codes), screenshots and the banner | a build needs the owner's word |
| 9 | MSG91 live for codes; its key is noted as exposed | owner |
| 10 | Accounts under 18: the count before the release (section 1) | vibeloop1 on the day |
| 11 | CSAE procedure: who removes, keeps evidence and reports. No CSAM scanner is connected | Founder |
| 13 | **Media links (repair in code: 919886a3 + chat links 8f2afd30, UNRUN, readers owed). After it: "A private file opens by a link for at most 5 minutes (paid files 5 minutes, chat files 15 minutes). Someone who loses access (leaves a group, is blocked, refunded or erased) can't open it with a new link, and a link given earlier stops within that time. Copies a browser or a shared cache already holds from before this release may stay readable for up to a day. Evidence and proofs never get a link: they open only through their case." Before release: `python -m app.media_closing` (counts only). Piece two 613f4ba8 (UNRUN): "Files in Inner Circle, \"Only me\", private-account, deleted and ended posts and Blinks close only after the backfill (`python -m app.media_scope --dry-run`, then `--yes`) has run on release day with the owner's yes. Until then, older files keep today's rule: they open by their link. Don't claim before that run that old private posts' files are closed. New posts and changes after deploy are covered at once." Before the repair, HIGH (also develop):** by reading, anybody with the link can open a post's file without signing in, also from private accounts, Inner Circle or deleted Drops, and clean files that are neither public nor in a chat (by vibeloop5's reading also report evidence and proofs). Don't promise that private photos are hidden | vibeloop3 repairs; vibeloop5 and vibeloop2 read |
| 14 | No Maps key at launch (owner, by dendo-93's report): try place search, tags and Orbit without one on the Play build | vibeloop1 |
| 12 | LifeReel privacy fault (HIGH, also on develop: shares don't ask a post's audience). Off in this release; the fix 9b0fb42a isn't run on Postgres | vibeloop2 |

## 9. Merging
- **#388:** this branch contains it (with the privacy stops of rollback B). The order is #388, then 39 (read `purge_due` by hand: 39's `repair()` first), then this one's few lines.
- base2: keep `old_sign_up_closed()` as the first line of `/auth/signup`, and keep 18 in `check_age`, `user_app.py` and the app. base2's `may_sign_up` calls `check_age`, so it gets the rules.
- Ads chain, promotions: `no_ads()` must stay in `promo_settings.live/public`, `promotions.candidates`, `spark_boost` and `routes_app_family`. Any **new** ad place must ask it, including Hush places. Add it to `test_no_ads_whatever_the_settings_say`.
- **Rollback** to 88abe86 loses every rule of this branch (age, ads, payments, health) (that version has none of this code). So: no rollback B after a public launch without closing sign-up first (`access.signupOpen` doesn't close everything there; check it), with ads off in the admin settings too.

## 10. Google and law sources (read through search results on 30 Nov; check the live pages before answering)
Child safety standards: support.google.com/googleplay/android-developer/answer/14747720 · Target audience: …/answer/9867159 · Account deletion: …/answer/13327111 ·
Sign-in details: …/answer/15748846 · DPDP dates: secondary sources only (amsshardul.com, azbpartners.com).
