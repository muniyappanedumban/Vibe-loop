// LoopVib Lexicon: one unique, modern, single-word name for every screen and section (owner request, 2026-11-27).
// Applied at render time by Header/CHeader through lexName(), so route names, deep links and analytics keys do not change,
// and a name can be changed again without touching screens. Translations look up the NEW name: key `name.<NewName>` in the
// language pack (admin → translations). Plain titles are kept on purpose for legal/safety screens (delete account, data
// download, consent, 2FA, recovery, copyright) so nobody is confused about what they are agreeing to.
// Words borrowed from other platforms (Snap, Stories, Highlights, Explore, DM, Shorts, Feed, Followers, Like) are replaced via TERMS.

import { ownLabel, ownOrTranslated } from './ownLook';
export const LEXICON: Record<string, string> = {
  "Account activity": "Footprint",
  "Home services": "Home Helper",      // owner 28 Dec (LV-G21): the own name of the part
  "Account standing": "Standing",
  "Ad preferences": "Adwise",
  "Ads Manager": "Adforge",
  "Ask Box": "Askit",
  "Asset Locker": "Vaultbox",
  "Audio Studio": "Soundlab",
  "Bag Check": "Bagcheck",
  "Billing & invoices": "Billbook",
  "Birthday Buddy": "Birthbuddy",
  "Blink Chain": "Blinkchain",
  "Blink archive": "Blinkvault",
  "Blink stickers": "Stickit",
  "Book Nook": "Booknook",
  "Boost this": "Lift",
  "Brain Map": "Mindmap",
  "Bucket Board": "Dreamboard",
  "Cash Flow": "Cashflow",
  "Chat Streak": "Chatflame",
  "Check-in Circle": "Checkring",
  "Chore Rotation": "Chorewheel",
  "Collab Canvas": "Cocanvas",
  "Compliment Cards": "Praisecards",
  "Compliment Shelf": "Praiseshelf",
  "Confession Box": "Confessa",
  "Control Room": "VibeControl",   // R168: the owner's names for the settings sections (5 Dec); was Cockpit
  "Countdown Together": "Countalong",
  "Creator Milestones": "Milemarks",
  "Creator Polls Board": "Pollstage",
  "Creator Studio": "Makerspace",
  "Creator Tools": "Toolkit",
  "Creator insights": "Statsight",
  "Curious Corner": "Curionook",
  "Cut Room": "Cutroom",
  "Feed Dial": "Streamdial",
  "Meme Maker": "Memeforge",
  "Poster Maker": "Festcraft",
  "Studio": "Vibeworks",
  "Daily Doodle": "Doodleday",
  "Daily Spark": "Sparkday",
  "Decision Dice": "Decidice",
  "Edit list": "Listedit",
  "Edit post": "Dropedit",
  "Edit profile": "Selfedit",
  "Emergency Card": "Lifecard",
  "Event Countdowns": "Eventclock",
  "Expense Cards": "Spendcards",
  "Fan Missions": "Fanquests",
  "Find Anything": "Findall",
  "Fit Check": "Fitcheck",
  "Five Faces": "Fivefold",
  "Flop Files": "Flopfiles",
  "Follow Knocks": "Knocks",
  "Gift Pool": "Giftpool",
  "Glow Extras": "Glowplus",
  "Go-Live Gate": "Livegate",
  "Goal Ladder": "Goalstep",
  "Gratitude Jar": "Thankjar",
  "Gratitude Round": "Thankround",
  "Group Anniversary": "Groupday",
  "Group Roles": "Roleset",
  "Habit Buddies": "Habitpals",
  "Help & Support": "Helpdesk",
  "Hidden Gems": "Gemfinds",
  "Hidden Vault": "Hideaway",
  "Highlights": "Glints",
  "Hot Take": "Hottake",
  "Hot Take Duels": "Takeoff",
  "House Rules": "Rulebook",
  "Hush Control Room": "HushSpace",   // R168; was Sanctum
  "Hush Extras": "Hushplus",
  "Hush Tab": "Hushtab",
  "Hush profile": "Hushself",
  "ID Card": "Idcard",
  "Idea Engine": "Ideaforge",
  "Kindness Streak": "Kindflame",
  "Lend Log": "Lendlog",
  "Lend-a-Hand": "Handup",
  "Level Up": "Levelup",
  "Live Lane": "Livelane",
  "Live Lens": "Lensbox",
  "Local Deals": "Dealdrop",
  "Local Pulse": "Citypulse",
  "Login & security": "Guardrail",
  "Loop Lab": "Looplab",
  "Lost & Found": "Foundit",
  "Love Trail": "Lovetrail",
  "Media, files & links": "Mediabin",
  "Meeting Notes": "Meetnotes",
  "Meetup Board": "Meetboard",
  "Memory Jar": "Memojar",
  "Memory Lane": "Rewind",
  "Mentor Match": "Mentormatch",
  "Micro Challenges": "Minidares",
  "Mood Drop": "Mooddrop",
  "Mood Weather": "Moodcast",
  "Moodboard Pins": "Moodboard",
  "My Boosts": "Myboosts",
  "Neighbour Nod": "Nod",
  "New @ID": "Rename",
  "New Mood": "Moodnew",
  "New campaign": "Kickoff",
  "Night Owl Mode": "Owlmode",
  "Office Hours": "Officehours",
  "Orbit Map": "Orbit",
  "Packing Kits": "Packkit",
  "Payout details": "Payinfo",
  "Personas": "Facets",
  "Pet Corner": "Petnook",
  "Photo Prompt": "Shotprompt",
  "Place Note Drop": "Placenote",
  "Plan Board": "Planboard",
  "Playlist Pins": "Playlists",
  "Poll of Plans": "Planpoll",
  "Polls Board": "Pollboard",
  "Polls with Deadlines": "Deadpolls",
  "Privacy & Safety": "Safehold",
  "Privacy dashboard": "Glassview",
  "Pulse Board": "Pulseboard",
  "Question of the Night": "Nightq",
  "Quiet Reply": "Softreply",
  "Read-Later Shelf": "Laterlist",
  "Recipe Box": "Recipebox",
  "Recipe Swap": "Recipeswap",
  "Region & Lingo": "Lingo",
  "Remind Them": "Nudge",
  "Remix Relay": "Twistrelay",
  "Ride Rota": "Riderota",
  "Ring Log": "Ringlog",
  "Safe Arrival": "Homesafe",
  "Save Stack": "Stash",
  "Secret Santa": "Giftswap",
  "Session notes": "Sessionlog",
  "Shared Budget": "Kitty",
  "Shared Notes Pad": "Jotpad",
  "Shared Shopping List": "Shoplist",
  "Shoutout Swap": "Shoutswap",
  "Silent Check": "Quietcheck",
  "Skill Swap Board": "Skillswap",
  "Speak Up": "Voiceup",
  "Spot the lie": "Fibfind",
  "Spotlight Wall": "Fame",
  "Star Box": "Starbox",
  "Start a Hood": "Hoodnew",
  "Start a Hush": "Hushnew",
  "Storage & data": "Datavault",
  "Streak Garden": "Flamegrove",
  "Study Notes": "Studynotes",
  "Study Sprint": "Studysprint",
  "Sunrise Notes": "Dawnnotes",
  "Thank-You Stories": "Thankyous",
  "Throwback Thursday": "Throwback",
  "Time Capsules": "Capsules",
  "Time Zone Board": "Zoneboard",
  "Time-Lock Polls": "Lockpolls",
  "Tongue Swap": "Tongueswap",
  "Trip Planner": "Tripkit",
  "Two-Truths": "Twotruths",
  "Two-Truths Game": "Truthgame",
  "Vibe Meter": "Vibemeter",
  "Vibe Swap": "Vibeswap",
  "Voice Note Notes": "Voicememo",
  "Volunteer need": "Volunteer",
  "Vote to Pin": "Pinvote",
  "Wake-up Buddy": "Wakebuddy",
  "Wander List": "Wanderlist",
  "Wander Lists": "Wanderbook",
  "Watch Queue": "Watchlist",
  "Watch-party": "Watchparty",
  "What's In": "Trendcheck",
  "Wish Shelf": "Wishshelf",
  "Workout Pair": "Fitpair",
  "Your devices": "Devices",
};

