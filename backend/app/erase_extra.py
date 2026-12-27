"""Account erasure: what the table-by-table purge (routes_trust.purge_user) can't see. A post's row stays (other people's comments point at it) but
nothing the person wrote, drew, filmed or where they were may stay on it; and many features keep private data in KV, keyed by the person, by
something they made, or with the owner inside the value.

KEPT on purpose is listed in KEPT with the reason, so that nothing is left by accident (test_erase_extra)."""
import logging
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M

log = logging.getLogger("vibeloop.erase")

# Every column of posts: emptied with this value, or kept (a reason).
POST_EMPTY = {"text": "", "media_url": None, "media": None, "media_kind": None, "edit": None, "canvas": None, "place": None, "lat": None, "lng": None, "tags": [], "collab": None,
              "sound": None, "poll": None, "lens": None, "bg": None, "slides": None, "mood": "", "interest": "", "pinned_at": None, "publish_at": None, "seed_reactions": {}, "lang": None}
POST_KEPT = {"likes_off": "a yes/no", "comments_off": "a yes/no", "id": "comments and reports point at it", "author_id": "points at 'Deleted account'", "kind": "a word like photo", "hue": "a colour", "shares": "a count", "views": "a count",
             "hidden": "set: nobody sees it", "at": "order of the records", "audience": "circle or public",
             "synthetic": "the AI-made label (ONE LIST 1507): says nothing about the person"}

