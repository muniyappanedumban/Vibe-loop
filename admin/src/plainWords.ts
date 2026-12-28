/** Owner 24 Dec: "each and every text should be easily understandable". The server's setting names and notes were written for programmers
 *  ("R96: was MAX_PINS", "features.trialVideo", "(s)"). These pure rules turn them into plain sentences before staff read them. */
const words = (k: string) => { const t = k.replace(/([a-z0-9])([A-Z])/g, '$1 $2').replace(/[_.-]+/g, ' ').toLowerCase().trim(); return t.charAt(0).toUpperCase() + t.slice(1); };
let named: Record<string, string> = {};
/** The real names of the switches, so a note can say “Trip story maker” and not "routeStory". */
export const nameSwitches = (list: { id: string; name?: string | null }[]) => { named = Object.fromEntries(list.filter(x => x.name).map(x => [x.id, x.name as string])); };
export const switchName = (k: string) => named[k.replace(/^features\./, '')] ?? words(k.replace(/^features\./, '').split('.').pop()!);

/** What a "how often" limit counts, in words. */
const DOING: Record<string, string> = {
  ad_estimate: 'Ad price estimates', assistant: 'Questions to the assistant', call_summary: 'Call summaries', chat_export: 'Chat downloads', chatmove: 'Moving chats to a new phone', chosen: 'Changes to who may see a post',
  code_post: 'Posts with code', comment: 'Comments', conv_create: 'New chats', coupon: 'Coupon codes tried', duo: 'Duo requests', fee_quote: 'Fee questions', friend_photo: 'Photos from friends', friend_request: 'Friend requests',
  gameRounds: 'Game rounds', game_match: 'Game matches started', game_move: 'Moves in a game', game_tick: 'Game updates', handoff: 'Moving to another device', insights: 'Opening insights', invite_item: 'Invitations', lead_reveal: 'Opening a lead’s contact details',
  licence_ask: 'Requests for a licence', licence_price: 'Licence price changes', lift: 'Lift offers and requests', lift_search: 'Lift searches', link_preview: 'Link previews', listen_together: 'Listen together actions', live_location: 'Live locations started',
  live_location_move: 'Live location updates', message: 'Messages', message_key: 'Tries of a first-message key', orbit_share: 'Orbit shares', party_invite: 'Party invitations', party_join: 'Joining a Party', photo_sticker: 'Photo stickers made', ping: 'Pings',
  post: 'New posts', pref: 'Changes to preferences', private_link: 'Opening private links', promo_event: 'Promotion events', reelsuggest: 'Video suggestions', report: 'Reports', report_repeat: 'Reports about the same thing', rji_voice: 'Voice questions to RAJI',
  sealed_claim: 'Encryption keys taken', sealed_keys: 'Encryption keys sent in', sealed_query: 'Encryption key look-ups', sealed_send: 'Encrypted messages', search: 'Searches', search_click: 'Search results opened', search_page: 'More search results', shared_board: 'Lines on a shared board',
  shop: 'Shop actions', shop_case: 'Shop problems opened', shop_driver: 'Delivery person actions', shop_link: 'Shop links made', shop_many: 'Shop changes in bulk', shop_place: 'Shop orders placed', sound_try: 'Sounds tried', status: 'Moods posted', studio_write: 'Studio writing help',
  trust_write: 'Verification requests', unlock: 'Unlock tries', upi_request: 'UPI requests in chat', upload_init: 'Uploads started', work: 'Work actions (jobs, organisations)',
};
const SPAN: Record<string, string> = { '1 min': 'a minute', '10 min': 'in 10 minutes', '1 h': 'an hour', '24 h': 'a day' };
const RATE = /^Rate: (\S+) per (person|IP) per (\d+ (?:min|h))(, all accounts younger than a day together)?$/;