/** Words borrowed from other platforms, replaced inside longer copy by lexText(). */
export const TERMS: Record<string, string> = {
  "Snaps": "Zaps",   // owner 29 Nov (OWNER_DECISION_NAMES_ROAM_ZAP): Snap → Zap in Hush (was "Moments" 28 Nov)
  "Snap": "Zap",
  "Highlights": "Glints",
  "Highlight": "Glint",
  "Explore": "Roam",
  "Stories": "Blinks",
  "DM": "Whisper",
  "Shorts": "Flicks",
  "Feed": "Stream",
  "Followers": "Fans",
  "Likes": "Glows",
  "Like": "Glow",
  // R98 (owner-approved renames, 4 Dec): display words only; internal keys/routes keep the old names
  "Duets": "Pairclips",
  "Duet": "Pairclip",
  "Spaces": "Nooks",
  "Remixes": "Twists",
  "Remix": "Twist",
  "Streaks": "Flames",
  "Streak": "Flame",
  // R161 (4 Dec): more words of other platforms; display only
  "For You": "Mix",
  "LifeReel": "Yearbook",
  // LV-G21 (28 Dec): a camera maker's name used as a word for a photo frame; display only
  "Polaroid": "White frame",
  "Reels": "Flicks",
  "Reel": "Flick",
  // LV-G21 (28 Dec): the map screen carries LoopVib's own map name
  "City view": "VibeMap",
  "Lenses": "Tints",
};