# KV rows of these namespaces go when one part of the key (parts are split by ':') is the person's id.
BY_PERSON = {"staffformans": "their answers to questions staff added to a form (staff_fields.py)", "work_meta": "what our staff noted on a request of theirs in a work queue: priority, who has it, when it is due", "handyme": "which Handy answers they hid, marked or share with friends, their own numbers and quiet kinds of notices, and how often they used one today", "buzzwait": "how many notices of each kind wait for their evening list", "townaskme": "that they answer questions of their town (Ask my town)", "townaskday": "how many questions they asked today", "townaskh": "which answers they called helpful", "carthere": "their cart: what they sell and where, while it is on", "cartfollow": "whose cart they want to hear about (goes when either leaves)", "areacut": "their report of a power, water or network cut", "areacutday": "how often today", "blooddonor": "their blood group, to be asked (encrypted)", "bloodday": "how many blood requests today", "bloodtold": "how often they were asked today", "bloodyes": "their answer to a blood request", "eldercare": "their medicines and who is told (encrypted)", "eldertook": "when they ticked a medicine", "elderhome": "when they said: I reached home", "storybook": "who may read their story book", "storypage": "the pages of their story book", "shopwords": "their shop's word list", "shopwordsent": "that a word in a comment opened a chat with them", "wabutton": "their chat button", "crossLink": "their linked other apps (encrypted)", "crossday": "posts to other apps today",
             "trust_file": "that they sent a file, as a code the file can't be read out of", "reviewer_name": "the name our staff member signs decisions with", "billauto": "whether their bills come by themselves into Hush (transactions)", "homeoff": "visits they called off as a helper at home", "resume": "where they stopped in long videos", "join": "whether a joining fee was asked of this account, and the place they said (the order itself is a money record)", "bizcoming": "events of a business they said they come to", "family": "their family: who is in it, the yes between two people and what they chose to share (family_people)", "servicepay": "the price of a service they booked or were booked for (the order itself is a money record)", "nogift": "that they take no memberships as a present", "income_yes": "their yes to income by views or a share of ads", "bizclaim": "which place of the map they said is their business", "bizremove": "which listing they asked to take away", "bizlists": "their saved lists of businesses", "sitecheck": "their websites in Check my website, and the last report", "liftwoman": "that our team saw the papers of a woman who drives (Women only in Lift)", "story3d_me": "how they want to see 3D stories", "ownbills": "which bills their office pays and which are on a Tab (own_bills)", "ownpeople": "around our own apps: what they chose to see, their food choices and the way to their door, and who orders for whom (goes when either leaves)", "owntogether": "Order together: an order they started in a chat, and their line in one", "makeroles": "their part in Make and send, as staff", "shoppaper": "what RAJI said about a paper of their store (shop_needs)", "videolook": "the look files they brought for their videos", "jarshare": "savings jars noted together with a friend (goes when either leaves)", "ad_unmarked": "which of their ads are without the mark", "maker_pack": "what is left of the packs they bought", "clean_person": "the admin's rule for their saves without a watermark", "ad_picture_drafts": "their unfinished ad pictures", "mood_keep": "whether they keep their old Moods", "elder": "Elder Mode: their choices and the four people on their call page", "extras_prefs": "their choices: keep my messages, @everyone, friends see my likes, who comments on my stories", "profile_order": "the order of their posts", "chatmove": "locked chat history on its way to their new phone",
             "bizapi_me": "whether businesses may message them through the Business API", "bizapi_report": "their reports about a business (Business API)", "callpart": "reminders to call back, and who asked to be told when they are free (at most a day)", "petcare": "the feelings they kept for their pets", "petplan": "the care list and weight log they wrote for their pets", "petshare": "who helps care for whose pet (goes when either leaves)", "onetapreq": "One Tap requests: the whole row, whichever of the two leaves", "onetapshop": "which One Tap requests their shop takes, and its town",
             "hoodmay": "what a Hood's admins picked them for (posting, inviting)", "bizstamp": "stamp cards: a shop's card, and each customer's stamps at a shop (goes when either leaves)", "famshield": "Family Scam Shield: their choices, and who is whose trusted person (goes when either leaves)", "msgplan": "message plans of their business", "msgplan_got": "which businesses sent them a planned message this week", "bizmute": "businesses they muted for a month (goes when either leaves)", "winback": "Win back: a shop's offers, and the offers a customer got (goes when either leaves)", "shopvisit": "QR to shop visits: a shop's codes and its counts", "myday_ent": "My Day: until when their plan or parts run (the orders stay as money records)", "myday_use": "My Day: how many times they used a priced part on a day",
             "contentPlan": "their 12 weeks of posts and their own words (content_plan.py)", "learndone": "the guides they marked as finished and their certificates (learn_done.py)",
             "brand_kit": "their brand kit in Studio extras: colours, font, logo, words",
             "shopguide": "which guides of the shop they saw", "shoppaperask": "papers the shop asked them for by name", "magicedit_day": "how many Magic Edits they made today (13 Dec)", "magicedit_person": "what the admin set for them in Magic Edit", "ownfont": "the fonts they added", "vibestage": "their VibeStage running orders", "vibestage_on": "the running order used in a live of theirs", "bizinbox": "whether their chat with a business was shared with its team, and that chat's log (41 decisions #31)", "script": "video scripts they own (L1257; the scripts a team member helped write go with their owner)", "bridge_in": "Drops they were asked onto (Creator Bridge)", "handoff": "text and files waiting for their other devices (owner 12 Dec e, 10 minutes at most)", "ssaccess": "a hash of their sealed-sender access key (L1514)", "ssbox": "sealed envelopes waiting for them (L1514)", "ssshare": "a sealed-sender access key one person gave another, sealed (L1514)", "frankproof": "the text a reporter proved a person sent them, on that report (L1531)", "flamewarn": "that they were told a Chat Flame was ending (L1567)", "stickerown": "sticker packs they own (L199; the orders stay as money records)", "dropseries": "their Drop series (L850)", "creator_team": "creator team roles they gave or were given (L1557)", "blinkrepost": "which Blink their repost points at (R187 s21)", "invite_of": "their invite code and how many joined with it (L281)", "invited_by": "whose invite brought them (L281)", "hypecircle": "the group their new public Drops go to (L731 Hype Circle)", "identity": "their creator profile: name, bio, photo, links (multi_identity)", "forge": "VibeForge invitations to them (R167-06; the key holds their id)", "forge_off": "that they turned VibeForge invitations off", "filterhide": "the filters they hid from their own list", "vibeid": "R167-01 who may see which part of their VibeID", "vibeid_link_of": "R167-01 a pointer to their live verify code", "echochain": "R167-09 which Echo their Echo answers", "capsule_drop": "R167-08 which of their Drops a capsule opens on", "capsule_drop_of": "R167-08 the same, by owner", "capsule_place": "R167-08 the place a capsule to oneself opens at (id and name)", "vibeflow": "R167-15 the discovery steps they finished", "hushbiz": "their private Hush business card and settings", "hushbiz_day": "how many offers they sent today", "hushbiz_ok": "which businesses may send them offers, and who agreed to theirs", "vibelink_of": "their own VibeLink code (a pointer)", "phototold": "that they were told of a photo tag once (R72)", "ordervar": "the colour they chose for a Kiosk item (R72)", "phototag": "photo tags of them (R72; the key holds their id)", "friendcode_of": "their own friend code (a pointer)", "e2eesign": "a device's public signing key (e2ee_devices)", "e2eevouch": "which of their devices confirmed which", "e2eeroot": "their first encryption device", "read_hours": "at which hours they read notifications", "taken_down": "what staff took down, for an appeal", "taken_rows": "the removed things themselves, 180 days", "phone_also": "the accounts on their mobile number (R153)", "phone_also_of": "whose number they share", "phone_key": "phones that know this account (hashes)", "phone_ticket": "a sign-in under way", "pwreset": "a password reset code (its hash)", "idea_vote": "which ideas they voted for", "flashcards": "their private flashcards", "study_reminder": "when they asked to be reminded to revise", "hood_saved": "the Hoods they kept for later", "backup_reminder": "when they asked to be reminded to download their data", "group_notice": "when a group last sent them a push", "app_feedback_last": "the week they were last asked for feedback", "comment_rules": "who can mention them, slow mode on their Drops", "contact_find": "that they can be found by phone number", "passkeys": "their passkeys (public keys, names)", "trust_profession": "R129 the profession a person chose", "trust_subject": "R123 person→consent subject_ref link (deleted so kept consents lead to nobody)", "trust_views": "R123 staff file-view counter (key staffid:day)", "notes": "private notes", "notes_in": "notes inbox", "planner": "private planner", "planner_in": "planner inbox", "col_shared": "collections shared with them", "col_order": "the order they put their collections in (UX lane 1)", "notif_digest": "held notices", "campus_code": "a college e-mail code (L997, key <uid>)", "matchban": "kept out of a Match Vibes room (L998, key <match>:<uid>)", "matchside": "their side in a Match Vibes room (L998, key <match>:<uid>)", "matchreacted": "when they last sent each reaction (L998, key <match>:<uid>:<n>)",
             "brief_invites": "whether brands may invite them", "enq_open": "enquiry note", "rate_card": "the prices they ask brands for", "brandquote": "quotations and agreements with a brand (goes when either leaves)", "brandquote_in": "which quotations they got", "peer_me": "whether they are counted in Creators like me", "creator_rewards_me": "whether they take part in creator rewards, their level and what they reached", "pro_profile": "professional profile", "shield_dismiss": "hidden tips", "email_change": "holds an email address", "email_own": "holds an email address and a phone", "late_proof": "the order of an address's accounts", "recovery_cooldown": "", "acct_mode": "account mode",
             "usage_split": "daily use", "app_feedback_any": "how many notes they sent us this week (Send feedback)", "helpVotes": "help votes", "leadinv": "invitations", "ctool": "private notes, research, outlines, requests", "loopx": "private loop notes", "cheer": "cheers inbox", "localtalent": "that they are shown in their state's creator list",
             "guardian": "guardian's name and email", "org_invite": "invitations", "totpUsed": "last 2-step code step", "recovered": "an address given by staff that isn't proved yet", "signup_from": "the phone an unfinished sign-up was begun on", "audienceReview": "their own request for a follower review (R54)",
             "thumbs": "cover suggestions of their videos (R71)", "thumbs_busy": "", "choir": "that they gave a voice clip for the choir of a chat (the clip goes with their media)", "choirhide": "whose voice they did not want to hear in the choir of a chat", "flamefreeze": "the freeze passes they used for a Flame (social engines)", "moment": "their daily moment: when, and which photo (the photo goes with their media)", "lantern": "the light and the wish they let go today (live engines)", "stormok": "that friends may throw colour at their profile picture", "famphoto": "the photo they hung for their family, and its words (the photo goes with their media)", "deckin": "that they joined the Vibe deck", "deck": "whom they said hi to or passed on the Vibe deck (goes when either leaves)", "signupReview": "a staff review of their new account (R71)", "gmatchq": "waiting for a game partner (R77)", "gmatched": "the game they were just paired into (R77)", "ghist": "their match history (R78)", "feedlog": "a sample of feed items shown to them (R71, 7 days)", "suggestlog": "people suggested to them (R71, 14 days)",
             "ent": "one-time unlocks (the orders stay as money records)", "access_pref": "their own on/off choices", "access_uses": "how often they used a gift from our team", "ext_layout": "their pinned, hidden and recent extensions", "access_groups": "groups staff put them in", "short_id_reissue": "a waiting request for a new ID",
             "acadone": "Admin Academy lessons a staff member passed (R90)", "r78prof": "winner details (name, location, skills, address, contact)", "r78winner": "verified winner records", "r78grant": "rewards given", "quiet_held": "titles of pushes held during their quiet hours", "themereport": "which shared themes they reported", "hoodrules": "which Hood rules they accepted", "hoodrsvp": "their answers to Hood events", "intapp": "their internship applications (R78)", "profile_layout": "how their profile is laid out (L67)", "worth_ask": "their answers to 'worth your time?' (L1542)", "drivertip": "thank-yous a buyer noted for a delivery person (goes when either leaves)", "triptix": "My tickets: the tickets, stays, refunds and travellers they wrote down", "contact_note": "private nicknames and notes they wrote about people, and those about them (L1699)",
             "moneynext": "their savings goals, spending limit, freeze, UPI app, bills left for later, and who shows them their spending",
             "rji": "RAJI: their settings, memory, reminders, usage counts, staff overrides and conversation list (R192; the conversations themselves go in the rji conversations step)",
             "savedpay": "their saved ways to pay (a label and a gateway token, never a number)", "msgkey": "their key for first messages", "msgkey_try": "who gave a key, and wrong tries", "postalert": "whose posts they want to hear about, and who wants to hear about theirs", "postalert_me": "the list of those people", "postalert_due": "when their next summary goes out", "storyhide": "who doesn't see their stories",
             "ring": "an order that rings on their phones now", "driverday": "a driver's hours and costs of a day", "helpset": "who they trust in danger", "helpcall": "their calls for help", "shopparcel": "parcels they sent (the body is sealed)", "driverhelp": "a driver's calls for help", "shoplivetell": "that they asked to be told when Quick is ready again (two days at most)", "shoplivetold": "when they last got an alert of the live map", "driverpaper": "that a driver was told a paper ends",
             "fanname": "that they may be named to somebody they follow (Fan river)",
             "walkhome": "their walks home with friends (the place goes when the walk ends)",
             "myplaces": "the places they kept for themselves (Home, Work and others)",
             "liveloc": "where they were sharing their live location (the place goes when the share ends)",
             "learnRouteSaved": "the Learn Route listings they saved (R186)", "learncert": "their proofs and certificates of finished courses", "special": "their special accounts: level, dates, papers, agreement", "specialme": "whether they show the badge", "entSsoLink": "that they connected their company's sign-in", "shareGroups": "their saved groups of people to share with", "friend_ask": "the words they put in a friend request that waits", "invite_gift": "the thank-you ring they got for inviting friends", "photostick": "their photo stickers (the files go with their media)", "duofeed": "the friends they share a video feed with", "calmtime": "their quiet time from strangers", "codetry": "their tries at a post's secret code", "learnRoutePlan": "their Learn Route stops, in their order (R186)"}
