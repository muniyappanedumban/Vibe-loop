# First Google Play release: evidence, blockers, decisions (#389)

Prepared on 30 Nov 2026 on top of #388. **Prepare only.** Nothing was deployed, pushed or changed in Play Console. "Read" = read in the code,
not tried on a phone. The answers below are proposals: the owner approves each one, for the exact build that is uploaded. Not legal advice.
**The release doesn't match the Play answers until the blockers in section 8 are closed.**

## 1. Age
| Point | State |
|---|---|
| Lowest age | 15 in the server; an admin can't set less, and an older saved 13 counts as 15. App, website and legal drafts say 15 |
| App sign-up (`/auth/register`) | Asks for the date of birth. With `FIRST_RELEASE` also if an admin or a country layer turns the age gate off (keep it on: the app hides its field when it is off) |
| Old sign-up (`/auth/signup`, used by the website's form) | **Asked no age and proved no address.** Closed by `FIRST_RELEASE`; the website form then shows "Please create your account in the VibeLoop app". To do: replace the form. base2 (9f1350f9) adds the age check there; keep this door closed at that merge |
| Google and one-time codes | Read: they only sign in accounts that exist |
| A date of birth | Is what the person types; it isn't proof of age |
| Accounts of people under 15 from before | Production had 1 user on 30 Nov (#388); nobody's age was read. Count again before the release. If any: the owner decides (close, with export and notice). No script was run |

**15 to 17 is closed by default (`UNDER18_SIGNUP=0`), although the owner chose 15+.** Two reasons:
1. The consent isn't verifiable: the child types the "parent's" email and then the code. Nothing shows that the person is an adult or the parent, and the child's data is saved first.
2. It doesn't cover everything. A search of the code found that **30 of 705** signed-in user write routes ask for it (through `write_limit`). It is a static count
   (some routes are harmless, some may be missed), but it includes calls, reactions and Blinks. The setting's text "every write waits" is wrong.

If someone under 18 already has an account, `FIRST_RELEASE` asks for consent where the code asks at all. Reports say India's DPDP Rule 10 (verifiable consent) applies from about 13 or 14 May 2027; a lawyer has to check the Gazette and what applies before. Our own policy already promised verified consent.
Google's age groups are 13-15, 16-17 and 18+. **None is "15+"**; 13-15 also covers ages we refuse. "18 and over" alone fits the prepared state and allows Google's Restrict Minor Access.

## 2. Ads
The owner told vibeloop1 "no ads". dendo-93 then reported a change to "yes". **The two conflict and the owner has to confirm.** Until then `NO_ADS=1`.
It has its own switch, so the answer can change without touching the age rules. **Play Console already says Ads = Yes (saved by dendo-93, not sent): it doesn't match this release.**
With `NO_PAYMENTS=1`, the `ads` feature and wallet top-ups are off as well, so business ads would also need a decision on how they are paid for.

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
**If ads are confirmed:** there is no ad network, ad SDK or advertising-ID code in `package.json` and `mobile/src`. Our server stores who saw or clicked which
campaign, when and where. The app labels ads "Sponsored" with Why, Hide and Report. Personalised ads are refused under 18 and without a known adult age, but ads that aren't personalised can reach minors:
rules for each ad type must be checked first. The terms promise no ads in Hush conversations, calls and Vault. The API's `/safety` page says "No ads in Hush", so the chat list,
Moods and Channels would break that. The open ads faults (PREDEPLOY list, ads chain 7887bd91 → 76561e15) come first. `NO_ADS=0` alone turns nothing on: the admin switches decide then.

## 3. Pages
| Page | State |
|---|---|
| `/delete-account` | New, with the app steps and a request by email without the app. DENDO and VibeLoop named. Waiting, kept data and delays match `ERASURE_HOLD` and 39 (erasure may wait) |
| `/child-safety` | New: what isn't allowed (CSAE), reporting, what we do, contact |
| `/privacy`, `/terms` | Drafts: 15, 15 to 17 closed, mobile number and date of birth, location including Orbit, no ads in the first version, delete link |
| `/safety` | Two false lines replaced (no live location sharing; guardian consent) |

All of these are on the website only; on 30 Nov dendo-93 found production's `/delete-account`, `/account-deletion` and `/child-safety` "not found" (404). **They must be live before their links go into Play.**
The owner must approve the words and be able to keep them: someone reads support@dendo.store every day, knows how to handle CSAE reports (remove, keep evidence safely, report as the law says) and can speak for enforcement. No automatic CSAM scanner is connected.
The API has its own older `/delete-account` and `/safety`. Use one page each, and correct the API texts.
With `ERASURE_HOLD=1`, requests are taken but no account is erased. **That can't stay after launch:** Google doesn't accept only freezing an account. Task 39 has to be live, and the hold off, soon after launch, before the first deletion is due.

## 4. Reporting in the app (read)
A post's menu has Report post; Moods have Report; chat requests have Block & report; Speak Up takes reports about anything. Speak Up's categories include harassment, violation, intimate imagery and
self-harm, **but none for child safety**. Google requires a way to report in the app. A clear "Child safety" choice that goes to the front of the queue is recommended before release. It isn't built.

## 5. Google review login (design only: not built, owner approves first)
Google needs a login that always works, from anywhere and without a one-time code. **The app has no password field**: it signs in with codes only, or with a second device (also unsuitable).
The server has `/auth/login` and the app's `signIn()` exists, but no screen uses it. No route sets a password. The website's sign-in can't show the app to a reviewer.
- **Recommended:** one ordinary account ("creator", adult, no staff role, no money, made-up posts, with dummy friends to chat with) and an "Email and password" screen that calls the existing `/auth/login`. It must not skip any code, so `DEMO_OTP` stays 0.
  A command run on the server by the owner creates it, asks for the password hidden, never prints or logs it, and can switch it off (password removed, all sessions ended, audit line). Only this account can have a password, so the screen opens nothing for others.
  Limits stay (tries, device alerts). The account has two-step sign-in off, and the server sees that the account can't change its email, phone or security, pay, or message real people.
- **Needed first:** an account of its own (no phone, so `auth.requirePhone` stays off), a decision on those limits in the server, and two readers (it is a sign-in door). The owner types the password in Play Console. No session sees it.
- **Not recommended:** a fixed code, a code that works for one number, demo codes, or a shared inbox for real codes. A shared inbox is allowed by Google but can be lost, and it sends a working sign-in code to more people.
- After the review: switch it off only when no review or update is waiting; change the password after each review.

## 6. Facts for the Play answers (proposals)
**Data safety** (read; the owner checks every line against the build and the live settings):
| Data | Why | Notes |
|---|---|---|
| Name, email, phone, @ID, date of birth | Account, sign-in, safety | Phone is asked for in the app's sign-up. A password hash only if the account has one |
| Photos, videos, audio, files, messages, comments, posts | App functions | Optional. Messages are stored on the server. **Don't claim end-to-end encryption**: it isn't released |
| Approximate and precise location | Place tags, nearby, chat places, Orbit live sharing | Optional. An older manifest asks for both, with no background permission |
| Health information | Emergency Card: blood group, allergies, medicines (shown to chosen friends) | Off with NO_HEALTH=1; without it, on by default |
| Other people's contact details | Emergency Card contacts (off with NO_HEALTH), guardian, nominee | No phone contacts access found |
| Purchase history, payout details (KYC, bank) | Only if money is on | Stays OFF: then the answer depends on whether the screens are in the build |
| App activity: views, searches, reactions, time in the app | Functions, ranking, wellbeing | Ad views and clicks only if ads are on |
| Device IDs (push token), device name, IP address | Notifications, safety, sign-in alerts | |
| Error messages from the app | Keeping it working | Sentry is optional on the server; no crash or analytics SDK was found in `package.json` |

Sent to others when switched on: AWS (hosting, storage), Expo and Google FCM (push), MSG91 (codes by SMS/email), payment providers, AI providers (if a key is set), LiveKit/TURN for calls (our host). Whether
each counts as "sharing" or as a service provider is a question for the owner's adviser. Encrypted in transit: production builds use HTTPS; calls and other links must be checked in the build. Deletion can be requested.
**SDKs** (`package.json`): Expo modules, React Native, WebRTC, LiveKit, Matrix crypto, TweetNaCl, NetInfo, AsyncStorage. `google-services.json` is for FCM. **The final bundle's merged manifest and SDK list must be checked**; the manifest above is from an older build (47b9cd33),
not this one. That one also asks for old storage, Bluetooth, microphone, camera, biometrics and a media-playback foreground service (which needs its own Play declaration if it stays). None of it proves the new build.

**Financial features:** the code has tips, gifts, memberships, subscriptions, a shop, payouts with KYC, ad wallets and bill splitting (Hush Tab, Shared Budget: no money moves). No loans were found by reading. All payments stay OFF:
`NO_PAYMENTS=1` makes every money switch count as off, refuses every new order (so also ad-wallet top-ups: no payment page is made) and payouts (tested). Auto-recharge: no code that charges by itself was found; the setting is only stored.
Payment, payout and ad screens are still in the app. Proposed answer only after the Play build shows that none can be reached: "My app doesn't provide any financial features". Hush Tab and Shared Budget record who owes what and move no money: the owner checks whether "Other" fits better.
**Play Billing:** these digital goods use Razorpay or Cashfree links. Google normally requires Play Billing for digital goods, with regional options. **Payments stay off, with no way to reach a payment page from the Play app,** until this is checked for each item and India's current rules.
**Health:** the Emergency Card holds medical information; add-ons include workouts; Wellbeing shows screen time; Mood is a status. Don't answer "no health features" while the Emergency Card is on. `NO_HEALTH=1` turns the Emergency Card and Workout Pair off in the server (tested: 403, and nothing is deleted). Their entries in the app still have to be checked in the Play build.
Still on, for the owner to decide: Mood Weather, Check-in Circle and Habit Buddies (mood check-ins, habits), Wellbeing (screen time, breaks, bedtime). "Stress management, relaxation, mental acuity" or "Sleep management" may fit these, so **don't answer "no health features" yet**. Safest: switch those three off too and read the Wellbeing texts again.
The launch choices (health, payments, no Hush ads, no ads under 18) come through dendo-93, who says the owner left them to it. All of them are the closed side.
**Content rating:** users interact, chat, call, share photos and videos with people they don't know, and may share location. There are anonymous notes in groups. Purchases: only if on. Answer as a social app with user content. Government app: no (owner).

## 7. Store text (owner's approval as reported by dendo-93) against the code (read, no phone test)
| Claim | Result |
|---|---|
| Share photos, videos and moments | Supported (picker, `/posts`, Blinks). Real media on the production build untested |
| Discover posts, follow people | Supported |
| Message friends, join group chats | Supported. "Join" may mean an invitation from a member |
| Make calls | In the code (WebRTC/TURN). **Untested** on two phones with production's TURN. Don't publish this claim before that |
| Make something new, share ideas, find your community | Supported (studios, Hoods). General wording |
| Manage your privacy | Supported, but **open faults weaken it**: LifeReel (below), and the block and visibility items on the PREDEPLOY list |
| Choose who can message you | Supported: everyone, friends or nobody. Test each choice in direct, group and request chats |
| Block or report accounts | Block is on the profile. A person can be reported through Speak Up; a direct "Report account" button on a Glow profile wasn't found. Test it before this claim |
| Dendo, Dharmapuri, support@dendo.store | Matches the website. The owner confirms that the mailbox is read |

Not claimed: age, earning, no ads, end-to-end encryption. Keep it like this. Screenshots and the 1024x500 banner don't exist yet. They must come from the release build with made-up data.

## 8. Blockers, in this order
1. **The release itself:** #388 (deploy, S3, rollback, restore), a green full run of the final commit, and the PREDEPLOY list (sign-up takeover among it). The live version is from 27 Nov.
2. **LifeReel, HIGH, also on develop (checked here):** `build()` takes all the owner's posts without asking their audience, so a shared reel can show text from a Circle post. With vibeloop2. Until it is fixed, set `features.lifeReel` off.
3. **15 to 17:** verifiable consent, every write covered, and legal advice. Or an 18+ launch (the owner's decision).
4. **Ads:** the owner's confirmation. Then the app, the terms and the Play answer must say the same.
5. **Deletion:** 39 live, the hold's end planned, both pages live.
6. **Child safety:** the owner's words, a responsible person and procedure, the "Child safety" report choice.
7. **Review login:** approval, building, two readers, a test on the Play build.
8. **The upload build:** merged manifest, SDKs, permissions, Data safety check, real phones (calls, media, block, report, delete, codes). Codes need MSG91 live; its exposed-key risk is still open.
9. Payments and Play Billing, the Emergency Card, screenshots and the banner, legal reading.

## 9. Merging
- **#388:** this branch contains it (with the privacy stops of rollback B). The order is #388, then 39 (read `purge_due` by hand: 39's `repair()` first), then this one's few lines.
- base2: keep `old_sign_up_closed()` as the first line of `/auth/signup`, and keep 15 in `check_age`, `user_app.py` and the app. base2's `may_sign_up` calls `check_age`, so it gets the rules.
- Ads chain, promotions: `no_ads()` must stay in `promo_settings.live/public`, `promotions.candidates`, `spark_boost` and `routes_app_family`. Any **new** ad place must ask it, including Hush places. Add it to `test_no_ads_whatever_the_settings_say`.
- **Rollback** to 88abe86 loses every rule of this branch (age, ads, payments, health) (that version has none of this code). So: no rollback B after a public launch without closing sign-up first (`access.signupOpen` doesn't close everything there; check it), with ads off in the admin settings too.

## 10. Google and law sources (read through search results on 30 Nov; check the live pages before answering)
Child safety standards: support.google.com/googleplay/android-developer/answer/14747720 · Target audience: …/answer/9867159 · Account deletion: …/answer/13327111 ·
Sign-in details: …/answer/15748846 · DPDP dates: secondary sources only (amsshardul.com, azbpartners.com).
