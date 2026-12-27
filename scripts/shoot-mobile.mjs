// Screenshots every mobile screen into ONE folder: screenshots/user/<NN-name>.png (+ <NN-name>-full.png for long screens).
// Signs in through the real Sign-in screen against the live API (default http://localhost:8787) first.
// Usage: (cd mobile && npx expo export -p web) && node scripts/shoot-mobile.mjs [folderPrefix]
import { assertLocal, lockToLocal } from './local-only.mjs';
import { onlyReachable } from './web-target.mjs';
import { signInWeb } from './web-sign-in.mjs';
import { distFile } from './dist-file.mjs';
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module'; import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const dist = path.join(root, 'mobile', 'dist');
// Two flat folders: Social module → screenshots/vibeloop, Chat module → screenshots/chat
const CHAT = new Set(['Chats', 'ChatRoom', 'NewChat', 'ChatSearch', 'Starred', 'Friends', 'MyCode', 'Vibes', 'StatusCompose', 'StatusView', 'Towns', 'TownRoom', 'CreateTown', 'ChatMe', 'ChangeHandle', 'ChatSecurity', 'BubbleMojiGallery', 'ShareToChat', 'Accounts', 'LanguageRegion', 'Call', 'CallLog', 'SnapView', 'HushSettings', 'HushProfile', 'HushPrivacy', 'HushBlocked', 'HushNotifications', 'HushChats', 'HushArchive', 'HushCalls', 'HushSecurity', 'HushStorage', 'HushAbout', 'HushExtras', 'SafeArrival', 'Pacts', 'HushTab', 'CheckInCircle', 'PlanBoard', 'BirthdayBuddy', 'RideRota', 'DecisionDice', 'GiftPool', 'ChoreRotation', 'WatchQueue', 'SecretSanta', 'LendLog', 'HabitBuddies', 'TripPlanner', 'EmergencyCard', 'RemindThem', 'MeetingNotes', 'MemoryJar', 'KindnessStreak', 'QuietReply', 'ConfessionBox', 'TimeZoneBoard', 'ReadLaterShelf', 'StudySprint', 'SharedBudget', 'VoteToPin', 'HushNightOwl', 'HushGroupRoles', 'HushShopList', 'HushDeadlinePolls', 'HushVoiceNoteNotes', 'HushChatStreak', 'ExpenseCards', 'HouseRules', 'PlaceNoteDrop', 'CountdownTogether', 'WakeUpBuddy', 'GratitudeRound', 'RecipeSwap', 'WorkoutPair', 'PackingKits', 'MoodWeather', 'NightQuestion', 'LostFoundBoard', 'SilentCheck', 'SharedNotesPad', 'GroupAnniversary', 'PollOfPlans']);
const DIRS = { social: path.join(root, 'screenshots', 'vibeloop'), chat: path.join(root, 'screenshots', 'chat') };
const out = DIRS.social;
const API = process.env.API_URL || 'http://localhost:8787'; assertLocal(API);
const { chromium } = createRequire(path.join(root, 'admin', 'package.json'))('playwright');
const src = fs.readFileSync(path.join(root, 'mobile/src/navigation/routes.ts'), 'utf8');
const SCREENS = onlyReachable([...src.matchAll(/name: '(\w+)', folder: '([\w-]+)'(?:, query: '([^']+)')?/g)].map(m => ({ name: m[1], folder: m[2], q: m[3] })), s => s.name, s => s.q);   // before anything is deleted
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.ttf': 'font/ttf' };
const PORT = 4175;
const server = http.createServer((req, res) => {
  const p = distFile(dist, req.url);
  res.writeHead(200, { 'content-type': TYPES[path.extname(p)] ?? 'application/octet-stream' }); fs.createReadStream(p).pipe(res);
}).listen(PORT);
const only = process.argv[2];
if (!only) { for (const d of [...Object.values(DIRS), path.join(root, 'screenshots', 'user')]) fs.rmSync(d, { recursive: true, force: true }); }
for (const d of Object.values(DIRS)) fs.mkdirSync(d, { recursive: true });
// Money features are admin-switchable and OFF by default. Turn them on for the shoot (so Stash/Backstage Pass/Props/Cash Flow/Boosts show), restore after.
const apiJ = async (m, p, b, t) => (await fetch(API + p, { method: m, headers: { 'content-type': 'application/json', ...(t ? { authorization: 'Bearer ' + t } : {}) }, body: b && JSON.stringify(b) })).json();
const ADM = (await apiJ('POST', '/auth/login', { email: 'admin@vibeloop.app', password: process.env.SEED_PASSWORD ?? (() => { throw new Error('Set SEED_PASSWORD'); })() })).token;
const moneyBefore = await apiJ('GET', '/admin/money/settings', null, ADM);
const SWITCH = process.env.KEEP_SWITCHES !== '1';      // on a copy that others use too, no switch is touched
// whatever happens after this, the switches go back: at the end, after an error, and when somebody stops the script
let back = !SWITCH; const putBack = async () => { if (back) return; back = true; const r = await fetch(API + '/admin/money/settings', { method: 'PUT', headers: { 'content-type': 'application/json', authorization: 'Bearer ' + ADM }, body: JSON.stringify(moneyBefore) }); if (!r.ok) console.error(`The money switches are NOT back as they were (${r.status}). Look at them in admin.`); };
for (const [e, code] of [['SIGINT', 130], ['SIGTERM', 143], ['SIGALRM', 142], ['uncaughtException', 1], ['unhandledRejection', 1]]) process.on(e, x => { if (code === 1) console.error(x); putBack().catch(y => console.error('The money switches are NOT back as they were:', y.message)).finally(() => process.exit(code)); });
if (SWITCH) await apiJ('PUT', '/admin/money/settings', { ...moneyBefore, money: true, subscriptions: true, store: true, tips: true, ads: true, platformFees: true }, ADM);
const browser = await chromium.launch({ channel: 'chrome' });
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true });
const lock = await lockToLocal(ctx); const page = await ctx.newPage(); let errors = [];
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); }); page.on('pageerror', e => errors.push(e.message));
const base = `http://localhost:${PORT}`;
// sign in once through the UI (session token lives in this tab's sessionStorage)
await signInWeb(page, base, API, { wrong: () => page.screenshot({ path: path.join(out, '01b-otp-code.png') }) });      // the page that asks for the code
console.log('✓ signed in against', API);
let failures = 0;
for (const s of SCREENS.filter(x => !only || x.folder.startsWith(only))) {
  errors = [];
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${base}/?s=${s.name}${s.q ? '&' + s.q : ''}`, { waitUntil: 'networkidle' });
  await page.waitForTimeout(/^(5|6)\d-/.test(s.folder) ? 2200 : 900);
  const dir = CHAT.has(s.name) || s.folder.includes('hush') ? DIRS.chat : DIRS.social;  // Hush Hub/Guide/Notes → chat folder
  await page.screenshot({ path: path.join(dir, `${s.folder}.png`) });
  const h = await page.evaluate(() => Math.max(...[...document.querySelectorAll('div')].filter(d => d.offsetParent !== null && getComputedStyle(d).overflowY !== 'visible' && d.getBoundingClientRect().left >= 0 && d.getBoundingClientRect().left < 50).map(d => d.scrollHeight), 844));
  if (h > 900) { await page.setViewportSize({ width: 390, height: Math.min(h, 6000) }); await page.waitForTimeout(400); await page.screenshot({ path: path.join(dir, `${s.folder}-full.png`) }); }
  const real = errors.filter(e => !/favicon/.test(e));
  if (real.length) { failures++; console.log(`✗ ${s.folder}\n   ${real.slice(0, 3).join('\n   ')}`); } else console.log(`✓ ${s.folder}`);
}
// ---- Server-driven theme variant: same account switched to country US → admin's US theme (Ocean social / Coral chat) ----
if (!only) {
  const api = async (m, p, b, t) => (await fetch(API + p, { method: m, headers: { 'content-type': 'application/json', ...(t ? { authorization: 'Bearer ' + t } : {}) }, body: b && JSON.stringify(b) })).json();
  const T = (await api('POST', '/auth/login', { email: 'riya@vibeloop.app', password: process.env.SEED_PASSWORD ?? (() => { throw new Error('Set SEED_PASSWORD'); })() })).token;
  await api('PATCH', '/me/profile', { country: 'US' }, T);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${base}/?s=Home`, { waitUntil: 'networkidle' }); await page.waitForTimeout(2500);            // config arrives → theme changed → app reloads itself
  for (const [name, q, file, mod] of [['Home', '', '70-theme-us-home', 'social'], ['Explore', '', '71-theme-us-explore', 'social'], ['Profile', '', '72-theme-us-profile', 'social'],
                                      ['Chats', '', '73-theme-us-chat-list', 'chat'], ['ChatMe', '', '75-theme-us-chat-me', 'chat']]) {
    await page.goto(`${base}/?s=${name}${q ? '&' + q : ''}`, { waitUntil: 'networkidle' }); await page.waitForTimeout(2200);
    await page.screenshot({ path: path.join(DIRS[mod], `${file}.png`) }); console.log('✓', file);
  }
  await api('PATCH', '/me/profile', { country: 'IN' }, T);
}
await putBack();
await browser.close(); server.close(); process.exit(!lock.check() ? 2 : failures ? 1 : 0);