# KV rows of these namespaces go when one part of the key is the id of a post by this person.
BY_POST = {"vdubs": "translated voices the author showed", "post_failed": "that a planned post of theirs didn't go out yet, and how often it was tried (Didn't go out)", "crossJob": "where a post went in other apps", "credrepost": "whether our official account may repost it", "video_looks": "what a public video looks like, as numbers", "same_video": "that a video looks like another one, for staff", "licence_price": "the price and words for using their post", "postpath": "the choices under their post (loop_paths)", "codepost": "the secret code of a Drop, its hint and who opened it", "codetry": "tries at that code", "vidcuts": "how long each shot of their video is", "postposter": "a preview picture still to be made (share_page)", "answer_post": "which comment a video answers (social_extras)", "bridge": "the creators named on a Drop (Creator Bridge)", "postver": "earlier versions of a Drop's photos and videos (R187)", "forge": "VibeForge editors of their Drop (R167-06)", "phototold": "", "duckcurve": "how far music ducks in a video Drop (R72)", "phototag": "people tagged on their photo (R72)", "post_reports": "what staff decided after reports of a post", "ctool": "captions, sources and marks of a post", "captions": "caption job", "render": "render job: names the input files", "collab": "collaboration of a post", "duet": "duet job", "duet_off": "", "webviews": "how often a Drop was opened on the website", "timeline": "a video Drop's edit document (R49)", "timelineHist": "its kept versions (R49)", "vsuggest": "automatic edit suggestions of a Drop (R49)", "vdub": "a Drop's dubbing: the person's speech as text, and its result file (R49/R125)", "chosenPost": "the people chosen for a Drop", "membersPost": "a members-only Drop's lowest tier (R105)", "worth_post": "the product named on a post", "worth_ask": "viewers' answers about the Drop (L1542)", "nammaVoice": "an audio Drop's Namma Voice language (L992)", "content_licence": "the reuse terms the author picked for a Drop (L1421)", "embed_off": "", "plink": "private share links of a Drop (L744)", "adult_post": "the 18+ mark on a Drop (R193)"}   # one assignment (vibeloop8 at the fold: three used to overwrite each other)
# KV rows of these namespaces go when value[field] is the person's id.
BY_OWNER = {"shoptrial": "by", "play_token": "user", "play_sub": "user", "play_acct": "user", "townask": "by", "townaskr": "by", "bloodreq": "by", "chanthreadc": "by", "biz_web": "owner", "biz_word": "owner", "biz_visits": "owner", "bizsupply": "owner", "bizplace": "owner", "hoodsponsor": "owner", "lead_list": "owner", "postpath": "by", "ownplanme": "by", "story3d": "owner", "story3d_card": "owner", "story3d_reply": "owner", "story3d_report": "owner", "keyperson": "by", "autorenew": "owner", "friendpic": "by", "friendpic_on": "owner", "mood_kept": "by", "trialvid": "owner", "answer_post": "by", "storycomment": "by", "comment_slide": "by", "movingphoto": "by", "biznum": "owner", "bizrev_reply": "owner", "townspark": "by", "ownfont_file": "owner", "plink": "by", "invite_code": "owner", "invited_by": "by", "gameRounds": "owner", "hushbiz_send": "owner", "moodsong": "owner", "vibeid_link": "owner", "echoparent": "by", "questci": "owner", "questrun": "owner", "voice_intro": "owner", "voice_caption": "by", "vibelink": "owner", "prodvar": "owner", "friendcode": "owner", "wmcopy": "owner", "editcopy": "owner", "glowbiz": "owner", "glowbiz_comm": "owner", "biz_page": "owner", "biz_prof": "owner", "biz_handle": "owner", "biz_taken": "owner", "biz_update": "by", "org_enquiry": "from", "idea": "by", "mood_held": "user", "worth_post": "owner", "worth_review": "by", "sa_raise": "user", "sa_told": "user", "lifereel": "owner", "transfer": "owner", "gifs": "owner", "cutroom": "owner", "studiofx": "owner", "enq": "from", "assistantConv": "user", "intcert": "uid", "copyrightFlag": "uid", "groupBot": "owner", "groupNick": "uid", "groupBoostOf": "uid", "loop_rules": "owner", "townboardc": "by", "towncover": "by", "townmedia": "by", "townfile": "by", "matchmsg": "by", "campus_proof": "by", "inst_member": "by", "campus_email": "by"}
from . import engines26 as _E26      # the engines of 26 Dec say themselves what they keep
from . import avatar_keys as _MA      # their own avatar
BY_PERSON |= _MA.BY_PERSON; BY_OWNER |= _MA.BY_OWNER
from . import avatar_use_keys as _MU; BY_PERSON |= _MU.BY_PERSON
BY_PERSON |= _E26.BY_PERSON; BY_POST |= _E26.BY_POST; BY_OWNER |= _E26.BY_OWNER
# Tables that name a person without a foreign key: rows that are only about this person.
TABLES = [("install_events", "user_id"), ("feature_use", "user_id"), ("ent_scopes", "user_id"), ("ent_requests", "user_id"), ("announcement_acks", "user_id"), ("promotion_events", "user_id"), ("push_sends", "user_id"), ("sealed_otks", "user_id"), ("sealed_to_device", "user_id"), ("sealed_to_device", "sender"), ("sticker_answers", "user_id"), ("media_uses", "owner_id"), ("group_bans", "user_id"), ("glow_asks", "author_id"), ("glow_asks", "creator_id"), ("glow_ask_votes", "user_id"), ("glow_trails", "owner_id"), ("glow_trail_progress", "user_id"), ("post_tags", "author_id"), ("search_names", "user_id"), ("wallet_entries", "user_id"), ("access_grants", "subject_id"), ("emergency_info", "user_id")]   # media_uses: where their files were used; the files themselves go
KEPT = {
    "KV shoppayout": "money records of the shop: what was sent, came back or was corrected, with the number only (a hold on a delivery person's money goes, money_sending.erase)",
    "view_marks, view_days": "how many views of a creator's video counted that day (view_quality.py): numbers that income was worked out from; no viewer can be read out of them",
    "conv_members": "R164: a copy of a chat's member list (Conv.members), which erasure keeps as the chat's own record; the rows match that list and go with the chat",
    "KV tab_remind": "when a shared expense was last reminded: a time, no person (R155)",
    "paper_decisions": "every yes or no about a paper, with the ID only (paper_log.py): the record of what our staff decided; never the paper or its number",
    "income_events": "money record: what a creator earned, with the ID only (income.py); no view, no person who watched",
    "money_books, money_members, money_entries, money_bills": "money_book.erase does them: the own book goes, a shared one goes on with its first manager, rows in others' books lose the person",
    "emergency_requests, retired_short_ids": "R138: a staff opening of someone's emergency info is a legal record of who looked and why (the info itself is deleted); a retired ID is never given again",
    "orders, gifts, memberships, ledger_entries, journal_entries, payout_holds, membership_tiers, spark_boosts, ad_invoices, subscription_events, service_quotes": "money records (tax and accounting law; a quote is the price an order was made at)",
    "payout_transfers, refunds, tax_snapshots, approval_requests, recon_runs, webhook_events, audit, KV disputes": "money and decision records, kept on purpose; how long is a question for the owner, a CA and a lawyer",
    "orders.note, gifts.note": "the person's own words on a money record: OPEN, emptying them is proposed (vibeloop3), not decided",
    "service_quotes, service_credit_accounts, service_credit_entries": "money records: price-book quotes point at orders; the service-credit ledger (tax and accounting law)",
    "marketplace_briefs": "the advertiser's brief (business record); the person's own pitches go (marketplace_applications)",
    "boost_impressions": "counts an advertiser was charged for", "creator_kyc, pro_verify": "identity checks: how long is a legal question for the owner",
    "chat_messages, messages, town_messages": "they stay with the other people and show 'Deleted account' (documented above)", "consent_records": "proof of consent", "rights_strikes, copyright_notices, upload_declarations, incidents": "safety and rights records",
    "sealed_device_changes": "tells other people's devices that keys changed", "lead_responses, ad_conversions": "answers this person gave to a business stay with it / its measurement stays without the person: a legal question for the owner. Answers to THIS person's own forms go with lead_forms (the database cascades): owner question 45",
    "dead letters of OTHER people": "a push to someone else can carry this person's name and words; it isn't found by id: OPEN (a time limit on the table would end it)",
    "KV org, org_seat": "the organisation's own record of its members",
    "ent_activity, ent_batches, ent_campaigns, ent_approvals, ent_deals, ent_payments": "the company's own business record of who did what (LoopVib for Enterprise); what one person may see and their request for a panel go",
    "rji_subscriptions": "R192 RAJI plan periods: a money record like orders (tier, dates, order id; nothing the person wrote)", "KV creator jar/slots/split/costs": "money settings", "KV live_*, loopx qa/exits, others' cheers and rr boxes": "things said in other people's spaces: the id then points at 'Deleted account'; open question for the owner",
}