const LABEL: Record<string, string> = {
  'limits.uploadMaxBytes': 'Largest file anyone may upload, in bytes (0 = use the sizes in MB instead)',
  'limits.edgeRatePerIp10m': 'Follows, likes and saves from one network in 10 minutes', 'limits.edgeRatePerUser10m': 'Follows, likes and saves by one person in 10 minutes',
  'limits.reactRatePerIp10m': 'Reactions and comment likes from one network in 10 minutes', 'limits.reactRatePerUser10m': 'Reactions and comment likes by one person in 10 minutes',
  'limits.perAddressPerMinute': 'All requests from one network in a minute (0 = no limit)', 'limits.otpResendSec': 'Wait before a sign-in code can be sent again (seconds, 0 = normal)',
  'limits.aiPerDay': 'AI tools: uses a day for one person, all tools together (0 = no limit)', 'limits.phoneOnlyIdleDays': 'Days without use after which an account with only a phone number is not opened from a new phone (0 = never)',
  'access.emailRequiredAtSignup': 'Ask for an e-mail address at sign-up', 'access.signupOpen': 'New people may sign up', 'access.requirePhone': 'Every member needs a confirmed phone number',
  'access.maintenance': 'Close the app for maintenance', 'access.maintenanceMessage': 'What people read during maintenance', 'access.readOnly': 'Look only: nobody can post, message or pay', 'access.readOnlyMessage': 'What people read while it is look only',
  'access.minAppVersion': 'Oldest app version that may still be used', 'access.forceUpdate': 'Make people on an older version update', 'access.latestAppVersion': 'Newest app version', 'access.updateMessage': 'What people read when an update is offered',
  'security.signupBotCheck': 'Stop robots at sign-up', 'security.signupPowBits': 'How hard the robot check is', 'security.atoDetection': 'Watch for stolen accounts at sign-in', 'security.stepUp': 'Ask staff to sign in again before sensitive actions',
  'security.staffMfaRequired': 'Staff need an authenticator app to open this admin panel', 'security.adminIpAllow': 'Networks this admin panel may be opened from', 'security.granularRoles': 'Give staff separate roles (moderator, support, finance…)',
  'security.sessionList': 'People can see their devices and sign them out', 'safety.pushSandbox': 'Test mode for notifications: keep a record, send nothing', 'safety.hashBlocklist': 'Refuse files that are on the list of known bad files',
  'privacy.nominee': 'People can name somebody to use their data rights for them', 'privacy.guardNewDays': 'Days an account counts as new, for holding its comments', 'safety.parentalConsent': 'Under-18s need a parent’s yes before posting or messaging',
  'defaults.hush.moods.viewers': 'Moods: people see who viewed theirs', 'addons.glow.remixRelayMaxLinks': 'Twist Relay: most lines one story can have', 'limits.pushDailyCapSocial': 'Most social and marketing notifications one person gets a day (0 = no limit)', 'security.staffSessionHours': 'Hours before staff must sign in here again',
  'privacy.pushPreview': 'Show names and words in Glow notifications', 'defaults.hush.tones': 'Tones people can try in Hush notifications', 'defaults.onboarding.steps': 'Steps a new person goes through after signing up',
};
const HELP: Record<string, string> = {
  'defaults.travel.routeCards': 'The cards a person can put in a trip story, such as a station board, tickets, photos, weather and tolls. Untick a card to take it away.', 'defaults.travel.routeModes': 'Untick a way of travelling to take it away.',
  'defaults.travel.routeKinds': 'The kinds of trip story people can make: loop is the loop map of one trip, run is the map of a whole year with the km counting up, months is the line month by month, photos is the line of photo cards, year is the summary card. Tick a kind to offer it. With none ticked, people get the loop map.',
  'limits.routeLineStops': 'The most stops a travel timeline shows. With more posts than this, they are thinned evenly over the whole time, and the first and the last stay.',
  'defaults.map.markKinds': 'What people may mark on the map: ramps, lit streets, shaded walks, clean toilets, drinking water.',
  'limits.teenQuietFrom': 'At night, people who are not friends cannot message anyone under 18.', 'limits.teenQuietTo': 'When the quiet hours end.',
  'limits.photoUploadMaxMB': 'The largest photo sent straight from the app. The most is 50.', 'limits.videoUploadMaxMB': 'The largest video sent straight from the app. The most is 200. Bigger videos are sent in parts.', 'limits.uploadMaxMB': 'For large files, which are sent in parts. 1,000 MB is 1 GB.',
  'limits.uploadMaxBytes': 'Leave it at 0 unless you want one single limit for everyone. Above 0 it replaces the sizes in MB.', 'limits.cutroomMaxSec': 'The whole length after clips are joined. The most is 10 minutes; longer ones can fail.',
  'limits.allowedPhotoFormats': 'A photo of a kind that is not ticked is refused. With nothing ticked, no photo can be uploaded.', 'limits.allowedVideoFormats': 'A video of a kind that is not ticked is refused. With nothing ticked, no video can be uploaded.',
  'limits.reactRatePerUser10m': 'Somebody over this number is told to slow down.', 'limits.townFileMaxMb': 'Never above the largest chat file.', 'auth.reviewPhone': 'Only the app-store reviewers use this number. It gets no SMS; the code is the one below. Clear both after the review.', 'auth.reviewCode': 'The six digits the store reviewer types. Works only with the number above.', 'limits.smsPerDayTotal': 'Every SMS costs money. This stops a flood of false numbers. At the limit no more codes are sent that day.',
  'limits.perAddressPerMinute': 'Protects the server. A mobile network puts many people behind one address, so keep it high, for example 3000.', 'limits.aiPerDay': 'Keeps the cost of the AI tools down.', 'limits.walletAdminSingleMax': 'Above this a second person has to approve.',
  'limits.adLocationDays': 'One rough place per person, replaced each time. No history is kept.', 'limits.adLeadRetentionDays': 'The most is 90 days, because of the privacy law. A lower number deletes older leads, and they cannot be brought back.',
  'privacy.pushPreview': 'Off: a Glow notification says only what happened, like “New comment”. Hush never shows words. On: the words pass through a notification service outside India.',
  'defaults.hush.screenshotProtection': 'On: each person may turn it on for themselves. Android phones block the screenshot; an iPhone only tells the sender.', 'defaults.glow.screenshotProtection': 'On: each person may turn it on for themselves. Android phones block the screenshot; an iPhone only tells the author.',
  'limits.fadeMinSec': 'People choose 1 hour, 24 hours or 7 days. Only the choices between shortest and longest are offered. 3600 seconds is 1 hour.', 'limits.fadeMaxSec': '604800 seconds is 7 days.',
  'security.signupBotCheck': 'The phone solves a small puzzle, and throwaway e-mail addresses are refused. Very old app versions cannot sign up while this is on.', 'security.signupPowBits': 'Higher is slower for robots, and for phones too. 18 takes under a second on a normal phone.',
  'safety.pushSandbox': 'On: nothing reaches any phone. Use it only for testing.', 'security.twoFactor': 'Off: people cannot turn it on, and nobody is asked for the second code. What is already set up is kept.', 'security.adminIpAllow': 'Network addresses with commas between them. Empty means any network. The owner is never blocked.',
  'security.staffMfaRequired': 'On: a staff member without an authenticator app cannot open any page here until they set one up in the LoopVib app.', 'security.stepUp': 'Before an export, a payment, a change of owner or of staff. Somebody who signed in during the last 5 minutes is not asked.',
  'security.granularRoles': 'Off: only the owner can use this admin panel.', 'access.emailRequiredAtSignup': 'Off: the mobile number alone opens an account. Somebody who then loses the number cannot get back in until they have added an e-mail address.',
  'access.maintenance': 'On: nobody but staff can use the app. People see the message below.', 'access.readOnly': 'On: people can sign in and look around, but posting, messages and payments wait. Milder than closing the app.', 'access.minAppVersion': 'Older versions are refused while “Make people on an older version update” is on.',
  'access.latestAppVersion': 'People on an older version see a note that an update is ready. They can close it.', 'limits.configRefreshMin': 'How soon an open app takes up a switch you change here. A lower number is more work for the server. 0 = only when the app is opened.',
  'safety.parentalConsent': 'On: a person under 18 can only read until a parent confirms with the code sent to them.', 'safety.hashBlocklist': 'Each file is compared with a list of files that are known to be harmful.', 'safety.scanUploads': 'Without a scanner, uploads wait on the page “Safety scan queue” for a person.',
  'notify.lockPrivacy': 'full: everything. name: only who or where. hidden: only “LoopVib – New notification”. A person may choose to show less, never more.', 'notify.kindsOn': 'A kind that is not ticked is not sent. Safety and security notices are always sent.', 'notify.parts': 'What a person can choose for their notifications.',
  'defaults.glow.videoTypes': 'Untick a kind of video to take it away. Each kind may have its own longest length.', 'defaults.onboarding.steps': 'Untick a step to skip it for new people.', 'limits.onetapKeepDays': 'After this the order’s text and the person’s name are removed.',
  'limits.reactRatePerIp10m': 'People in one college, office or mobile network count together, so keep it high.', 'limits.edgeRatePerIp10m': 'People in one college, office or mobile network count together, so keep it high.', 'limits.statusHours': 'How long a Mood stays before it goes by itself.',
  'security.atoDetection': 'When many wrong passwords are tried, password sign-in stops for a while and the owner of the account is told.', 'security.newDeviceAlerts': 'The person is told when their account is opened on a new phone.', 'limits.rajiBonusPerFriend': 'Never money.', 'limits.rajiBonusMost': 'However many friends somebody invites, never more than this.',
  'limits.waImportMedia': 'Off: only the words are brought over.', 'limits.groupNotifyWindowMin': 'A group that is not opened sends one notification, then waits this long.', 'limits.mentionsNotifyMax': 'Names after this many stay in the text, but those people get no notification.', 'limits.postColoursPerMin': 'For searching photos by colour. Raise it if new photos take long to be found.',
};
/** The names and notes written by hand, by setting: the Find helper on the server searches them too (scripts/helper-pages.mjs). */
export const settingWords = () => ({ label: LABEL, help: HELP });
/** A setting's name without programmers' short forms. */
export function plainLabel(l: string, path = ''): string {
  if (LABEL[path]) return LABEL[path];
  const r = l.match(RATE); if (r) return `${DOING[r[1]] ?? words(r[1])}: the most ${r[2] === 'IP' ? 'from one network' : 'for one person'} ${SPAN[r[3]] ?? 'in ' + r[3]}${r[4] ? ', from accounts younger than a day' : ''}`;
  let m = l.match(/^(Hush|Glow): (\w+) section$/); if (m) return `${words(m[2])}: shown in ${m[1]}`;
  m = l.match(/^Smart filters in (Hush|Glow): (\w+)$/); if (m) return `Smart filters: ${words(m[2]).toLowerCase()}, in ${m[1]}`;
  return l.replace(/^Add-on: /, '').replace(/\s*\((?:with )?features\.[^)]*\)/g, '').replace(/\(s\)/g, '(seconds)').replace(/\(min\)/g, '(minutes)').replace(/\bMiB\b/g, 'MB').replace(/\bRSVPs?\b/g, 'who is coming')
    .replace(/\s*\((?:B\d+|DPDP Act s\d+)\)/g, '').replace(/\bMax\b/g, 'Most:').replace(/\bmax length\b/g, 'longest').replace(/\bauto-hide\b/gi, 'hide by themselves').replace(/  +/g, ' ').trim();
}
const CODE = /(?:\bfeatures\.|\blimits\.|\bdefaults\.|\w+\.py\b|\bvibeloop\d|\bvlq\b|\bR\d{2,}\b|\bL\d{3,}\b|\bOFF\b|\bowner \d|\/[a-z{][\w{}/-]+|\bPOST\b|\bidea \d|\bEM-\d)/;
/** A setting's note as a plain sentence. Ticket numbers, file names and addresses go; a switch is called by its name. */
export function plainHelp(h: string, path = ''): string {
  if (HELP[path]) return HELP[path];
  if (/^limits\.rate\./.test(path) || /write-rate table/.test(h)) return /IP/.test(h) && !/429/.test(h) ? 'People in one college, office or mobile network count together, so keep it high.' : /Fresh accounts/.test(h) ? 'Stops many new accounts at one place. Older accounts have their own number.' : 'Stops floods. Somebody over this number is asked to wait a little.';
  if (/\.smartFilters\./.test(path)) return 'People see it here only while Smart Filters and this kind are both on (page “Smart Filters”).';
  if (/\.sections\./.test(path)) return 'People see it here only while its main switch is on (page “Screen sections”).';
  let t = h; let was = '';
  while (t !== was) { was = t; t = t.replace(/^\s*(?:vlq\s*#\d+|[RLG]\d+(?:\s+(?:owner|credits|wallet credits))?|#\d+|Decision \d+|Owner decision \d+|Owner \d+ \w+|UX \([^)]*\)|AI-area gap L\d+|Scale suite)\s*(?:\([^)]*\))?\s*[:.]?\s*/i, ''); }
  t = t.replace(/was [A-Z][A-Z_]{3,}( in code)?\s*/g, '').replace(/\(([^()]*)\)/g, (all, x: string) => CODE.test(x) ? '' : all).replace(/\s+([.,;:])/g, '$1');
  const alone = t.trim().match(/^features\.([\w.]+?)\.?$/); if (alone) return `Works while the switch “${switchName(alone[1])}” is on.`;
  t = t.replace(/^\s*features\.[\w]+(?:\s*\([^)]*\))?\s*[.:]\s*/, '').replace(/^\s*[\w]+\.py\s*\.?\s*/, '').replace(/^Our own apps\s*\.?\s*$/, '').replace(/^Lead forms\s*\.?\s*$/, '')
    .replace(/\bfeatures\.(\w+)/g, (_, k) => `“${switchName(k)}”`).replace(/\b(?:the )?switch ([a-z]+[A-Z]\w*)/g, (_, k) => `the switch “${switchName(k)}”`)
    .replace(/Admin (?:>|→) /g, '').replace(/a person gets 429/g, 'a person is asked to wait').replace(/\bgets? (?:403|426|503)\b/g, 'is refused').replace(/\s+([.,;:])/g, '$1').replace(/\s*→\s*/g, ' > ').replace(/  +/g, ' ').trim();
  t = t.replace(/^\(([^()]+)\)$/, '$1').replace(/^[\s.;:,]+/, '');
  return t ? t.charAt(0).toUpperCase() + t.slice(1) : '';
}
/** One choice of a list: "routeStory" → "Route story"; short codes and numbers stay as they are. */
export const plainChoice = (o: unknown): string => { const s = String(o); return /^[a-z]+[A-Z_][A-Za-z_]*$/.test(s) || /^[a-z]{4,}$/.test(s) ? words(s) : s; };
/** Any switch or setting key as words. */
export const keyInWords = words;
const SHORT = new Set(['kyc', 'gst', 'tds', 'tcs', 'upi', 'sms', 'otp', 'cod', 'emi', 'pan', 'url', 'qr', 'pdf', 'csv', 'id', 'ip', 'cpc', 'cpm', 'cpv', 'cpl', 'cpa', 'cpi', 'ctr', 'nps', 'sla', 'dpdp', 'tv', 'vip', 'api', 'sac', 'hsn', 'b2b', 'b2c', 'faq', 'pin', 'cpu', 'gpu']);
const SAID: Record<string, string> = { upi_direct: 'Our own UPI ID',
  razorpay: 'Razorpay', phonepe: 'PhonePe', paytm: 'Paytm', cashfree: 'Cashfree', google_play: 'Android app store', app_store: 'iPhone app store', rji: 'RAJI', raji: 'RAJI', loopvib: 'LoopVib', adworks: 'Paid ads',
  owner: 'Owner', super_admin: 'Platform admin', ops_admin: 'Operations admin', devops_admin: 'Server admin', read_only: 'Read only', in_app: 'In the app', opt_in: 'Said yes', opt_out: 'Said no', na: 'Does not apply', ok: 'OK',
};
const ID = /^(?:usr|org|ord|sub|cmp|adv|post|conv|plan|pay|inv|tkt)_/;
/** A code the server sends (a state, a kind, a role, a company) as a word: "on_hold" → "On hold", "kyc" → "KYC". Ids, handles, numbers and sentences stay as they are. */
export const codeWord = (v: unknown): string => {
  const s = String(v ?? ''); if (SAID[s]) return SAID[s]; if (/^[A-Z]+(?:_[A-Z]+)+$/.test(s)) return codeWord(s.toLowerCase());
  if (!/^[a-z]{2,}(?:_[a-z]+|[A-Z][a-z]+)*$/.test(s) || ID.test(s)) return SHORT.has(s) ? s.toUpperCase() : s;
  return words(s).replace(/[A-Za-z]+/g, w => SHORT.has(w.toLowerCase()) ? w.toUpperCase() : w);
};
/** What was done, in the history: "price.draft" → "Price draft". */
export const actionWords = (a: string) => words(a).replace(/[A-Za-z]+/g, w => SHORT.has(w.toLowerCase()) ? w.toUpperCase() : w);
const CAMEL = /\b[a-z]+(?:[A-Z][a-z]+)+\b/g, apart = (w: string) => w.replace(/[A-Z]/g, c => ' ' + c.toLowerCase());
/** The switch names inside a sentence of the server: "downloadOthers is on but can't work" → "Download others is on but can't work". */
export const namesInWords = (s: string): string => s.replace(CAMEL, w => named[w] ?? words(w));
/** The detail of a history entry in words: "jobs.home_help {'slab': {'type': 'per_unit'}, 'active': False}" → "Jobs home help slab: type: per unit, active: no".
 *  Only codes and such a list of settings change. Sentences, ids, handles, addresses, file names and links stay as they are. */
export const detailWords = (s: string): string => s
  .replace(/^asked: [^:]*(?= on\b)/, namesInWords)      // “Turn on” pressed on a page: the switches by their names
  .replace(/\{['"][^]*\}/g, x => x.replace(/\bTrue\b|\btrue\b/g, 'yes').replace(/\bFalse\b|\bfalse\b/g, 'no').replace(/\bNone\b|\bnull\b/g, 'empty').replace(/[{}[\]'"]/g, '').replace(/[a-z]+(?:_[a-z]+)+/g, w => w.replace(/_/g, ' ')).replace(CAMEL, apart))
  .replace(/\[['"][^\]]*['"]\]/g, x => x.replace(/[[\]'"]/g, '')).replace(/(?<![\w./-])[a-z]+(?:[A-Z][a-z]+)+(?=: )/g, apart)
  .replace(/^([a-z_]+)=(?=[a-z_]+\.[a-z])/, '$1: ').replace(/(?<=[a-z]),(?=[a-z_]+\.[a-z])/g, ', ')
  .replace(/(?<![@\w./-])[a-z]{2,}(?:[._][a-z]+)+\b(?![@\w/-]|\.\w)/g, w => /\.(?:com|in|app|org|net|csv|json|pdf|png|jpe?g|webp|zip|html|md|mp[34])$/.test(w) || ID.test(w) ? w : actionWords(w));