export const lexName = (title: string) => LEXICON[title] ?? title;
const TERM_RX = new RegExp(`\\b(${Object.keys(TERMS).join('|')})\\b`, 'g');
const lexWords = (s: string) => s.replace(TERM_RX, w => TERMS[w] ?? w);
/** Skyline ON: a sentence keeps the plain words too (Followers, not Fans), without each caller adding skyName after it. */
function skyOnNow(): boolean { try { const { useConfig } = require('./config') as typeof import('./config'); return (useConfig.getState().cfg.features as any)?.skyline === true; } catch { return false; } }
export const lexText = (s: string) => { const t = lexWords(s); return typeof s === 'string' && skyOnNow() ? skyName(t) : t; };

/** Owner, 12 Dec (R190 names): while Skyline is ON, simple everyday English replaces the coined names. Display only: routes,
 *  keys and analytics keep the old names, and with Skyline OFF nothing changes. Translations use `name.<PlainName>`. */
export const SKY_NAMES: Record<string, string> = {
  Hub: 'Home', Drift: 'Find', Roam: 'Find', Flicks: 'Videos', Flick: 'Video', Drops: 'Posts', Drop: 'Post', Blinks: 'Stories', Blink: 'Story', Loops: 'Posts', Loop: 'Post', Hoods: 'Local groups', Hood: 'Local group', Squads: 'Friends', Squad: 'Friends', Clips: 'Videos', Clip: 'Video',
  Vibes: 'Now', Stream: 'Latest', Glows: 'Cheers', Glints: 'Pinned', Nooks: 'Lounges', Nook: 'Lounge', Pairclips: 'Side by Side',
  Pairclip: 'Side by Side', Twists: 'Remakes', Twist: 'Remake', Flames: 'Chains', Flame: 'Chain', Mix: 'Picked for You',
  Yearbook: 'My Year', Tints: 'Looks', Zaps: 'Quick Looks', Zap: 'Quick Look', Whisper: 'Message', Adforge: 'Ads Manager', 'My Stash': 'My Shop', 'Save your Blinks as Glints': 'Pin your stories',
  Communities: 'Groups', You: 'Me',   // Updates stays "Updates" (owner's Simple plan, 13 Dec): the bar, the page and the plan say one word
  // owner 12 Dec ("go your recommend"): the last coined labels. Drop became Post on 13 Dec (owner: one word for one thing: Post, Story, Video).
  Pings: 'Notifications', Seek: 'Search', Stash: 'Saved', 'Save Stack': 'Saved', Streamdial: 'Feed settings', Glowplus: 'More in Glow',
  Hushplus: 'More in Hush', Kickoff: 'New campaign', 'New Blink': 'New story', 'Stream prefs': 'Feed settings',
  // owner 13 Dec ("easy for anyone, our own simple names"): the creator area's coined names, in both the Lexicon form and the form some screens still write.
  Makerspace: 'Creator Studio', Looplab: 'Drafts', 'Loop Lab': 'Drafts', Mindmap: 'What Works', 'Brain Map': 'What Works', Flopfiles: 'Lessons', 'Flop Files': 'Lessons',
  Bagcheck: 'Earnings', 'Bag Check': 'Earnings', Levelup: 'Learn', 'Level Up': 'Learn', Trendcheck: 'Features', "What's In": 'Features', Cashout: 'Withdraw', Payinfo: 'Payout Details',
  IconKit: 'Icons', Locker: 'Library', Ideaforge: 'Ideas', 'Idea Engine': 'Ideas', Livelane: 'Live', 'Live Lane': 'Live', Livegate: 'Go Live Check', 'Sound Booth': 'Record Sound',
  'New Loop': 'New Post', 'Loop Score': 'Post Score', 'LIVE LOOP': 'LIVE POST',
  // seen on the simulator (13 Dec): the Make area's coined names
  Vibeworks: 'Create', Memeforge: 'Meme Maker', Kiosk: 'Shop', Soundlab: 'Sounds', Cutroom: 'Video Editor', 'Future Drop': 'Send Later',
  // vibeloop6's second sweep (13 Dec): the account area's coined titles
  Footprint: 'Account Activity', Knocks: 'Follow Requests', Guardrail: 'Security', Lingo: 'Language & Region', Voiceup: 'Report', 'Speak Up': 'Report', Echoes: 'Voice Replies', Rename: 'Change @ID',
  Fans: 'Followers', Fan: 'Follower', Glint: 'Pinned',
  // owner 13 Dec: the approved name of the temporary-connection feature
  VibeLink: 'Circuit Mode',
  // on the owner's phone, 26 Dec: a row said one name (Insights) and its page another (Pulse Board)
  'Pulse Board': 'Insights', Pulseboard: 'Insights', Lovetrail: 'My Reactions', VibeControl: 'Settings', HushSpace: 'Hush Settings', Starbox: 'Starred Messages', Ringlog: 'Call History', Vaultbox: 'My Files',
  'Daily Spark': 'Question of the Day', Sparkday: 'Question of the Day',
};
// Inside longer copy only the coined words change; everyday words (You, Updates, Stream, Mix…) change only as a whole label.
// The list itself is backend/app/data/plain_names.json (served to the admin panel, the Ads website and the landing site at /plain-names);
// SKY_NAMES and SKY_IN_TEXT are its copy for the app, which must open with no network. test/plainNamesShared.test.ts keeps the two equal.
export const SKY_IN_TEXT = ['Flicks', 'Flick', 'Blinks', 'Blink', 'Pairclips', 'Pairclip', 'Glints', 'Nooks', 'Nook', 'Zaps', 'Zap', 'Yearbook', 'Tints', 'Adforge', 'Twists', 'Twist', 'Flames', 'Flame', 'Glows', 'Pings', 'Seek', 'Streamdial', 'Glowplus', 'Hushplus', 'Kickoff', 'Makerspace', 'Looplab', 'Mindmap', 'Flopfiles', 'Bagcheck', 'Levelup', 'Trendcheck', 'Cashout', 'Payinfo', 'Ideaforge', 'Livelane', 'Livegate', 'Vibeworks', 'Memeforge', 'Kiosk', 'Soundlab', 'Cutroom', 'Footprint', 'Knocks', 'Guardrail', 'Voiceup', 'Echoes', 'Fans', 'Glint', 'Roam', 'Whisper', 'VibeLink', 'Drops', 'Drop', 'Hoods', 'Hood', 'Squads', 'Squad'];
const SKY_RX = new RegExp(`\\b(${SKY_IN_TEXT.join('|')})\\b`, 'g');
// Every other coined name (the Lexicon has ~170) falls back to the plain title it replaced, so Skyline never shows a made-up word
// that nobody listed here. Whole labels only: "Nudge" or "Orbit" inside a sentence stays as written.
const SKY_BACK: Record<string, string> = Object.fromEntries(Object.entries(LEXICON).filter(([plain, coined]) => plain !== coined && !(coined in SKY_NAMES)).map(([plain, coined]) => [coined, plain]));
// LoopVib names (features.ownNames, OFF): our own word for a label that stands alone, asked before the plain one. null = the plain names.
const ownNow = (s: string): string | null => { try { const o = require('./own') as typeof import('./own'); return o.isOwn() ? ownLabel(s, o.ownCfg()) : null; } catch { return null; } };
export const skyTitle = (coined: string, plain?: string) => ownNow(coined) ?? ownNow(plain ?? '') ?? SKY_NAMES[coined] ?? SKY_BACK[coined] ?? plain ?? coined;
/** The name of a row as its page says it, for lists that join several names in one line. */
export const shownName = (label: string): string => { const n = lexName(label); return skyOnNow() ? skyTitle(n, label) : n; };
export const skyName = (s: string) => typeof s !== 'string' ? s : ownNow(s) ?? SKY_NAMES[s] ?? SKY_BACK[s] ?? s.replace(SKY_RX, w => SKY_NAMES[w] ?? w);
function useSkyNames() { const { useSwitch } = require('./config') as typeof import('./config'); const o = require('./own') as typeof import('./own'); o.useOwn(); /* draw again when the person changes the names */ return useSwitch('skyline'); }