def has_part(key: str, ids: set[str]) -> bool: return any(p in ids for p in key.split(":"))

def _kv_by_part(db: Session, spaces, ids: set[str]):
    """The key is compared part by part: an id is never matched as a piece of a longer one, and '_' in an id is not a wildcard."""
    for ns in spaces:
        if not ids: return
        keys = [k for k in db.scalars(select(M.KV.key).where(M.KV.ns == ns)) if has_part(k, ids)]
        for k in keys: db.delete(db.get(M.KV, (ns, k)))

DEAD_FIELDS = ("uid", "userId", "user_id")
def _dead_letters(db: Session, uid: str):
    """And those in which THEY are named ("by": a call for help, done ones too). Failed pushes TO this person: title, body, device. Whose it is stands in the payload and at the start of ref ("<uid>:<kind>"); both are compared
    whole. A row with an odd payload is found by its ref. One source today: push (push.py); another one that names its person the same way goes too."""
    from sqlalchemy import func, or_
    from .deadletter import DeadLetter as D
    mine = [D.payload["by"].as_string() == uid] + [D.payload[f].as_string() == uid for f in DEAD_FIELDS] + [D.ref == uid, func.substr(D.ref, 1, len(uid) + 1) == uid + ":"]
    for i in list(db.scalars(select(D.id).where(or_(*mine)))): db.execute(D.__table__.delete().where(D.__table__.c.id == i))

def _safety_notices(db: Session, uid: str):
    """Others' notices that say this person's name: an alarm of theirs, a call for help. Reads every notice (no index on kind and params): for the list of indexes."""
    N = M.Notice
    for i in list(db.scalars(select(N.id).where(N.kind == "safety", N.params["by"].as_string() == uid))): db.execute(N.__table__.delete().where(N.__table__.c.id == i))

def _try(db: Session, what: str, f):
    sp = db.begin_nested()
    try: f(); db.flush(); sp.commit(); return True
    except Exception as e: sp.rollback(); log.error("erase %s failed (%s)", what, type(e).__name__); return False

def _loop_offers(db: Session, uid: str):
    """Offers, requests and supporters' invites in other people's Loops hold the id in their value. Each row is taken and read again: a gift or a decision beside this must not write the id back."""
    for ns, pre in (("loopx", "gifts:"), ("loopx", "join:"), ("creator", "loopinv:")):
        for key in sorted(db.scalars(select(M.KV.key).where(M.KV.ns == ns, M.KV.key.startswith(pre, autoescape=True)))):
            k = db.get(M.KV, (ns, key), populate_existing=True); v = k.value if k and isinstance(k.value, dict) else {}
            if uid not in str(v): continue
            k = db.get(M.KV, (ns, key), with_for_update=True, populate_existing=True); v = k.value if k and isinstance(k.value, dict) else {}
            new = {f: [x for x in xs if not (isinstance(x, dict) and x.get("uid") == uid)] if isinstance(xs, list) else xs for f, xs in v.items() if f != uid}
            if new != v: k.value = new

def _sessions(db: Session, uid: str):
    """Coaches' slots this person booked: a time still to come is free again, a past one keeps no name."""
    from sqlalchemy import String, cast
    for key in sorted(db.scalars(select(M.KV.key).where(M.KV.ns == "creator", M.KV.key.startswith("slots:", autoescape=True), cast(M.KV.value, String).contains(uid, autoescape=True)))):
        k = db.get(M.KV, ("creator", key), with_for_update=True, populate_existing=True)
        if not k or not isinstance(k.value, list): continue
        k.value = [x if x.get("by") != uid else {f: v for f, v in x.items() if f != "by" and (x["startAt"] < M.now_ms() or f not in ("orderId", "heldAt", "movedAt", "reminded"))} for x in k.value]

def _copied_names(db: Session, uid: str):
    """Other people's rows that hold a COPY of the name: a Loop's members (the seat goes) and a mention sticker (the words go). Loops in one order, each taken and read again."""
    from sqlalchemy import String, cast
    from .routes_blink_stickers import BlinkSticker
    from .routes_loop_extras import forget_member; forget_member(db, uid)
    for s in db.scalars(select(BlinkSticker).where(BlinkSticker.kind == "mention", cast(BlinkSticker.config, String).contains(uid, autoescape=True))):
        if isinstance(s.config, dict) and s.config.get("userId") == uid: s.config = {**s.config, "handle": "", "name": "Deleted account"}

def _named_by_others(db: Session, uid: str):
    """R114 port of e995d7c24, what was missing: a Drop's collaborator (asked or accepted) and the names a creator shows as supporters. Each row is taken and read again."""
    from sqlalchemy import String, cast
    for key in sorted(db.scalars(select(M.KV.key).where(M.KV.ns == "collab", M.KV.value["partner"].as_string() == uid))):
        k = db.get(M.KV, ("collab", key), with_for_update=True, populate_existing=True)
        if not k or not isinstance(k.value, dict) or k.value.get("partner") != uid: continue
        if p := db.get(M.Post, key, with_for_update=True, populate_existing=True): p.collab = None
        db.delete(k)
    for key in sorted(db.scalars(select(M.KV.key).where(M.KV.ns == "creator", M.KV.key.startswith("credits:", autoescape=True), cast(M.KV.value, String).contains(uid, autoescape=True)))):
        k = db.get(M.KV, ("creator", key), with_for_update=True, populate_existing=True)
        if k and isinstance(k.value, dict) and uid in k.value: k.value = {i: n for i, n in k.value.items() if i != uid}