/** Screen title as shown: new Lexicon name, translated when the language pack has `name.<NewName>`. */
export function useLexTitle(title: string) {
  const { useT } = require('./config') as typeof import('./config');
  const tr = useT(); const sky = useSkyNames(); const n = lexName(title); const m = sky ? skyTitle(n, title) : n;
  return ownTr(tr, m, n, title);
}
/** Our word, unless the person's language has the plain word and not ours. */
const ownTr = (tr: (k: string, d: string) => string, word: string, coined: string, label: string) => word === (SKY_NAMES[coined] ?? SKY_BACK[coined] ?? label) ? tr(`name.${word}`, word) : ownOrTranslated(word, SKY_NAMES[coined] ?? label, tr);

/** Core actions (key `ui.action.<id>`). Labels that are exactly one of these get translated by key. */
export const ACTIONS: Record<string, string> = {
  Post: 'post', Send: 'send', Save: 'save', Share: 'share', Follow: 'follow', Unfollow: 'unfollow', Report: 'report', Block: 'block',
  Unblock: 'unblock', Delete: 'delete', Settings: 'settings', 'Sign in': 'signIn', 'Sign out': 'signOut', 'Create account': 'createAccount',
  Cancel: 'cancel', Done: 'done', Edit: 'edit', Reply: 'reply', Search: 'search', Next: 'next', Back: 'back', Skip: 'skip',
  Continue: 'continue', Remove: 'remove', Mute: 'mute', Unmute: 'unmute', Retry: 'retry', 'Try again': 'retry', Close: 'close',
  Comment: 'comment', Copy: 'copy', Add: 'add', Join: 'join', Leave: 'leave', Accept: 'accept', Decline: 'decline', All: 'all',
};
/** Button / chip / tab label as shown: core action → `ui.action.*`; a Lexicon title → `name.*`; otherwise borrowed words swapped. */
export function useLexLabel(label: string) {
  const { useT } = require('./config') as typeof import('./config');
  const tr = useT(); const sky = useSkyNames();
  if (typeof label !== 'string') return label;
  const a = ACTIONS[label]; if (a) return tr(`ui.action.${a}`, label);
  const n0 = LEXICON[label]; if (n0) { const n = sky ? skyTitle(n0, label) : n0; return sky ? ownTr(tr, n, n0, label) : tr(`name.${n}`, n); }
  return sky ? skyName(lexText(label)) : lexText(label);
}
/** Inline component so lists (Segmented options) can translate without breaking the rules of hooks. */
export function Lx({ s }: { s: string }) { return useLexLabel(s) as any; }

// Owner 28 Dec (LV-G21): no other company's model or program names on screens. Plain labels for the admin RAJI and models pages; the
// program's own name stays in the row's `program` field of /admin/models/local. mobile/test/noProgramWords.test.ts keeps RAJI's own screens free of these words.
export const PROGRAM_WORDS = ['qwen', 'whisper.cpp', 'ollama', 'vosk', 'piper', 'tesseract', 'ffmpeg', 'mediapipe', 'llama', 'openai', 'chatgpt', 'gemini', 'gemma', 'mistral', 'deepseek'] as const;
export const PLAIN_PROGRAMS: Record<string, string> = {
  "Qwen 2.5 1.5B (phone)": "RAJI phone model",
  "Qwen 2.5 (server, through Ollama)": "RAJI server model",
  "Whisper small (whisper.cpp)": "Caption listener",
  "Selfie segmenter": "Person cut-out",
  "FFmpeg 7.1 (LGPL build)": "Video and sound tool",
  "Vosk small en-IN (wake word)": "Wake-word listener",
};