def _typed_handle(db: Session, uid: str):
    """Where only the @ID stands, which the erasure still knows (a retry after it changed finds nothing more): the newest friends in others' LifeReels, a tag, a collaborator from before there were requests.
    Whole, whatever the case. Free text (captions, comments) keeps what its writer typed."""
    from sqlalchemy import String, cast, func
    u = db.get(M.User, uid); h = (u.handle if u else "").lstrip("@").lower()
    if not h or h.startswith("deleted_"): return
    # The JSON text is searched with its quotes: "@raj" doesn't find, and lock, every post tagged @rajesh. Reads all posts once for an erasure (no index on tags as text): for the list of indexes.
    same = lambda x: isinstance(x, str) and x.startswith("@") and x[1:].lower() == h  # noqa: E731
    for key in sorted(db.scalars(select(M.KV.key).where(M.KV.ns == "lifereel", func.lower(cast(M.KV.value, String)).contains(f'"@{h}"', autoescape=True)))):
        k = db.get(M.KV, ("lifereel", key), with_for_update=True, populate_existing=True); v = k.value if k and isinstance(k.value, dict) else {}
        d = v.get("data") if isinstance(v.get("data"), dict) else {}; f = d.get("friends") if isinstance(d.get("friends"), dict) else {}
        if not isinstance(f.get("newest"), list): continue
        now = [x for x in f["newest"] if not (isinstance(x, dict) and same(x.get("handle")))]
        if now != f["newest"]: k.value = {**v, "data": {**d, "friends": {**f, "newest": now}}}
    for i in sorted(db.scalars(select(M.Post.id).where(func.lower(cast(M.Post.tags, String)).contains(f'"@{h}"', autoescape=True) | (func.lower(func.ltrim(M.Post.collab, "@")) == h)))):
        p = db.get(M.Post, i, with_for_update=True, populate_existing=True)
        if not p: continue
        if (p.collab or "").lstrip("@").lower() == h: p.collab = None
        if isinstance(p.tags, list) and any(same(x) for x in p.tags): p.tags = [x for x in p.tags if not same(x)]

def _live_tickets(db: Session, uid: str):
    """L1659: the person leaves every live's ticket holder list (the paid order stays with the payment records)."""
    from sqlalchemy import cast
    from sqlalchemy.dialects.postgresql import JSONB
    for r in db.scalars(select(M.KV).where(M.KV.ns == "live_ticket", cast(M.KV.value, JSONB).contains({"holders": [uid]})).with_for_update()):
        r.value = {**r.value, "holders": [h for h in r.value.get("holders") or [] if h != uid]}


def _board_parts(db: Session, uid: str):
    """The names of the parts of their saved boards (reads.py), the order of their playlists (glow_library.py) and whether a collection is private (routes_micro.py), which are kept under the board's id; also of boards that are gone."""
    C = M.Collection; db.execute(delete(M.KV).where(M.KV.ns.in_(("boardparts", "playlist", "col_meta")), M.KV.key.not_in(select(C.id).where(C.owner_id != uid))))

def _biz_orders(db: Session, uid: str):
    """Buyer leaves a chat order: the shop keeps the sale record, without the buyer's id, chat, address or words."""
    from sqlalchemy import cast
    from sqlalchemy.dialects.postgresql import JSONB
    for r in db.scalars(select(M.KV).where(M.KV.ns == "bizorder", cast(M.KV.value, JSONB).contains({"buyer": uid})).with_for_update()):
        r.value = {**{k: v for k, v in r.value.items() if k not in ("note", "delivery", "proofAnswer")}, "buyer": None, "owner": None, "conv": None, "buyerLeft": True}

def _conversions(db: Session, uid: str):
    from .routes_ad_measure import forget
    forget(db, uid)

def posts(db: Session, uid: str) -> list[str]:
    ids = []
    for p in db.scalars(select(M.Post).where(M.Post.author_id == uid)):
        p.hidden = True; ids.append(p.id)
        for c, v in POST_EMPTY.items(): setattr(p, c, type(v)(v) if isinstance(v, (list, dict)) else v)
    return ids

LEFT_NS = "purge_left"      # key = the account; value = step names and times only, nothing about the person
HOUR = 3_600_000

def pause(tries: int) -> int:
    """1 h, 2 h, 4 h … at most a day. It never gives up."""
    return min(24 * HOUR, HOUR * 2 ** min(max(tries, 1) - 1, 10))

def remember(db: Session, uid: str, left: list[str], by: str):
    """Writes down what is left, or that it is complete. In the same transaction as the erasure, so neither is there without the other."""
    from .security import audit
    r = db.get(M.KV, (LEFT_NS, uid)); now = M.now_ms(); old = r.value if r and isinstance(r.value, dict) else {}
    if left:
        v = {"left": sorted(set(left)), "since": old.get("since") or now, "at": now, "tries": int(old.get("tries") or 0) + 1}
        if r: r.value = v
        else: db.add(M.KV(ns=LEFT_NS, key=uid, value=v))
        if old.get("left") != v["left"]: audit(db, by, "privacy.purge_incomplete", f"{uid}: {', '.join(v['left'])}"[:300])
    elif r: db.delete(r); audit(db, by, "privacy.purge_complete", f"{uid} after {int(old.get('tries') or 0) + 1} tries")

def retry(db: Session, steps) -> int:
    """Tries again what failed. Every step runs, also those that worked: they are safe to repeat, and something new may have been added since."""
    n = 0
    for key in list(db.scalars(select(M.KV.key).where(M.KV.ns == LEFT_NS))):
        try:
            r = db.scalar(select(M.KV).where(M.KV.ns == LEFT_NS, M.KV.key == key).with_for_update(skip_locked=True).execution_options(populate_existing=True))
            v = r.value if r and isinstance(r.value, dict) else {}
            if r and M.now_ms() - int(v.get("at") or 0) >= pause(int(v.get("tries") or 1)): remember(db, key, steps(db, key), "system"); n += 1
            db.commit()
        except Exception as e: db.rollback(); log.error("a later erasure step failed (%s)", type(e).__name__); _count(db, key)
    return n

def _count(db: Session, key: str):
    """A try that broke outside the steps was undone with everything else: it is counted on its own, so the pause grows and staff see it."""
    try:
        r = db.scalar(select(M.KV).where(M.KV.ns == LEFT_NS, M.KV.key == key).with_for_update(skip_locked=True).execution_options(populate_existing=True))
        if r:
            v = r.value if isinstance(r.value, dict) else {}; now = M.now_ms()
            r.value = {"left": v.get("left") or ["(the retry itself)"], "since": v.get("since") or now, "at": now, "tries": int(v.get("tries") or 0) + 1}
        db.commit()
    except Exception as e: db.rollback(); log.error("a failed erasure try could not be counted (%s)", type(e).__name__)

def files_left(db: Session, uid: str, again: bool = False) -> list[str]:
    """Files on this machine that are still there after storage.erase (which says nothing when a file can't be removed). `again` tries those first.
    Objects in S3 have their own queue and sweep (storage.retry_deletes)."""
    import os
    from . import storage
    from .routes_trust import media_name
    from .sticker_store import published_art
    keep = published_art(db)
    def here(): return [n for n in {media_name(f) for f in db.scalars(select(M.MediaFile).where(M.MediaFile.owner_id == uid)) if f.id not in keep} if os.path.lexists(os.path.join(storage._media_dir(), n))]
    names = here()
    if names and again: storage.erase(names, db); names = here()
    return ["files"] if names else []

def left_list(db: Session) -> list[dict]:
    now = M.now_ms(); out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == LEFT_NS)):
        v = r.value if isinstance(r.value, dict) else {}; since, at = int(v.get("since") or 0), int(v.get("at") or 0); t = int(v.get("tries") or 1)
        out.append({"userId": r.key, "steps": v.get("left") or [], "since": since, "ageHours": max(0, now - since) // HOUR if since else None, "tries": t, "lastTry": at, "nextTry": at + pause(t)})
    return sorted(out, key=lambda x: x["since"])

def _ask_votes(db: Session, uid: str):
    """Their votes leave, and each ask they voted on is counted again from the votes that are left (so 'top' isn't inflated)."""
    from .glow_asks import GlowAsk, GlowAskVote
    from sqlalchemy import delete, func
    ids = list(db.scalars(select(GlowAskVote.ask_id).where(GlowAskVote.user_id == uid)))
    if not ids: return
    db.execute(delete(GlowAskVote).where(GlowAskVote.user_id == uid))
    for a in db.scalars(select(GlowAsk).where(GlowAsk.id.in_(ids)).with_for_update()):
        a.votes = db.scalar(select(func.count()).select_from(GlowAskVote).where(GlowAskVote.ask_id == a.id)) or 0


def _games(db: Session, uid: str):
    """Every game row that names them goes or is scrubbed, also one they left before (vibeloop5): games live 24 h, ≤ 3 per chat, so this scan
    of the recent ones is small; older finished rows are removed by expiry too."""
    from sqlalchemy import Text, cast, delete, or_
    from .chat_games import scrub
    named = lambda col: cast(col, Text).contains(f'"{uid}"', autoescape=True)   # noqa: E731
    db.execute(delete(M.GameSession).where(M.GameSession.created_by == uid))
    for g in db.scalars(select(M.GameSession).where(M.GameSession.expires_at > M.now_ms() - 7 * 86_400_000, or_(named(M.GameSession.players), named(M.GameSession.state))).order_by(M.GameSession.id).with_for_update()):
        scrub(g, uid)


def _earlier_texts(db: Session, uid: str):
    """P18: what they wrote before an edit."""
    from sqlalchemy import update
    db.execute(update(M.ChatMsg).where(M.ChatMsg.sender == uid, M.ChatMsg.meta.is_not(None)).values(meta=None).execution_options(synchronize_session=False))

def _unopened_once(db: Session, uid: str):
    """View-once messages nobody opened yet go with their sender (their encrypted files go with the sender's files)."""
    for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.sender == uid, M.ChatMsg.kind == "viewonce", M.ChatMsg.deleted.is_(False))):
        if not m.opened_by: m.deleted, m.text, m.enc, m.ref = True, "", None, None

def run(db: Session, uid: str) -> list[str]:
    """Erases it all; returns what could not be erased (empty = everything). Safe to run again."""
    from .db import Base
    bad, mine = [], set(); steps = [("permissions for posts", lambda: __import__("app.content_licence", fromlist=["x"]).forget_person(db, uid)), ("shared boards", lambda: __import__("app.shared_board", fromlist=["x"]).forget_person(db, uid)), ("shared number", lambda: __import__("app.phone_accounts", fromlist=["erased"]).erased(db, uid)), ("chosen people", lambda: __import__("app.chosen_posts", fromlist=["x"]).forget_person(db, uid)), ("opened by code", lambda: __import__("app.social_more", fromlist=["x"]).forget_person(db, uid)), ("earlier texts", lambda: _earlier_texts(db, uid)), ("unopened view-once", lambda: _unopened_once(db, uid)), ("posts", lambda: mine.update(posts(db, uid))), ("kv by person", lambda: _kv_by_part(db, BY_PERSON, {uid})), ("kv by post", lambda: _kv_by_part(db, BY_POST, mine)), ("dead letters", lambda: _dead_letters(db, uid))]
    steps.insert(4, ("rji conversations", lambda: __import__("app.rji_chat", fromlist=["erase"]).erase(db, uid)))   # R192: before "kv by person" takes the list that finds them
    steps.append(("guide certificate numbers", lambda: __import__("app.learn_done", fromlist=["x"]).erase(db, uid)))
    steps.append(("payment news in Hush", lambda: __import__("app.transactions", fromlist=["x"]).forget(db, uid)))
    steps.append(("group plans", lambda: __import__("app.group_plan", fromlist=["x"]).forget(db, uid)))
    steps.append(("family care lists", lambda: __import__("app.family_care", fromlist=["x"]).forget(db, uid)))
    steps.append(("capsules for two", lambda: __import__("app.pairs_more", fromlist=["x"]).forget(db, uid)))
    steps.append(("follows of them", lambda: db.execute(delete(M.Edge).where(M.Edge.kind.in_(("follow", "block", "restrict")), M.Edge.target == uid))))   # else their followers keep "Following 3" over a list of one
    from . import money_next; steps.append(("family spending lists", lambda: money_next.erase(db, uid)))
    steps.append(("loop offers", lambda: _loop_offers(db, uid)))
    steps.append(("booked sessions", lambda: _sessions(db, uid)))
    steps.append(("raji folders", lambda: __import__("app.raji_folders", fromlist=["erase"]).erase(db, uid)))
    steps.append(("ads location", lambda: __import__("app.ad_location", fromlist=["erase"]).erase(db, uid)))   # R144
    steps.append(("told for ads", lambda: __import__("app.ad_people", fromlist=["erase"]).erase(db, uid)))
    steps.append(("settled marks", lambda: __import__("app.addons.routes_addons_b15", fromlist=["erase_settled"]).erase_settled(db, uid)))   # R72: "Settled" marks they made on shared cards
    steps.append(("emergency info", lambda: __import__("app.emergency", fromlist=["erase"]).erase(db, uid)))   # R138 B: hard delete
    steps.append(("studio jobs", lambda: __import__("app.studio_jobs", fromlist=["erase"]).erase(db, uid)))   # R132
    steps.append(("safety warnings", lambda: __import__("app.safety_rules", fromlist=["erase"]).erase(db, uid)))   # R132: the count; alerts go by the retention policy (safetyAlertsDays)
    steps.append(("chat games", lambda: _games(db, uid)))        # R51: games they began go; in others their moves' words and their name go. Before the competitions: a move locks its game first, then the competition
    steps.append(("competition teams", lambda: __import__("app.competitions", fromlist=["erase"]).erase(db, uid)))   # R78: off every team; empty teams → walkovers
    steps.append(("saathi learning rows", lambda: __import__("app.ai_saathi", fromlist=["erase"]).erase(db, uid)))   # R71 (rows keyed by a person hash)
    steps.append(("ad phone buttons", lambda: __import__("app.routes_ad_creatives", fromlist=["erase"]).erase(db, uid)))
    steps.append(("copied names", lambda: _copied_names(db, uid)))
    steps.append(("named by others", lambda: _named_by_others(db, uid)))
    steps.append(("typed @ID", lambda: _typed_handle(db, uid)))
    steps.append(("safety notices", lambda: _safety_notices(db, uid)))
    steps.append(("ad conversions", lambda: _conversions(db, uid)))
    steps.append(("chat orders", lambda: _biz_orders(db, uid))); steps.append(("parts of their boards", lambda: _board_parts(db, uid))); steps.append(("their lunch week", lambda: __import__("app.own_raji", fromlist=["x"]).forget(db, uid))); steps.append(("links by message", lambda: __import__("app.word_link", fromlist=["x"]).forget(db, uid)))
    steps.append(("live tickets", lambda: _live_tickets(db, uid)))
    steps.append(("glow ask votes", lambda: _ask_votes(db, uid)))
    steps.append(("hood events", lambda: __import__("app.hood_plus", fromlist=["erase"]).erase(db, uid)))
    steps.append(("hood polls", lambda: __import__("app.town_polls", fromlist=["erase"]).erase(db, uid)))   # L1330: their polls go; their votes leave others' polls   # events they made go with EVERYONE's answers to them
    steps.append(("call summaries", lambda: __import__("app.call_summary", fromlist=["erase"]).erase(db, uid)))      # the others who said yes keep theirs, without this person's name
    steps.append(("plan offers", lambda: __import__("app.plan_give", fromlist=["erase"]).erase(db, uid)))
    steps.append(("message plans", lambda: __import__("app.biz_plan", fromlist=["erase"]).erase(db, uid)))      # their plans, and their id in other businesses' plans
    steps.append(("3D stories", lambda: __import__("app.story3d", fromlist=["erase"]).erase(db, uid)))      # with their invitations and every answer to them
    steps.append(("loopvib sites", lambda: __import__("app.sites", fromlist=["erase"]).erase(db, uid)))      # 27 Dec: each site with its address, domain, versions, visitors' messages and counts
    steps.append(("user themes", lambda: __import__("app.user_themes", fromlist=["erase"]).erase(db, uid)))      # APPEAR-3: personal colours + published themes
    steps.append(("business followers", lambda: __import__("app.business_page", fromlist=["forget"]).forget(db, uid)))
    from .own_plans import forget_person
    steps.append(("kv ownplan", lambda: forget_person(db, uid)))
    for ns, f in BY_OWNER.items():
        if ns == "lifereel":      # its cards are emptied in the same step as the shares go: a failure keeps both, and the list, for the retry
            from .routes_lifereel import erase_cards
            steps.append(("kv lifereel", lambda: erase_cards(db, uid))); continue
        steps.append((f"kv {ns}", lambda ns=ns, f=f: [db.delete(r) for r in db.scalars(select(M.KV).where(M.KV.ns == ns, M.KV.value[f].as_string() == uid))]))
    for t, c in TABLES:
        tab = Base.metadata.tables[t]; steps.append((f"{t}.{c}", lambda tab=tab, c=c: db.execute(tab.delete().where(tab.c[c] == uid))))
    for what, f in steps:
        if not _try(db, what, f): bad.append(what)
    return bad
